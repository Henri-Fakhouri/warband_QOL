def assemble_source(entry,grid):
    # Exact native menu ID, including NUL. No module-specific numeric indices.
    def allowed(names):
     blocks=[]
     for index,name in enumerate(names):
      checks=[]
      for i,v in enumerate(name.encode()+b'\0'):
       checks.extend([f'cmp byte ptr [rdx+{i}], {v}',f'jne next{index}'])
      blocks.extend(checks+['jmp approved',f'next{index}:'])
     return '\n'.join(blocks)
    menus=['menu_total_victory','menu_manage_loot_pool','total_victory','manage_loot_pool']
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
    {allowed(menus)}
    jmp done
    approved:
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
    cmp byte ptr [rdx+0],116
    jne done
    cmp byte ptr [rdx+1],114
    jne done
    cmp byte ptr [rdx+2],112
    jne done
    cmp byte ptr [rdx+3],95
    jne done
    cmp byte ptr [rdx+4],116
    jne done
    cmp byte ptr [rdx+5],101
    jne done
    cmp byte ptr [rdx+6],109
    jne done
    cmp byte ptr [rdx+7],112
    jne done
    cmp byte ptr [rdx+8],95
    jne done
    cmp byte ptr [rdx+9],116
    jne done
    cmp byte ptr [rdx+10],114
    jne done
    cmp byte ptr [rdx+11],111
    jne done
    cmp byte ptr [rdx+12],111
    jne done
    cmp byte ptr [rdx+13],112
    jne done
    cmp byte ptr [rdx+14],0
    jne done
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
    '''
    return asm
