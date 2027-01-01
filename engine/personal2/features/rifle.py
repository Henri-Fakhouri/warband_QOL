"""Build and hook the Personal Hunting Rifle freestanding x64 handler into .qcode."""
from features.ctrl_sweep import compile_native, assemble

RIFLE_START = 0x860000
RIFLE_STATE = 0x85ae00

# Verified WSE2 x64 1.1.5.9 call sites & targets
SITE_TACTICAL_CONTROLS = 0x255f39
ORIG_TACTICAL_CONTROLS = 0x267c80

SITE_TACTICAL_OPEN_CLEAR = 0x252e9b
ORIG_WINDOW_CLEAR = 0x38fc80

SITE_SPAWN_MISSILE = 0x4f977
ORIG_SPAWN_MISSILE = 0x62490

SITE_UPDATE_RELOAD = 0x4ea1d
ORIG_UPDATE_RELOAD = 0x61e90

ORIG_USE_AMMO = 0x62d90
SITES_USE_AMMO = [
    0x4f997,  # Shot ammo use inside mbAgent::updateRangedAttackAction
    0x4fc8c,  # Reload completion ammo use inside mbAgent::updateRangedAttackAction
    0x4fe35,  # Secondary shot ammo use inside mbAgent::updateRangedAttackAction
]

ORIG_CALC_DAMAGE = 0x1780d0
SITES_CALC_DAMAGE = [
    0x174a20,  # Shield hit inside mbMission::checkAttackCollision
    0x17570e,  # Primary agent hit inside mbMission::checkAttackCollision
    0x176038,  # Secondary/rider hit inside mbMission::checkAttackCollision
]


def install(pe, data):
    offset, body = compile_native('rifle')
    entry = RIFLE_START + 544 + offset

    # 1. Tactical updateControls wrapper (RCX=win, XMM1=dt, XMM2=a2)
    w_tick = RIFLE_START
    asm_tick = assemble(f"""
        lea r10, [rip - {w_tick + 7}]
        sub rsp, 56
        mov rdx, rcx
        movd r8d, xmm1
        movd r9d, xmm2
        mov qword ptr [rsp + 32], r10
        mov qword ptr [rsp + 40], 0
        mov qword ptr [rsp + 48], 0
        xor ecx, ecx
        call {entry}
        add rsp, 56
        ret
    """, w_tick)

    # 2. Tactical open reset wrapper
    w_reset = RIFLE_START + 64
    asm_reset = assemble(f"""
        lea rax, [rip - {w_reset + 7}]
        mov qword ptr [rax + {RIFLE_STATE}], 0
        mov qword ptr [rax + {RIFLE_STATE + 8}], 0
        jmp {ORIG_WINDOW_CLEAR}
    """, w_reset)

    # 3. spawnMissile wrapper (RCX=agent) -> rifle(1, agent, base, 0, 0, 0, 0)
    w_spawn = RIFLE_START + 112
    asm_spawn = assemble(f"""
        lea r10, [rip - {w_spawn + 7}]
        sub rsp, 56
        mov rdx, rcx
        mov r8, r10
        xor r9d, r9d
        mov qword ptr [rsp + 32], 0
        mov qword ptr [rsp + 40], 0
        mov qword ptr [rsp + 48], 0
        mov ecx, 1
        call {entry}
        add rsp, 56
        ret
    """, w_spawn)

    # 4. calculateDamage wrapper (9-arg Win64 void)
    w_dmg = RIFLE_START + 192
    asm_dmg = assemble(f"""
        lea r10, [rip - {w_dmg + 7}]
        push rbx
        push rsi
        push rdi
        push r12
        push r13
        push r14
        sub rsp, 88
        mov r14, r10
        mov rbx, rcx
        mov rsi, r8
        mov rdi, r9
        mov r12d, dword ptr [rsp + 184]
        mov r13d, dword ptr [rsp + 192]
        mov rax, qword ptr [rsp + 176]
        mov qword ptr [rsp + 32], rax
        mov dword ptr [rsp + 40], r12d
        mov dword ptr [rsp + 48], r13d
        mov rax, qword ptr [rsp + 200]
        mov qword ptr [rsp + 56], rax
        movzx eax, byte ptr [rsp + 208]
        mov byte ptr [rsp + 64], al
        call {ORIG_CALC_DAMAGE}
        mov ecx, 2
        mov rdx, rbx
        mov r8, rsi
        mov r9, rdi
        mov dword ptr [rsp + 32], r12d
        mov dword ptr [rsp + 40], r13d
        mov qword ptr [rsp + 48], r14
        call {entry}
        add rsp, 88
        pop r14
        pop r13
        pop r12
        pop rdi
        pop rsi
        pop rbx
        ret
    """, w_dmg)

    # 5. updateReloadAction wrapper (RCX=agent, RDX=itemKind) -> rifle(3, agent, itemKind, base, 0, 0, 0)
    w_reload = RIFLE_START + 384
    asm_reload = assemble(f"""
        lea r10, [rip - {w_reload + 7}]
        sub rsp, 56
        mov r8, rdx
        mov rdx, rcx
        mov r9, r10
        mov qword ptr [rsp + 32], 0
        mov qword ptr [rsp + 40], 0
        mov qword ptr [rsp + 48], 0
        mov ecx, 3
        call {entry}
        add rsp, 56
        ret
    """, w_reload)

    # 6. useAmmo wrapper (RCX=agent, EDX=amount) -> rifle(4, agent, amount, base, 0, 0, 0)
    w_use_ammo = RIFLE_START + 464
    asm_use_ammo = assemble(f"""
        lea r10, [rip - {w_use_ammo + 7}]
        sub rsp, 56
        mov r8d, edx
        mov rdx, rcx
        mov r9, r10
        mov qword ptr [rsp + 32], 0
        mov qword ptr [rsp + 40], 0
        mov qword ptr [rsp + 48], 0
        mov ecx, 4
        call {entry}
        add rsp, 56
        ret
    """, w_use_ammo)

    assert (len(asm_tick) <= 64 and len(asm_reset) <= 48 and len(asm_spawn) <= 80
            and len(asm_dmg) <= 192 and len(asm_reload) <= 80 and len(asm_use_ammo) <= 80), (
        len(asm_tick), len(asm_reset), len(asm_spawn), len(asm_dmg), len(asm_reload), len(asm_use_ammo)
    )

    # Native getAmmoValues(agent, outItem, weaponSlot, remaining, capacity, ammoSlot).
    # Query only for ranged input and missile creation. -1 is the native no-slot sentinel.
    w_values = RIFLE_START + 544 + len(body)
    asm_values = assemble(f"""
        lea r10,[rip-{w_values+7}]
        push rcx
        push rdx
        push r8
        push r9
        sub rsp,56
        mov rdx,rcx
        mov r9,r10
        mov ecx,5
        call {entry}
        add rsp,56
        pop r9
        pop r8
        pop rdx
        pop rcx
        test eax,eax
        js 0x62060
        mov [rdx],eax
        mov dword ptr [rdx+4],0
        mov dword ptr [r9],120
        mov r10,[rsp+40]
        mov dword ptr [r10],120
        mov r10,[rsp+48]
        mov dword ptr [r10],-1
        mov rax,rdx
        ret
    """, w_values)
    sites = [
        (0x4ea12, 0x62060, w_values),
        (0x62cd7, 0x62060, w_values),
        (SITE_TACTICAL_CONTROLS, ORIG_TACTICAL_CONTROLS, w_tick),
        # Note: SITE_TACTICAL_OPEN_CLEAR (0x252e9b) is owned by spartan_kick.c which clears 0x85ac00..0x85afff
        (SITE_SPAWN_MISSILE, ORIG_SPAWN_MISSILE, w_spawn),
        (SITE_UPDATE_RELOAD, ORIG_UPDATE_RELOAD, w_reload),
    ] + [(s, ORIG_USE_AMMO, w_use_ammo) for s in SITES_USE_AMMO] + [(s, ORIG_CALC_DAMAGE, w_dmg) for s in SITES_CALC_DAMAGE]

    for site, orig, dest in sites:
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos + 5] != assemble(f'call {orig}', site):
            raise RuntimeError(f'Rifle hook site mismatch at {hex(site)}')
        data[pos:pos + 5] = assemble(f'call {dest}', site)

    # Patch mbItemKind::getRequirement musket case (RVA 0x141a67..0x141a76) directly so
    # out_attribute = 0 (ca_strength) and out_skill = -1 regardless of rgl_config.ini values.
    req_off = pe.get_offset_from_rva(0x141a67)
    orig_req = bytes.fromhex('8b0503e854004189018b05f6e75400418900c3')
    if bytes(data[req_off:req_off + len(orig_req)]) != orig_req:
        raise RuntimeError('Unexpected mbItemKind::getRequirement musket bytes at 0x141a67')
    new_req = bytes.fromhex('b80000000090418901b8ffffffff90418900c3')
    data[req_off:req_off + len(new_req)] = new_req

    header = (
        asm_tick.ljust(64, b'\x90')
        + asm_reset.ljust(48, b'\x90')
        + asm_spawn.ljust(80, b'\x90')
        + asm_dmg.ljust(192, b'\x90')
        + asm_reload.ljust(80, b'\x90')
        + asm_use_ammo.ljust(80, b'\x90')
    )
    assert len(header) == 544
    block = header + body + asm_values
    if len(block) > 6144:
        raise RuntimeError(f'Rifle native block too large: {len(block)}')
    return block.ljust(6144, b'\0')
