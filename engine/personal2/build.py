"""Build from the exact stock WSE2 x64 1.1.5.9 image only. Run from game folder."""
from pathlib import Path
import sys,struct,hashlib,shutil
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'tools'))
import pefile,keystone
stock=Path('mb_warband_wse2_x64.exe')
target=Path('mb_warband_wse2_x64_QoL_Custom.exe')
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
from features.loot_all import assemble_source
asm=assemble_source(entry,grid)
code=bytes(keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_64).asm(asm,entry)[0])
def build():
 data=bytearray(original)
 from features.party import assemble
 payload=code.ljust(1536,b'\x90')+assemble(pe,data,entry+1536)
 from features.buttons import install
 require(len(code)<=1536)
 payload=install(pe,data,entry,payload)
 from features.ctrl_sweep import install as sweep
 extra=sweep(pe,data)
 require(len(extra)<=4096)
 extra=extra.ljust((len(extra)+511)&~511,b'\0')
 h=pe.sections[-1].get_file_offset()+40
 require(h+120<=pe.OPTIONAL_HEADER.SizeOfHeaders and not any(data[h:h+120]))
 require(len(data)%512==0 and len(payload)<4096)
 size=(len(payload)+511)&~511
 struct.pack_into('<8sIIIIIIHHI',data,h,b'.qol',len(payload),entry,size,len(data),0,0,0,0,0x60000020)
 struct.pack_into('<H',data,pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),len(pe.sections)+3)
 struct.pack_into('<8sIIIIIIHHI',data,h+40,b'.qstate',512,entry+4096,0,0,0,0,0,0,0xc0000080)
 struct.pack_into('<8sIIIIIIHHI',data,h+80,b'.sweep',len(extra),entry+8192,len(extra),len(data)+size,0,0,0,0,0x60000020)
 for field,amount in [('SizeOfUninitializedData',512),('SizeOfImage',12288),('SizeOfCode',size+len(extra))]:
  struct.pack_into('<I',data,pe.OPTIONAL_HEADER.get_field_absolute_offset(field),getattr(pe.OPTIONAL_HEADER,field)+amount)
 off=pe.get_offset_from_rva(hook)
 data[off:off+5]=call(entry)
 data.extend(payload.ljust(size,b'\0'))
 data.extend(extra)
 check=pefile.PE(data=bytes(data),fast_load=True)
 struct.pack_into('<I',data,check.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'),check.generate_checksum())
 return bytes(data)
if __name__=='__main__':
 result=build()
 (root/target.name).write_bytes(result)
 print('Built',hex(entry),len(result),hashlib.sha256(result).hexdigest())


