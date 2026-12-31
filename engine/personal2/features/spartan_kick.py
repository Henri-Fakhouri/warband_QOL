"""Compile and hook the freestanding x64 Spartan Kick module into .qcode."""
from .ctrl_sweep import assemble, compile_native

# Verified WSE2 x64 1.1.5.9 hook sites:
#   - 0x4a589: call 0x583e0 (mbAgent::kick) -> 0.5s player cooldown + arm tracker
#   - 0x2c6c4: 9-byte `movss dword ptr [rbx+rdi+0x86c], xmm1` inside mbAgent::setAction
#              -> 2.5x speed on ALL player kick actions 20..25 (channel 0 only)
#   - 0x2afec: call 0x4cb10 (mbAgent::updateKicking) -> Spartan Kick impact
#   - 0x2b117: call 0x51c50 (mbAgent::updateDynamics) -> low-FPS window, reactions, travel & CC
#   - 0x252e9b: call 0x38fc80 (rglWindowManager::clear in mbTacticalWindow::open) -> state reset
#   - 0x529e6: call 0x2aa420 (rglCharacterController::integrateMotion) -> collision-aware knockback
CALL_HOOKS = (
    (0, 0x4a589, 0x583e0, 0),
    (2, 0x2afec, 0x4cb10, 2),
    (3, 0x2b117, 0x51c50, 3),
    (4, 0x252e9b, 0x38fc80, 4),
)

SPEED_STORE_SITE = 0x2c6c4
SPEED_STORE_ORIG = bytes.fromhex("f30f118c3b6c080000")  # movss dword ptr [rbx+rdi+0x86c], xmm1

INTEGRATE_SITE = 0x529e6
INTEGRATE_ORIG_TARGET = 0x2aa420

TABLE_SIZE = 512  # tightly packed 6 wrappers (~470 B) + 7680 B C body <= 8192 B


def install(pe, data, start):
    offset, body = compile_native("spartan_kick")
    dispatch_rva = start + TABLE_SIZE + offset
    wrappers = bytearray()

    # Standard 5-byte call-replacement wrappers (ops 0, 2, 3, 4)
    for idx, site, orig, op in CALL_HOOKS:
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos + 5] != assemble(f"call {orig}", site):
            raise ValueError(f"Unexpected WSE2 Spartan Kick call site at 0x{site:x}")
        waddr = start + len(wrappers)
        # sub rsp,0x68 (4 bytes) + lea rax,[rip-...] (7 bytes) => RIP = waddr + 11
        code = assemble("; ".join([
            "sub rsp,0x68",
            f"lea rax,[rip-{waddr + 11}]",
            "mov [rsp+0x20],rax",
            "mov [rsp+0x28],rcx",
            "mov [rsp+0x30],rdx",
            "mov [rsp+0x38],r8",
            "mov [rsp+0x40],r9",
            "movss dword ptr [rsp+0x48],xmm1",
            "mov dword ptr [rsp+0x4c],0",
            f"mov dword ptr [rsp+0x50],{op}",
            "lea rcx,[rsp+0x20]",
            f"call {dispatch_rva}",
            "add rsp,0x68",
            "ret",
        ]), waddr)
        if code[:4] != b"\x48\x83\xec\x68":
            raise ValueError(f"Spartan Kick wrapper {idx} invalid prologue")
        wrappers.extend(code)
        data[pos:pos + 5] = assemble(f"call {waddr}", site)

    # Wrapper 1: 9-byte store replacement at 0x2c6c4 (rdi=agent, rbx=chan*0x38, r14d=actionNo, r15d=chan, xmm1=speed)
    spos = pe.get_offset_from_rva(SPEED_STORE_SITE)
    if bytes(data[spos:spos + 9]) != SPEED_STORE_ORIG:
        raise ValueError("Unexpected WSE2 setAction speed store bytes at 0x2c6c4")
    w1 = start + len(wrappers)
    code1 = assemble("; ".join([
        "sub rsp,0x68",
        f"lea rax,[rip-{w1 + 11}]",
        "mov [rsp+0x20],rax",
        "mov [rsp+0x28],rdi",
        "mov eax,r15d",
        "shl eax,16",
        "movzx r10d,r14w",
        "or eax,r10d",
        "mov [rsp+0x40],rax",
        "movss dword ptr [rsp+0x48],xmm1",
        "mov dword ptr [rsp+0x4c],0",
        "mov dword ptr [rsp+0x50],1",
        "lea rcx,[rsp+0x20]",
        f"call {dispatch_rva}",
        "movss xmm1,dword ptr [rsp+0x4c]",
        "movss dword ptr [rbx+rdi+0x86c],xmm1",
        "add rsp,0x68",
        "ret",
    ]), w1)
    if code1[:4] != b"\x48\x83\xec\x68":
        raise ValueError("Spartan Kick wrapper 1 invalid prologue")
    wrappers.extend(code1)
    data[spos:spos + 9] = assemble(f"call {w1}", SPEED_STORE_SITE) + b"\x90\x90\x90\x90"

    # Wrapper 5: transparent pre-hook trampoline at 0x529e6 (call 0x2aa420 integrateMotion).
    # Preserves all 6 arguments (including stack args 5 & 6 above entry RSP) and tail-jumps to 0x2aa420.
    # At 0x529e6: rbx=agent (callee-saved), rcx=cc, rdx=g_scene, xmm2=dt, r9=&contacts.
    ipos = pe.get_offset_from_rva(INTEGRATE_SITE)
    if data[ipos:ipos + 5] != assemble(f"call {INTEGRATE_ORIG_TARGET}", INTEGRATE_SITE):
        raise ValueError("Unexpected WSE2 integrateMotion call site at 0x529e6")
    w5 = start + len(wrappers)
    # sub rsp,0x88 is 7 bytes (48 81 ec 88 00 00 00), lea rax,[rip-...] is 7 bytes => RIP = w5 + 14
    code5 = assemble("; ".join([
        "sub rsp,0x88",
        f"lea rax,[rip-{w5 + 14}]",
        "mov [rsp+0x60],rcx",
        "mov [rsp+0x68],rdx",
        "mov [rsp+0x70],r8",
        "mov [rsp+0x78],r9",
        "movss dword ptr [rsp+0x80],xmm2",
        "mov [rsp+0x20],rax",
        "mov [rsp+0x28],rbx",
        "mov [rsp+0x30],rcx",
        "movss dword ptr [rsp+0x48],xmm2",
        "mov dword ptr [rsp+0x50],5",
        "lea rcx,[rsp+0x20]",
        f"call {dispatch_rva}",
        "mov rcx,[rsp+0x60]",
        "mov rdx,[rsp+0x68]",
        "mov r8,[rsp+0x70]",
        "mov r9,[rsp+0x78]",
        "movss xmm2,dword ptr [rsp+0x80]",
        "add rsp,0x88",
        f"jmp {INTEGRATE_ORIG_TARGET}",
    ]), w5)
    if code5[:7] != b"\x48\x81\xec\x88\x00\x00\x00":
        raise ValueError("Spartan Kick wrapper 5 invalid prologue")
    wrappers.extend(code5)
    data[ipos:ipos + 5] = assemble(f"call {w5}", INTEGRATE_SITE)

    if len(wrappers) > TABLE_SIZE:
        raise ValueError(f"Spartan Kick wrappers overflow ({len(wrappers)} > {TABLE_SIZE})")
    return bytes(wrappers).ljust(TABLE_SIZE, b"\x90") + body
