"""Verify Inventory Sort (Bit 23) button creation, reset, category order, trade-flag sync, and guards in Unicorn."""
from pathlib import Path
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
import pefile, struct

root = Path(__file__).resolve().parent
pe = pefile.PE(str(root / 'mb_warband_wse2_x64_QoL_Tracker.exe'), fast_load=True)

base = 0x180000000
u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, 0x900000)
u.mem_write(base, pe.get_memory_mapped_image())

HEAP = 0x200000000
u.mem_map(HEAP, 0x1000000)
STACK = 0x210000000
u.mem_map(STACK, 0x100000)

def w8(a, v): u.mem_write(a, bytes([v & 0xff]))
def w32(a, v): u.mem_write(a, struct.pack('<i', v))
def w64(a, v): u.mem_write(a, struct.pack('<Q', v & 0xffffffffffffffff))
def r32(a): return struct.unpack('<i', u.mem_read(a, 4))[0]
def r64(a): return struct.unpack('<Q', u.mem_read(a, 8))[0]

GAME = HEAP + 0x1000
WIN = HEAP + 0x20000
POPUP = HEAP + 0x24000
BTN = HEAP + 0x25000
ITEMS = HEAP + 0x30000      # 64 * 0x770
TROOPS = HEAP + 0x60000     # 4 * 0xa28
SLOTS_MEM = HEAP + 0x70000

w64(base + 0x697e40, GAME)
w64(base + 0x697e30, ITEMS)
w32(base + 0x697e74, 64)
w8(base + 0x859f00, 0xff)   # Bit 6 buttons ON
w8(base + 0x859f05, 0xff)   # Bit 23 sort ON

w32(GAME + 0x42c, 0)
w64(GAME + 0x13e70, TROOPS)
w32(GAME + 0x13e78, 4)

# Define test items covering every category & edge case
# (id, type, extra_flags, value, food_slot1)
ITEM_DEFS = [
    (1,  11, 0,        30000, 0),   # Qualis Gem -> Tier 0 (Rare)
    (2,  11, 0,        20000, 0),   # Large Diamond -> Tier 0 (Rare)
    (3,  11, 0,         5000, 0),   # Gold Bar -> Tier 0 (Rare)
    (4,  20, 0,         5000, 0),   # Book (Noldor) -> Tier 1 (Books)
    (5,  11, 0x80000,     50, 16),  # Bread (+16 morale) -> Tier 2 (Food)
    (6,  11, 0,          220, 10),  # Wine (+10 morale via slot 1, no itp_food) -> Tier 2 (Food)
    (7,  11, 0x80000,     80, 0),   # Dried Meat (itp_food, slot 1 = 0) -> Tier 2 (Food)
    (8,  11, 0,         1020, 0),   # Velvet -> Tier 3 (Trade)
    (9,  11, 0,          250, 0),   # Salt -> Tier 3 (Trade)
    (10, 17, 0x1000,       1, 0),   # Personal Rifle (unique firearm)
    (11, 2,  0x1000,       1, 0),   # Templar Longsword (unique 1H)
    (12, 2,  0,         1200, 0),   # Fine Sword (1H)
    (13, 3,  0,          900, 0),   # Greatsword (2H)
    (14, 4,  0,          800, 0),   # Polearm
    (15, 8,  0,         2000, 0),   # Noldor Bow
    (16, 5,  0,          500, 0),   # Arrows
    (17, 7,  0,         1500, 0),   # Heater Shield
    (18, 12, 0,         4000, 0),   # Great Helm
    (19, 13, 0,         8000, 0),   # Plate Armor
    (20, 14, 0,         2500, 0),   # Greaves
    (21, 15, 0,         1800, 0),   # Gauntlets
    (22, 1,  0x1000,       1, 0),   # Templar Warhorse (unique horse)
    (23, 1,  0,          300, 0),   # Sumpter Horse
]

for iid, itype, extra, val, fbonus in ITEM_DEFS:
    ik = ITEMS + iid * 0x770
    w64(ik + 0x6c0, itype | extra)
    w32(ik + 0x6d0, val)
    if fbonus:
        sbuf = SLOTS_MEM + iid * 64
        w64(ik + 0x120, sbuf)
        w64(ik + 0x128, sbuf + 4 * 8)
        w64(sbuf + 1 * 8, fbonus)

# Exercise the stock WSE2 item-value routine with runtime modifier multipliers.
for modifier, multiplier in [(0, 1.0), (1, 2.0)]:
    u.mem_write(base + 0x712c80 + modifier * 0x98, struct.pack('<f', multiplier))

# Stubs
FN_UPDATE_INV_GRID  = 0x13c620
FN_GET_NUM_SLOTS    = 0x28c620
FN_RGLSTR_CTOR      = 0x371f70
FN_CREATE_SHORT_BTN = 0x388920
FN_ORIG_CLEAR       = 0x38fc80

for addr in (base + FN_UPDATE_INV_GRID, base + FN_GET_NUM_SLOTS, base + FN_RGLSTR_CTOR,
             base + FN_CREATE_SHORT_BTN, base + FN_ORIG_CLEAR):
    u.mem_write(addr, b'\xc3')

# Use WSE2's actual checkState. A mock returning 0 in all of EAX masks ABI errors.
vt = base + 0x5d4280
poll = r64(vt + 0xb8) - pe.OPTIONAL_HEADER.ImageBase + base
assert poll == base + 0x383540
w64(vt + 0xb8, poll)
w64(BTN, vt)

created = []
refreshed = []

def on_stub(cpu, addr, size, _):
    rva = addr - base
    rcx = cpu.reg_read(UC_X86_REG_RCX)
    rdx = cpu.reg_read(UC_X86_REG_RDX)
    if rva == FN_RGLSTR_CTOR:
        s = bytes(cpu.mem_read(rdx, 5)).split(b'\0')[0]
        assert s == b'Sort', s
    elif rva == FN_CREATE_SHORT_BTN:
        x = struct.unpack('<f', cpu.reg_read(UC_X86_REG_XMM2).to_bytes(16, 'little')[:4])[0]
        y = struct.unpack('<f', cpu.reg_read(UC_X86_REG_XMM3).to_bytes(16, 'little')[:4])[0]
        created.append((rcx, round(x, 3), round(y, 3)))
        cpu.reg_write(UC_X86_REG_RAX, BTN)
    elif rva == FN_GET_NUM_SLOTS:
        cpu.reg_write(UC_X86_REG_RAX, 30)
    elif rva == FN_UPDATE_INV_GRID:
        refreshed.append((rcx, rdx))

for addr in (base + FN_UPDATE_INV_GRID, base + FN_GET_NUM_SLOTS, base + FN_RGLSTR_CTOR,
             base + FN_CREATE_SHORT_BTN):
    u.hook_add(UC_HOOK_CODE, on_stub, begin=addr, end=addr)

RET_SENTINEL = base + 0x10
u.mem_write(RET_SENTINEL, b'\x90')

def call_sort():
    rsp = STACK + 0x80000 - 8
    w64(rsp, RET_SENTINEL)
    u.reg_write(UC_X86_REG_RSP, rsp)
    u.reg_write(UC_X86_REG_RCX, WIN)
    u.reg_write(UC_X86_REG_RDX, base)
    u.emu_start(base + 0x868600, RET_SENTINEL, count=500000)

# Configure mbInventoryWindow (Trade mode = 2)
w32(WIN + 8, 2)
w32(WIN + 0xcd8, 2)
w64(WIN + 0xce0, POPUP)
w32(WIN + 0xea0, 0)
w32(WIN + 0xeb8, -1)
w32(WIN + 0xebc, -1)

# Scramble all 23 test items + 7 empty gaps into backpack slots 0..29, with distinct trade flags/prices
scrambled = [
    -1, 23, 19, -1, 9, 17, 12, -1, 7, 21,
    3, 15, -1, 22, 6, 14, 18, 1, -1, 11,
    8, 20, 4, 16, 10, -1, 2, 13, 5, -1,
]
assert len(scrambled) == 30
for i, iid in enumerate(scrambled):
    raw = 0xffffffff if iid == -1 else (iid | ((0x10 + i) << 32))
    if iid == 12:
        raw |= 1 << 56  # 1200 sword becomes 2400, ahead of the 2000 bow
    w64(TROOPS + 0x1a0 + i * 8, raw)
    w32(WIN + 0x6d8 + i * 4, 1 if (iid in (3, 12, 19)) else 0)
    w32(WIN + 0x9d8 + i * 4, iid * 100 if iid > 0 else 0)

# 1. First frame creates the Sort button at (0.515, 0.222) and caches it at 0x85a160
call_sort()
assert created == [(POPUP, 0.515, 0.222)]
assert r64(base + 0x85a160) == BTN
assert refreshed == []

def click_sort():
    w32(BTN + 0xd8, 0x10000)
    call_sort()

def backpack():
    return bytes(u.mem_read(TROOPS + 0x1a0, 30 * 8))

before = backpack()
call_sort()
assert not refreshed and backpack() == before, 'Idle frame sorted inventory'

# 2. Clicking Sort while mid-drag (w+0xea0 != 0) does nothing
w32(WIN + 0xea0, 1)
click_sort()
assert refreshed == []
w32(WIN + 0xea0, 0)

# 3. Clicking Sort in Trade mode sorts all 23 items in exact tier order + compacts 7 empty slots + keeps trade flags/prices paired!
click_sort()
assert refreshed == [(WIN, 0)]
result_ids = [r32(TROOPS + 0x1a0 + i * 8) for i in range(30)]
expected_ids = [
    1, 2, 3, 4, 6, 7, 5, 8, 9,
    12, 15, 17, 13, 14, 16, 11, 10,  # equal-value uniques retain input order
    19, 18, 20, 21, 23, 22,
] + [-1] * 7
assert result_ids == expected_ids, (result_ids, expected_ids)

# Verify parallel trade flags (+0x6d8) & trade prices (+0x9d8) stayed attached to each moved item!
for i, iid in enumerate(expected_ids):
    if iid != -1:
        assert r64(TROOPS + 0x1a0 + i * 8) == struct.unpack_from("<Q", before, scrambled.index(iid) * 8)[0]
    fl = r32(WIN + 0x6d8 + i * 4)
    pr = r32(WIN + 0x9d8 + i * 4)
    assert fl == (1 if iid in (3, 12, 19) else 0), (i, iid, fl)
    assert pr == (iid * 100 if iid > 0 else 0), (i, iid, pr)

# The click is consumed once. A manual rearrangement must survive idle frames.
assert not (r32(BTN + 0xd8) & 0x10000)
first = r64(TROOPS + 0x1a0)
w64(TROOPS + 0x1a0, r64(TROOPS + 0x1a8))
w64(TROOPS + 0x1a8, first)
manual = backpack()
call_sort()
assert refreshed == [(WIN, 0)] and backpack() == manual

# 4. Native RESET (0x859d40) clears cached Sort button pointer at 0x85a160!
rsp = STACK + 0x80000 - 8
w64(rsp, RET_SENTINEL)
u.reg_write(UC_X86_REG_RSP, rsp)
u.emu_start(base + 0x859d40, RET_SENTINEL, count=50000)
assert r64(base + 0x85a160) == 0

# 5. Works in all 5 modes (0..4) and respects Bit 23 / Bit 6 toggles
refreshed.clear()
for mode in range(5):
    w32(WIN + 8, mode)
    w64(base + 0x85a160, BTN)
    click_sort()
assert len(refreshed) == 5

refreshed.clear()
w8(base + 0x859f05, 0x7f)  # Bit 23 OFF
click_sort()
assert refreshed == []
w8(base + 0x859f05, 0xff)
w8(base + 0x859f00, 0xbf)  # Bit 6 buttons OFF
click_sort()
assert refreshed == []

print('PASS: inv_sort_test (ASLR 0x180000000, Sort button (0.515, 0.222), RESET clear, descending modified value across all 7 tiers, trade flags/prices preserved, all 5 modes, drag & toggle guards)')
