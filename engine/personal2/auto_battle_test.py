"""Offline Unicorn tests at ASLR base 0x180000000 for Auto-Battle Overhaul (Bit 21)."""
from pathlib import Path
import struct, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *

ROOT = Path(__file__).resolve().parent
EXE  = ROOT / 'mb_warband_wse2_x64_QoL_Tracker.exe'
raw  = EXE.read_bytes()
pe   = pefile.PE(data=raw, fast_load=True)

base = 0x180000000  # non-preferred ASLR base
u = Uc(UC_ARCH_X86, UC_MODE_64)
img_size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff
u.mem_map(base, img_size)
u.mem_write(base, raw[:pe.OPTIONAL_HEADER.SizeOfHeaders])
for s in pe.sections:
    if s.SizeOfRawData:
        u.mem_write(base + s.VirtualAddress, raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData])

# Synthetic heap & stack
HEAP  = 0x200000
STACK = 0x600000
u.mem_map(HEAP, 0x200000)
u.mem_map(STACK, 0x40000)
STACK_TOP = STACK + 0x38000

def put(a, v, n=8): u.mem_write(a, int(v).to_bytes(n, 'little', signed=(v < 0)))
def get(a, n=8):    return int.from_bytes(u.mem_read(a, n), 'little', signed=False)
def get_i64(a):     return int.from_bytes(u.mem_read(a, 8), 'little', signed=True)
def put_f32(a, v):  u.mem_write(a, struct.pack('<f', v))
def get_f32(a):     return struct.unpack('<f', u.mem_read(a, 4))[0]

MASK_EXT    = base + 0x859f05
NET_MODE    = base + 0x6dca10 + 0x4f68
G_GAME      = base + 0x697e40
G_REGS      = base + 0x6dcc80
AUTO_STATE  = base + 0x85a6a0

W_SCRIPT    = base + 0x861840
EXEC_ENTRY  = base + 0x22d610
EXEC_CONT   = base + 0x22d615
RET_TRAP    = base + 0x200

GAME_PTR    = HEAP + 0x0000
PARTY0_PTR  = HEAP + 0x20000
STACKS_MEM  = HEAP + 0x28000
TROOPS_MEM  = HEAP + 0x40000  # 512 troops * 0xa28 = ~1.3 MB? Let's place at 0x800000!
u.mem_map(0x800000, 0x200000)
u.mem_map(0xa00000, 0x400000)
TROOPS_MEM  = 0x800000
SLOTS_MEM   = 0xa00000
PARAMS_MEM  = HEAP + 0x1000
KT_BLOCK    = HEAP + 0x2000
KT_OBJ      = HEAP + 0x3000
KT_NAME     = HEAP + 0x3200
PARTY_ID_BOX = HEAP + 0x4000

# Skill table for mock troop_get_skill / party_get_skill
TROOP_SKILLS = {}  # (troop_ptr, skl) -> val
PARTY_SKILLS = {10: 10, 15: 6}  # Surgery=10, Tactics=6

# Stub native engine helpers in WSE2 image space
# 1. ORIG_READ_BLOCK (0x22d240): ret
u.mem_write(base + 0x22d240, b'\xc3')
# 2. FN_IS_VALID_PARTY (0x10dcb0): return (edx == 0) ? 1 : 0
#    xor eax, eax; test edx, edx; sete al; ret
u.mem_write(base + 0x10dcb0, bytes.fromhex('31c085d20f94c0c3'))
# 3. FN_GET_PARTY (0x10dd40): mov rax, PARTY0_PTR; ret
u.mem_write(base + 0x10dd40, b'\x48\xb8' + struct.pack('<Q', PARTY0_PTR) + b'\xc3')
# 4. ORIG_TRY_HIT (0x1163a0): always return 1 (strike landed) so we can measure dodge rate cleanly
u.mem_write(base + 0x1163a0, b'\xb0\x01\xc3')

# 5. Stub FN_TROOP_GET_SKILL (0x28b9d0) and FN_PARTY_GET_SKILL (0x1f26f0) via Unicorn code hook!
from unicorn import UC_HOOK_CODE
u.mem_write(base + 0x28b9d0, b'\xc3')
u.mem_write(base + 0x1f26f0, b'\xc3')

def stub_hook(uc, addr, size, user_data):
    if addr == base + 0x28b9d0:
        trp = uc.reg_read(UC_X86_REG_RCX)
        skl = uc.reg_read(UC_X86_REG_RDX) & 0xffffffff
        uc.reg_write(UC_X86_REG_RAX, TROOP_SKILLS.get((trp, skl), 0))
    elif addr == base + 0x1f26f0:
        skl = uc.reg_read(UC_X86_REG_RDX) & 0xffffffff
        uc.reg_write(UC_X86_REG_RAX, PARTY_SKILLS.get(skl, 0))

u.hook_add(UC_HOOK_CODE, stub_hook, begin=base + 0x1f26f0, end=base + 0x1f26f0)
u.hook_add(UC_HOOK_CODE, stub_hook, begin=base + 0x28b9d0, end=base + 0x28b9d0)
u.hook_add(UC_HOOK_CODE, lambda uc, a, s, _: uc.emu_stop(), begin=EXEC_CONT, end=EXEC_CONT)
u.hook_add(UC_HOOK_CODE, lambda uc, a, s, _: uc.emu_stop(), begin=RET_TRAP, end=RET_TRAP)

# Wire g_game
put(G_GAME, GAME_PTR, 8)
put(GAME_PTR + 0x42c, 0, 4)          # player troop id = 0
put(GAME_PTR + 0x13e70, TROOPS_MEM, 8)
put(GAME_PTR + 0x13e78, 500, 4)      # 500 troops

def troop_ptr(tid): return TROOPS_MEM + tid * 0xa28

def setup_troop(tid, level=10, str_v=10, agi_v=10, hero=False, hp=100.0, prof=100.0, skills=None, slots=None):
    tp = troop_ptr(tid)
    put(tp + 0x128, 0x10 if hero else 0, 8)
    put(tp + 0x140, str_v, 4)
    put(tp + 0x144, agi_v, 4)
    for k in range(7):
        put_f32(tp + 0x168 + k * 4, prof if k == 0 else 50.0)
    put_f32(tp + 0x188, hp)
    put(tp + 0x198, level, 4)
    for skl, val in (skills or {}).items():
        TROOP_SKILLS[(tp, skl)] = val
    if slots:
        sb = SLOTS_MEM + tid * 0x800
        put(tp + 0xa08, sb, 8)
        put(tp + 0xa10, sb + 180 * 8, 8)
        for sl, val in slots.items():
            put(sb + sl * 8, val, 8)

def set_party_stacks(stacks):
    put(PARTY0_PTR + 0x160, STACKS_MEM, 8)
    put(PARTY0_PTR + 0x178, len(stacks), 4)
    for i, (tid, num, wnd) in enumerate(stacks):
        st = STACKS_MEM + i * 0x1c
        put(st + 0x00, num, 4)
        put(st + 0x04, tid, 4)
        put(st + 0x10, wnd, 4)

def run_fn(addr, regs=None):
    put(STACK_TOP, RET_TRAP, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    for r, v in (regs or {}).items():
        u.reg_write(r, v)
    try: u.emu_start(addr, RET_TRAP, count=200000)
    except Exception: pass
    assert u.reg_read(UC_X86_REG_RIP) == RET_TRAP, hex(u.reg_read(UC_X86_REG_RIP) - base)

def call_kt(party_id, skip_leader, is_siege):
    for k, v in enumerate((party_id, skip_leader, is_siege)):
        put(PARAMS_MEM + k * 8, v, 8)
    put(STACK_TOP, RET_TRAP, 8)
    put(STACK_TOP + 0x28, PARAMS_MEM, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, KT_BLOCK)
    u.reg_write(UC_X86_REG_R9, 3)
    try: u.emu_start(EXEC_ENTRY, 0, count=200000)
    except Exception: pass
    rip = u.reg_read(UC_X86_REG_RIP)
    if rip == EXEC_CONT: return 'continue', None
    assert rip == RET_TRAP, hex(rip - base)
    return 'returned', (get_i64(G_REGS + 0), get_i64(G_REGS + 8), get_i64(G_REGS + 16))

# 1. Load kt_party_calculate_strength via w_script
u.mem_write(KT_NAME, b'kt_party_calculate_strength\0')
put(KT_OBJ + 8, KT_NAME, 8)
run_fn(W_SCRIPT, {UC_X86_REG_RSI: KT_OBJ, UC_X86_REG_RCX: KT_BLOCK})
assert get(AUTO_STATE, 8) == KT_BLOCK

# Setup troops
# trp_0: OP Player (STR 1000, AGI 100, lvl 62, max skills, prof 650)
max_skl = {23: 10, 24: 10, 25: 10, 26: 10, 27: 10, 33: 10, 34: 10, 35: 10, 36: 10}
setup_troop(0, level=62, str_v=1000, agi_v=100, hero=True, hp=100.0, prof=650.0, skills=max_skl)
# trp_10: Max-level companion (lvl 60, STR 63, AGI 63, max skills, prof 600)
setup_troop(10, level=60, str_v=63, agi_v=63, hero=True, hp=100.0, prof=600.0, skills=max_skl)
# trp_11: Low-skill companion (lvl 15, STR 15, AGI 15, no combat skills, prof 120)
setup_troop(11, level=15, str_v=15, agi_v=15, hero=True, hp=100.0, prof=120.0, skills={})
# trp_347: Trained CKO Knight (lvl 45, STR 45, AGI 40, high skills, prof 450)
cko_skl = {24: 8, 26: 8, 27: 8, 35: 9, 36: 9, 33: 8}
setup_troop(347, level=45, str_v=45, agi_v=40, hero=False, prof=450.0, skills=cko_skl, slots={169: 24, 170: 21, 171: 9, 172: 3})
# trp_404: Trained CKO Sergeant (lvl 39, STR 35, AGI 30, solid skills, prof 350)
sgt_skl = {24: 6, 26: 7, 27: 6, 35: 7, 36: 7}
setup_troop(404, level=39, str_v=35, agi_v=30, hero=False, prof=350.0, skills=sgt_skl, slots={169: 11, 170: 11, 171: 0, 172: 3})
# trp_99: Regular Sarleon Knight (lvl 40, slot 169=175, 170=51, 171=33, 172=1 cav -> field atk=328, def=76)
setup_troop(99, level=40, slots={169: 175, 170: 51, 171: 33, 172: 1})
# trp_185: Pendor Recruit (lvl 5, slot 169=12, 170=7, 171=0, 172=0)
setup_troop(185, level=5, slots={169: 12, 170: 7, 171: 0, 172: 0})

set_party_stacks([(0, 1, 0), (10, 1, 0), (99, 10, 0)])

# 2. Gate checks: Bit 21 OFF, MP, enemy party, skip_leader==0 must all fall through to stock!
put(MASK_EXT, 0x1f, 1)  # Bit 21 OFF
put(NET_MODE, 0, 4)
assert call_kt(0, 1, 0) == ('continue', None)

put(MASK_EXT, 0x3f, 1)  # Bit 21 ON
put(NET_MODE, 1, 4)     # Multiplayer
assert call_kt(0, 1, 0) == ('continue', None)

put(NET_MODE, 0, 4)
assert call_kt(5, 0, 0) == ('continue', None)  # Enemy party (including Noldor) untouched!
assert call_kt(5, 1, 0) == ('continue', None)
assert call_kt(0, 0, 0) == ('continue', None)  # Non-autobattle call untouched!

# 3. Player STR 1000 soft cap & wounded player exclusion
PARTY_SKILLS[15] = 0  # Tactics = 0 to verify raw math cleanly
set_party_stacks([(0, 1, 0)])
st, (atk_p, vuln_p, fit_p) = call_kt(0, 1, 0)
assert st == 'returned' and fit_p == 1
assert 2200 <= atk_p <= 3000, f'STR 1000 player should be strong but soft-capped, got {atk_p}'
assert vuln_p == 10  # 90% max armor cap -> 10% vulnerability

# Verify STR 1000 doesn't explode compared to STR 10000
put(troop_ptr(0) + 0x140, 10000, 4)
_, (atk_p10k, _, _) = call_kt(0, 1, 0)
assert atk_p10k == atk_p, 'STR cap above 1000 must stay bounded!'
put(troop_ptr(0) + 0x140, 1000, 4)

# Wounded player (<15% HP) contributes 0
put_f32(troop_ptr(0) + 0x188, 10.0)
_, (atk_pw, _, _) = call_kt(0, 1, 0)
assert atk_pw == 0
put_f32(troop_ptr(0) + 0x188, 100.0)

# 4. Companion live skills matter massively!
set_party_stacks([(10, 1, 0)])
_, (atk_max_c, vuln_max_c, _) = call_kt(0, 1, 0)
set_party_stacks([(11, 1, 0)])
_, (atk_low_c, vuln_low_c, _) = call_kt(0, 1, 0)
assert atk_max_c > atk_low_c * 3, (atk_max_c, atk_low_c)
assert vuln_max_c < vuln_low_c, (vuln_max_c, vuln_low_c)
# Boost low companion's Power Strike & Ironflesh -> immediately raises atk & lowers vulnerability!
TROOP_SKILLS[(troop_ptr(11), 35)] = 10
TROOP_SKILLS[(troop_ptr(11), 36)] = 10
_, (atk_low_c2, vuln_low_c2, _) = call_kt(0, 1, 0)
assert atk_low_c2 > atk_low_c + 200 and vuln_low_c2 < vuln_low_c

# 5. Secret CKO Knight & Sergeant boost (vs regular Sarleon Knight)
set_party_stacks([(99, 1, 0)])
_, (atk_reg, vuln_reg, _) = call_kt(0, 1, 0)
set_party_stacks([(347, 1, 0)])
_, (atk_cko_k, vuln_cko_k, _) = call_kt(0, 1, 0)
set_party_stacks([(404, 1, 0)])
_, (atk_cko_s, vuln_cko_s, _) = call_kt(0, 1, 0)
assert atk_cko_k > atk_reg * 2.5 and atk_cko_k < 2000, (atk_cko_k, atk_reg)
assert atk_cko_s > atk_reg * 1.5 and atk_cko_s < atk_cko_k, (atk_cko_s, atk_cko_k)
assert vuln_cko_k <= 18 and vuln_cko_s <= 24

# 6. Tactics bonus & strength-weighted armor (recruits don't ruin elite armor)
set_party_stacks([(347, 20, 0), (185, 20, 0)])
_, (atk_t0, vuln_mixed, fit_mixed) = call_kt(0, 1, 0)
assert fit_mixed == 40
assert vuln_mixed <= 20, f'Strength-weighted armor should resist recruit dilution, got vuln={vuln_mixed}'
PARTY_SKILLS[15] = 10  # Tactics = 10 -> +30% atk
_, (atk_t10, _, _) = call_kt(0, 1, 0)
assert abs(atk_t10 - (atk_t0 * 130) // 100) <= 1, (atk_t0, atk_t10)

# 7. Hook 0x115ef9 (w_hit): CKO 2x dodge for p_main_party only!
def test_hit_roll(tid, pid, mask=0x3f):
    put(MASK_EXT, mask, 1)
    put(PARTY_ID_BOX, pid, 4)
    put(STACK_TOP, RET_TRAP, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, GAME_PTR)
    u.reg_write(UC_X86_REG_RDX, tid)
    u.reg_write(UC_X86_REG_R9, tid)
    u.reg_write(UC_X86_REG_R10, 42)
    u.reg_write(UC_X86_REG_R11, GAME_PTR)
    u.reg_write(UC_X86_REG_R15, PARTY_ID_BOX)
    u.emu_start(base + 0x115ef9, base + 0x115efe, count=5000)
    assert u.reg_read(UC_X86_REG_R9) == tid and u.reg_read(UC_X86_REG_R10) == 42 and u.reg_read(UC_X86_REG_R11) == GAME_PTR
    return u.reg_read(UC_X86_REG_RAX) & 0xff

cko_hits = sum(test_hit_roll(347, 0) for _ in range(100))
assert 30 <= cko_hits <= 70, f'Expected ~50% CKO dodge, got {cko_hits}/100'
assert sum(test_hit_roll(99, 0) for _ in range(20)) == 20   # Regular troop: 0% dodge
assert sum(test_hit_roll(347, 5) for _ in range(20)) == 20  # Enemy party: 0% dodge
assert sum(test_hit_roll(347, 0, mask=0x1f) for _ in range(20)) == 20  # Bit 21 OFF: 0% dodge

# Stop hooks at 0x11604f, 0x115fd5, 0x115f6c, 0x1160df
def stop_at_targets(uc, addr, size, _):
    if addr in (base + 0x11604f, base + 0x115fd5, base + 0x115f6c, base + 0x1160df):
        uc.emu_stop()
u.hook_add(UC_HOOK_CODE, stop_at_targets, begin=base + 0x115f6c, end=base + 0x1160e0)

# 8. Hook 0x115f2a (w_hero): Companion multi-hit Ironflesh durability (no instant 1-hit KO!)
put(MASK_EXT, 0x3f, 1)
put(PARTY_ID_BOX, 0, 4)
put_f32(troop_ptr(10) + 0x188, 100.0)  # Ironflesh 10 -> 15 HP per hit -> 6 hits to drop <15!
hits_to_ko = 0
for _ in range(10):
    hits_to_ko += 1
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, troop_ptr(10))
    u.reg_write(UC_X86_REG_R15, PARTY_ID_BOX)
    try: u.emu_start(base + 0x115f2a, 0, count=2000)
    except Exception: pass
    rip = u.reg_read(UC_X86_REG_RIP)
    if rip == base + 0x115f6c:
        break
    assert rip == base + 0x1160df, hex(rip - base)
assert hits_to_ko == 6 and get_f32(troop_ptr(10) + 0x188) == 10.0, (hits_to_ko, get_f32(troop_ptr(10) + 0x188))

# Enemy hero falls through to stock 0x115f32
put(PARTY_ID_BOX, 5, 4)
u.reg_write(UC_X86_REG_RSP, STACK_TOP)
u.reg_write(UC_X86_REG_RCX, troop_ptr(10))
u.reg_write(UC_X86_REG_R15, PARTY_ID_BOX)
u.emu_start(base + 0x115f2a, base + 0x115f32, count=500)
assert u.reg_read(UC_X86_REG_RIP) == base + 0x115f32

# 9. Hook 0x115fcf (w_surg): Real party Surgery in p_main_party only!
def test_surgery(roll_val, pid, surg_lvl, mask=0x3f):
    PARTY_SKILLS[10] = surg_lvl
    put(MASK_EXT, mask, 1)
    put(PARTY_ID_BOX, pid, 4)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RDI, PARTY0_PTR)
    u.reg_write(UC_X86_REG_R8, 0x123456)
    u.reg_write(UC_X86_REG_R10, 7)
    u.reg_write(UC_X86_REG_R11, GAME_PTR)
    u.reg_write(UC_X86_REG_R15, PARTY_ID_BOX)
    u.reg_write(UC_X86_REG_XMM0, struct.unpack('<I', struct.pack('<f', roll_val))[0])
    u.reg_write(UC_X86_REG_XMM10, struct.unpack('<I', struct.pack('<f', 0.65))[0])
    # Stop at either 0x11604f (killed) or 0x115fd5 (wounded)
    u.emu_start(base + 0x115fcf, 0, count=2000)
    rip = u.reg_read(UC_X86_REG_RIP)
    assert u.reg_read(UC_X86_REG_R8) == 0x123456 and u.reg_read(UC_X86_REG_R10) == 7
    return 'killed' if rip == base + 0x11604f else ('wounded' if rip == base + 0x115fd5 else hex(rip - base))

assert test_surgery(0.40, 0, 10) == 'wounded'  # Surgery 10 -> 25% kill, 0.40 survives as wounded!
assert test_surgery(0.20, 0, 10) == 'killed'   # 0.20 < 0.25 -> killed
assert test_surgery(0.16, 0, 14) == 'wounded'  # Surgery 14 -> 15% cap, 0.16 wounded!
assert test_surgery(0.14, 0, 14) == 'killed'   # 0.14 < 0.15 -> killed
assert test_surgery(0.40, 5, 14) == 'killed'   # Enemy party -> stock 65% kill!
assert test_surgery(0.40, 0, 14, mask=0x1f) == 'killed'  # Bit 21 OFF -> stock 65% kill!

print(f'PASS: auto_battle_test (ASLR 0x180000000, STR1000={atk_p}, MaxComp={atk_max_c}, CKO_K={atk_cko_k}, CKO_S={atk_cko_s}, RegK={atk_reg}, CKO_dodge={100-cko_hits}%, HeroHitsToKO={hits_to_ko}, Surgery/Tactics/Noldor-untouched)')
