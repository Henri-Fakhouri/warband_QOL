"""Run patched comparisons and stock hit-list code, without simulating damage."""
from pathlib import Path
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

pe = pefile.PE(str(Path(__file__).with_name("mb_warband_wse2_x64_QoL_Tracker.exe")), fast_load=True)
# Verify opcode dispatch and constrain all changes in the original code
# section relative to a build with only the new installer bit, no hooks.
from unittest.mock import patch
import build
with patch("features.multihit.install", return_value=b""):
    reference = pefile.PE(data=build.build(), fast_load=True)
for op, handler in [(3353, 0x21fe46), (3354, 0x21fe95)]:
    index = pe.get_data(0x22bae8 + op - 3301, 1)[0]
    assert pe.get_dword_at_rva(0x22b900 + index*4) == handler
original = reference.sections[0].get_data()
restored = bytearray(pe.sections[0].get_data())
for rva, size in [(0x17597e, 7), (0x176381, 8)]:
    offset = rva - pe.sections[0].VirtualAddress
    restored[offset:offset+size] = original[offset:offset+size]
assert restored == original
print("PASS: WSE2 dispatch and unchanged original code outside the comparisons")

base = 0x180000000  # nonpreferred base
cpu = Uc(UC_ARCH_X86, UC_MODE_64)
cpu.mem_map(base, 0x900000)
cpu.mem_write(base, pe.get_memory_mapped_image())
cpu.mem_map(0x100000, 0x200000)
mission, pages, page, stack, mask = 0x110000, 0x120000, 0x130000, 0x280000, 0x290000
frame = stack + 0x100
agent = page + 3*0x9640
attack = agent + 0x1b8
reg = cpu.reg_write
read = cpu.reg_read


def put(addr, value, size=4):
    cpu.mem_write(addr, (value % (1 << (size*8))).to_bytes(size, "little"))


def run(start, *ends):
    def stop(uc, pc, size, ctx):
        if pc-base in ends:
            uc.emu_stop()
    hook = cpu.hook_add(UC_HOOK_CODE, stop)
    try:
        cpu.emu_start(base+start, 0, count=2000)
        end = read(UC_X86_REG_RIP)-base
        assert end in ends, hex(end)
        return end
    finally:
        cpu.hook_del(hook)


def setup():
    reg(UC_X86_REG_RSP, stack)
    reg(UC_X86_REG_RBP, frame)
    reg(UC_X86_REG_R12, 0)
    reg(UC_X86_REG_R15, agent)
    put(base+0x859f02, 4, 1)
    put(base+0x6dca10+0x4f68, 0)
    put(base+0x697e48, mission, 8)
    put(frame-0x50, mission, 8)
    put(frame+0x2a38, 19)
    put(frame+0x2a58, attack, 8)
    put(mission+0xc0, 19)
    put(mission+0xc, 32)
    put(mission+0x28, pages, 8)
    put(pages+8, page, 8)
    for offset, value in [(8, 1), (0x28, 0), (0x30, 1), (0x2a0, 2),
                          (0x92c9, 0), (0x92cc, 1), (0x1b8, 1)]:
        put(agent+offset, value)


def check(enabled, native=False):
    for site, off, capped, unlimited in [(0x175979, 0x1759a5, 0x175987, 0x1759a0),
                                         (0x17637c, 0x1763bd, 0x17638b, 0x1763ab)]:
        before = bytes(cpu.mem_read(agent, 0x9640))
        reg(UC_X86_REG_RAX, 123)
        reg(UC_X86_REG_RDX, 456)
        attacker = read(UC_X86_REG_R15)
        result = run(site, off, capped, unlimited)
        assert result == (unlimited if enabled else capped if native else off), hex(result)
        assert read(UC_X86_REG_RSP) == stack
        assert read(UC_X86_REG_RAX) == 123 and read(UC_X86_REG_RDX) == 456
        assert read(UC_X86_REG_R15) == (attack if enabled and site == 0x17637c else attacker)
        assert bytes(cpu.mem_read(agent, 0x9640)) == before
        reg(UC_X86_REG_R15, attacker)


for direction in (0, 1, 2, 3, 4, -1):
    for mount in (-1, 27):
        setup()
        put(attack, direction)
        put(agent+0x110, mount)
        check(direction in (1, 2, 3))
for addr, value in [(base+0x859f02, 3), (base+0x6dca10+0x4f68, 1),
                    (base+0x6dca10+0x4f68, 2), (mission+0xc0, -1),
                    (mission+0xc0, 20), (mission+0xc, 19), (agent+8, 0),
                    (agent+0x28, 1), (agent+0x30, 2), (agent+0x2a0, 1),
                    (pages+8, page+8), (mission+0x28, 0)]:
    setup()
    put(addr, value)
    check(False)
    put(agent+0x92c9, 1, 1)
    check(False, native=True)
setup()
reg(UC_X86_REG_R15, 0)
check(False)
setup()
reg(UC_X86_REG_R12, 0x111000)
assert run(0x175974, 0x1759a5, 0x1759a0) == 0x1759a5
assert run(0x1762d4, 0x1762d9, 0x176312) == 0x1762d9
setup()
check(True)
put(base+0x697e48, 0, 8)
check(False)
put(base+0x697e48, mission, 8)
put(frame-0x50, mission+1024, 8)
check(False)
setup()
put(mission+0xc0, 20)
check(False)
agent += 0x9640
attack = agent + 0x1b8
setup()
put(mission+0xc0, 20)
put(frame+0x2a38, 20)
check(True)
print("PASS: both native decisions, controls, modes, invalid agents, replacement, direction and missile gates")

# Enter after geometry and block processing. Stop before deliverBlow, then
# resume after it. Use the actual stock mask test, record, count and clear.
put(attack+0x98, mask, 8)
put(attack+0xa0, mask+256, 8)
put(attack+0xa8, mask+256, 8)


def call(rva):
    reg(UC_X86_REG_RCX, attack)
    reg(UC_X86_REG_RSP, stack-8)
    put(stack-8, base+0x1000, 8)
    run(rva, 0x1000)
    return read(UC_X86_REG_RAX)


for targets in [[7], [7, 8], [7, 7, 8, 1025, 1025, 49], [7, 8]]:
    call(0x6fe30)
    assert call(0x6ff10) == 0
    seen = set()
    for victim in targets:
        reg(UC_X86_REG_R9, victim)
        skipped = run(0x174050, 0x1763f3, 0x1740f0) == 0x1763f3
        assert skipped == (victim in seen)
        if skipped:
            continue
        put(stack+0x54, victim)
        reg(UC_X86_REG_R14, 0x270000)
        reg(UC_X86_REG_R13, mission)
        reg(UC_X86_REG_R15, agent)
        reg(UC_X86_REG_RDI, attack)
        run(0x175974, 0x175a00)
        assert read(UC_X86_REG_RDX) == 20 and read(UC_X86_REG_R8) == victim
        run(0x175a05, 0x175a5a)
        seen.add(victim)
        assert call(0x6ff10) == len(seen)
print("PASS: native hit mask, attribution arguments, duplicate rejection, high IDs, consecutive swings")
