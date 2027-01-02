"""Hook mbAgent::calculateMaxSpeed call at 0x49400 for smooth Alt sprinting (Bit 22),
and place the Inventory Sort handler (Bit 23) at 0x868400 in the same 4 KiB page."""
from features.ctrl_sweep import compile_native, assemble

SPRINT_START = 0x868000
INV_SORT_START = 0x868600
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

    sprint_block = wrapper.ljust(64, b'\x90') + body
    if len(sprint_block) > INV_SORT_START - SPRINT_START:
        raise RuntimeError(f'Sprint native block too large: {len(sprint_block)}')

    sort_off, sort_body = compile_native('inv_sort')
    sort_entry = INV_SORT_START + 16 + sort_off
    sort_dispatch = assemble(f'jmp {sort_entry}', INV_SORT_START)
    assert len(sort_dispatch) <= 16, len(sort_dispatch)
    sort_block = sort_dispatch.ljust(16, b'\x90') + sort_body

    block = sprint_block.ljust(INV_SORT_START - SPRINT_START, b'\0') + sort_block
    if len(block) > 4096:
        raise RuntimeError(f'Sprint + inv_sort native block too large: {len(block)}')
    return block.ljust(4096, b'\0')
