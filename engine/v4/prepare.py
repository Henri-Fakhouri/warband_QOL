from pathlib import Path
import sys
v=Path(sys.argv[1])
def edit(name,fn):
 p=v/name
 t=(v.parent/'v3'/name).read_text()
 p.write_text(fn(t))
def build(t):
 return t.replace('QoL_v3','QoL_v4').replace(' h=pe.sections',' from features.buttons import install\n require(len(code)<=1536)\n payload=install(pe,data,entry,payload)\n h=pe.sections').replace('h+40','h+80').replace('len(pe.sections)+1','len(pe.sections)+2').replace(" for field,amount in [('SizeOfImage',4096)", """ struct.pack_into('<8sIIIIIIHHI',data,h+40,b'.qstate',512,entry+4096,0,0,0,0,0,0,0xc0000080)
 for field,amount in [('SizeOfUninitializedData',512),('SizeOfImage',8192)""")
def loot(t):
 i=t.index('    cmp dword ptr [rbp+0xea0]')
 j=t.index('    mov r10,[rbx+0x697e40]')
 guard=t[i:j].replace('    lea rcx,[rbx+0x6dbd10]',"""    test al,al
    jnz activate
    lea rcx,[rbx+0x6dbd10]""")
 t=t[:i]+t[j:]
 return t.replace('    mov rcx,rsi\n    call 0x28c620',"""    mov rcx,[rbp+0xce0]
    xor edx,edx
    call 0x859c00
"""+guard+"""    activate:
    mov rcx,rsi
    call 0x28c620""",1)
def party(t):
 start=t.index(' lea rcx,[rbx+0x6dbd10]')
 end=t.index(' mov eax,[rcx+0x8c]')
 keyboard=t[start:end]
 t=t[:start]+""" xor r15d,r15d
 cmp dword ptr [rsi+8],0
 jne check_battle
 cmp dword ptr [rsi+0x61c8],1
 jne normal
 mov rcx,[rsi+0x68]
 mov edx,1
 call 0x859c00
 movzx r15d,al
 jmp input
 check_battle:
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
"""+t[end:]
 return t.replace(' jnz normal\n cmp dword ptr [rsi+8],0',""" jnz normal
 test r15d,r15d
 jz keys
 mov byte ptr [rsp+0x48],r15b
 jmp begin
 keys:
"""+keyboard+' cmp dword ptr [rsi+8],0',1)
edit('build.py',build)
edit('features/loot_all.py',loot)
edit('features/party.py',party)

