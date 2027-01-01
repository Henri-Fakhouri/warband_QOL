"""Offline Unicorn tests at ASLR base 0x180000000 for Smooth Alt Sprinting (Bit 22)."""
from pathlib import Path
import struct, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

ROOT = Path(__file__).resolve().parent
EXE  = ROOT / 'mb_warband_wse2_x64_QoL_Tracker.exe'
raw  = EXE.read_bytes()
pe   = pefile.PE(data=raw, fast_load=True)

base = 0x180000000
u = Uc(UC_ARCH_X86, UC_MODE_64)
img_size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xfff) & ~0xfff
u.mem_map(base, img_size)
u.mem_write(base, raw[:pe.OPTIONAL_HEADER.SizeOfHeaders])
for s in pe.sections:
    if s.SizeOfRawData:
        u.mem_write(base + s.VirtualAddress, raw[s.PointerToRawData:s.PointerToRawData + s.SizeOfRawData])

HEAP  = 0x200000
STACK = 0x600000
u.mem_map(HEAP, 0x200000)
u.mem_map(STACK, 0x40000)
STACK_TOP = STACK + 0x38000

def put(a, v, n=8): u.mem_write(a, int(v).to_bytes(n, 'little', signed=(v < 0)))
def get(a, n=8):    return int.from_bytes(u.mem_read(a, n), 'little', signed=False)
def put_f32(a, v):  u.mem_write(a, struct.pack('<f', v))
def get_f32(a):     return struct.unpack('<f', u.mem_read(a, 4))[0]

MASK_EXT  = base + 0x859f05
NET_MODE  = base + 0x6dca10 + 0x4f68
IS_CLIENT = base + 0x76c1c0 + 0x59
G_TIMERS  = base + 0x697e00
G_GAME    = base + 0x697e40
G_MISSION = base + 0x697e48
G_INPUT   = base + 0x6dbd10
SPRINT_ST = base + 0x85a700

GAME_PTR    = HEAP + 0x0000
MISSION_PTR = HEAP + 0x20000
PAGES_PTR   = HEAP + 0x24000
PAGE0_PTR   = HEAP + 0x30000  # 16 agents * 0x9640 = 0x96400 bytes -> fits in 0x200000!
TROOPS_MEM  = HEAP + 0x100000
OUT_VEC     = HEAP + 0x1000
RET_TRAP    = base + 0x200

# Stub 0x2d8d0 (mbAgent::calculateMaxSpeed): write BASE_VX, BASE_VY to [rdx] and return rdx in rax!
BASE_SPEED = [0.0, 6.0]
ATHLETICS  = [10]

u.mem_write(base + 0x2d8d0, b'\xc3')
u.mem_write(base + 0x28b9d0, b'\xc3')

def stub_hook(uc, addr, size, _):
    if addr == base + 0x2d8d0:
        out_p = uc.reg_read(UC_X86_REG_RDX)
        put_f32(out_p + 0, BASE_SPEED[0])
        put_f32(out_p + 4, BASE_SPEED[1])
        uc.reg_write(UC_X86_REG_RAX, out_p)
    elif addr == base + 0x28b9d0:
        uc.reg_write(UC_X86_REG_RAX, ATHLETICS[0])

u.hook_add(UC_HOOK_CODE, stub_hook, begin=base + 0x2d8d0, end=base + 0x2d8d0)
u.hook_add(UC_HOOK_CODE, stub_hook, begin=base + 0x28b9d0, end=base + 0x28b9d0)

# Wire g_game, g_mission, page table, player agent (idx 0) and AI agent (idx 1)
put(G_GAME, GAME_PTR, 8)
put(GAME_PTR + 0x13e70, TROOPS_MEM, 8)
put(GAME_PTR + 0x13e78, 10, 4)

put(G_MISSION, MISSION_PTR, 8)
put(MISSION_PTR + 0x0c, 2, 4)        # count = 2
put(MISSION_PTR + 0x28, PAGES_PTR, 8)
put(MISSION_PTR + 0xc0, 0, 4)        # player idx = 0
put(PAGES_PTR + 0, PAGE0_PTR, 8)

PLAYER_AG = PAGE0_PTR + 0 * 0x9640
AI_AG     = PAGE0_PTR + 1 * 0x9640

def setup_agent(ag, idx, is_player=True):
    put(ag + 0x08, 1, 4)                      # valid
    put(ag + 0x0c, idx, 4)                    # agent id
    put(ag + 0x28, 0, 4)                      # human
    put(ag + 0x30, 1, 4)                      # alive
    put(ag + 0x110, -1, 4)                    # on foot
    put(ag + 0x2a0, 2 if is_player else 1, 4) # ac_player vs ac_ai
    put(ag + 0x2c8, 0, 4)                     # troop id = 0
    put(ag + 0x90d4, 0, 4)                    # not reloading
    put(ag + 0x928c, 1, 4)                    # forward input (+1)
    put(ag + 0x9290, 0, 4)                    # strafe input
    put(ag + 0x952c, 0, 4)                    # not crouching/walking

setup_agent(PLAYER_AG, 0, True)
setup_agent(AI_AG, 1, False)

TICKS = [1000000]
def step_sprint(ag=PLAYER_AG, dt_ms=16, lalt=False, ralt=False, mask=0x7f, net=0, vx=0.0, vy=6.0):
    TICKS[0] += int(dt_ms * 100)  # 100 ticks per ms (100,000 ticks/sec)
    BASE_SPEED[0], BASE_SPEED[1] = vx, vy
    put(G_TIMERS, TICKS[0], 8)
    put(MASK_EXT, mask, 1)
    put(NET_MODE, net, 4)
    put(IS_CLIENT, 0, 1)
    put(G_INPUT + 0x18 + 0x38 * 4, 1 if lalt else 0, 4)
    put(G_INPUT + 0x18 + 0xb8 * 4, 1 if ralt else 0, 4)
    put(STACK_TOP, RET_TRAP, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RBX, ag)
    u.reg_write(UC_X86_REG_RCX, ag)
    u.reg_write(UC_X86_REG_RDX, OUT_VEC)
    u.emu_start(base + 0x49400, base + 0x49405, count=50000)
    assert u.reg_read(UC_X86_REG_RAX) == OUT_VEC
    return get_f32(OUT_VEC + 0), get_f32(OUT_VEC + 4)

# 1. Bit 22 OFF -> no boost
_, vy = step_sprint(lalt=True, mask=0x3f)
assert abs(vy - 6.0) < 1e-4, vy

# 2. Multiplayer -> no boost
_, vy = step_sprint(lalt=True, net=1)
assert abs(vy - 6.0) < 1e-4, vy

# 3. AI agent -> no boost
_, vy = step_sprint(ag=AI_AG, lalt=True)
assert abs(vy - 6.0) < 1e-4, vy

# 4. Smooth ramp-in with Left Alt + W (Athletics 10 -> target 1.75x = 10.5)
ATHLETICS[0] = 10
prev_vy = 6.0
for k in range(15):
    _, vy = step_sprint(lalt=True, dt_ms=16)
    assert vy >= prev_vy - 1e-5
    if k == 0:
        assert 6.0 < vy < 7.0, f'Expected smooth start on frame 1, got {vy}'
    prev_vy = vy
assert abs(vy - 6.0 * 1.75) < 0.02, f'Expected 1.75x (10.5), got {vy}'

# 5. Diagonal movement preserves direction ratio cleanly
vx, vy = step_sprint(lalt=True, dt_ms=16, vx=4.0, vy=4.0)
assert abs(vx - vy) < 1e-4 and abs(vx - 4.0 * 1.75) < 0.02, (vx, vy)

# 6. Athletics scaling: Ath 0 -> 1.55x, Ath 15 -> 1.85x
ATHLETICS[0] = 0
_, vy0 = step_sprint(lalt=True, dt_ms=16)
assert abs(vy0 - 6.0 * 1.55) < 0.02, vy0
ATHLETICS[0] = 15
_, vy15 = step_sprint(lalt=True, dt_ms=16)
assert abs(vy15 - 6.0 * 1.85) < 0.02, vy15

# 7. Smooth ramp-out when releasing Alt (no abrupt drop on frame 1!)
_, vy_rel1 = step_sprint(lalt=False, dt_ms=16)
assert 6.0 < vy_rel1 < vy15, f'Expected smooth deceleration, got {vy_rel1}'
for _ in range(20):
    _, vy_end = step_sprint(lalt=False, dt_ms=16)
assert abs(vy_end - 6.0) < 1e-4, vy_end

# 8. Right Alt also works
ATHLETICS[0] = 10
for _ in range(15):
    _, vy_r = step_sprint(ralt=True, dt_ms=16)
assert abs(vy_r - 6.0 * 1.75) < 0.02, vy_r

# 9. Guards: backward, walking/crouching, reloading ease off; mounted resets immediately
put(PLAYER_AG + 0x928c, -1, 4)  # backward
for _ in range(20):
    _, vy_b = step_sprint(lalt=True, dt_ms=16)
assert abs(vy_b - 6.0) < 1e-4, vy_b
put(PLAYER_AG + 0x928c, 1, 4)

for _ in range(15): step_sprint(lalt=True, dt_ms=16)
put(PLAYER_AG + 0x952c, 0x100, 4)  # crouch/walk
for _ in range(20): _, vy_w = step_sprint(lalt=True, dt_ms=16)
assert abs(vy_w - 6.0) < 1e-4
put(PLAYER_AG + 0x952c, 0, 4)

for _ in range(15): step_sprint(lalt=True, dt_ms=16)
put(PLAYER_AG + 0x90d4, 5, 4)  # reloading
for _ in range(20): _, vy_rl = step_sprint(lalt=True, dt_ms=16)
assert abs(vy_rl - 6.0) < 1e-4
put(PLAYER_AG + 0x90d4, 0, 4)

for _ in range(15): step_sprint(lalt=True, dt_ms=16)
put(PLAYER_AG + 0x110, 3, 4)  # mounted!
_, vy_m = step_sprint(lalt=True, dt_ms=16)
assert abs(vy_m - 6.0) < 1e-4 and get_f32(SPRINT_ST + 8) == 0.0
put(PLAYER_AG + 0x110, -1, 4)

# 10. Large timer gap (pause/new mission) resets ramp cleanly
for _ in range(15): step_sprint(lalt=True, dt_ms=16)
TICKS[0] += 500000  # 5s gap
_, vy_gap = step_sprint(lalt=False, dt_ms=16)
assert abs(vy_gap - 6.0) < 1e-4

print(f'PASS: sprint_test (ASLR 0x180000000, smooth cubic ramp, Ath0={vy0/6:.2f}x, Ath10=1.75x, Ath15={vy15/6:.2f}x, diagonal, LAlt/RAlt, mounted/back/walk/reload/AI/MP/toggle guards)')
