"""Hook Steward dialogue, presentation loading, and 12h build trigger for Fief & Build Queue Manager (Bit 18)."""
from features.ctrl_sweep import compile_native, assemble

FIEF_START = 0x862400
FIEF_STATE = 0x85a840

SITE_SENTENCE_READ_CONSEQ = 0x84df5   # mbSentence::readStream -> call mbStatementBlock::readStream (0x22d240)
SITE_PRSNT_READ_TRIGGERS  = 0x1fb244  # mbPresentation::readStream -> call mbSimpleTriggerManager::readStream (0x246250)
SITE_TRIG_READ_BLOCK      = 0x245edb  # mbSimpleTrigger::readStream -> call mbStatementBlock::readStream (0x22d240)
SITE_TRIG_EXEC_BLOCK      = 0x24600a  # mbSimpleTrigger::execute -> call mbStatementBlock::execute (0x22d610)

ORIG_READ_BLOCK = 0x22d240
ORIG_READ_TRIGS = 0x246250
ORIG_EXEC_BLOCK = 0x22d610


def install(pe, data):
    offset, body = compile_native('fief_manager')
    entry = FIEF_START + 320 + offset

    # 0. Fixed dispatch trampoline at FIEF_START (0x862000) so lord_capture.c can call fief_manager(...) directly
    w_dispatch = FIEF_START
    asm_dispatch = assemble(f'jmp {entry}', w_dispatch)

    # 1. mbSentence::readStream (0x84df5): rbx=mbSentence*, [rbx+0x50]=m_id, rcx=conseq block, rdx=stream
    w_sent = FIEF_START + 16
    p_sent = assemble(f"""
        sub rsp, 56
        call {ORIG_READ_BLOCK}
    """, w_sent)
    asm_sent = p_sent + assemble(f"""
        lea rax, [rip - {w_sent + len(p_sent) + 7}]
        xor ecx, ecx
        mov rdx, rbx
        mov r8, qword ptr [rbx + 0x50]
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
        add rsp, 56
        ret
    """, w_sent + len(p_sent))

    # 2. mbPresentation::readStream (0x1fb244): rdi=mbPresentation*, ebx=prsnt_idx, [rdi+8]=m_id
    w_prsnt = FIEF_START + 80
    p_prsnt = assemble(f"""
        sub rsp, 56
        call {ORIG_READ_TRIGS}
    """, w_prsnt)
    asm_prsnt = p_prsnt + assemble(f"""
        lea rax, [rip - {w_prsnt + len(p_prsnt) + 7}]
        mov ecx, 1
        mov edx, ebx
        mov r8, qword ptr [rdi + 8]
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
        add rsp, 56
        ret
    """, w_prsnt + len(p_prsnt))

    # 3. mbSimpleTrigger::readStream (0x245edb): rbp=mbSimpleTrigger*, rcx=rbp+8 (block), edi=trig_idx
    w_tread = FIEF_START + 144
    p_tread = assemble(f"""
        sub rsp, 56
        call {ORIG_READ_BLOCK}
    """, w_tread)
    asm_tread = p_tread + assemble(f"""
        lea rax, [rip - {w_tread + len(p_tread) + 7}]
        mov ecx, 2
        lea rdx, [rbp + 8]
        mov r8d, edi
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
        add rsp, 56
        ret
    """, w_tread + len(p_tread))

    # 4. mbSimpleTrigger::execute (0x24600a): forward all 6 args to 0x22d610, then if rdi+8 == build_trigger_block call mode 3
    w_texec = FIEF_START + 208
    # Note: caller placed arg5 at [rsp+0x20] and arg6 at [rsp+0x28] BEFORE call w_texec!
    # After call w_texec, return addr is at [rsp], so caller's arg5 is at [rsp+0x28] and arg6 at [rsp+0x30].
    p_texec = assemble(f"""
        push rbx
        sub rsp, 64
        mov rax, qword ptr [rsp + 0x70]
        mov qword ptr [rsp + 0x20], rax
        mov rax, qword ptr [rsp + 0x78]
        mov qword ptr [rsp + 0x28], rax
        call {ORIG_EXEC_BLOCK}
        mov bl, al
    """, w_texec)
    asm_texec = p_texec + assemble(f"""
        lea rax, [rip - {w_texec + len(p_texec) + 7}]
        lea rdx, [rdi + 8]
        cmp rdx, qword ptr [rax + {FIEF_STATE + 32}]
        jne done
        mov ecx, 3
        xor r8d, r8d
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
    done:
        mov al, bl
        add rsp, 64
        pop rbx
        ret
    """, w_texec + len(p_texec))

    assert (len(asm_dispatch) <= 16 and len(asm_sent) <= 64 and len(asm_prsnt) <= 64
            and len(asm_tread) <= 64 and len(asm_texec) <= 112), (
        len(asm_dispatch), len(asm_sent), len(asm_prsnt), len(asm_tread), len(asm_texec)
    )

    for site, orig, dest in (
        (SITE_SENTENCE_READ_CONSEQ, ORIG_READ_BLOCK, w_sent),
        (SITE_PRSNT_READ_TRIGGERS, ORIG_READ_TRIGS, w_prsnt),
        (SITE_TRIG_READ_BLOCK, ORIG_READ_BLOCK, w_tread),
        (SITE_TRIG_EXEC_BLOCK, ORIG_EXEC_BLOCK, w_texec),
    ):
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos + 5] != assemble(f'call {orig}', site):
            raise RuntimeError(f'Fief manager call site mismatch at {hex(site)}')
        data[pos:pos + 5] = assemble(f'call {dest}', site)

    header = (
        asm_dispatch.ljust(16, b'\x90')
        + asm_sent.ljust(64, b'\x90')
        + asm_prsnt.ljust(64, b'\x90')
        + asm_tread.ljust(64, b'\x90')
        + asm_texec.ljust(112, b'\x90')
    )
    assert len(header) == 320
    block = header + body
    if len(block) > 15360:
        raise RuntimeError(f'Fief manager native block too large: {len(block)}')
    return block.ljust(15360, b'\0')
