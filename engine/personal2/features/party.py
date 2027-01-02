"""WSE2 x64 1159 mbPartyWindow::frameMove. Use native single-button paths.
The 8-byte scratch slot rsp+48 is unused between +2e1 and +cff. No persistent
state survives the frame. The function's own stack alignment is unchanged.
"""
import struct,keystone
frame=0x1a3b20
def party(reg,fail='finish'):
 return f"""
 mov rcx,r12
 mov edx,{reg}
 call 0x10dcb0
 test al,al
 jz {fail}
 lea rcx,[r12+0x4f8]
 mov edx,{reg}
 call 0x86160
 test eax,eax
 js {fail}
 mov edx,eax
 shr edx,4
 and eax,15
 imul rdi,rax,0x5810
 mov rcx,[r12+0x13dd0]
 add rdi,[rcx+rdx*8]
 """
def source(entry):
 # Mode 6..9 is exchange: bit 1 selects source and bit 0 selects prisoners after subtracting 6.
 # Mode 5 is F7. It runs mode 4 (XP) once, then becomes mode 1
 # before re-entering the promotion loop so new tiers never get fresh XP.
 # Keys use rglInputManager::keyClicked; avoid native Ctrl/Shift batch overrides.
 return f"""
 mov qword ptr [rsp+0x48],0
 lea rbx,[rip + table]
 sub rbx,{entry}
 xor r15d,r15d
 cmp dword ptr [rsi+8],0
 jne check_battle
 cmp dword ptr [rsi+0x61c8],1
 jne normal
 mov rcx,[rsi+0x68]
 mov edx,1
 call 0x859c00
 movzx r15d,al
 mov rcx,[rsi+0x68]
 mov edx,4
 call 0x859c00
 test al,al
 jz input
 mov r15d,4
 jmp input
 check_battle:
 cmp dword ptr [rsi+8],1
 je two_way
 cmp dword ptr [rsi+8],6
 jne battle_results
 two_way:
 cmp dword ptr [rsi+0x61c8],2
 jne normal
 cmp dword ptr [rbx+0x6dca10+0x4f68],0
 jne normal
 cmp byte ptr [rbx+0x76c219],0
 jne normal
 test byte ptr [rbx+0x859f05],1
 jz normal
 mov r13d,6
 exchange_buttons:
 mov rcx,[rsi+0x68]
 mov edx,r13d
 call 0x859c00
 test al,al
 cmovnz r15d,r13d
 inc r13d
 cmp r13d,10
 jb exchange_buttons
 jmp input
 battle_results:
 cmp dword ptr [rsi+8],4
 jne normal
 cmp dword ptr [rsi+0x61c8],2
 jne normal
 mov rcx,[rsi+0x68]
 mov edx,2
 call 0x859c00
 movzx r15d,al
 add r15d,r15d
 mov rcx,[rsi+0x68]
 mov edx,3
 call 0x859c00
 test al,al
 jz input
 mov r15d,3
 input:
 lea rcx,[rbx+0x6dbd10]
 mov eax,[rcx+0x8c]
 or eax,[rcx+0x28c]
 or eax,[rcx+0xc0]
 or eax,[rcx+0xf0]
 jnz normal
 test r15d,r15d
 jz keys
 mov byte ptr [rsp+0x48],r15b
 jmp begin
 keys:
 test byte ptr [rbx+0x859f00],128
 jz normal
 lea rcx,[rbx+0x6dbd10]
 cmp qword ptr [rcx+0x398],0
 jne normal
 cmp qword ptr [rcx+0x798],0
 jne normal
 cmp dword ptr [rsi+8],0
 jne battle
 cmp dword ptr [rsi+0x61c8],1
 jne normal
 movzx eax,byte ptr [rbx+0x859f00]
 and eax,0x12
 cmp eax,0x12
 jne sell_key
 mov edx,65
 call 0x306f70
 test al,al
 jz sell_key
 mov byte ptr [rsp+0x48],5
 jmp begin
 sell_key:
 cmp dword ptr [rbx+0x6dca10+0x4f68],0
 jne normal
 cmp byte ptr [rbx+0x76c219],0
 jne normal
 test byte ptr [rbx+0x859f02],64
 jz normal
 lea rcx,[rbx+0x6dbd10]
 mov edx,66
 call 0x306f70
 test al,al
 jz normal
 mov byte ptr [rsp+0x48],10
 jmp begin
 battle:
 cmp dword ptr [rsi+8],4
 jne normal
 cmp dword ptr [rsi+0x61c8],2
 jne normal
 test byte ptr [rbx+0x859f00],4
 jz prisoners
 mov edx,67
 call 0x306f70
 test al,al
 jz prisoners
 mov byte ptr [rsp+0x48],2
 jmp begin
 prisoners:
 lea rcx,[rbx+0x6dbd10]
 test byte ptr [rbx+0x859f00],8
 jz normal
 mov edx,68
 call 0x306f70
 test al,al
 jz normal
 mov byte ptr [rsp+0x48],3
 begin:
 mov dword ptr [rsp+0x4c],8192
 restart:
 dec dword ptr [rsp+0x4c]
 js finish
 mov r12,[rbx+0x697e40]
 test r12,r12
 jz finish
 {party('dword ptr [r12+0x418]')}

 cmp byte ptr [rsp+0x48],10
 je sell_prisoners
 cmp byte ptr [rsp+0x48],6
 jae exchange
 cmp byte ptr [rsp+0x48],4
 jb standard
 cmp dword ptr [rsi+8],0
 jne finish
 xor r13d,r13d
 xp_loop:
 cmp r13d,[rdi+0x178]
 jae xp_refresh
 imul r14,r13,28
 add r14,[rdi+0x160]
 test byte ptr [r14+8],1
 jnz xp_next
 mov edx,[r14+4]
 cmp edx,[r12+0x13e78]
 jae xp_next
 cmp edx,[r12+0x42c]
 je xp_next
 imul rax,rdx,0xa28
 add rax,[r12+0x13e70]
 test byte ptr [rax+0x128],16
 jnz xp_next
 cmp dword ptr [rax+0x138],0
 jle xp_next
 mov r15d,[r14+0x14]
 test r15d,r15d
 js xp_next
 cmp r15d,[r14]
 jge xp_next
 mov rcx,r12
 call 0x111a90
 test eax,eax
 jle xp_next
 mov r8d,[r14]
 sub r8d,r15d
 imul r8,rax
 mov eax,0x1000000
 cmp r8,rax
 cmova r8,rax
 mov rcx,rdi
 mov edx,r13d
 call 0x1fa200
 cmp [r14+0x14],r15d
 jg xp_loop
 xp_next:
 inc r13d
 jmp xp_loop
 xp_refresh:
 mov rcx,rsi
 xor edx,edx
 call 0x1a65a0
 cmp byte ptr [rsp+0x48],5
 jne finish
 mov byte ptr [rsp+0x48],1
 jmp reload
 sell_prisoners:
 sub rsp,0x30
 mov [rsp+0x20],rbx
 mov ecx,4
 mov rdx,r12
 mov r8,rdi
 xor r9d,r9d
 call 0x869000
 add rsp,0x30
 test rax,rax
 jnz xp_refresh
 jmp finish
 standard:
 cmp byte ptr [rsp+0x48],1
 jne incoming
 cmp dword ptr [rsi+8],0
 jne finish
 xor r13d,r13d
 jmp scan
 exchange:
 cmp dword ptr [rsi+8],1
 je two_way_restart
 cmp dword ptr [rsi+8],6
 jne finish
 two_way_restart:
 cmp dword ptr [rsi+0x61c8],2
 jne finish
 movzx r13d,byte ptr [rsp+0x48]
 sub r13d,6
 cmp r13d,2
 jae take
 mov edx,[rsi+0x10]
 cmp edx,[r12+0x418]
 je finish
 mov rcx,r12
 call 0x10dcb0
 test al,al
 jz finish
 jmp scan
 incoming:
 movzx r13d,byte ptr [rsp+0x48]
 cmp dword ptr [rsi+8],4
 jne finish
 take:
 mov eax,[rsi+0x10]
 cmp eax,[r12+0x418]
 je finish
 mov rcx,rdi
 cmp r13d,3
 je prisoner_cap
 call 0x1f8d70
 mov r15d,eax
 mov rcx,rdi
 call 0x1f8d10
 jmp capacity
 prisoner_cap:
 call 0x1f8df0
 mov r15d,eax
 mov rcx,rdi
 call 0x1f8d40
 capacity:
 cmp eax,r15d
 jge finish
 {party('dword ptr [rsi+0x10]')}
 scan:
 movzx r15d,word ptr [rsp+0x4a]
 cmp r15d,512
 jae finish
 mov eax,r13d
 shl eax,9
 add eax,r15d
 mov edx,[rsi+rax*4+0x41c8]
 cmp edx,-1
 je finish
 cmp edx,[rdi+0x178]
 jae finish
 cmp qword ptr [rsi+rax*8+0x1b8],0
 je finish
 imul rdx,rdx,28
 add rdx,[rdi+0x160]
 cmp dword ptr [rdx],0
 jle advance
 mov eax,[rdx+8]
 xor eax,r13d
 test al,1
 jnz advance
 mov eax,[rdx+4]
 cmp eax,[r12+0x13e78]
 jae advance
 cmp eax,[r12+0x42c]
 je advance
 imul rax,rax,0xa28
 add rax,[r12+0x13e70]
 test byte ptr [rax+0x128],16
 jnz advance
 cmp byte ptr [rsp+0x48],6
 jb classify
 test dword ptr [rax+0x128],0x10000000
 jnz advance
 classify:
 cmp byte ptr [rsp+0x48],1
 jne select_row
 cmp dword ptr [rdx+0x14],0
 jle advance
 cmp dword ptr [rax+0x138],0
 jle advance
 select_row:
 mov rcx,rsi
 mov edx,r13d
 shr edx,1
 mov r8d,r13d
 and r8d,1
 mov r9d,r15d
 call 0x1abdc0
 mov rcx,rsi
 call 0x1a9270
 cmp [rsi+0x61d8],r15d
 jne finish
 cmp byte ptr [rsp+0x48],1
 je upgrade
 mov rax,[rsi+0xd0]
 test byte ptr [rax+0x174],3
 jnz advance
 cmp byte ptr [rsi+0xe1f4],0
 jne advance
 mov r14d,1
 jmp {frame+0x2fe}
 upgrade:
 mov rax,[rsi+0xb8]
 mov rcx,[rsi+0xc0]
 test byte ptr [rax+0x174],3
 setz r15b
 test byte ptr [rcx+0x174],3
 setz r11b
 test r15b,r15b
 jnz first_ok
 test r11b,r11b
 jz advance
 jmp choose
 first_ok:
 test r11b,r11b
 jz choose
 rdtsc
 xor eax,edx
 imul eax,eax,0x343fd
 shr eax,16
 and eax,1
 mov r15d,eax
 choose:
 movzx r15d,r15b
 mov eax,r15d
 xor eax,1
 mov byte ptr [rbp+0x120],al
 inc word ptr [rsp+0x4a]
 jmp {frame+0x72e}
 advance:
 inc word ptr [rsp+0x4a]
 jmp scan
 normal:
 mov rcx,[rsi+0xd0]
 jmp {frame+0x2e8}
 after_transfer:
 cmp byte ptr [rsp+0x48],0
 je vanilla_upgrade
 mov word ptr [rsp+0x4a],0
 jmp reload
 vanilla_upgrade:
 mov rcx,[rsi+0xb8]
 jmp {frame+0x6f3}
 promoted:
 call 0x1a9270
 mov word ptr [rsp+0x4a],0
 jmp {frame+0xbc5}
 after_upgrade:
 cmp byte ptr [rsp+0x48],0
 je resume
 reload:
 lea rbx,[rip+table]
 sub rbx,{entry}
 jmp restart
 finish:
 mov rcx,rsi
 mov edx,-1
 mov r8d,edx
 mov r9d,edx
 call 0x1abdc0
 mov rcx,rsi
 call 0x1a9270
 mov r14d,1
 resume:
 mov rcx,[rsi+0xd8]
 jmp {frame+0xd06}
 """
def assemble(pe,data,entry):
 # Fixed-size entry table. Derive RIP anchor from assembler labels.
 ks=keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_64)
 src='table:\njmp start\njmp after_transfer\njmp promoted\njmp after_upgrade\nstart:\n'+source(entry)
 import capstone
 code=bytes(ks.asm(src,entry)[0])
 jumps=list(capstone.Cs(3,8).disasm(code,entry,count=4))
 anchors=[i for i in capstone.Cs(3,8).disasm(code,entry) if i.mnemonic=='lea' and 'rbx, [rip' in i.op_str]
 assert len(anchors)==2 and all(i.address+7+struct.unpack('<i',i.bytes[-4:])[0]==entry for i in anchors)
 for off,orig,j in zip([0x2e1,0x6ec,0xbc0,0xcff],['488b8ed0000000','488b8eb8000000','e88b4b0000','488b8ed8000000'],jumps):
  at=pe.get_offset_from_rva(frame+off)
  old=bytes.fromhex(orig)
  assert data[at:at+len(old)]==old and j.mnemonic=='jmp'
  data[at:at+len(old)]=b'\xe9'+struct.pack('<i',j.address-frame-off-5)+b'\x90'*(len(old)-5)
 return code
