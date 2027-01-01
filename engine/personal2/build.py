"""Build from the exact stock WSE2 x64 1.1.5.9 image only. Run from game folder."""
from pathlib import Path
import sys,struct,hashlib,shutil
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'tools'))
import pefile,keystone
stock=Path('mb_warband_wse2_x64.exe')
target=Path('mb_warband_wse2_x64_QoL_Tracker.exe')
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
 payload=code.ljust(1152,b'\x90')+assemble(pe,data,entry+1152)
 from features.buttons import install
 require(len(code)<=1152)
 payload=install(pe,data,entry,payload)
 from features.ctrl_sweep import install as sweep
 extra=sweep(pe,data)
 from features.companion import install as companion
 extra=companion(pe,data,extra)
 from features.templar import install as protect
 extra+=protect(pe,data,entry+8192+len(extra))
 require(len(extra)<=4096)
 from features.ctrl_sweep import compile_native,assemble as native
 offset,body=compile_native('track')
 track=entry+12288
 # Win64 RCX and XMM1 are the original camera arguments. R8 receives image base.
 wrapper=native(f'lea r8,[rip-{track+7}]; jmp {track+64+offset}',track)
 reset=native(f'lea rax,[rip-{track+32+7}]; mov qword ptr [rax+0x85a200],0; jmp 0x38fc80',track+32)
 require(len(wrapper)<=32 and len(reset)<=32)
 for site,orig,dest in [(0x149dd0+0x16de,0x14c5d0,track),(0x148ea0+0xcc,0x38fc80,track+32)]:
  pos=pe.get_offset_from_rva(site)
  require(data[pos:pos+5]==native(f'call {orig}',site))
  data[pos:pos+5]=native(f'call {dest}',site)
 extra=extra.ljust(4096,b'\0')+wrapper.ljust(32,b'\x90')+reset.ljust(32,b'\x90')+body
 from features.multihit import install as multihit
 extra+=multihit(pe,data,entry+8192+len(extra))
 from features.horse_charge import install as horse_charge
 payload=payload.ljust(0xf10,b"\0")
 payload+=horse_charge(pe,data,entry+len(payload))
 require(len(extra)<=12288)
 extra=extra.ljust(12288,b'\0')
 from features.spartan_kick import install as spartan_kick
 extra+=spartan_kick(pe,data,entry+8192+len(extra))
 require(len(extra)<=20480)
 extra=extra.ljust(20480,b'\0')
 from features.rifle import install as rifle
 extra+=rifle(pe,data)
 require(len(extra)==26624)
 from features.lord_capture import install as lord_capture
 extra+=lord_capture(pe,data)
 require(len(extra)==29696)
 from features.fief_manager import install as fief_manager
 extra+=fief_manager(pe,data)
 require(len(extra)<=45056)
 extra=extra.ljust(45056,b'\0')
 from features.saber import install as saber
 extra+=saber(pe,data,entry+8192+len(extra))
 require(len(extra)<=49152)
 extra=extra.ljust(49152,b'\0')
 from features.auto_battle import install as auto_battle
 extra+=auto_battle(pe,data)
 require(len(extra)<=53248)
 extra=extra.ljust(53248,b'\0')
 from features.sprint import install as sprint
 extra+=sprint(pe,data)
 require(len(extra)<=57344)
 extra=extra.ljust(57344,b'\0')
 from features.cko_templar import install as cko_templar
 extra+=cko_templar(pe,data)
 require(len(extra)<=61440)
 extra=extra.ljust(61440,b'\0')
 h=pe.sections[-1].get_file_offset()+40
 require(h+120<=pe.OPTIONAL_HEADER.SizeOfHeaders and not any(data[h:h+120]))
 require(len(data)%512==0 and len(payload)<4096)
 size=(len(payload)+511)&~511
 struct.pack_into('<8sIIIIIIHHI',data,h,b'.qol',len(payload),entry,size,len(data),0,0,0,0,0x60000020)
 struct.pack_into('<H',data,pe.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),len(pe.sections)+3)
 struct.pack_into('<8sIIIIIIHHI',data,h+40,b'.qstate',4096,entry+4096,0,0,0,0,0,0,0xc0000080)
 struct.pack_into('<8sIIIIIIHHI',data,h+80,b'.qcode',len(extra),entry+8192,len(extra),len(data)+size,0,0,0,0,0x60000020)
 for field,amount in [('SizeOfUninitializedData',4096),('SizeOfImage',69632),('SizeOfCode',size+len(extra))]:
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
