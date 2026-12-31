"""Character sheet of a single-player NPC hero only. Leave Warband's original reset snapshot intact."""
from features.buttons import asm,STATE,POLL

def install(pe,data,extra):
    start=0x85b000+len(extra)
    # The character sheet stores its reset snapshot after creating controls.
    reset=asm(f"""
        lea rax,[rip-{start+7}]
        mov qword ptr [rax+{STATE+40}],0
        jmp 0x82790
    """,start)
    addr=start+len(reset)
    # Heroes have individual stats even outside the party. Never edit shared troop types.
    # frameMove holds the character window in R13 and viewed troop in R15.
    code=asm(f"""
        push rbx
        sub rsp,32
        call 0x3941c0
        lea rbx,[rip-{addr+17}]
        test byte ptr [rbx+0x859f02],2
        jz finish
        cmp dword ptr [rbx+0x6dca10+0x4f68],0
        jne finish
        cmp byte ptr [rbx+0x76c1c0+0x59],0
        jne finish
        cmp dword ptr [r13+0x514],-1
        jne finish
        mov rax,[rbx+0x697e40]
        test rax,rax
        jz finish
        mov edx,[r13+0x14]
        cmp edx,[rax+0x42c]
        je finish
        cmp edx,[rax+0x13e78]
        jae finish
        imul rcx,rdx,0xa28
        cmp qword ptr [rax+0x13e70],0
        je finish
        add rcx,[rax+0x13e70]
        cmp rcx,r15
        jne finish
        test byte ptr [r15+0x128],16
        jz finish
        mov rcx,[r13+0x68]
        mov rax,[rbx+0x6c1aa8]
        cmp rax,[rbx+0x6c1aa0]
        jbe finish
        cmp [rax-8],rcx
        jne finish
        mov edx,5
        call {POLL}
        test al,al
        jz finish
        mov r8d,[r13+0x508]
        cmp r8d,42
        ja finish
        mov ecx,4
        attr:
        cmp dword ptr [r15+rcx*4+0x13c],63
        jge nextattr
        mov dword ptr [r15+rcx*4+0x13c],63
        nextattr:
        dec ecx
        jnz attr
        skill:
        dec r8d
        js weapons
        mov eax,[r13+r8*4+0x460]
        cmp eax,42
        jae skill
        imul edx,eax,224
        mov edx,[rbx+rdx+0x6d9928]
        cmp edx,15
        ja skill
        mov ecx,eax
        and ecx,1
        shl ecx,2
        shr eax,1
        lea rax,[r15+rax+0x150]
        movzx r9d,byte ptr [rax]
        shr r9d,cl
        and r9d,15
        sub edx,r9d
        jle skill
        shl edx,cl
        add [rax],dl
        jmp skill
        weapons:
        mov ecx,7
        prof:
        cmp dword ptr [r15+rcx*4+0x164],0x442ec000
        jge nextprof
        mov dword ptr [r15+rcx*4+0x164],0x442ec000
        nextprof:
        dec ecx
        jnz prof
        mov byte ptr [r13+0x798],1
        mov rcx,r13
        call 0x80950
        mov rcx,r13
        call 0x7f4a0
        mov rcx,r13
        call 0x7f840
        mov rcx,r13
        call 0x7f6d0
        finish:
        add rsp,32
        pop rbx
        ret
    """,addr)
    for site,orig,dest in [(0x7afb0+0x2eec,0x82790,start),(0x7e0f0+0xf7,0x3941c0,addr)]:
        pos=pe.get_offset_from_rva(site)
        if data[pos:pos+5]!=asm(f'call {orig}',site):raise ValueError('Character window mismatch')
        data[pos:pos+5]=asm(f'call {dest}',site)
    return extra+reset+code
