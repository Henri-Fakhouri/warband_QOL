"""Native Warband popup buttons, stock 1.174 WSE2 x64 1159.
RGL owns all widgets. The non-owning references live in a separate RW section.
"""
import struct,keystone
POLL=0x859c00
RESET=0x859d40
LABELS=0x859dc0
STATE=0x85a000
buttons=[('Loot All',.363,.030),('Upgrade All',.0345,.026),
         ('Recruit All',.0345,.026),('Capture All',.181,.026),('Cheat XP',.181,.026),
         ('Max Stats',.43,.011),
         # Almerra Castle mode 6: the free footer ends before Reset at x=.365.
         ('Give Troops',.190,.047),('Give Prisoners',.190,.004),
         ('Take Troops',.0345,.047),('Take Prisoners',.0345,.004)]
def asm(src,rva):
 return bytes(keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_64).asm(src,rva)[0])
def install(pe,data,entry,payload):
 assert entry+4096==STATE and len(payload)<=POLL-entry
 # Both window opens call the native clear function before creating controls.
 for at in (0x1363ad,0x1a1c5a):
  offset=pe.get_offset_from_rva(at)
  assert data[offset:offset+5]==asm('call 0x38fc80',at)
  data[offset:offset+5]=asm(f'call {RESET}',at)
 reset=asm(f"""
 lea rax,[rip-7]
 xor edx,edx
 mov [rax+{STATE-RESET}],rdx
 mov [rax+{STATE-RESET+8}],rdx
 mov [rax+{STATE-RESET+16}],rdx
 mov [rax+{STATE-RESET+24}],rdx
 mov [rax+{STATE-RESET+32}],rdx
 mov [rax+{STATE-RESET+0x140}],rdx
 mov [rax+{STATE-RESET+0x148}],rdx
 mov [rax+{STATE-RESET+0x150}],rdx
 mov [rax+{STATE-RESET+0x158}],rdx
 mov [rax+{STATE-RESET+0x160}],rdx
 mov [rax+{STATE-RESET+64}],rdx
 mov [rax+{STATE-RESET+256}],rdx
 jmp 0x38fc80
 """,RESET)
 # RCX=popup, EDX=button index, RBX=module base. Build one short inline
 # rglString. Native short-button constructor registers the child in its popup.
 poll=asm(f"""
 test byte ptr [rbx+0x859f00],64
 jz idle
 cmp edx,5
 jb regular
 je companion
 test byte ptr [rbx+0x859f05],1
 jz idle
 jmp enabled
 companion:
 test byte ptr [rbx+0x859f02],2
 jz idle
 jmp enabled
 regular:
 bt dword ptr [rbx+0x859f00],edx
 jnc idle
 enabled:
 test rcx,rcx
 jz idle
 lea r10,[rbx+rdx*8+{STATE}]
 cmp edx,6
 jb lookup
 add r10,0x110
 lookup:
 mov rax,[r10]
 test rax,rax
 jnz check
 sub rsp,0x98
 mov [rsp+0x78],r10
 mov [rsp+0x80],rcx
 shl edx,5
 lea rdx,[rbx+rdx+{LABELS}]
 mov [rsp+0x88],rdx
 lea rcx,[rsp+0x30]
 call 0x371f70
 mov rax,[rsp+0x88]
 movss xmm2,[rax+16]
 movss xmm3,[rax+20]
 mov eax,[rax+24]
 mov [rsp+0x20],eax
 mov rcx,[rsp+0x80]
 lea rdx,[rsp+0x30]
 call 0x388920
 mov r10,[rsp+0x78]
 mov [r10],rax
 add rsp,0x98
 idle:
 xor eax,eax
 ret
 check:
 mov rcx,rax
 mov rax,[rcx]
 mov edx,0x10000
 jmp qword ptr [rax+0xb8]
 """,POLL)
 assert len(poll)<RESET-POLL and len(reset)<LABELS-RESET
 blob=payload.ljust(POLL-entry,b'\x90')+poll
 blob=blob.ljust(RESET-entry,b'\x90')+reset
 blob=blob.ljust(LABELS-entry,b'\0')
 for name,x,y in buttons:
  assert len(name)<16
  blob+=struct.pack('<16sfff4x',name.encode(),x,y,.04)
 # Bits 0..4 follow buttons, 5 sweep, 6 buttons, 7 keyboard, 8..15 high byte, +4 rifle reload key (DIK_T=20), +5/+6 bits 16..23 and history.
 assert len(blob)<=0xf00
 return blob.ljust(0xf00,b'\0')+b'\xff\0\xff\0\x14\xff\0'

