from pathlib import Path
import struct,sys,re
sys.path.insert(0,str(Path(__file__).parent/'tools'))
import capstone,pefile
p=Path('mb_warband_wse2_x64.pdb').read_bytes()
def u(b,o=0): return struct.unpack_from('<I',b,o)[0]
bs=u(p,32)
def pages(b,o,n):return b''.join(p[a*bs:a*bs+bs] for a in struct.unpack_from('<%dI'%((n+bs-1)//bs),b,o))[:n]
d=pages(p,u(p,52)*bs,u(p,44))
off=4+4*u(d); streams=[]
for i in range(u(d)):
 n=u(d,4+i*4); n=0 if n==0xffffffff else n
 streams.append(pages(d,off,n));off+=4*((n+bs-1)//bs)
t=streams[2]; types={};o=u(t,4)
while o<len(t):
 n=int.from_bytes(t[o:o+2],'little');types[len(types)+4096]=t[o+2:o+2+n];o+=2+n
exe=pefile.PE('mb_warband_wse2_x64.exe',fast_load=True)
sy={}
for m in re.finditer(rb'\x0e\x11[^\n]{4}(.{4})(..)([ -~]+)\0',streams[int.from_bytes(streams[3][20:22],'little')],re.S):
 a,b,c=m.groups();b=int.from_bytes(b,'little')
 if 0<b<=len(exe.sections):sy[u(a)+exe.sections[b-1].VirtualAddress]=c.decode()
def show(n):
 for i,b in types.items():
  if b[:2] in (b'\x04\x15',b'\x05\x15',b'\x07\x15') and n.encode()+b'\0' in b and len(b)>14:
   f=u(b,10 if b[0]==7 else 6)
   if f:
    z=types[f];print(n,hex(i),len(z))
    for a in re.finditer(rb'\x0d\x15(..)(....)(..)([ -~]+)\0|\x02\x15(..)(..)([ -~]+)\0',z,re.S):
     g=a.groups();print(hex(int.from_bytes(g[2] or g[5],'little')),hex(u(g[1])) if g[1] else '',(g[3] or g[6]).decode())
def dis(name,lo=0,hi=10000):
 a=next(k for k,v in sy.items() if name in v)
 for ins in capstone.Cs(3,8).disasm(exe.get_data(a,hi),a):
  if ins.address-a>=lo:
   arg=ins.op_str
   if arg.startswith('0x'):arg=sy.get(int(arg,16),arg)
   print('%04x'%(ins.address-a),ins.mnemonic,arg)
  if ins.address+ins.size in sy:break


import contextlib
out=Path(__file__).parent
with open(out/'fields.txt','w') as f,contextlib.redirect_stdout(f):
 for name in ['mbInventoryWindow','mbInventoryWindowMode','mbTroop','mbItem','mbGame','mbGameScreen','mbGameMenuWindow','rglInputManager','mbInventoryWindowSlotFlags']:show(name)
with open(out/'names.txt','w') as f:
 for a,v in sorted(sy.items()):print(hex(a),v,file=f)
for a,v in sy.items():
 if re.match(r'^\?\w+@mbInventoryWindow@@|^\?(getInventory|addItem|removeItem|findFree|isKey|keyClicked|keyDown).*?@(mbTroop|rglInput)',v):
  with open(out/(v.split('@')[0][1:]+'.txt'),'w') as f,contextlib.redirect_stdout(f):
   print(hex(a),v);dis(v,0,min([i-a for i in sy if i>a]+[18000]))
print([(s.Name,hex(s.VirtualAddress),hex(s.Misc_VirtualSize),hex(s.SizeOfRawData)) for s in exe.sections])
