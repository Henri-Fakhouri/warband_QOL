"""Save-safe, idempotent Pendor Enhanced module patcher for the Personal Hunting Rifle.

Supports:
- Installing all rifle module resources (BRF, DDS textures, WAV sounds, module.ini,
  sounds.txt, particle_systems.txt, actions.txt, item_kinds1.txt, menus.txt).
- Safe-compatible uninstallation (default): keeps inert placeholder item stubs in
  item_kinds1.txt (referencing built-in 'invalid_item') so existing saves never fail
  with 'Invalid number of item kinds' or missing-mesh errors, while removing camp
  acquisition, module.ini resource, and custom files.
- Full uninstallation (for saves that never touched the rifle feature).
"""
from pathlib import Path
import datetime, re, shutil

ITEM_RIFLE = 'itm_personal_hunting_rifle'
ITEM_AMMO = 'itm_personal_rifle_cartridges'
RES_LINE = 'load_mod_resource = warband_qol_rifle'

SOUND_FILES = [
    'qol_rifle_shot.wav',
    'qol_rifle_empty.wav',
    'qol_rifle_mag_out.wav',
    'qol_rifle_mag_in.wav',
    'qol_rifle_reload_done.wav',
    'qol_rifle_casing.wav',
]
SOUND_IDS = [
    'snd_qol_rifle_shot',
    'snd_qol_rifle_empty',
    'snd_qol_rifle_mag_out',
    'snd_qol_rifle_mag_in',
    'snd_qol_rifle_reload_done',
    'snd_qol_rifle_casing',
]
SOUND_FLAGS = [
    3232,  # shot: 0xCA0 = vol 12/10, priority 10, loud 3D rifle report
    2720,  # empty click: 0xAA0 = vol 10/10, priority 10
    2720,  # mag out: 0xAA0 = vol 10/10, priority 10
    2976,  # mag in: 0xBA0 = vol 11/10, priority 10
    2976,  # reload complete / bolt rack: 0xBA0 = vol 11/10, priority 10
    2208,  # brass casing clink: 0x8A0 = vol 8/10, priority 10
]
PSYS_IDS = [
    'psys_qol_rifle_flash',
    'psys_qol_rifle_smoke',
    'psys_qol_rifle_casing',
]
ACTION_IDS = [
    'qol_rifle_recoil',
    'qol_rifle_reload',
]
MENU_OPT_CLAIM = 'mno_qol_rifle_claim'
MENU_OPT_REMOVE = 'mno_qol_rifle_remove'

# Warband operand tag constants
TAG_SND = 1152921504606846976     # 16 << 56
TAG_PSYS = 1008806316530991104    # 14 << 56
TAG_ITM = 288230376151711744      # 4 << 56
TAG_TRP_PLAYER = 360287970189639680  # trp_player = (5 << 56) | 0
TAG_LOCAL0 = 1224979098644774912  # ":local0"


def _backup(path: Path):
    ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
    bak = path.with_name(f'{path.name}.qol-{ts}.bak')
    shutil.copy2(path, bak)
    return bak


def _atomic_write(path: Path, data: bytes, make_backup=True):
    if make_backup and path.exists():
        _backup(path)
    tmp = path.with_name(path.name + '.qol.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)


def patch_module_ini(mod_dir: Path, enable: bool):
    ini = mod_dir / 'module.ini'
    text = ini.read_text(encoding='latin1')
    lines = text.splitlines()
    has = any(l.strip() == RES_LINE for l in lines)
    if enable and not has:
        if lines and lines[-1].strip() != '':
            lines.append('')
        lines.append(RES_LINE)
        _atomic_write(ini, ('\r\n'.join(lines) + '\r\n').encode('latin1'))
    elif not enable and has:
        lines = [l for l in lines if l.strip() != RES_LINE]
        _atomic_write(ini, ('\r\n'.join(lines) + '\r\n').encode('latin1'))


def parse_sounds(mod_dir: Path):
    path = mod_dir / 'sounds.txt'
    lines = path.read_text(encoding='latin1').splitlines()
    assert lines[0].startswith('soundsfile version 3')
    n_samples = int(lines[1].strip())
    samples = lines[2:2 + n_samples]
    n_sounds = int(lines[2 + n_samples].strip())
    sounds = lines[3 + n_samples:3 + n_samples + n_sounds]
    tail = lines[3 + n_samples + n_sounds:]
    return lines[0], samples, sounds, tail


def patch_sounds(mod_dir: Path, enable: bool):
    """Register or remove our 6 rifle sounds. Returns dict {snd_id: index} when enabled."""
    hdr, samples, sounds, tail = parse_sounds(mod_dir)
    snd_map = {}
    for idx, s in enumerate(sounds):
        tok = s.split()[0]
        if tok in SOUND_IDS:
            snd_map[tok] = idx

    if enable:
        sample_names = [s.strip().split()[0] for s in samples]
        sample_indices = []
        for fn, fl in zip(SOUND_FILES, SOUND_FLAGS):
            if fn in sample_names:
                sidx = sample_names.index(fn)
                samples[sidx] = f' {fn} {fl}'
                sample_indices.append(sidx)
            else:
                sample_indices.append(len(samples))
                samples.append(f' {fn} {fl}')
                sample_names.append(fn)
        for sid, fl, sidx in zip(SOUND_IDS, SOUND_FLAGS, sample_indices):
            if sid in snd_map:
                sounds[snd_map[sid]] = f'{sid} {fl} 1 {sidx} 0 '
            else:
                snd_map[sid] = len(sounds)
                sounds.append(f'{sid} {fl} 1 {sidx} 0 ')
        out = [hdr, str(len(samples))] + samples + [str(len(sounds))] + sounds + tail
        _atomic_write(mod_dir / 'sounds.txt', ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return snd_map
    else:
        if not snd_map:
            return {}
        # Remove only if they are at the tail so we never shift other sound indices
        while sounds and sounds[-1].split()[0] in SOUND_IDS:
            sounds.pop()
        while samples and samples[-1].strip().split()[0] in SOUND_FILES:
            samples.pop()
        out = [hdr, str(len(samples))] + samples + [str(len(sounds))] + sounds + tail
        _atomic_write(mod_dir / 'sounds.txt', ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return {}


def _psys_blocks():
    # Each particle system in particle_systems.txt is 8 lines:
    # Header + alpha + red + green + blue + scale + emit_box/vel/dir + rot_speed/damping
    flash = [
        'psys_qol_rifle_flash 530 prt_mesh_fire_2  12 0.060000 0.200000 0.000000 10.000000 0.000000 ',
        '0.000000 0.950000   1.000000 0.000000',
        '0.000000 1.000000   1.000000 0.900000',
        '0.000000 0.850000   1.000000 0.550000',
        '0.000000 0.450000   1.000000 0.150000',
        '0.000000 0.220000   1.000000 0.420000',
        '0.020000 0.020000 0.020000   0.000000 1.800000 0.000000   0.400000 ',
        '40.000000 0.000000 ',
    ]
    smoke = [
        'psys_qol_rifle_smoke 512 prtcl_dust_a  22 0.750000 0.550000 -0.150000 30.000000 1.200000 ',
        '0.000000 0.280000   1.000000 0.000000',
        '0.000000 0.850000   1.000000 0.780000',
        '0.000000 0.850000   1.000000 0.780000',
        '0.000000 0.820000   1.000000 0.760000',
        '0.000000 0.100000   1.000000 0.360000',
        '0.030000 0.030000 0.030000   0.000000 1.100000 0.250000   0.600000 ',
        '15.000000 0.000000 ',
    ]
    # Mesh-based brass casing ejection: right (+Z in weapon pos1) + slight up (-X/+Z), gravity 1.6, tumble 320 deg/s, 1.8s lifetime
    casing = [
        'psys_qol_rifle_casing 256 qol_rifle_casing  1 1.800000 0.080000 1.600000 0.000000 0.000000 ',
        '0.000000 1.000000   0.920000 1.000000',
        '0.000000 1.000000   1.000000 1.000000',
        '0.000000 1.000000   1.000000 1.000000',
        '0.000000 1.000000   1.000000 1.000000',
        '0.000000 1.000000   1.000000 1.000000',
        '0.010000 0.010000 0.010000   -0.900000 -0.250000 2.300000   0.350000 ',
        '320.000000 0.000000 ',
    ]
    return [flash, smoke, casing]


def patch_particle_systems(mod_dir: Path, enable: bool):
    """Register or remove our 3 rifle particle systems. Returns dict {psys_id: index}."""
    path = mod_dir / 'particle_systems.txt'
    lines = path.read_text(encoding='latin1').splitlines()
    assert lines[0].startswith('particle_systemsfile version 1')
    count = int(lines[1].strip())
    body = lines[2:]

    # Parse blocks (each starts with 'psys_')
    blocks = []
    cur = []
    for l in body:
        if l.startswith('psys_') and cur:
            blocks.append(cur)
            cur = [l]
        else:
            cur.append(l)
    if cur:
        blocks.append(cur)

    psys_map = {b[0].split()[0]: i for i, b in enumerate(blocks) if b and b[0].split()[0] in PSYS_IDS}
    if enable:
        if len(psys_map) == len(PSYS_IDS):
            return psys_map
        for blk in _psys_blocks():
            pid = blk[0].split()[0]
            if pid not in psys_map:
                psys_map[pid] = len(blocks)
                blocks.append(blk)
        out = [lines[0], str(len(blocks))] + [l for b in blocks for l in b]
        _atomic_write(path, ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return psys_map
    else:
        if not psys_map:
            return {}
        while blocks and blocks[-1][0].split()[0] in PSYS_IDS:
            blocks.pop()
        out = [lines[0], str(len(blocks))] + [l for b in blocks for l in b]
        _atomic_write(path, ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return {}


def patch_actions(mod_dir: Path, enable: bool):
    """Register dedicated rifle recoil & 2.5s magazine reload animations without touching global anims."""
    path = mod_dir / 'actions.txt'
    lines = path.read_text(encoding='latin1').splitlines()
    count = int(lines[0].strip())
    body = lines[1:]

    # Group action entries (non-indented header line + indented clip lines)
    entries = []
    cur = []
    for l in body:
        if l and not l.startswith(' '):
            if cur:
                entries.append(cur)
            cur = [l]
        else:
            cur.append(l)
    if cur:
        entries.append(cur)

    existing = {e[0].split()[0]: i for i, e in enumerate(entries) if e and e[0].split()[0] in ACTION_IDS}
    if enable:
        if len(existing) == len(ACTION_IDS):
            return existing
        # Recoil: crisp 0.22s upper-body kick using pa_pop_shoot_musket_ani release frames
        recoil = [
            'qol_rifle_recoil 1678770176 572534794  1',
            '  0.220000 pa_pop_shoot_musket_ani 120 131 2 0 0.0 0.0 0.0 0.0 ',
        ]
        # Magazine reload: 2.50s upper-body sequence using reload_pistol_new (magazine/breech hand motion,
        # no medieval ramrod / muzzle-loading motion; works cleanly mounted and dismounted)
        reload_anim = [
            'qol_rifle_reload 0 35651644  1',
            '  2.500000 reload_pistol_new 60 250 4 0 0.0 0.0 0.0 0.0 ',
        ]
        for blk in (recoil, reload_anim):
            aid = blk[0].split()[0]
            if aid not in existing:
                existing[aid] = len(entries)
                entries.append(blk)
        out = [str(len(entries))] + [l for e in entries for l in e]
        _atomic_write(path, ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return existing
    else:
        if not existing:
            return {}
        while entries and entries[-1][0].split()[0] in ACTION_IDS:
            entries.pop()
        out = [str(len(entries))] + [l for e in entries for l in e]
        _atomic_write(path, ('\r\n'.join(out) + '\r\n').encode('latin1'))
        return {}


def _split_item_blocks(lines):
    """Parse item_kinds1.txt into (header_line, count, list_of_item_blocks)."""
    hdr = lines[0]
    count = int(lines[1].strip())
    blocks = []
    cur = []
    for l in lines[2:]:
        if l.startswith(' itm_'):
            if cur:
                blocks.append(cur)
            cur = [l]
        else:
            if cur:
                cur.append(l)
    if cur:
        blocks.append(cur)
    return hdr, count, blocks


def _rifle_item_block(snd_shot_idx, psys_flash_idx, psys_smoke_idx, psys_casing_idx):
    # ti_on_weapon_attack (-51.0):
    # 1. play_sound snd_qol_rifle_shot
    # 2. copy_position pos2, pos1 (save receiver origin)
    # 3. position_move_y pos1, 90 (muzzle tip +0.90m)
    # 4. particle_system_burst psys_qol_rifle_flash, pos1, 12
    # 5. particle_system_burst psys_qol_rifle_smoke, pos1, 10
    # 6. position_move_y pos2, 12 (receiver ejection port +0.12m)
    # 7. position_move_z pos2, 5  (right side +0.05m)
    # 8. particle_system_burst psys_qol_rifle_casing, pos2, 1
    trig = (
        f'-51.000000  8 '
        f'600 1 {TAG_SND | snd_shot_idx} '
        f'700 2 2 1 '
        f'721 2 1 90 '
        f'1969 3 {TAG_PSYS | psys_flash_idx} 1 12 '
        f'1969 3 {TAG_PSYS | psys_smoke_idx} 1 10 '
        f'721 2 2 12 '
        f'722 2 2 5 '
        f'1969 3 {TAG_PSYS | psys_casing_idx} 2 1 '
    )
    # Flags: itp_type_musket(0x11) | itp_two_handed(0x200000) | itp_primary(0x400000) | itp_can_penetrate_shield(0x1000000) = 23068689
    # weapon_length=0 matches itm_arquebus_1 & crossbows so carry_crossbow_back sits flush on the back.
    # Capabilities: 555393482752 (itcf_shoot_musket | itcf_reload_musket | itcf_carry_crossbow_back)
    return [
        f' {ITEM_RIFLE} Personal_Hunting_Rifle Personal_Hunting_Rifle 2  qol_hunting_rifle 0  qol_hunting_rifle_inv 1152921504606846976  23068689 555393482752 1 0 3.600000 0 0 0 99 30 0 115 260 0 6 380 0',
        ' 0',
        '1',
        trig,
        '',
    ]


def _ammo_item_block():
    # Flags: 16810002 (0x1008012 = itp_type_bullets | itp_default_ammo | itp_can_penetrate_shield, non-merchandise, abundance=0)
    return [
        f' {ITEM_AMMO} Rifle_Cartridges Rifle_Cartridges 3  qol_rifle_cartridge 0  qol_rifle_bullet_fly 2305843009213693952  qol_rifle_cartridge 1152921504606846976  16810002 0 1 0 1.200000 0 0 0 0 0 0 0 0 5 120 286 0',
        ' 0',
        '0',
        '',
    ]


def _placeholder_blocks():
    # Inert save-compatible stubs referencing built-in 'invalid_item' mesh (zero missing resource risk)
    return (
        [
            f' {ITEM_RIFLE} Personal_Hunting_Rifle_(Disabled) Personal_Hunting_Rifle_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0',
            ' 0',
            '0',
            '',
        ],
        [
            f' {ITEM_AMMO} Rifle_Cartridges_(Disabled) Rifle_Cartridges_(Disabled) 1  invalid_item 0  0 0 1 0 0.000000 0 0 0 0 0 0 0 0 0 0 0 0',
            ' 0',
            '0',
            '',
        ],
    )


def patch_items(mod_dir: Path, mode: str, snd_map=None, psys_map=None):
    """mode: 'enable' | 'stub' (save-compatible uninstall) | 'remove' (full removal if at tail).
    Returns (rifle_idx, ammo_idx) or (-1, -1).
    """
    path = mod_dir / 'item_kinds1.txt'
    lines = path.read_text(encoding='latin1').splitlines()
    hdr, count, blocks = _split_item_blocks(lines)

    idx_rifle = next((i for i, b in enumerate(blocks) if b[0].split()[0] == ITEM_RIFLE), -1)
    idx_ammo = next((i for i, b in enumerate(blocks) if b[0].split()[0] == ITEM_AMMO), -1)

    if mode == 'enable':
        r_blk = _rifle_item_block(
            snd_map['snd_qol_rifle_shot'],
            psys_map['psys_qol_rifle_flash'],
            psys_map['psys_qol_rifle_smoke'],
            psys_map['psys_qol_rifle_casing'],
        )
        a_blk = _ammo_item_block()
        if idx_rifle >= 0:
            blocks[idx_rifle] = r_blk
        else:
            idx_rifle = len(blocks)
            blocks.append(r_blk)
        if idx_ammo >= 0:
            blocks[idx_ammo] = a_blk
        else:
            idx_ammo = len(blocks)
            blocks.append(a_blk)
    elif mode == 'stub':
        if idx_rifle < 0 and idx_ammo < 0:
            return (-1, -1)
        r_stub, a_stub = _placeholder_blocks()
        if idx_rifle >= 0:
            blocks[idx_rifle] = r_stub
        if idx_ammo >= 0:
            blocks[idx_ammo] = a_stub
    elif mode == 'remove':
        # Never shift other items: only pop if strictly at the tail!
        while blocks and blocks[-1][0].split()[0] in (ITEM_RIFLE, ITEM_AMMO):
            blocks.pop()
        idx_rifle = idx_ammo = -1
    else:
        raise ValueError(mode)

    out = [hdr, str(len(blocks))] + [l for b in blocks for l in b]
    _atomic_write(path, ('\r\n'.join(out) + '\r\n').encode('latin1'))
    return (idx_rifle, idx_ammo)


def _strip_rifle_camp_options(choices_line: str):
    """Remove any existing mno_qol_rifle_* options from menu_camp choices line, returning (new_line, removed_count)."""
    removed = 0
    for opt in (MENU_OPT_CLAIM, MENU_OPT_REMOVE):
        pat = re.compile(rf' {opt}  .*?  \. ')
        new_line, n = pat.subn('', choices_line)
        if n:
            choices_line = new_line
            removed += n
    return choices_line, removed


def patch_camp_menu(mod_dir: Path, enable: bool, rifle_idx: int = -1, ammo_idx: int = -1):
    """Add or remove Acquire / Safely Remove Personal Hunting Rifle entries in menu_camp."""
    path = mod_dir / 'menus.txt'
    lines = path.read_text(encoding='latin1').splitlines()
    i = next((k for k, l in enumerate(lines) if l.startswith('menu_camp ')), -1)
    if i < 0 or i + 1 >= len(lines):
        raise RuntimeError('menu_camp not found in menus.txt')

    hdr = lines[i]
    choices = lines[i + 1]
    parts = hdr.rsplit(' ', 1)
    n_choices = int(parts[1])

    # First strip any previous rifle entries for idempotency
    choices, removed = _strip_rifle_camp_options(choices)
    n_choices -= removed

    if enable:
        assert rifle_idx >= 0 and ammo_idx >= 0
        itm_r = TAG_ITM | rifle_idx
        itm_a = TAG_ITM | ammo_idx
        # Warband opcodes (verified against live Pendor Enhanced menus.txt):
        # 150 = player_has_item(itm)           (neg=2147483798, this_or_next=1073741974)
        # 151 = troop_has_item_equipped(trp,itm) (neg=2147483799, this_or_next=1073741975)
        # 1530 = troop_add_item(trp, itm, imod)
        # 1531 = troop_remove_item(trp, itm)
        # 2167 = store_free_inventory_capacity(dst, trp), 30 = ge, 2040 = change_screen_return
        opt_claim = (
            f' {MENU_OPT_CLAIM}  4 '
            f'2147483798 1 {itm_r} '
            f'2147483799 2 {TAG_TRP_PLAYER} {itm_r} '
            f'2167 2 {TAG_LOCAL0} {TAG_TRP_PLAYER} '
            f'30 2 {TAG_LOCAL0} 2  '
            f'CHEAT_:_Acquire_Personal_Hunting_Rifle  3 '
            f'1530 3 {TAG_TRP_PLAYER} {itm_r} 0 '
            f'1530 3 {TAG_TRP_PLAYER} {itm_a} 0 '
            f'2040 0  . '
        )
        # Safe removal option: shown when player has rifle or ammo in inventory OR equipped
        opt_remove = (
            f' {MENU_OPT_REMOVE}  4 '
            f'1073741974 1 {itm_r} '
            f'1073741975 2 {TAG_TRP_PLAYER} {itm_r} '
            f'1073741974 1 {itm_a} '
            f'151 2 {TAG_TRP_PLAYER} {itm_a}  '
            f'Safely_Remove_Personal_Hunting_Rifle  5 '
            f'1531 2 {TAG_TRP_PLAYER} {itm_r} '
            f'1531 2 {TAG_TRP_PLAYER} {itm_r} '
            f'1531 2 {TAG_TRP_PLAYER} {itm_a} '
            f'1531 2 {TAG_TRP_PLAYER} {itm_a} '
            f'2040 0  . '
        )
        anchor = ' mno_camp_action_1 '
        if anchor not in choices:
            raise RuntimeError('mno_camp_action_1 anchor not found in menu_camp')
        choices = choices.replace(anchor, opt_claim + opt_remove + anchor, 1)
        n_choices += 2

    lines[i] = f'{parts[0]} {n_choices}'
    lines[i + 1] = choices
    _atomic_write(path, ('\r\n'.join(lines) + '\r\n').encode('latin1'))


def install_rifle_module(mod_dir: Path, assets_dir: Path):
    """Install all Personal Hunting Rifle assets and module patches."""
    # Copy BRF, DDS textures, WAV sounds
    for sub in ('Resource', 'Textures', 'Sounds'):
        src_sub = assets_dir / sub
        dst_sub = mod_dir / sub
        dst_sub.mkdir(parents=True, exist_ok=True)
        for f in src_sub.iterdir():
            if f.is_file():
                shutil.copy2(f, dst_sub / f.name)

    patch_module_ini(mod_dir, True)
    snd_map = patch_sounds(mod_dir, True)
    psys_map = patch_particle_systems(mod_dir, True)
    rifle_idx, ammo_idx = patch_items(mod_dir, 'enable', snd_map, psys_map)
    patch_camp_menu(mod_dir, True, rifle_idx, ammo_idx)
    return {
        'rifle_idx': rifle_idx,
        'ammo_idx': ammo_idx,
        'sounds': snd_map,
        'particles': psys_map,
    }


def uninstall_rifle_module(mod_dir: Path, save_compatible: bool = True):
    """Uninstall Personal Hunting Rifle module resources.
    save_compatible=True (default): preserves inert item_kinds1.txt stubs so saves never break.
    save_compatible=False: removes tail item entries completely.
    """
    patch_camp_menu(mod_dir, False)
    patch_items(mod_dir, 'stub' if save_compatible else 'remove')
    patch_particle_systems(mod_dir, False)
    patch_sounds(mod_dir, False)
    patch_module_ini(mod_dir, False)

    # Remove copied asset files cleanly
    for rel in [
        Path('Resource') / 'warband_qol_rifle.brf',
        Path('Textures') / 'qol_hunting_rifle_diff.dds',
        Path('Textures') / 'qol_hunting_rifle_n.dds',
        Path('Textures') / 'qol_hunting_rifle_s.dds',
        *(Path('Sounds') / s for s in SOUND_FILES),
    ]:
        p = mod_dir / rel
        if p.exists():
            p.unlink()


def detect_rifle_module_state(mod_dir: Path) -> str:
    """Return 'enabled' | 'stubbed' | 'absent'."""
    ik = mod_dir / 'item_kinds1.txt'
    if not ik.exists():
        return 'absent'
    txt = ik.read_text(encoding='latin1')
    if f' {ITEM_RIFLE} Personal_Hunting_Rifle ' in txt:
        return 'enabled'
    if f' {ITEM_RIFLE} Personal_Hunting_Rifle_(Disabled) ' in txt:
        return 'stubbed'
    return 'absent'
