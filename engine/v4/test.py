from build import *
from unicorn import Uc,UC_ARCH_X86,UC_MODE_64,UC_HOOK_CODE
from unicorn.x86_const import *
import random
image=(root/target.name).read_bytes()
assert image==build()
exe=pefile.PE(data=image,fast_load=True)
base=exe.OPTIONAL_HEADER.ImageBase
u=Uc(UC_ARCH_X86,UC_MODE_64)
u.mem_map(base,0x900000)
u.mem_write(base,exe.get_memory_mapped_image())
u.mem_map(0x100000,0x100000)
game,window,troops,menu,text,stack=0x110000,0x130000,0x140000,0x150000,0x160000,0x1f0000
player=troops
loot=troops+3*0xa28
def put(a,v,n=4):u.mem_write(a,(v%(1<<(8*n))).to_bytes(n,'little'))
def get(a,n=4):return int.from_bytes(u.mem_read(a,n),'little')
# Skip GPU/cursor drawing. Leave native key, capacity, pickup, drop, setSlot intact.
for rva in (0x140be0,0x394640):u.mem_write(base+rva,b'\x31\xc0\xc3')
put(base+0x697e40,game,8)
put(base+0x697ed8,menu,8)
put(base+0x697e84,1)
put(base+0x697e74,5000)
put(menu+0x50,text,8)
put(game+0x430,1)  # Pendor uses source 3 despite the engine default of 1
put(game+0x13e70,troops,8)
put(game+0x13e78,4)
put(base+0x28c620+0x1b+0x44dd6d,10)
for t in (loot,player):put(t+0x128,16)
def item(i):return (0x12345678<<32)+i
empty=0xffffffff
random.seed(74)
def test(mode=1,name='menu_total_victory',src=3,key=1,held=0,drag=0,mouse=0,modal=-1,skill=10,full=False,none=False,block=False,bulk=False,live=False,parent=0,source_id=b"trp_temp_troop"):
 put(loot+0xe8,text+128,8)
 u.mem_write(text+128,source_id+bytes(1))
 u.mem_write(window,bytes(0x1000))
 put(window+0xce0,parent,8)
 put(window+8,mode)
 put(window+0x14,src)
 put(window+0xcd8,2)
 put(window+0xea0,drag)
 put(window+0xeb8,modal,8)
 put(base+0x6dbd10+0x18+0x42*4,key)
 put(base+0x6dbd10+0x418+0x42*4,held)
 put(base+0x6dbd10+0x398,mouse)
 u.mem_write(text,name.encode()+b'\0')
 put(loot+0x156,10)
 put(player+0x156,skill)
 a=[item(i+100) if not none and (bulk or i==89 or random.random()<.23) else empty for i in range(96)]
 b=[item(i+500) if full or (not bulk and random.random()<.5) else empty for i in range(96)]
 if live:
  a=[item(i+100) if i<55 else empty for i in range(96)]
  b=[item(i+500) if i<60 else empty for i in range(96)]
 def pack(L):return struct.pack('<96Q',*L)
 for t,L in [(loot,a),(player,b)]:
  u.mem_write(t+0x1a0,pack(L))
  u.mem_write(t+0x150,bytes([66])*6)
 before=[u.mem_read(t,0xa28) for t in (loot,player)]
 if not block:
  free=iter(i for i in range(96 if skill==10 else 30+6*skill) if b[i]==empty)
  for i,j in zip([i for i in range(96) if a[i]!=empty],free):
   b[j]=a[i]
   a[i]=(a[i]&~empty)|empty
 u.reg_write(UC_X86_REG_RSP,stack)
 u.reg_write(UC_X86_REG_RCX,window)
 try:u.emu_start(base+hook,base+grid,count=250000)
 except Exception:
  print('RIP',hex(u.reg_read(UC_X86_REG_RIP)-base));raise
 assert u.reg_read(UC_X86_REG_RIP)==base+grid
 assert u.reg_read(UC_X86_REG_RSP)==stack-8 and get(stack-8,8)==base+hook+5
 assert u.reg_read(UC_X86_REG_RCX)==window
 assert get(window+0xea0)==drag and get(window+0xe90)==0
 for t,old,L in zip((loot,player),before,(a,b)):
  old[0x1a0:0x4a0]=pack(L)
  actual=u.mem_read(t,0xa28)
  assert actual==old,(hex(t),[(hex(i),x,y) for i,(x,y) in enumerate(zip(actual,old)) if x!=y][:8])
test(live=True)
test(source_id=b'trp_temp_troop_extra',block=True)
test(source_id=b'trp_merchant',block=True)
test(src=1,block=True)
for mode in (0,2,3,4):test(mode=mode,block=True)
for args in (dict(name='menu_camp'),dict(src=2),dict(key=0),dict(held=1),dict(drag=1),dict(mouse=1),dict(modal=0),dict(name='menu_total_victory_extra')):test(block=True,**args)
test(full=True)
test(none=True)
test(bulk=True)
for n in ['menu_total_victory','menu_manage_loot_pool','total_victory','manage_loot_pool']:
 for k in range(11):test(name=n,skill=k)
print('63 tests passed, including original WSE2 slot capacity, F8 and updateItemAction machine code')




