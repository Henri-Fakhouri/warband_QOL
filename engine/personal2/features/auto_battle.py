"""Hook player auto-battle strength, CKO dodge, companion multi-hit HP, and real Surgery (Bit 21)."""
from features.ctrl_sweep import compile_native, assemble

AUTO_START = 0x867000
AUTO_STATE = 0x85a6a0
MASK_EXT   = 0x859f05
NET_MODE   = 0x6dca10 + 0x4f68

SITE_TRY_HIT   = 0x115ef9  # call 0x1163a0 (5 bytes) inside mbGame::inflictCasualtiesToPartyGroup
SITE_HERO_HP   = 0x115f2a  # movss xmm0, dword ptr [rcx + 0x188] (8 bytes)
SITE_KILL_ROLL = 0x115fcf  # comiss xmm10, xmm0 (4B) + ja 0x11604f (2B) = 6 bytes

ORIG_TRY_HIT   = 0x1163a0
ORIG_HERO_HP   = 'movss xmm0, dword ptr [rcx + 0x188]'
ORIG_KILL_ROLL = 'comiss xmm10, xmm0\nja 0x11604f'


def install(pe, data):
    offset, body = compile_native('auto_battle')
    entry = AUTO_START + 448 + offset

    # 0. Fixed dispatch trampoline at AUTO_START (0x867000) so lord_capture.c can call auto_battle(...)
    w_dispatch = AUTO_START
    asm_dispatch = assemble(f'jmp {entry}', w_dispatch)

    # 1. Hook 0x115ef9 (call 0x1163a0): call original hit roll; if hit (al==1) and Bit 21 ON + SP + [r15]==0,
    #    give CKO Knights (347) & Sergeants (404) a 50% dodge roll via mode 1.
    #    Preserves r9 (troop_id), r10 (stack_idx), r11 (g_game); r15 points to current party_id.
    w_hit = AUTO_START + 16
    p_hit = assemble(f"""
        push r9
        push r10
        push r11
        sub rsp, 48
        call {ORIG_TRY_HIT}
    """, w_hit)
    asm_hit = p_hit + assemble(f"""
        lea r10, [rip - {w_hit + len(p_hit) + 7}]
        test al, al
        jz hit_done
        cmp dword ptr [r15], 0
        jne hit_done
        test byte ptr [r10 + {MASK_EXT}], 0x20
        jz hit_done
        cmp dword ptr [r10 + {NET_MODE}], 0
        jne hit_done
        mov ecx, 1
        mov edx, dword ptr [rsp + 64]
        xor r8d, r8d
        xor r9d, r9d
        mov qword ptr [rsp + 32], r10
        call {entry}
        xor al, 1
    hit_done:
        add rsp, 48
        pop r11
        pop r10
        pop r9
        ret
    """, w_hit + len(p_hit))

    # 2. Hook 0x115f2a (hero HP wipe): when Bit 21 ON + SP + [r15]==0, apply Ironflesh-scaled HP loss (mode 2).
    #    If hero is still fit (HP >= 15 -> al==0), skip casualty logging & dec esi (jump to 0x1160df).
    #    If hero is now KO (HP < 15 -> al==1), jump to 0x115f6c (normal wounded logging & dec esi).
    #    Displaced 8 bytes: movss xmm0, dword ptr [rcx + 0x188] -> resume at 0x115f32 when inactive.
    w_hero = AUTO_START + 128
    asm_hero = assemble(f"""
        lea rax, [rip - {w_hero + 7}]
        cmp dword ptr [r15], 0
        jne hero_orig
        test byte ptr [rax + {MASK_EXT}], 0x20
        jz hero_orig
        cmp dword ptr [rax + {NET_MODE}], 0
        jne hero_orig
        sub rsp, 48
        mov rdx, rcx
        mov ecx, 2
        xor r8d, r8d
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
        add rsp, 48
        test al, al
        jz 0x1160df
        jmp 0x115f6c
    hero_orig:
        movss xmm0, dword ptr [rcx + 0x188]
        jmp 0x115f32
    """, w_hero)

    # 3. Hook 0x115fcf (comiss xmm10, xmm0; ja 0x11604f): when Bit 21 ON + SP + [r15]==0, compute
    #    Surgery-adjusted kill threshold via mode 3 (returns float bits in eax), compare against xmm0.
    #    Preserves r8 (troop flags!), r10 (stack idx!), r11, xmm0!
    w_surg = AUTO_START + 256
    asm_surg = assemble(f"""
        lea rax, [rip - {w_surg + 7}]
        cmp dword ptr [r15], 0
        jne surg_orig
        test byte ptr [rax + {MASK_EXT}], 0x20
        jz surg_orig
        cmp dword ptr [rax + {NET_MODE}], 0
        jne surg_orig
        push r8
        push r10
        push r11
        sub rsp, 56
        movss dword ptr [rsp + 40], xmm0
        mov ecx, 3
        mov rdx, rdi
        xor r8d, r8d
        xor r9d, r9d
        mov qword ptr [rsp + 32], rax
        call {entry}
        movd xmm1, eax
        movss xmm0, dword ptr [rsp + 40]
        add rsp, 56
        pop r11
        pop r10
        pop r8
        comiss xmm1, xmm0
        ja 0x11604f
        jmp 0x115fd5
    surg_orig:
        comiss xmm10, xmm0
        ja 0x11604f
        jmp 0x115fd5
    """, w_surg)

    assert (len(asm_dispatch) <= 16 and len(asm_hit) <= 112
            and len(asm_hero) <= 128 and len(asm_surg) <= 192), (
        len(asm_dispatch), len(asm_hit), len(asm_hero), len(asm_surg)
    )

    # Patch Site 1: call 0x1163a0 -> call w_hit
    p1 = pe.get_offset_from_rva(SITE_TRY_HIT)
    if data[p1:p1 + 5] != assemble(f'call {ORIG_TRY_HIT}', SITE_TRY_HIT):
        raise RuntimeError('Auto-battle call site mismatch at 0x115ef9')
    data[p1:p1 + 5] = assemble(f'call {w_hit}', SITE_TRY_HIT)

    # Patch Site 2: movss xmm0, [rcx+0x188] (8 bytes) -> jmp w_hero + 3 nops
    p2 = pe.get_offset_from_rva(SITE_HERO_HP)
    orig2 = assemble(ORIG_HERO_HP, SITE_HERO_HP)
    if len(orig2) != 8 or data[p2:p2 + 8] != orig2:
        raise RuntimeError('Auto-battle hero HP site mismatch at 0x115f2a')
    data[p2:p2 + 8] = assemble(f'jmp {w_hero}', SITE_HERO_HP) + b'\x90\x90\x90'

    # Patch Site 3: comiss xmm10, xmm0; ja 0x11604f (6 bytes) -> jmp w_surg + nop
    p3 = pe.get_offset_from_rva(SITE_KILL_ROLL)
    orig3 = assemble(ORIG_KILL_ROLL, SITE_KILL_ROLL)
    if len(orig3) != 6 or data[p3:p3 + 6] != orig3:
        raise RuntimeError('Auto-battle surgery site mismatch at 0x115fcf')
    data[p3:p3 + 6] = assemble(f'jmp {w_surg}', SITE_KILL_ROLL) + b'\x90'

    header = (
        asm_dispatch.ljust(16, b'\x90')
        + asm_hit.ljust(112, b'\x90')
        + asm_hero.ljust(128, b'\x90')
        + asm_surg.ljust(192, b'\x90')
    )
    assert len(header) == 448
    block = header + body
    if len(block) > 4096:
        raise RuntimeError(f'Auto-battle native block too large: {len(block)}')
    return block.ljust(4096, b'\0')
