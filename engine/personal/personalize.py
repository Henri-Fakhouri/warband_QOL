from pathlib import Path
import sys
v=Path(sys.argv[1])
def change(name,edits):
 p=v/name
 t=(v.parent/'v4'/name).read_text()
 for old,new in edits:
  assert old in t,old
  t=t.replace(old,new)
 p.write_text(t)
change('build.py',[('QoL_v4','QoL_Personal')])
change('features/buttons.py',[("'Upgrade All',.111","'Upgrade All',.0345"),("('Capture All',.181,.026)]","('Capture All',.181,.026),('Cheat XP',.181,.026)]"),(' jmp 0x38fc80',' mov [rax+{STATE-RESET+32}],rdx\n jmp 0x38fc80')])
xp="""
 cmp byte ptr [rsp+0x48],4
 jne standard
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
 jmp finish
 standard:
"""
change('features/party.py',[(' movzx r15d,al\n jmp input',""" movzx r15d,al
 mov rcx,[rsi+0x68]
 mov edx,4
 call 0x859c00
 test al,al
 jz input
 mov r15d,4
 jmp input"""),(" cmp byte ptr [rsp+0x48],1\n jne incoming",xp+" cmp byte ptr [rsp+0x48],1\n jne incoming")])
tests="""
# Execute both native experience functions. Supply deterministic responses to
# game_get_upgrade_xp instead of loading campaign scripts in the emulator.
thresholds={1:210,2:417,8:10001}
def xp_script():
 assert reg(UC_X86_REG_EDX)==43
 put(base+0x6dcc00,thresholds[reg(UC_X86_REG_R8D)])
 return 1
stub(0x10d480,xp_script)
put(troops+9*0xa28+0x128,16)
put(troops+9*0xa28+0x138,3)
put(troops+9*0xa28+0x184,800)
roster=[row(0),row(1,93,x=8,w=5),row(2,3,x=1),row(8,2000),row(1,4,x=4),row(5,9),row(9),row(2,7,p=1)]
roster[2]=roster[2][:6]+(struct.unpack('<i',struct.pack('<f',22.5))[0],)
expected=roster.copy()
expected[1:4]=[row(1,93,x=93,w=5),row(2,3,x=3),row(8,2000,x=2000)]
click(4)
got=run(0,0,roster,S,parent=popup,money=0)
assert got==(expected,S,0),got
assert get(troops+9*0xa28+0x184)==800
assert run(0,0,roster,S,parent=popup)==(roster,S,1000)
click(4)
assert run(0,0,expected,S,parent=popup)==(expected,S,1000)
print('XP tests passed, including large and partially ready stacks, wounded, heroes, prisoners, top tier and repeat click')
"""
change('button_test.py', [('u.mem_read(state,32)','u.mem_read(state,40)'), *[(f'len(created)=={x}',f'len(created)=={x+1}') for x in (5,4,3,1)],('click(1)\na,b,g=go(0)',tests+'\nclick(1)\na,b,g=go(0)')])

