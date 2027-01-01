"""Verify Templar CKO wardrobe unlock, fast companion training, and daily chapter growth in Unicorn."""
from pathlib import Path
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
import pefile, struct, sys

root = Path(__file__).resolve().parent
pe = pefile.PE(str(root / 'mb_warband_wse2_x64_QoL_Tracker.exe'), fast_load=True)

base = 0x180000000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, 0x900000)
u.mem_write(base, pe.get_memory_mapped_image())

# Scratch arenas
HEAP = 0x200000000
u.mem_map(HEAP, 0x1000000)
STACK = 0x210000000
u.mem_map(STACK, 0x100000)

def w8(a, v): u.mem_write(a, bytes([v & 0xff]))
def w32(a, v): u.mem_write(a, struct.pack('<i', v))
def w64(a, v): u.mem_write(a, struct.pack('<Q', v & 0xffffffffffffffff))
def wf(a, v): u.mem_write(a, struct.pack('<f', v))
def r32(a): return struct.unpack('<i', u.mem_read(a, 4))[0]
def r64(a): return struct.unpack('<Q', u.mem_read(a, 8))[0]
def rf(a): return struct.unpack('<f', u.mem_read(a, 4))[0]

# Lay out synthetic game, items (1664), troops (1200), parties (80)
GAME = HEAP + 0x1000
ITEMS = HEAP + 0x20000          # 1664 * 0x770 = 0x309800
TROOPS = HEAP + 0x400000        # 1200 * 0xa28 = 0x4c2c00
STRINGS = HEAP + 0x900000
SLOTS_MEM = HEAP + 0x920000
PARTIES = HEAP + 0xa00000       # 80 * 0x6000 = 0x1e0000
STACKS_MEM = HEAP + 0xc00000
BLOCKS = HEAP + 0xd00000
STMTS = HEAP + 0xd10000

w64(base + 0x697e40, GAME)
w64(base + 0x697e30, ITEMS)
w32(base + 0x697e74, 1664)
w32(base + 0x6dca10 + 0x4f68, 0)  # SP mode
w8(base + 0x859f02, 0x08)         # Bit 11 Templar ON

w32(GAME + 0x42c, 0)              # trp_player = 0
w64(GAME + 0x13e70, TROOPS)
w32(GAME + 0x13e78, 1200)

# Populate appended item names: 1651..1660 itm_qolt_*, 1661 rifle, 1662 ammo, 1663 saber
item_slots = {}   # slots_vec_addr -> dict[slot, val]
troop_slots = {}  # slots_vec_addr -> dict[slot, val]
party_slots = {}  # slots_vec_addr -> dict[slot, val]
skills_db = {}    # (troop_addr, skill_no) -> level
added_members = []  # (party_id, troop_no, count, flags, wounded)

def put_str(off, s):
    a = STRINGS + off
    u.mem_write(a, s.encode('ascii') + b'\0')
    return a

for idx, nm in [
    (1651, 'itm_qolt_great_helm'), (1652, 'itm_qolt_surcoat'), (1653, 'itm_qolt_gauntlets'),
    (1654, 'itm_qolt_chausses'), (1655, 'itm_qolt_shield'), (1656, 'itm_qolt_longsword'),
    (1657, 'itm_qolt_greatsword'), (1658, 'itm_qolt_lance'), (1659, 'itm_qolt_warhorse'),
    (1660, 'itm_qolt_banner'), (1661, 'itm_personal_hunting_rifle'),
    (1662, 'itm_personal_rifle_cartridges'), (1663, 'itm_qol_lightsaber'),
]:
    ik = ITEMS + idx * 0x770
    w64(ik + 0x98, put_str((idx - 1651) * 48, nm))
    w32(ik + 0x6d0, 1)

# Stub WSE2 helpers
FN_IS_VALID_PARTY    = 0x10dcb0
FN_GET_PARTY         = 0x10dd40
FN_FORCE_ADD_MEMBERS = 0x1fa8c0
FN_SLOTS_SET         = 0x24ea10
FN_TROOP_GET_SKILL   = 0x28b9d0
FN_TROOP_SET_SKILL   = 0x28c040

for fn in (FN_IS_VALID_PARTY, FN_GET_PARTY, FN_FORCE_ADD_MEMBERS, FN_SLOTS_SET, FN_TROOP_GET_SKILL, FN_TROOP_SET_SKILL):
    u.mem_write(base + fn, b'\xc3')

def on_stub(cpu, addr, size, _):
    rva = addr - base
    rcx = cpu.reg_read(UC_X86_REG_RCX)
    rdx = cpu.reg_read(UC_X86_REG_RDX)
    r8  = cpu.reg_read(UC_X86_REG_R8)
    r9  = cpu.reg_read(UC_X86_REG_R9)
    if rva == FN_SLOTS_SET:
        val = struct.unpack('<q', cpu.mem_read(r8, 8))[0]
        item_slots.setdefault(rcx, {})[rdx] = val
    elif rva == FN_TROOP_GET_SKILL:
        cpu.reg_write(UC_X86_REG_RAX, skills_db.get((rcx, rdx), 0))
    elif rva == FN_TROOP_SET_SKILL:
        skills_db[(rcx, rdx)] = r8
    elif rva == FN_IS_VALID_PARTY:
        cpu.reg_write(UC_X86_REG_RAX, 1 if 22 <= rdx < 80 else 0)
    elif rva == FN_GET_PARTY:
        cpu.reg_write(UC_X86_REG_RAX, PARTIES + rdx * 0x6000)
    elif rva == FN_FORCE_ADD_MEMBERS:
        rsp = cpu.reg_read(UC_X86_REG_RSP)
        wounded = struct.unpack('<i', cpu.mem_read(rsp + 0x28, 4))[0]
        pid = (rcx - PARTIES) // 0x6000
        added_members.append((pid, rdx, r8, r9, wounded))

for fn in (FN_IS_VALID_PARTY, FN_GET_PARTY, FN_FORCE_ADD_MEMBERS, FN_SLOTS_SET, FN_TROOP_GET_SKILL, FN_TROOP_SET_SKILL):
    u.hook_add(UC_HOOK_CODE, on_stub, begin=base + fn, end=base + fn)

RET_SENTINEL = base + 0x10
u.mem_write(RET_SENTINEL, b'\x90')

def call_cko(mode, a1=0, a2=0, a3=0):
    rsp = STACK + 0x80000
    w64(rsp, RET_SENTINEL)
    w64(rsp + 0x28, base)
    u.reg_write(UC_X86_REG_RSP, rsp)
    u.reg_write(UC_X86_REG_RCX, mode)
    u.reg_write(UC_X86_REG_RDX, a1)
    u.reg_write(UC_X86_REG_R8, a2)
    u.reg_write(UC_X86_REG_R9, a3)
    u.emu_start(base + 0x869000, RET_SENTINEL, count=500000)
    return u.reg_read(UC_X86_REG_RAX)

# 1. Wardrobe script registration & pre-exec hook
wblk = BLOCKS
wstmts = STMTS
w64(wblk + 0, wstmts)
w32(wblk + 8, 25)
loop_s = wstmts + 5 * 0x110
w32(loop_s + 0, 6)  # try_for_range
w32(loop_s + 4, 3)
w64(loop_s + 8, (17 << 56) | 9)
w64(loop_s + 16, 0)
orig_end = (4 << 56) | 1572
w64(loop_s + 24, orig_end)

call_cko(0, wblk)
assert r64(base + 0x85a740) == wblk
assert r64(base + 0x85a748) == loop_s
assert r64(base + 0x85a750) == orig_end

# Active SP + Bit 11 -> extends loop to 1664, unlocks ONLY itm_qolt_* (1651..1660), excludes Rifle & Saber!
call_cko(1, wblk)
assert r64(loop_s + 24) == ((4 << 56) | 1664)
for idx in range(1651, 1661):
    ik = ITEMS + idx * 0x770
    assert r32(ik + 0x6d0) == 95000
    assert item_slots[ik + 0x120] == {65: 1, 66: 250, 67: 250}
for idx in (1661, 1662, 1663):
    ik = ITEMS + idx * 0x770
    assert r32(ik + 0x6d0) == 1
    assert (ik + 0x120) not in item_slots

# Bit 11 OFF -> restores orig_end
w8(base + 0x859f02, 0x00)
call_cko(1, wblk)
assert r64(loop_s + 24) == orig_end
# MP mode -> restores orig_end even if Bit 11 ON
w8(base + 0x859f02, 0x08)
w32(base + 0x6dca10 + 0x4f68, 1)
call_cko(1, wblk)
assert r64(loop_s + 24) == orig_end
w32(base + 0x6dca10 + 0x4f68, 0)

# 2. Fast companion CKO training (simple_trigger[10])
tblk = BLOCKS + 0x100
tstmts = STMTS + 0x20000
w64(tblk + 0, tstmts)
w32(tblk + 8, 155)
s0 = tstmts + 2 * 0x110
w32(s0 + 0, 540); w32(s0 + 4, 3); w64(s0 + 16, 152); w64(s0 + 24, 9)
s1 = tstmts + 20 * 0x110
w32(s1 + 0, 1520); w32(s1 + 4, 3); w64(s1 + 8, (5 << 56) | 347)

call_cko(2, tblk, 10)
assert r64(base + 0x85a758) == tblk

# Setup trainer companion (trp 507) with slot 152 == 9 and maxed stats (63/10/699)
trainer = TROOPS + 507 * 0xa28
slot_buf = SLOTS_MEM
w64(trainer + 0xa08, slot_buf)
w64(trainer + 0xa10, slot_buf + 200 * 8)
w64(slot_buf + 152 * 8, 9)
for a in range(4): w32(trainer + 0x140 + a * 4, 63)
for s in (17, 23, 24, 25, 26, 27, 33, 34, 35, 36): skills_db[(trainer, s)] = 10
for w in range(7): wf(trainer + 0x168 + w * 4, 699.0)

kn, kns = TROOPS + 347 * 0xa28, TROOPS + 1166 * 0xa28
sg, sgs = TROOPS + 404 * 0xa28, TROOPS + 1167 * 0xa28
w32(kn + 0x140, 18); w32(kn + 0x144, 12); w32(kn + 0x148, 12); w32(kn + 0x14c, 15)
w32(sg + 0x140, 12); w32(sg + 0x144, 12); w32(sg + 0x148, 9);  w32(sg + 0x14c, 12)
for w in range(7):
    wf(kn + 0x168 + w * 4, 200.0)
    wf(sg + 0x168 + w * 4, 150.0)

# One 18h tick: +5 STR/AGI, +2 combat/riding skills, +60 profs, mirrored to _save!
call_cko(3, tblk)
assert (r32(kn + 0x140), r32(kn + 0x144)) == (23, 17)
assert (r32(kns + 0x140), r32(kns + 0x144), r32(kns + 0x148), r32(kns + 0x14c)) == (23, 17, 12, 15)
assert (r32(sg + 0x140), r32(sg + 0x144)) == (17, 17)
assert (r32(sgs + 0x140), r32(sgs + 0x144)) == (17, 17)
assert skills_db[(kn, 24)] == 2 and skills_db[(kns, 24)] == 2
assert skills_db[(sg, 24)] == 2 and skills_db[(sgs, 24)] == 2
assert rf(kn + 0x168) == 260.0 and rf(kns + 0x168) == 260.0
assert rf(sg + 0x168) == 210.0 and rf(sgs + 0x168) == 210.0

# 12 more ticks -> both Knights and Sergeants cap cleanly at companion max (63/63, 10, 699)!
for _ in range(12):
    call_cko(3, tblk)
for trp in (kn, kns, sg, sgs):
    assert (r32(trp + 0x140), r32(trp + 0x144)) == (63, 63)
    for s in (17, 23, 24, 25, 26, 27, 33, 34, 35, 36):
        assert skills_db[(trp, s)] == 10
    for w in range(7):
        assert rf(trp + 0x168 + w * 4) == 699.0

# 3. Daily CKO Chapter garrison growth (simple_trigger[18])
dblk = BLOCKS + 0x200
dstmts = STMTS + 0x40000
w64(dblk + 0, dstmts)
w32(dblk + 8, 40)
w32(dstmts + 0, 1); w32(dstmts + 4, 4)
w64(dstmts + 8, (13 << 56) | 689)
w64(dstmts + 16, (5 << 56) | 347)
w64(dstmts + 24, (5 << 56) | 1166)

call_cko(2, dblk, 18)
assert r64(base + 0x85a760) == dblk

def setup_party(pid, ptype, lord, order, stacks):
    p = PARTIES + pid * 0x6000
    sbuf = SLOTS_MEM + 0x10000 + pid * 0x1000
    w64(p + 0x52d0, sbuf)
    w64(p + 0x52d8, sbuf + 300 * 8)
    w64(sbuf + 0 * 8, ptype)
    w64(sbuf + 7 * 8, lord)
    w64(sbuf + 289 * 8, order)
    stbuf = STACKS_MEM + pid * 0x400
    w64(p + 0x160, stbuf)
    w32(p + 0x178, len(stacks))
    for i, (cnt, tid, flg) in enumerate(stacks):
        w32(stbuf + i * 0x1c + 0, cnt)
        w32(stbuf + i * 0x1c + 4, tid)
        w32(stbuf + i * 0x1c + 8, flg)

setup_party(22, 3, 0, 347, [(10, 347, 0), (20, 404, 0)])         # Player town with CKO chapter -> +4 K, +6 S
setup_party(40, 2, 0, 347, [(98, 347, 0), (100, 404, 0)])        # Player castle near cap -> +2 K, +0 S
setup_party(41, 2, 0, 347, [(10, 347, 1)])                       # Prisoner stack doesn't count -> +4 K, +6 S
setup_party(42, 2, 0, 328, [])                                   # Player castle with non-CKO order -> skipped
setup_party(43, 2, 50, 347, [])                                  # Enemy castle -> skipped

call_cko(3, dblk)
assert added_members == [
    (22, 347, 4, 0, 0), (22, 404, 6, 0, 0),
    (40, 347, 2, 0, 0),
    (41, 347, 4, 0, 0), (41, 404, 6, 0, 0),
], added_members

# 4. End-to-end trampoline verification through real hook sites (0x245ad4, 0x22d610, 0x245edb, 0x24600a)
# Reset state and verify real WSE2 call sites route into cko_templar without clobbering registers/stack.
u.mem_write(base + 0x85a740, bytes(40))
w64(loop_s + 24, orig_end)
item_slots.clear()
added_members.clear()

# Stub ORIG_READ_BLOCK (0x22d240) and mbStatementBlock::execute continuation (0x22d615)
u.mem_write(base + 0x22d240, b'\xc3')
u.mem_write(base + 0x22d615, b'\xb0\x01\xc3')  # mov al, 1; ret

# 4a. mbScript::readStream (0x245ad4): rcx=block, rsi=script ([rsi+8]=name)
script_obj = BLOCKS + 0x300
w64(script_obj + 8, put_str(1200, 'prepare_dummy_and_wardrobe_for_upgrade'))
rsp = STACK + 0x70000
w64(rsp, RET_SENTINEL)
u.reg_write(UC_X86_REG_RSP, rsp)
u.reg_write(UC_X86_REG_RCX, wblk)
u.reg_write(UC_X86_REG_RSI, script_obj)
u.emu_start(base + 0x245ad4, base + 0x245ad9, count=50000)
assert r64(base + 0x85a740) == wblk and u.reg_read(UC_X86_REG_RSP) == rsp

# 4b. mbStatementBlock::execute (0x22d610) on wblk -> runs pre-hook, restores regs, resumes 0x22d615
rsp = STACK + 0x70000
w64(rsp, RET_SENTINEL)
w64(rsp + 0x28, 0)
u.reg_write(UC_X86_REG_RSP, rsp)
u.reg_write(UC_X86_REG_RCX, wblk)
u.reg_write(UC_X86_REG_RDX, 0x1111)
u.reg_write(UC_X86_REG_R8, 0x2222)
u.reg_write(UC_X86_REG_R9, 0x3333)
u.emu_start(base + 0x22d610, RET_SENTINEL, count=50000)
assert r64(loop_s + 24) == ((4 << 56) | 1664)
assert u.reg_read(UC_X86_REG_RAX) & 0xff == 1
assert u.reg_read(UC_X86_REG_RCX) == wblk
assert u.reg_read(UC_X86_REG_RDX) == 0x1111

# 4c. mbSimpleTrigger::readStream (0x245edb) for trig 18 (rbp+8 == dblk) -> caches daily_trig_block
trig_obj = dblk - 8
rsp = STACK + 0x70000
u.reg_write(UC_X86_REG_RSP, rsp)
u.reg_write(UC_X86_REG_RBP, trig_obj)
u.reg_write(UC_X86_REG_RCX, dblk)
u.reg_write(UC_X86_REG_RDI, 18)
u.emu_start(base + 0x245edb, base + 0x245ee0, count=50000)
assert r64(base + 0x85a760) == dblk and u.reg_read(UC_X86_REG_RSP) == rsp

# 4d. mbSimpleTrigger::execute (0x24600a) on trig 18 (rdi == trig_obj) -> calls 0x22d610 then chapter_growth_tick!
rsp = STACK + 0x70000
w64(rsp + 0x20, 0)
w64(rsp + 0x28, 0)
u.reg_write(UC_X86_REG_RSP, rsp)
u.reg_write(UC_X86_REG_RDI, trig_obj)
u.reg_write(UC_X86_REG_RCX, dblk)
u.emu_start(base + 0x24600a, base + 0x24600f, count=500000)
assert len(added_members) == 5 and (u.reg_read(UC_X86_REG_RAX) & 0xff) == 1
assert u.reg_read(UC_X86_REG_RSP) == rsp

print('PASS: cko_templar_test (ASLR 0x180000000, all 4 real hook trampolines, wardrobe unlock/slots/exclusions, fast companion training to 63/10/699, daily chapter growth + cap 100 + guards)')
