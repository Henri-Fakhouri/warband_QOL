"""Offline Unicorn CPU emulation + Pendor module patcher tests for Personal Hunting Rifle."""
from pathlib import Path
import shutil, struct, sys, tempfile
import pefile, unicorn
from unicorn import x86_const as x86

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine' / 'personal2'))
import rifle_module

EXE_PATH = ROOT / 'engine' / 'personal2' / 'mb_warband_wse2_x64_QoL_Tracker.exe'
ASSETS_DIR = ROOT / 'assets' / 'personal_rifle'
BASE = 0x140000000

# Verified RVAs from rifle.py / rifle.c (unified main layout)
W_TICK     = 0x860000
W_RESET    = 0x860040
W_SPAWN    = 0x860070
W_DMG      = 0x8600c0
W_RELOAD   = 0x860180
W_USE_AMMO = 0x8601d0
RIFLE_STATE = 0x85ae00
MASK_HI = 0x859f02
RELOAD_KEY = 0x859f04
NET_ACTIVE = 0x76c1c0 + 0x59


def test_unicorn_native():
    raw = EXE_PATH.read_bytes()
    pe = pefile.PE(data=raw, fast_load=True)
    img_sz = (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff

    mu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
    mu.mem_map(BASE, img_sz)
    for s in pe.sections:
        if s.SizeOfRawData:
            mu.mem_write(BASE + s.VirtualAddress, raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData])

    # Synthetic heap + stack
    HEAP = 0x200000000
    STACK = 0x300000000
    RET_TRAP = 0x3fffff000
    mu.mem_map(HEAP, 0x200000)
    mu.mem_map(STACK, 0x20000)
    mu.mem_map(RET_TRAP, 0x1000)

    # Synthetic memory layout inside HEAP
    MISSION   = HEAP + 0x00000
    CHUNKS    = HEAP + 0x01000
    PAGE0     = HEAP + 0x02000  # 2 agents: agent 0 (player), agent 1 (hostile), agent 2 (ally)
    ITEMS     = HEAP + 0x40000  # 3 item kinds: 0=sword, 1=itm_personal_hunting_rifle, 2=itm_personal_rifle_cartridges
    SOUNDS    = HEAP + 0x44000  # 6 sounds
    STRINGS   = HEAP + 0x46000
    WIN       = HEAP + 0x48000
    POPUP     = HEAP + 0x49000
    WIDGET    = HEAP + 0x4a000
    MISSILE   = HEAP + 0x4b000
    DMG_OUT   = HEAP + 0x4e000
    CRUSH_OUT = HEAP + 0x4e010

    # Helper to write an rglString at addr with c-string in STRINGS
    str_cursor = [STRINGS]
    def put_rstr(addr, text: str):
        b = text.encode('latin1') + b'\0'
        sp = str_cursor[0]
        mu.mem_write(sp, b)
        str_cursor[0] += (len(b) + 15) & ~15
        mu.mem_write(addr + 8, struct.pack('<Q', sp))
        mu.mem_write(addr + 20, struct.pack('<I', len(text)))

    # Set up g_itemKinds (3 items)
    mu.mem_write(BASE + 0x697e30, struct.pack('<Q', ITEMS))
    mu.mem_write(BASE + 0x697e74, struct.pack('<I', 3))
    put_rstr(ITEMS + 0 * 0x770 + 0x90, 'itm_sword')
    put_rstr(ITEMS + 1 * 0x770 + 0x90, 'itm_personal_hunting_rifle')
    mu.mem_write(ITEMS + 1 * 0x770 + 0x704, struct.pack('<I', 6))
    put_rstr(ITEMS + 2 * 0x770 + 0x90, 'itm_personal_rifle_cartridges')
    mu.mem_write(ITEMS + 2 * 0x770 + 0x704, struct.pack('<I', 120))

    # Set up g_soundManager (6 sounds)
    snd_names = [
        'snd_qol_rifle_shot', 'snd_qol_rifle_empty', 'snd_qol_rifle_mag_out',
        'snd_qol_rifle_mag_in', 'snd_qol_rifle_reload_done', 'snd_qol_rifle_casing',
    ]
    mu.mem_write(BASE + 0x69b0b0 + 0x10, struct.pack('<I', len(snd_names)))
    mu.mem_write(BASE + 0x69b0b0 + 0x18, struct.pack('<Q', SOUNDS))
    for i, nm in enumerate(snd_names):
        put_rstr(SOUNDS + i * 0x68, nm)

    # Set up g_mission + 3 agents (0=player, 1=enemy, 2=ally)
    mu.mem_write(BASE + 0x697e48, struct.pack('<Q', MISSION))
    mu.mem_write(MISSION + 0xc, struct.pack('<I', 16))
    mu.mem_write(MISSION + 0x28, struct.pack('<Q', CHUNKS))
    mu.mem_write(MISSION + 0xc0, struct.pack('<I', 0))  # playerAgentNo = 0
    mu.mem_write(CHUNKS, struct.pack('<Q', PAGE0))
    for idx in range(3):
        ag = PAGE0 + idx * 0x9640
        mu.mem_write(ag + 8, struct.pack('<I', 1))    # active
        mu.mem_write(ag + 0xc, struct.pack('<I', idx))
        mu.mem_write(ag + 0x30, struct.pack('<I', 1))  # m_status = 1 (as_alive, verified in mbAgent::isAlive)

    # Player wields rifle in slot 0 (full 6), empty slot 1, rifle meta-mesh present
    PLAYER = PAGE0
    RIFLE_MESH = HEAP + 0x4f000
    mu.mem_write(PLAYER + 0xa78, struct.pack('<I', 0))
    mu.mem_write(PLAYER + 0x938, struct.pack('<Q', RIFLE_MESH))
    mu.mem_write(PLAYER + 0xa1c + 0, struct.pack('<II', 1, 0))  # rifle: kind=1, used=0 -> 6
    mu.mem_write(PLAYER + 0xa1c + 8, struct.pack('<iI', -1, 0))  # no cartridge stack
    mu.mem_write(PLAYER + 0xa1c + 16, struct.pack('<II', 0, 0)) # sword: kind=0

    # Tactical window & popup
    mu.mem_write(WIN + 0x68, struct.pack('<Q', POPUP))
    mu.mem_write(POPUP + 0x164, struct.pack('<ff', 1.333, 0.75))

    # Stubs for engine calls intercepted by hooks
    events = {'sounds': [], 'actions': [], 'prog': [], 'bolt': [], 'hud_text': None, 'hud_visible': False, 'spawn_calls': 0, 'dmg_orig_calls': 0}
    key_clicks = set()
    relations = {(0, 1): -1, (0, 2): 1}

    stubs = {
        BASE + 0x267c80: 'updateControls',
        BASE + 0x62490:  'spawnMissile',
        BASE + 0x61e90:  'updateReload',
        BASE + 0x62d90:  'useAmmoOrig',
        BASE + 0x1780d0: 'calcDamage',
        BASE + 0x170520: 'getRelation',
        BASE + 0x57730:  'playSound',
        BASE + 0x2c2c0:  'setAction',
        BASE + 0x2cd70:  'setActionProg',
        BASE + 0x3219e0: 'setVtxTime',
        BASE + 0x306f70: 'isKeyClicked',
        BASE + 0x371f70: 'strInit',
        BASE + 0x385a70: 'makeText',
        BASE + 0x384b30: 'nop',
        BASE + 0x383730: 'nop',
        BASE + 0x384780: 'nop',
        BASE + 0x3847c0: 'setText',
        BASE + 0x384c10: 'nop',
        BASE + 0x384b20: 'show',
        BASE + 0x384b10: 'hide',
        BASE + 0x38fc80: 'winClear',
    }
    for addr in stubs:
        mu.mem_write(addr, b'\xc3')  # ret

    def on_code(uc, addr, size, user_data):
        name = stubs.get(addr)
        if not name:
            return
        if name == 'spawnMissile':
            events['spawn_calls'] += 1
            uc.reg_write(x86.UC_X86_REG_RAX, 7)  # valid missile id
        elif name == 'calcDamage':
            events['dmg_orig_calls'] += 1
            dmg_ptr = uc.reg_read(x86.UC_X86_REG_R9)
            uc.mem_write(dmg_ptr, struct.pack('<f', 42.0))
        elif name == 'getRelation':
            a = uc.reg_read(x86.UC_X86_REG_RDX) & 0xffffffff
            b = uc.reg_read(x86.UC_X86_REG_R8) & 0xffffffff
            rel = relations.get((a, b), 0)
            uc.reg_write(x86.UC_X86_REG_RAX, rel & 0xffffffff)
        elif name == 'playSound':
            snd_id = uc.reg_read(x86.UC_X86_REG_R8) & 0xffffffff
            events['sounds'].append(snd_names[snd_id] if snd_id < len(snd_names) else snd_id)
        elif name == 'setAction':
            ag = uc.reg_read(x86.UC_X86_REG_RCX)
            ch = struct.unpack('<i', struct.pack('<I', uc.reg_read(x86.UC_X86_REG_RDX) & 0xffffffff))[0]
            act = struct.unpack('<i', struct.pack('<I', uc.reg_read(x86.UC_X86_REG_R8) & 0xffffffff))[0]
            events['actions'].append((ch, act))
            if ch == 1:
                uc.mem_write(ag + 0x878, struct.pack('<i', act))
            uc.reg_write(x86.UC_X86_REG_RAX, 1)
        elif name == 'setActionProg':
            ch = uc.reg_read(x86.UC_X86_REG_RDX) & 0xffffffff
            pr = struct.unpack('<f', struct.pack('<I', uc.reg_read(x86.UC_X86_REG_XMM2) & 0xffffffff))[0]
            events['prog'].append((ch, round(pr, 2)))
        elif name == 'setVtxTime':
            t = struct.unpack('<f', struct.pack('<I', uc.reg_read(x86.UC_X86_REG_XMM1) & 0xffffffff))[0]
            events['bolt'].append(t)
        elif name == 'updateReload':
            ag = uc.reg_read(x86.UC_X86_REG_RCX)
            uc.mem_write(ag + 0x911c, struct.pack('<i', 199))  # stock sets reload_musket (199)
        elif name == 'useAmmoOrig':
            amt = uc.reg_read(x86.UC_X86_REG_RDX) & 0xffffffff
            uc.reg_write(x86.UC_X86_REG_RAX, amt)
        elif name == 'isKeyClicked':
            sc = uc.reg_read(x86.UC_X86_REG_RDX) & 0xffffffff
            uc.reg_write(x86.UC_X86_REG_RAX, 1 if sc in key_clicks else 0)
        elif name == 'strInit':
            rstr = uc.reg_read(x86.UC_X86_REG_RCX)
            cstr = uc.reg_read(x86.UC_X86_REG_RDX)
            raw_b = bytes(uc.mem_read(cstr, 48)).split(b'\0', 1)[0]
            uc.mem_write(rstr + 8, struct.pack('<Q', cstr))
            uc.mem_write(rstr + 20, struct.pack('<I', len(raw_b)))
        elif name == 'makeText':
            uc.reg_write(x86.UC_X86_REG_RAX, WIDGET)
        elif name == 'setText':
            rstr = uc.reg_read(x86.UC_X86_REG_R8)
            sp = struct.unpack('<Q', uc.mem_read(rstr + 8, 8))[0]
            n = struct.unpack('<I', uc.mem_read(rstr + 20, 4))[0]
            events['hud_text'] = bytes(uc.mem_read(sp, n)).decode('latin1')
        elif name == 'show':
            events['hud_visible'] = True
        elif name == 'hide':
            events['hud_visible'] = False

    mu.hook_add(unicorn.UC_HOOK_CODE, on_code)

    def call_tick(dt=0.05):
        sp = STACK + 0x10000
        mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
        mu.reg_write(x86.UC_X86_REG_RSP, sp)
        mu.reg_write(x86.UC_X86_REG_RCX, WIN)
        mu.reg_write(x86.UC_X86_REG_XMM1, struct.unpack('<I', struct.pack('<f', dt))[0])
        mu.reg_write(x86.UC_X86_REG_XMM2, 0)
        mu.emu_start(BASE + W_TICK, RET_TRAP)

    def call_spawn(agent=PLAYER):
        sp = STACK + 0x10000
        mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
        mu.reg_write(x86.UC_X86_REG_RSP, sp)
        mu.reg_write(x86.UC_X86_REG_RCX, agent)
        mu.emu_start(BASE + W_SPAWN, RET_TRAP)
        res = mu.reg_read(x86.UC_X86_REG_RAX)
        return struct.unpack('<q', struct.pack('<Q', res))[0]

    def call_dmg(attacker=0, victim=1, weapon_kind=1):
        mu.mem_write(MISSILE + 0x2030, struct.pack('<I', weapon_kind))
        mu.mem_write(DMG_OUT, struct.pack('<f', 0.0))
        sp = STACK + 0x10000
        mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
        mu.mem_write(sp + 0x28, struct.pack('<Q', CRUSH_OUT))
        mu.mem_write(sp + 0x30, struct.pack('<Q', attacker))
        mu.mem_write(sp + 0x38, struct.pack('<Q', victim))
        mu.mem_write(sp + 0x40, struct.pack('<Q', 0))
        mu.mem_write(sp + 0x48, struct.pack('<Q', 0))
        mu.reg_write(x86.UC_X86_REG_RSP, sp)
        mu.reg_write(x86.UC_X86_REG_RCX, MISSION)
        mu.reg_write(x86.UC_X86_REG_RDX, 0)
        mu.reg_write(x86.UC_X86_REG_R8, MISSILE)
        mu.reg_write(x86.UC_X86_REG_R9, DMG_OUT)
        mu.emu_start(BASE + W_DMG, RET_TRAP)
        return struct.unpack('<f', mu.mem_read(DMG_OUT, 4))[0]

    # 1. Feature bit 13 OFF -> complete no-op
    mu.mem_write(BASE + MASK_HI, bytes([0]))
    assert call_dmg(0, 1, 1) == 42.0
    call_tick(0.05)
    assert events['hud_visible'] is False

    # 2. Enable bit 13 (0x20), test multiplayer guard -> complete no-op
    mu.mem_write(BASE + MASK_HI, bytes([0x20]))
    mu.mem_write(BASE + NET_ACTIVE, bytes([1]))
    assert call_dmg(0, 1, 1) == 42.0
    mu.mem_write(BASE + NET_ACTIVE, bytes([0]))

    # 3. Singleplayer + bit 13 ON: HUD shows '6 / INF'
    call_tick(0.05)
    assert events['hud_visible'] is True
    assert events['hud_text'] == '6 / INF', events['hud_text']

    # Exercise both real getAmmoValues call sites, including the two stack outputs.
    for site, slot in [(0x4ea12, 0), (0x62cd7, -1)]:
        sp, out = STACK + 0xff00, HEAP + 0x56000
        mu.mem_write(sp+32, struct.pack('<QQ', out+12, out+16))
        mu.mem_write(out, b'X'*20)
        for reg, value in [(x86.UC_X86_REG_RSP, sp), (x86.UC_X86_REG_RCX, PLAYER),
                           (x86.UC_X86_REG_RDX, out), (x86.UC_X86_REG_R8, slot),
                           (x86.UC_X86_REG_R9, out+8)]:
            mu.reg_write(reg, value)
        mu.emu_start(BASE+site, BASE+site+5, count=5000)
        assert mu.reg_read(x86.UC_X86_REG_RAX) == out
        assert struct.unpack('<5i', mu.mem_read(out, 20)) == (2, 0, 120, 120, -1)
        assert mu.reg_read(x86.UC_X86_REG_RSP) == sp

    def call_use_ammo(agent=PLAYER, amt=2):
        sp = STACK + 0x10000
        mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
        mu.reg_write(x86.UC_X86_REG_RSP, sp)
        mu.reg_write(x86.UC_X86_REG_RCX, agent)
        mu.reg_write(x86.UC_X86_REG_RDX, amt)
        mu.emu_start(BASE + W_USE_AMMO, RET_TRAP)
        return mu.reg_read(x86.UC_X86_REG_RAX) & 0xffffffff

    # 4. Fire 1 shot -> mag=5, unlimited reserve (native useAmmo suppressed -> returns 0!), cooldown blocks 2nd shot
    assert call_spawn(PLAYER) == 7
    assert call_use_ammo(PLAYER, 1) == 0  # native useAmmo suppressed for rifle!
    assert call_use_ammo(PAGE0 + 0x9640, 3) == 3  # NPC useAmmo passes through untouched!
    assert call_spawn(PLAYER) == -1  # blocked by 0.333s fire interval!
    call_tick(0.05)
    assert events['hud_text'] == '5 / INF', events['hud_text']

    # Advance 0.45s -> casing clink plays & cooldown clears
    for _ in range(9):
        call_tick(0.05)
    assert 'snd_qol_rifle_casing' in events['sounds']

    # 5. Fire 2nd shot -> mag=4 / INF, then partial manual reload with default key T (20)
    assert call_spawn(PLAYER) == 7
    assert call_use_ammo(PLAYER, 1) == 0
    call_tick(0.05)
    assert events['hud_text'] == '4 / INF', events['hud_text']

    events['sounds'].clear()
    events['actions'].clear()
    events['prog'].clear()
    key_clicks.add(20)  # DIK_T
    call_tick(0.05)
    key_clicks.clear()
    assert events['sounds'] == ['snd_qol_rifle_mag_out']
    # Verify exact mbAgent::setAction ABI: channel=1 FIRST, action=196 (reload_pistol) SECOND!
    assert (1, 196) in events['actions'], events['actions']
    assert len(events['prog']) >= 1 and events['prog'][0][0] == 1, events['prog']
    assert '[RELOAD]' in events['hud_text']
    assert call_spawn(PLAYER) == -1  # firing blocked while reloading!
    # Repeated native reload-completion useAmmo calls during reload MUST return 0 and NEVER drain reserve!
    for _ in range(20):
        assert call_use_ammo(PLAYER, 2) == 0
    # Verify bolt cycling vertex animation fired (1.0 on shot, 2.0 on close)
    assert 1.0 in events['bolt'] and 2.0 in events['bolt'], events['bolt']

    # Verify updateReloadAction hook overrides native ramrod (199) -> non-ramrod (196)
    sp = STACK + 0x10000
    mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
    mu.reg_write(x86.UC_X86_REG_RSP, sp)
    mu.reg_write(x86.UC_X86_REG_RCX, PLAYER)
    mu.reg_write(x86.UC_X86_REG_RDX, ITEMS + 1 * 0x770)
    mu.emu_start(BASE + W_RELOAD, RET_TRAP)
    assert struct.unpack('<i', mu.mem_read(PLAYER + 0x911c, 4))[0] == 196

    # Advance 2.5s -> mag_in, reload_done, mag=6 / INF (unused rounds preserved!)
    for _ in range(52):
        call_tick(0.05)
    rel_sounds = [s for s in events['sounds'] if s != 'snd_qol_rifle_casing']
    assert rel_sounds == ['snd_qol_rifle_mag_out', 'snd_qol_rifle_mag_in', 'snd_qol_rifle_reload_done'], events['sounds']
    assert events['hud_text'] == '6 / INF', events['hud_text']

    # 6. Reload interruption on weapon switch: ammo must NOT change
    for _ in range(10): call_tick(0.05)
    assert call_spawn(PLAYER) == 7
    assert call_use_ammo(PLAYER, 1) == 0
    key_clicks.add(20)
    call_tick(0.05)
    key_clicks.clear()
    assert '[RELOAD]' in events['hud_text']
    # Switch to sword (slot 2)
    mu.mem_write(PLAYER + 0xa78, struct.pack('<I', 2))
    call_tick(0.05)
    assert events['hud_visible'] is False
    # Switch back to rifle (slot 0) -> still 5 / INF, not reloading
    mu.mem_write(PLAYER + 0xa78, struct.pack('<I', 0))
    call_tick(0.05)
    assert events['hud_text'] == '5 / INF', events['hud_text']

    # 7. Empty magazine click + auto-reload
    for _ in range(5):
        for _ in range(8): call_tick(0.05)
        assert call_spawn(PLAYER) == 7
        assert call_use_ammo(PLAYER, 1) == 0
    call_tick(0.05)
    assert events['hud_text'] == '0 / INF', events['hud_text']
    events['sounds'].clear()
    key_clicks.add(0xe0)  # left mouse click on empty mag
    call_tick(0.05)
    key_clicks.clear()
    assert events['sounds'] == ['snd_qol_rifle_empty', 'snd_qol_rifle_mag_out']
    assert '[RELOAD]' in events['hud_text']

    for _ in range(52): call_tick(0.05)
    assert events['hud_text'] == '6 / INF'
    assert mu.mem_read(PLAYER + 0xa1c + 8, 8) == struct.pack('<iI', -1, 0)
    assert call_spawn(PLAYER) == 7

    # 8. Instant-kill & shield-shatter damage guards
    assert call_dmg(attacker=0, victim=1, weapon_kind=1) == 10000.0  # player + rifle + enemy -> LETHAL
    assert call_dmg(attacker=0, victim=1, weapon_kind=0) == 42.0     # player + sword + enemy -> unchanged
    assert call_dmg(attacker=1, victim=0, weapon_kind=1) == 42.0     # NPC + rifle -> unchanged
    assert call_dmg(attacker=0, victim=2, weapon_kind=1) == 42.0     # player + rifle + ally -> unchanged

    # 9. mbItemKind::getRequirement (0x1419d0) on musket (type 17) returns Strength (0) even if rgl_config has -1
    mu.mem_write(BASE + 0x690270, struct.pack('<i', -1))
    mu.mem_write(BASE + 0x69026c, struct.pack('<i', -1))
    mu.mem_write(ITEMS + 1 * 0x770 + 0x6c0, bytes([17]))  # itp_type_musket
    out_attr, out_skill = DMG_OUT + 0x20, DMG_OUT + 0x24
    mu.mem_write(out_attr, struct.pack('<i', -99))
    mu.mem_write(out_skill, struct.pack('<i', -99))
    sp = STACK + 0x10000
    mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
    mu.reg_write(x86.UC_X86_REG_RSP, sp)
    mu.reg_write(x86.UC_X86_REG_RCX, ITEMS + 1 * 0x770)
    mu.reg_write(x86.UC_X86_REG_RDX, out_attr)
    mu.reg_write(x86.UC_X86_REG_R8, out_skill)
    mu.emu_start(BASE + 0x1419d0, RET_TRAP)
    assert struct.unpack('<i', mu.mem_read(out_attr, 4))[0] == 0
    assert struct.unpack('<i', mu.mem_read(out_skill, 4))[0] == -1

    # 10. mbAgent::getHandForItem (0x599f0) with exact rifle flags (23068689) returns 0 (right hand) both dismounted & mounted
    mu.mem_write(ITEMS + 1 * 0x770 + 0x6c0, struct.pack('<Q', 23068689))
    for horse_no in (-1, 1):
        mu.mem_write(PLAYER + 0x110, struct.pack('<i', horse_no))
        sp = STACK + 0x10000
        mu.mem_write(sp, struct.pack('<Q', RET_TRAP))
        mu.reg_write(x86.UC_X86_REG_RSP, sp)
        mu.reg_write(x86.UC_X86_REG_RCX, PLAYER)
        mu.reg_write(x86.UC_X86_REG_RDX, 0)  # slot 0 = rifle
        mu.reg_write(x86.UC_X86_REG_R8, 0)
        mu.emu_start(BASE + 0x599f0, RET_TRAP)
        hand = struct.unpack('<i', struct.pack('<I', mu.reg_read(x86.UC_X86_REG_RAX) & 0xffffffff))[0]
        assert hand == 0, f'Expected right hand (0) for horse_no={horse_no}, got {hand}'

    print('PASS: Unicorn native rifle tests (firing, 6-round mag, partial/empty reload, interruption, HUD, instant-kill guards, STR requirement, wieldable mounted & dismounted)')


def test_module_patcher():
    src_mod = Path.cwd() / 'Modules' / 'Pendor Enhanced'
    if not src_mod.exists():
        print('SKIP: Pendor Enhanced not found for module patcher test')
        return
    with tempfile.TemporaryDirectory(prefix='rifle_mod_test_') as tmp:
        mod = Path(tmp) / 'Pendor Enhanced'
        mod.mkdir()
        for fn in ('module.ini', 'sounds.txt', 'particle_systems.txt', 'actions.txt', 'item_kinds1.txt', 'menus.txt'):
            shutil.copy2(src_mod / fn, mod / fn)

        if rifle_module.detect_rifle_module_state(mod) != 'absent':
            rifle_module.uninstall_rifle_module(mod, save_compatible=False)
        # A later item (e.g. the saber) prevents tail removal. Build a clean
        # append fixture only in this temporary copy, never in the game module.
        items = mod / 'item_kinds1.txt'
        def blocks():
            return rifle_module._split_item_blocks(items.read_text(encoding='latin1').splitlines())[2]

        def fixture(rows):
            header = items.read_text(encoding='latin1').splitlines()[0]
            lines = [header, str(len(rows))] + [line for row in rows for line in row]
            items.write_text('\n'.join(lines) + '\n', encoding='latin1')

        ids = (rifle_module.ITEM_RIFLE, rifle_module.ITEM_AMMO)
        fixture([row for row in blocks() if row[0].split()[0] not in ids])
        orig_items = int((mod / 'item_kinds1.txt').read_text(encoding='latin1').splitlines()[1].strip())
        assert rifle_module.detect_rifle_module_state(mod) == 'absent'

        # Install + idempotency
        res1 = rifle_module.install_rifle_module(mod, ASSETS_DIR)
        assert rifle_module.detect_rifle_module_state(mod) == 'enabled'
        assert res1['rifle_idx'] == orig_items and res1['ammo_idx'] == orig_items + 1
        assert (mod / 'Resource' / 'warband_qol_rifle.brf').exists()
        assert (mod / 'Textures' / 'qol_hunting_rifle_diff.dds').exists()
        assert (mod / 'Sounds' / 'qol_rifle_shot.wav').exists()
        res2 = rifle_module.install_rifle_module(mod, ASSETS_DIR)
        assert res2['rifle_idx'] == res1['rifle_idx']

        # Save-compatible uninstall (default): preserves item count & indices with invalid_item stubs
        rifle_module.uninstall_rifle_module(mod, save_compatible=True)
        assert rifle_module.detect_rifle_module_state(mod) == 'stubbed'
        stub_count = int((mod / 'item_kinds1.txt').read_text(encoding='latin1').splitlines()[1].strip())
        assert stub_count == orig_items + 2
        assert not (mod / 'Resource' / 'warband_qol_rifle.brf').exists()

        # Re-enable after stubbing reuses exact same item IDs!
        res3 = rifle_module.install_rifle_module(mod, ASSETS_DIR)
        assert res3['rifle_idx'] == res1['rifle_idx'] and res3['ammo_idx'] == res1['ammo_idx']

        # Full uninstall restores original item count cleanly
        rifle_module.uninstall_rifle_module(mod, save_compatible=False)
        assert rifle_module.detect_rifle_module_state(mod) == 'absent'
        final_count = int((mod / 'item_kinds1.txt').read_text(encoding='latin1').splitlines()[1].strip())
        assert final_count == orig_items

        # A later item must retain its ID even if full removal was requested.
        rifle_module.install_rifle_module(mod, ASSETS_DIR)
        rows = blocks()
        later = rows[0].copy()
        later[0] = later[0].replace(later[0].split()[0], 'itm_test_after_rifle', 1)
        fixture(rows + [later])
        rifle_module.uninstall_rifle_module(mod, save_compatible=False)
        assert blocks()[orig_items + 2] == later
        rifle_module.install_rifle_module(mod, ASSETS_DIR)
        assert blocks()[orig_items + 2] == later

    print('PASS: Pendor module patcher tests (install, idempotency, save-compatible stubs, re-enable, full uninstall)')


if __name__ == '__main__':
    test_unicorn_native()
    test_module_patcher()
