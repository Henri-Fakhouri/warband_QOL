"""Hook menu/script loading and statement block execution for guaranteed lord capture (Bit 17)."""
from features.ctrl_sweep import compile_native, assemble

CAPTURE_START = 0x861800
CAPTURE_STATE = 0x85a800

SITE_MENU_READ_BLOCK   = 0x1524cb  # mbMenu::readStream -> call mbStatementBlock::readStream
SITE_SCRIPT_READ_BLOCK = 0x245ad4  # mbScript::readStream -> call mbStatementBlock::readStream
ORIG_READ_BLOCK        = 0x22d240

SITE_EXEC_PROLOGUE     = 0x22d610  # mbStatementBlock::execute: mov dword ptr [rsp+0x20], r9d (5 bytes)
ORIG_EXEC_PROLOGUE     = 'mov dword ptr [rsp + 0x20], r9d'


def install(pe, data):
    offset, body = compile_native('lord_capture')
    entry = CAPTURE_START + 256 + offset

    def make_read_wrapper(addr, mode, name_expr):
        prefix = assemble(f"""
            push r12
            sub rsp, 48
            mov r12, rcx
            call {ORIG_READ_BLOCK}
        """, addr)
        lea_ip = addr + len(prefix) + 7
        tail = assemble(f"""
            lea rax, [rip - {lea_ip}]
            mov ecx, {mode}
            mov rdx, r12
            mov r8, {name_expr}
            xor r9d, r9d
            mov qword ptr [rsp + 32], rax
            call {entry}
            add rsp, 48
            pop r12
            ret
        """, addr + len(prefix))
        return prefix + tail

    # 1. mbMenu::readStream wrapper: save block (rcx), read block, inspect menu->m_id ([rbx+0x50])
    w_menu = CAPTURE_START
    asm_menu = make_read_wrapper(w_menu, 0, 'qword ptr [rbx + 0x50]')

    # 2. mbScript::readStream wrapper: save block (rcx), read block, inspect script->m_id ([rsi+0x08])
    w_script = CAPTURE_START + 64
    asm_script = make_read_wrapper(w_script, 1, 'qword ptr [rsi + 8]')

    # 3. mbStatementBlock::execute prologue trampoline:
    # Fast path compares rcx against the 3 cached statement blocks (no stack writes, no calls).
    w_exec = CAPTURE_START + 128
    asm_exec = assemble(f"""
        lea rax, [rip - {w_exec + 7}]
        test rcx, rcx
        jz resume
        cmp rcx, qword ptr [rax + {CAPTURE_STATE}]
        je slow
        cmp rcx, qword ptr [rax + {CAPTURE_STATE + 24}]
        je slow
        cmp rcx, qword ptr [rax + {CAPTURE_STATE + 48}]
        je slow
        cmp rcx, qword ptr [rax + 0x85a840]
        je slow
        cmp rcx, qword ptr [rax + 0x85a6a0]
        je slow
        cmp rcx, qword ptr [rax + 0x85a740]
        je slow
    resume:
        {ORIG_EXEC_PROLOGUE}
        jmp {SITE_EXEC_PROLOGUE + 5}
    slow:
        push rcx
        push rdx
        push r8
        push r9
        mov r8, qword ptr [rsp + 0x48]
        sub rsp, 56
        mov rdx, rcx
        mov qword ptr [rsp + 32], rax
        mov ecx, 2
        call {entry}
        add rsp, 56
        pop r9
        pop r8
        pop rdx
        pop rcx
        test al, al
        jz resume
        mov al, 1
        ret
    """, w_exec)

    assert len(asm_menu) <= 64 and len(asm_script) <= 64 and len(asm_exec) <= 128, (
        len(asm_menu), len(asm_script), len(asm_exec)
    )

    for site, orig, dest in (
        (SITE_MENU_READ_BLOCK, ORIG_READ_BLOCK, w_menu),
        (SITE_SCRIPT_READ_BLOCK, ORIG_READ_BLOCK, w_script),
    ):
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos + 5] != assemble(f'call {orig}', site):
            raise RuntimeError(f'Lord capture call site mismatch at {hex(site)}')
        data[pos:pos + 5] = assemble(f'call {dest}', site)

    exec_pos = pe.get_offset_from_rva(SITE_EXEC_PROLOGUE)
    orig_exec = assemble(ORIG_EXEC_PROLOGUE, SITE_EXEC_PROLOGUE)
    if len(orig_exec) != 5 or data[exec_pos:exec_pos + 5] != orig_exec:
        raise RuntimeError('Unexpected mbStatementBlock::execute prologue at 0x22d610')
    data[exec_pos:exec_pos + 5] = assemble(f'jmp {w_exec}', SITE_EXEC_PROLOGUE)

    header = (
        asm_menu.ljust(64, b'\x90')
        + asm_script.ljust(64, b'\x90')
        + asm_exec.ljust(128, b'\x90')
    )
    assert len(header) == 256
    block = header + body
    if len(block) > 3072:
        raise RuntimeError(f'Lord capture native block too large: {len(block)}')
    return block.ljust(3072, b'\0')
