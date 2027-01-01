"""Hook Steward dialogue, presentation loading, and 12h build trigger for Fief & Build Queue Manager (Bit 18)."""
from features.ctrl_sweep import compile_native, assemble

FIEF_START = 0x862400
FIEF_STATE = 0x85a840

SITE_SENTENCE_READ_CONSEQ = 0x84df5   # mbSentence::readStream -> call mbStatementBlock::readStream (0x22d240)
SITE_CONV_NEXT_WIN        = 0x88959   # mbConversationWindow::frameMove: ja 0x887ca (6 bytes) -> add edi==15 case
SITE_PRSNT_READ_TRIGGERS  = 0x1fb244  # mbPresentation::readStream -> call mbSimpleTriggerManager::readStream (0x246250)
SITE_TRIG_READ_BLOCK      = 0x245edb  # mbSimpleTrigger::readStream -> call mbStatementBlock::readStream (0x22d240)
SITE_TRIG_EXEC_BLOCK      = 0x24600a  # mbSimpleTrigger::execute -> call mbStatementBlock::execute (0x22d610)

ORIG_READ_BLOCK = 0x22d240
ORIG_READ_TRIGS = 0x246250
ORIG_EXEC_BLOCK = 0x22d610
ORIG_CONV_JA    = 'ja 0x887ca'


def install(pe, data):
    offset, body = compile_native('fief_manager')
    entry = FIEF_START + 576 + offset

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
        je fire
        cmp rdx, qword ptr [rax + 0x85a758]
        je fire
        cmp rdx, qword ptr [rax + 0x85a760]
        jne done
    fire:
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

    # 5. mbConversationWindow::frameMove (0x88959): handle pushed windowType == 15 (mbPresentationWindow)
    # Displaced 6 bytes: ja 0x887ca (when eax = edi - 0xb > 1).
    # Note: 0x89d68 reads r12d = m_nextWindows.back().type (15), then 0x89d73 -> 0x857d0 -> 0x85855
    # executes the next NPC sentence via 0x85bc0, which clears m_nextWindows ([g_game+0x4b0]=[+0x4a8])!
    # Therefore if m_nextWindows is non-empty we pop {15, prsnt_id}; otherwise we consume
    # FiefState.pending_prsnt (FIEF_STATE + 40), set g_presentationWindow->m_presentationId (+8)
    # and m_returnWindow (+0x18 = 0xc conversation), then jump to 0x887be with edx = 0x16.
    w_conv_prsnt = FIEF_START + 352
    p_conv = assemble("""
        jbe 0x8895f
        cmp edi, 15
        jne 0x887ca
    """, w_conv_prsnt)
    asm_conv_prsnt = p_conv + assemble(f"""
        lea rcx, [rip - {w_conv_prsnt + len(p_conv) + 7}]
        mov r8d, dword ptr [rcx + {FIEF_STATE + 40}]
        test r8d, r8d
        jle 0x887ca
        mov dword ptr [rcx + {FIEF_STATE + 40}], 0
        cmp r8d, dword ptr [rcx + {FIEF_STATE + 20}]
        jne 0x887ca
        test byte ptr [rcx + 0x859f05], 4
        jz 0x887ca
        cmp dword ptr [rcx + 0x6e1978], 0
        jne 0x887ca
        mov rdx, qword ptr [rcx + 0x697e40]
        test rdx, rdx
        jz 0x887ca
        mov rax, qword ptr [rcx + 0x714680]
        test rax, rax
        jz 0x887ca
        mov r9, qword ptr [rdx + 0x4b0]
        cmp qword ptr [rdx + 0x4a8], r9
        je open_prsnt
        cmp dword ptr [r9 - 8], 15
        jne 0x887ca
        cmp dword ptr [r9 - 4], r8d
        jne 0x887ca
        sub qword ptr [rdx + 0x4b0], 8
    open_prsnt:
        mov dword ptr [rax + 8], r8d
        mov dword ptr [rax + 0x18], 0xc
        mov edx, 0x16
        jmp 0x887be
    """, w_conv_prsnt + len(p_conv))

    assert (len(asm_dispatch) <= 16 and len(asm_sent) <= 64 and len(asm_prsnt) <= 64
            and len(asm_tread) <= 64 and len(asm_texec) <= 144 and len(asm_conv_prsnt) <= 224), (
        len(asm_dispatch), len(asm_sent), len(asm_prsnt), len(asm_tread), len(asm_texec), len(asm_conv_prsnt)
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

    cpos = pe.get_offset_from_rva(SITE_CONV_NEXT_WIN)
    orig_ja = assemble(ORIG_CONV_JA, SITE_CONV_NEXT_WIN)
    if len(orig_ja) != 6 or data[cpos:cpos + 6] != orig_ja:
        raise RuntimeError('Unexpected mbConversationWindow::frameMove branch at 0x88959')
    data[cpos:cpos + 6] = assemble(f'jmp {w_conv_prsnt}', SITE_CONV_NEXT_WIN) + b'\x90'

    header = (
        asm_dispatch.ljust(16, b'\x90')
        + asm_sent.ljust(64, b'\x90')
        + asm_prsnt.ljust(64, b'\x90')
        + asm_tread.ljust(64, b'\x90')
        + asm_texec.ljust(144, b'\x90')
        + asm_conv_prsnt.ljust(224, b'\x90')
    )
    assert len(header) == 576
    block = header + body
    if len(block) > 15360:
        raise RuntimeError(f'Fief manager native block too large: {len(block)}')
    return block.ljust(15360, b'\0')
