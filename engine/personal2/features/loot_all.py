def assemble_source(entry,grid):
    # Map the loot menu (including Pendor's queued return menu) to its
    # expected source class. Each entry is [kind,length,bytes including NUL].
    menus={1:['total_victory','manage_loot_pool','cattle_herd_kill',
              'cattle_herd_kill_end','village_loot_complete','close','bandit_lair'],
           2:['village_infestation_removed','village_take_food',
              'train_peasants_against_bandits_success','village','auto_return_to_map'],
           3:['noldor_castle_victory']}
    def table(groups):
        raw=bytearray()
        for kind,names in groups.items():
            for n in names:
                b=n.encode()+bytes(1)
                raw.extend(bytes([kind,len(b)])+b)
        raw.append(0)
        return '.byte '+','.join(map(str,raw))
    menu_table=table(menus)
    sources=table({1:['trp_temp_troop'],3:['trp_elacrai_loot']})
    # Win64 ABI. Save nonvolatile registers and reserve shadow space.
    # rbx=image base, rbp=window, rsi/rdi=loot/player, r12/r13=capacities,
    # r14/r15=source/destination indices. The original grid handler runs last.
    asm=f'''
    lea rax,[rip - {entry+7}]
    push rbx
    push rbp
    push rsi
    push rdi
    push r12
    push r13
    push r14
    push r15
    sub rsp,40
    mov rbx,rax
    mov rbp,rcx
    test byte ptr [rbx+0x859f00],1
    jz done
    cmp dword ptr [rbp+8],1
    jne done
    cmp dword ptr [rbp+0xcd8],2
    jne done
    mov r10,[rbx+0x697e40]
    test r10,r10
    jz done
    mov eax,[r10+0x13fd4]
    cmp eax,[rbx+0x697e84]
    jae done
    imul rax,rax,0x150
    mov rdx,[rbx+0x697ed8]
    test rdx,rdx
    jz done
    mov rdx,[rdx+rax+0x50]
    test rdx,rdx
    jz done
    cmp dword ptr [rdx],0x756e656d
    jne lookup
    cmp byte ptr [rdx+4],95
    jne lookup
    add rdx,5
    lookup:
    lea r11,[rip+menu_names]
    lookup_loop:
    movzx r12d,byte ptr [r11]
    test r12d,r12d
    jz done
    movzx ecx,byte ptr [r11+1]
    lea rsi,[r11+2]
    lea r11,[rsi+rcx]
    mov rdi,rdx
    repe cmpsb
    jne lookup_loop
    mov esi,[rbp+0x14]
    test esi,esi
    jz done
    mov edi,[r10+0x42c]
    cmp esi,edi
    je done
    cmp esi,[r10+0x13e78]
    jae done
    cmp edi,[r10+0x13e78]
    jae done
    mov rax,[r10+0x13e70]
    test rax,rax
    jz done
    imul rsi,rsi,0xa28
    imul rdi,rdi,0xa28
    add rsi,rax
    add rdi,rax
    mov rdx,[rsi+0xe8]
    test rdx,rdx
    jz done
    cmp r12d,2
    je elder
    lea r11,[rip+source_names]
    source_loop:
    movzx eax,byte ptr [r11]
    test eax,eax
    jz done
    movzx ecx,byte ptr [r11+1]
    add r11,2
    cmp eax,r12d
    je compare_source
    add r11,rcx
    jmp source_loop
    compare_source:
    mov al,[rdx]
    cmp al,[r11]
    jne done
    inc rdx
    inc r11
    dec ecx
    jnz compare_source
    jmp eligible
    elder:
    cmp dword ptr [rdx],0x5f707274
    jne done
    movabs rax,0x5f6567616c6c6976
    cmp [rdx+4],rax
    jne done
    add rdx,12
    xor eax,eax
    digit:
    movzx ecx,byte ptr [rdx]
    sub ecx,48
    cmp ecx,9
    ja suffix
    imul eax,eax,10
    add eax,ecx
    test eax,eax
    jz done
    cmp eax,90
    ja done
    inc rdx
    jmp digit
    suffix:
    test eax,eax
    jz done
    cmp dword ptr [rdx],0x646c655f
    jne done
    cmp word ptr [rdx+4],0x7265
    jne done
    cmp byte ptr [rdx+6],0
    jne done
    eligible:
    mov rcx,[rbp+0xce0]
    xor edx,edx
    call 0x859c00
    cmp dword ptr [rbp+0xea0],0
    jne done
    cmp dword ptr [rbp+0xe90],0
    jne done
    cmp qword ptr [rbp+0xeb8],-1
    jne done
    test al,al
    jnz activate
    test byte ptr [rbx+0x859f00],128
    jz done
    lea rcx,[rbx+0x6dbd10]
    cmp qword ptr [rcx+0x398],0
    jne done
    cmp qword ptr [rcx+0x798],0
    jne done
    mov edx,0x42
    call 0x306f70
    test al,al
    jz done
    activate:
    mov rcx,rsi
    call 0x28c620
    cmp eax,96
    ja done
    mov r12d,eax
    mov rcx,rdi
    call 0x28c620
    cmp eax,96
    ja done
    mov r13d,eax
    xor r14d,r14d
    xor r15d,r15d
    scan:
    cmp r14d,r12d
    jae done
    mov eax,[rsi+r14*8+0x1a0]
    cmp eax,[rbx+0x697e74]
    jae skip
    find:
    cmp r15d,r13d
    jae done
    cmp dword ptr [rdi+r15*8+0x1a0],-1
    je take
    inc r15d
    jmp find
    take:
    mov rcx,rbp
    lea rdx,[rsi+r14*8+0x1a0]
    mov r8d,1
    mov r9d,r14d
    call 0x13e210
    cmp dword ptr [rbp+0xea0],1
    jne done
    mov rcx,rbp
    lea rdx,[rdi+r15*8+0x1a0]
    cmp dword ptr [rdx],-1
    jne done
    xor r8d,r8d
    mov r9d,r15d
    call 0x13e210
    cmp dword ptr [rbp+0xea0],0
    jne done
    inc r15d
    skip:
    inc r14d
    jmp scan
    done:
    mov rcx,rbp
    test byte ptr [rbx+0x859f00],32
    jz check_sort
    mov rdx,rbx
    call 0x85b000
    check_sort:
    test byte ptr [rbx+0x859f05],128
    jz vanilla_grid
    mov rcx,rbp
    mov rdx,rbx
    call 0x868600
    vanilla_grid:
    mov rcx,rbp
    add rsp,40
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbp
    pop rbx
    jmp {grid}
    menu_names:
    {menu_table}
    source_names:
    {sources}
    '''
    return asm
