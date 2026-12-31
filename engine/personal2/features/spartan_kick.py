"""Compile and hook the freestanding x64 Spartan Kick module into .qcode."""
from .ctrl_sweep import assemble, compile_native

# Verified WSE2 x64 1.1.5.9 call sites:
#   (call_site_rva, original_target_rva, dispatch_op, extra_asm)
HOOKS = (
    # 0: mbAgent::kick inside mbAgent::updateMoving (shortens player kick cooldown, arms tracker)
    (0x4a589, 0x583e0, 0, ""),
    # 1: mbAgent::getActionSpeed inside mbAgent::setAction (2.5x speed on player kick actions 20..25)
    #    At 0x2c665, r14d = actionNo and r15d = channel (both callee-saved).
    (0x2c665, 0x5df70, 1, "mov eax,r15d; shl eax,16; movzx r10d,r14w; or eax,r10d; mov [rsp+0x40],rax"),
    # 2: mbAgent::updateKicking inside mbAgent::frameMove (replaces native player kick impact)
    (0x2afec, 0x4cb10, 2, ""),
    # 3: mbAgent::updateDynamics inside mbAgent::frameMove (low-FPS window, knockback, crowd control)
    (0x2b117, 0x51c50, 3, ""),
    # 4: rglWindowManager::clear inside mbTacticalWindow::open (mission-start state reset)
    (0x252e9b, 0x38fc80, 4, ""),
)

WRAPPER_STRIDE = 112
TABLE_SIZE = 640  # 5 wrappers * 112 = 560 <= 640


def install(pe, data, start):
    offset, body = compile_native("spartan_kick")
    dispatch_rva = start + TABLE_SIZE + offset
    wrappers = bytearray()
    for idx, (site, orig, op, extra) in enumerate(HOOKS):
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos + 5] != assemble(f"call {orig}", site):
            raise ValueError(f"Unexpected WSE2 Spartan Kick call site at 0x{site:x}")
        waddr = start + idx * WRAPPER_STRIDE
        # Stack frame: entry rsp is 8 mod 16 -> sub rsp, 0x68 aligns rsp to 16 bytes.
        # [rsp+0x00..0x1f] = Win64 shadow space for spartan_dispatch
        # [rsp+0x20..0x57] = SpartanCall struct:
        #   +0x00 base, +0x08 agent(rcx), +0x10 arg1(rdx), +0x18 arg2(r8),
        #   +0x20 arg3, +0x28 farg(xmm1), +0x2c fret, +0x30 op
        lines = [
            "sub rsp,0x68",
            f"lea rax,[rip-{waddr + 4 + 7}]",
            "mov [rsp+0x20],rax",
            "mov [rsp+0x28],rcx",
            "mov [rsp+0x30],rdx",
            "mov [rsp+0x38],r8",
            "mov [rsp+0x40],r9",
            "movss dword ptr [rsp+0x48],xmm1",
            "mov dword ptr [rsp+0x4c],0",
            f"mov dword ptr [rsp+0x50],{op}",
        ]
        if extra:
            lines.append(extra)
        lines.extend([
            "lea rcx,[rsp+0x20]",
            f"call {dispatch_rva}",
        ])
        if op == 1:
            lines.append("movss xmm0,dword ptr [rsp+0x4c]")
        lines.extend([
            "add rsp,0x68",
            "ret",
        ])
        code = assemble("; ".join(lines), waddr)
        if len(code) > WRAPPER_STRIDE:
            raise ValueError(f"Spartan Kick wrapper {idx} overflow ({len(code)} > {WRAPPER_STRIDE})")
        # Verify RIP-relative base calculation matches exact offset of lea rax,[rip-...]
        # sub rsp,0x68 is 4 bytes (48 83 ec 68), lea rax,[rip-...] is 7 bytes -> rip = waddr+11
        if code[:4] != b"\x48\x83\xec\x68":
            raise ValueError(f"Unexpected wrapper prologue encoding: {code[:4].hex()}")
        wrappers.extend(code.ljust(WRAPPER_STRIDE, b"\x90"))
        data[pos:pos + 5] = assemble(f"call {waddr}", site)
    return bytes(wrappers).ljust(TABLE_SIZE, b"\x90") + body
