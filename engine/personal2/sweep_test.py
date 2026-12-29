"""Exercise the actual frame hook through native updateGridActions and
updateItemAction. Only graphics, merchant quote, label and script services
are stubbed. All inventory, mouse and widget records are synthetic."""
from test import *

inp=base+0x6dbd10
wm=base+0x6c1aa0
# Derive the visibility byte from mbGameScreen::openWindow's MOV [rip+disp],al.
store=base+0x1223cd
assert u.mem_read(store,2)==bytes.fromhex('8805')
cursor=store+6+get(store+2)
assert cursor==wm+0xd00
state=base+0x85a040
vt=0x200000
kinds=0x280000
u.mem_map(vt,0x200000)
put(vt+0xb8,base+0x383540,8)
put(base+0x697e30,kinds,8)
put(base+0x2e2200+0xb+0x3e2d41,0,1)
for addr in (0x138840,0x13c620,0x13cc20,0x10d480):
 u.mem_write(base+addr,b'\xc3')
# Preserve the stock price and script call sites, count calls. Replace the
# cost label rendering by its original balance addition.
u.mem_write(base+0x13d560,bytes.fromhex('b80a000000c3'))
u.mem_write(base+0x13ede0,bytes.fromhex('0191900e0000c3'))
events=[]
def record(cpu,pc,size,ctx):
 events.append(pc-base)
for addr in (0x13d560,0x10d480):
 u.hook_add(UC_HOOK_CODE,record,begin=base+addr,end=base+addr)

def panel(side):return vt+0x1000+0x20000*side
def cell(side,i):return panel(side)+0x1000+0x300*i
def address(side,i):return (player,loot)[side]+0x1a0+8*i
def value(side,i):return get(address(side,i))
def rect(ptr,x,y,width,height):
 put(ptr,vt,8)
 u.mem_write(ptr+0x154,struct.pack('<8f',x,y,x,y,width,height,0,0))
def setup(side=1,mode=1):
 events.clear()
 u.mem_write(window,bytes(4096))
 u.mem_write(state,bytes(224))
 u.mem_write(inp+24,bytes(2048))
 # Live trading screen has a confined cursor and a populated context menu mesh.
 put(cursor,1,1)
 put(cursor+1,1,1)
 put(wm+0xd30,0x1e0,8)
 put(window+8,mode)
 put(window+0x14,3)
 put(window+0xcd8,2)
 put(window+0xeb8,-1,8)
 for k,t in enumerate((player,loot)):
  put(t+0x4a0,1000)
  put(t+0x156,0)
  p=panel(k)
  u.mem_write(p,bytes(0x20000))
  put(window+0x68+8*k,p,8)
  put(window+0x78+8*k,p+0x400,8)
  x=.625 if not k else .125
  rect(p,x,0,.1875,.625)
  rect(p+0x400,x,0,.1875,.375)
  for i in range(30):
   put(window+0xd8+8*(96*k+i),cell(k,i),8)
   rect(cell(k,i),x+(i%3)/16,(i//3)/16,.0625,.0625)
   put(address(k,i),item(1+i) if k==side else empty,8)

def frame(i,side=1,press=False,ctrl=29,down=True,half=.03125):
 put(inp+0x798,get(inp+0x398))
 put(inp+0x398,128 if down else 0)
 for k in (29,157):put(inp+24+4*k,128 if ctrl==k else 0)
 x,y=struct.unpack('<ff',u.mem_read(cell(side,i)+0x154,8))
 u.mem_write(wm+32,struct.pack('<ff',x+half,y+half))
 for k in (0,1):put(panel(k)+0x1db,int(k==side),1)
 if press:
  put(panel(side)+0xd8,65536)
  put(cell(side,i)+0xd8,65536)
 u.reg_write(UC_X86_REG_RSP,stack)
 u.reg_write(UC_X86_REG_RCX,window)
 try:u.emu_start(base+hook,base+hook+5,count=2000000)
 except Exception:
  print('fault',hex(u.reg_read(UC_X86_REG_RIP)-base));raise
 assert u.reg_read(UC_X86_REG_RIP)==base+hook+5
 assert u.reg_read(UC_X86_REG_RSP)==stack

# Replay a 2560x1440 merchant layout, including a scrolled player backpack.
put(base+0x6c4f4c,1)
put(base+0x6cf168,0x3f400000)
put(base+0x6c2758,0x3f400000)
put(wm+0xcf0,2560)
put(wm+0xcf4,1440)
for side in (0,1):
 setup(side,2)
 x=(.691,.023)[side]
 top=(1.2281,.6095)[side]
 rect(panel(side),x,top-2.728,.264,2.816)
 rect(panel(side)+0x400,x,.0995,.2875,.598)
 for i in range(30):
  rect(cell(side,i),x+.088*(i%3),top-.088*(i//3),.088,.088)
 first=21 if side==0 else 0
 frame(first,side,True,half=.044)
 frame(first+2,side,half=.044)
 assert [value(1-side,i) for i in range(3)]==list(range(first+1,first+4))
 assert get(window+0xea0)==0
print('PASS: merchant layout, visible confined cursor and scrolled backpack')
put(base+0x6c4f4c,0)
for mode in (0,1,2,3,4):
 for side in (0,1):
  setup(side,mode)
  put(game+0x430,3 if mode==0 else 1)
  frame(0,side,True)
  assert value(side,0)==empty and value(1-side,0)==1,(mode,side,value(side,0))
  frame(2,side)
  assert [value(1-side,i) for i in range(3)]==[1,2,3],(mode,side,get(state,8),events)
  assert get(window+0xea0)==0
  if mode==2:
   assert events==[0x13d560,0x10d480]*3,events
   assert get(window+0xe90)==((-30 if side else 30)&0xffffffff)
  frame(2,side)
  frame(0,side)
  assert value(1-side,3)==empty
print('PASS: native Ctrl-click and sweep in both directions across five modes')
put(game+0x430,3)
setup(0,0)
for i in range(7):put(address(1,i),item(70+i),8)
frame(0,0,True)
frame(2,0)
assert [value(1,i) for i in range(7,10)]==[1,2,empty]
assert value(0,2)==3 and not get(window+0xea0)
frame(2,0,down=False)
frame(8,1,True)
frame(6,1)
assert [value(0,i) for i in range(2)]==[2,1]
assert value(1,6)==76 and value(1,9)==empty and not get(window+0xea0)
put(game+0x430,1)
print('PASS: discard panel stops at nine and supports retrieval')
for side in (0,1):
 setup(side,2)
 put((loot,player)[side]+0x4a0,25)
 # The middle item has a stored reversal price above the available funds.
 put(window+0x6d8+4*(96*side+1),1)
 put(window+0x9d8+4*(96*side+1),30)
 frame(0,side,True)
 frame(2,side)
 assert [value(1-side,i) for i in range(3)]==[1,3,empty]
 assert value(side,1)==2 and not get(window+0xea0)
 assert events.count(0x10d480)==2
print('PASS: skip unaffordable items and continue in both directions')
for side in (0,1):
 setup(side,2)
 put((loot,player)[side]+0x4a0,25)
 frame(0,side,True)
 frame(2,side)
 assert value(side,2)==3 and value(1-side,1)==2 and not get(window+0xea0)
 assert events.count(0x10d480)==2
setup(mode=2)
put(window+0xe90,-990)
frame(0,press=True)
frame(2)
assert value(1,1)==2
setup(mode=2)
put(window+0x6d8+4*97,1)
put(window+0x9d8+4*97,7)
frame(0,press=True)
frame(1)
assert get(window+0xe90)==2**32-17 and events.count(0x13d560)==1
print('PASS: gold limits, pending balance, reversal prices')
for arg in (dict(ctrl=0),dict(down=False)):
 setup()
 frame(0,press=True)
 frame(1,**arg)
 frame(2)
 assert value(1,1)==2 and value(1,2)==3
setup()
frame(0,press=True,ctrl=0)
frame(1)
assert get(window+0xea0)==1 and value(1,1)==2
setup()
frame(0,press=True)
frame(0,0)
frame(2)
assert value(1,1)==2 and value(0,0)==1
setup()
frame(0,press=True)
put(address(1,0),item(80),8)
frame(2)
frame(0)
assert value(1,0)==80
setup()
for i in range(1,30):put(address(0,i),item(77),8)
frame(0,press=True)
frame(2)
assert value(1,1)==2 and get(window+0xea0)==0
setup()
frame(0,press=True)
put(panel(1)+0x400+0x7a8,1)
frame(2)
assert value(1,1)==2
setup()
frame(0,press=True)
frame(18)
assert value(1,18)==19
setup()
frame(0,press=True,ctrl=157)
frame(15,ctrl=157)
assert [value(0,i) for i in range(6)]==[1,4,7,10,13,16]
setup()
frame(0,press=True)
put(address(1,1),empty,8)
frame(2)
assert value(0,1)==3 and value(0,2)==empty
setup(mode=3,side=0)
put(kinds+2*0x770+0x6c0,1,1)
frame(0,0,True)
frame(2,0)
assert value(0,1)==2 and value(1,1)==3 and not get(window+0xea0)
setup()
frame(0,press=True)
put(cursor,0,1)
frame(1)
put(cursor,1,1)
frame(2)
assert value(1,1)==2 and value(1,2)==3
print('PASS: empty slots, chest restrictions and hidden cursor')
for mask in (223,32):
 put(base+0x859f00,mask,1)
 setup()
 frame(0,press=True)
 frame(2)
 assert value(0,0)==1 and value(0,1)==(2 if mask==32 else empty)
print('PASS: independent sweep option preserves single Ctrl-click')
print('PASS: release, normal drag, direction lock, revisit, capacity, scroll and fast movement')
