"""Build from the exact stock WSE2 x64 1.1.5.9 image only. Run from game folder."""
from pathlib import Path
import sys,struct,hashlib,shutil
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'tools'))
import pefile,keystone
stock=Path('mb_warband_wse2_x64.exe')
target=Path('mb_warband_wse2_x64_QoL.exe')
digest='4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49'
def require(ok):
 if not ok: raise RuntimeError('Unexpected build or layout, aborting')
original=stock.read_bytes()
require(hashlib.sha256(original).hexdigest()==digest)
pe=pefile.PE(data=original,fast_load=True)
hook=0x137d10+0x3b6
grid=0x13d6a0
entry=pe.OPTIONAL_HEADER.SizeOfImage
def call(addr): return b'\xe8'+struct.pack('<i',addr-hook-5)
require(pe.get_data(hook,5)==call(grid))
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
cmp dword ptr [rbp+0xea0],0
jne done
cmp dword ptr [rbp+0xe90],0
jne done
cmp qword ptr [rbp+0xeb8],-1
jne done
lea rcx,[rbx+0x6dbd10]
cmp qword ptr [rcx+0x398],0
jne done
cmp qword ptr [rcx+0x798],0
jne done
mov edx,0x42
call 0x306f70
test al,al
jz done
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
cmp esi,[r10+0x430]
jne done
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
code=bytes(keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_64).asm(asm,entry)[0])
def build():
 data=bytearray(original)
 h=pe.sections[-1].get_file_offset()+40
 require(h+40<=pe.OPTIONAL_HEADER.SizeOfHeaders and not any(data[h:h+40]))
 require(len(data)%512==0 and len(code)<4096)
 size=(len(code)+511)&~511
 struct.pack_into('<8sIIIIIIHHI',data,h,b'.qol',len(code),entry,size,len(data),0,0,0,0,0x60000020)
 struct.pack_into('<H',data,pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),len(pe.sections)+1)
 for field,amount in [('SizeOfImage',4096),('SizeOfCode',size)]:
  struct.pack_into('<I',data,pe.OPTIONAL_HEADER.get_field_absolute_offset(field),getattr(pe.OPTIONAL_HEADER,field)+amount)
 off=pe.get_offset_from_rva(hook)
 data[off:off+5]=call(entry)
 data.extend(code.ljust(size,b'\0'))
 check=pefile.PE(data=bytes(data),fast_load=True)
 struct.pack_into('<I',data,check.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'),check.generate_checksum())
 return bytes(data)
if __name__=='__main__':
 result=build()
 (root/target.name).write_bytes(result)
 print('Built',hex(entry),len(code),hashlib.sha256(result).hexdigest())

