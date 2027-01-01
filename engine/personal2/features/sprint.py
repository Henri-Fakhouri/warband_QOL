"""Hook mbAgent::calculateMaxSpeed call at 0x49400 for smooth Alt sprinting on foot (Bit 22)."""
from features.ctrl_sweep import compile_native, assemble

SPRINT_START = 0x868000
SITE_CALC_SPEED = 0x49400  # call 0x2d8d0 (mbAgent::calculateMaxSpeed)
ORIG_CALC_SPEED = 0x2d8d0


def install(pe, data):
    offset, body = compile_native('sprint')
    entry = SPRINT_START + 64 + offset

    # Wrapper at SPRINT_START: call original mbAgent::calculateMaxSpeed(rbx, rdx),
    # then pass (agent=rbx, out_speed=rax, base) to sprint_scale, returning out_speed in rax.
    p = assemble(f"""
        sub rsp, 40
        call {ORIG_CALC_SPEED}
    """, SPRINT_START)
    wrapper = p + assemble(f"""
        lea r8, [rip - {SPRINT_START + len(p) + 7}]
        mov rdx, rax
        mov rcx, rbx
        call {entry}
        add rsp, 40
        ret
    """, SPRINT_START + len(p))
    assert len(wrapper) <= 64, len(wrapper)

    pos = pe.get_offset_from_rva(SITE_CALC_SPEED)
    if data[pos:pos + 5] != assemble(f'call {ORIG_CALC_SPEED}', SITE_CALC_SPEED):
        raise RuntimeError('Sprint call site mismatch at 0x49400')
    data[pos:pos + 5] = assemble(f'call {SPRINT_START}', SITE_CALC_SPEED)

    block = wrapper.ljust(64, b'\x90') + body
    if len(block) > 4096:
        raise RuntimeError(f'Sprint native block too large: {len(block)}')
    return block.ljust(4096, b'\0')
