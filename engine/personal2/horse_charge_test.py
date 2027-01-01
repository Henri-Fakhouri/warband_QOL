"""Exercise the actual horse collision setup and both WSE2 knockdown decisions."""
from pathlib import Path
import struct
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *

base = 0x180000000
agent, mission, stack = 0x110000, 0x130000, 0x160000
cpu = Uc(UC_ARCH_X86, UC_MODE_64)
cpu.mem_map(base, 0x900000)
pe = pefile.PE(str(Path(__file__).with_name("mb_warband_wse2_x64_QoL_Tracker.exe")), fast_load=True)
cpu.mem_write(base, pe.get_memory_mapped_image())
cpu.mem_map(0x100000, 0x80000)


def put(addr, value, n=4):
    cpu.mem_write(addr, int(value % (1 << (8*n))).to_bytes(n, "little"))


def stop(uc, pc, size, ctx):
    if pc-base in (0x472a5, 0x47627):
        uc.emu_stop()


cpu.hook_add(UC_HOOK_CODE, stop)
cpu.reg_write(UC_X86_REG_RBP, stack)
cpu.reg_write(UC_X86_REG_RSP, stack-0x1000)
cpu.reg_write(UC_X86_REG_RDI, agent)
cpu.emu_start(base+0x568f5, base+0x5690d, count=20)
assert cpu.reg_read(UC_X86_REG_RCX) == agent
blow = bytes(cpu.mem_read(cpu.reg_read(UC_X86_REG_RDX), 0x90))
assert struct.unpack_from("<II", blow) == (4, 16)


def run(adjusted, enabled=True, player=3, net=0, controller=2, mount=-1,
        kind=4, flags=16, human=True, alive=True, valid=True, loaded=True):
    put(base+0x697d09, adjusted, 1)
    put(base+0x859f05, 8 if enabled else 7, 1)
    put(base+0x6e1978, net)
    put(base+0x697e48, mission if loaded else 0, 8)
    put(mission+0xc0, player)
    put(agent+8, valid)
    put(agent+12, 3)
    put(agent+0x28, 0 if human else 1)
    put(agent+0x30, 1 if alive else 4)
    put(agent+0x110, mount)
    put(agent+0x2a0, controller)
    cpu.mem_write(agent+0x9170, blow)
    put(agent+0x9170, kind)
    put(agent+0x9174, flags)
    cpu.mem_write(agent+0x91b4, struct.pack("<ff", 25.0, 12.0))
    before = cpu.mem_read(agent, 0x9640)
    cpu.reg_write(UC_X86_REG_RSI, agent)
    cpu.reg_write(UC_X86_REG_R8, 0)
    cpu.reg_write(UC_X86_REG_XMM12, 0)
    cpu.emu_start(base+0x47029, 0, count=300)
    assert before == cpu.mem_read(agent, 0x9640)
    assert cpu.reg_read(UC_X86_REG_RSP) == stack-0x1000
    pc = cpu.reg_read(UC_X86_REG_RIP)-base
    assert pc in (0x472a5, 0x47627), hex(pc)
    if pc == 0x47627:
        assert cpu.reg_read(UC_X86_REG_EDI) == 440
        assert int.from_bytes(cpu.mem_read(stack+0x5d8, 4), "little") == 441
    return pc


for mode in (0, 1):
    assert run(mode) == 0x472a5
    for case in [dict(enabled=False), dict(player=7), dict(player=-1), dict(net=1),
                 dict(controller=1), dict(mount=22), dict(kind=1), dict(kind=3),
                 dict(human=False), dict(alive=False), dict(valid=False), dict(loaded=False)]:
        assert run(mode, **case) == 0x47627, case
    for kind, flags in [(0, 0), (3, 0x83), (1, 0x82), (4, 0)]:
        put(base+0x6907b4, 123)
        expected = run(mode, enabled=False, kind=kind, flags=flags)
        put(base+0x6907b4, 123)
        assert run(mode, kind=kind, flags=flags) == expected
print("PASS: native horse blow, classic and adjusted reactions, player-only gates and unchanged damage")
