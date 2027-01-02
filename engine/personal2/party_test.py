from test import *
from features.party import frame
# Run dispatch, original frameMove action blocks, doAction, setSelection,
# native key checks and party counts. Stand in for UI, scripts, vector mutations.
party=0x170000
army=0x180000
widget=0x1a0000
def reg(x):return u.reg_read(x)
def stub(addr,fn):
 def handle(cpu,pc,size,ctx):
  result=fn()
  if result is not None:u.reg_write(UC_X86_REG_RAX,result)
 u.mem_write(base+addr,b'\xc3')
 u.hook_add(UC_HOOK_CODE,handle,begin=base+addr,end=base+addr)
def rows(n):
 return [tuple(struct.unpack('<7i',u.mem_read(army+n*0x4000+j*28,28))) for j in range(get(party+n*0x5810+0x178))]
def write(n,L):
 put(party+n*0x5810+0x178,len(L))
 put(party+n*0x5810+0x160,army+n*0x4000,8)
 for j,row in enumerate(L):u.mem_write(army+n*0x4000+j*28,struct.pack('<7i',*row))
def row(t,num=1,p=0,x=0,w=0):return (num,t,p,0,w,x,0)
def refresh():
 u.mem_write(window+0x41c8,b'\xff'*8192)
 for n in (0,1):
  indexes=[0,0]
  for j,R in enumerate(rows(n)):
   cat=R[2]&1
   idx=(2*n+cat)*512+indexes[cat]
   put(window+0x41c8+4*idx,j)
   put(window+0x1b8+8*idx,widget,8)
   indexes[cat]+=1
def info():
 j=get(window+0x61d8)
 flags=[3,3,3,3]
 if j!=0xffffffff:
  n=get(window+0x61d0)
  cat=get(window+0x61d4)
  ix=get(window+0x41c8+4*((2*n+cat)*512+j))
  if ix<len(rows(n)):
   t=rows(n)[ix][1]
   if t==8 and not n:flags[:2]=[2,0]
   elif t!=7:
    if n or get(window+8) in (1,6):flags[3]=0
    else:flags[:2]=[0 if get(troops+t*0xa28+off) else 3 for off in (0x138,0x13c)]
 for k,f in enumerate(flags):put(widget+(k+1)*0x400+0x174,f)
def remove():
 n=int(reg(UC_X86_REG_RCX)!=party)
 L=rows(n)
 L.pop(reg(UC_X86_REG_R8D))
 write(n,L)
def index():
 L=rows(int(reg(UC_X86_REG_RCX)!=party))
 return next((j for j,R in enumerate(L) if R[1:3]==(reg(UC_X86_REG_EDX),reg(UC_X86_REG_R8D))),len(L))
def add():
 t=reg(UC_X86_REG_EDX)
 L=rows(0)
 for j,R in enumerate(L):
  if R[1:3]==(t,0):
   L[j]=(R[0]+1,)+R[1:]
   write(0,L)
   return j
 write(0,L+[row(t)])
 return len(L)
def cost():put(base+frame+0x84d+0x538893,10)
for addr,fn in [(0x10dcb0,lambda:1),(0x86160,lambda:reg(UC_X86_REG_EDX)),(0x1f8d70,lambda:limits[0]),(0x1f8df0,lambda:limits[1]),(0x1a9270,info),(0x1a65a0,refresh),(0x1aad90,lambda:None),(0x1f9c10,remove),(0x1f9420,index),(0x1f9260,add),(0x1f9530,lambda:None),(0x22d610,cost),(0x4fbb90,lambda:None),(0x2e5690,lambda:0),(0x850000,lambda:0)]:stub(addr,fn)
put(base+0x697e40,game,8)
put(base+frame+0x7e7+0x5758e5,1)
put(game+0x13e78,30)
put(game+0x13dd0,0x19f000,8)
put(0x19f000,party,8)
put(game+0x418,0)
put(troops+0x128,16)
put(troops+3*0xa28+0x128,0) # the loot fixture used this promotion target as a hero
for t in (1,2,7):
 put(troops+t*0xa28+0x138,3)
put(troops+2*0xa28+0x13c,4)
put(widget,widget+0x1400,8)
put(widget+0x1478,base+0x850000,8)
put(widget+0x14b8,base+0x850000,8)
for k in range(5):put(widget+(k+1)*0x400,widget+0x1400,8)
def run(key,mode,L,S,cap=(100,100),money=1000,held=0,ctrl=0,parent=0):
 global limits
 limits=cap
 write(0,L)
 write(1,S)
 put(troops+0x4a0,money)
 u.mem_write(window,bytes(0xe200))
 put(window+0x68,parent,8)
 put(window+8,mode)
 put(window+0x10,1)
 put(window+0x61c8,1 if mode==0 else 2)
 put(window+0x61d8,-1)
 for k in range(5):put(window+0xb8+8*k,widget+(k+1)*0x400,8)
 refresh()
 inp=base+0x6dbd10+0x18
 u.mem_write(inp,bytes(2048))
 put(inp+key*4,1)
 put(inp+0x400+key*4,held)
 put(inp+29*4,ctrl)
 u.reg_write(UC_X86_REG_RSP,stack)
 u.reg_write(UC_X86_REG_RBP,stack+0x100)
 u.reg_write(UC_X86_REG_RSI,window)
 u.reg_write(UC_X86_REG_R14,1)
 try:u.emu_start(base+frame+0x2e1,base+frame+0xd06,count=3000000)
 except Exception:
  print('RIP',hex(reg(UC_X86_REG_RIP)-base));raise
 assert reg(UC_X86_REG_RIP)==base+frame+0xd06
 assert reg(UC_X86_REG_RSP)==stack
 return rows(0),rows(1),get(troops+0x4a0)
L=[row(0),row(1,8,x=5)]
S=[row(2,5,w=2),row(5,2),row(6,5,p=1)]
for k in (65,67,68):
 for m in range(8):
  if m!=(0 if k==65 else 4):assert run(k,m,L,S)==(L,S,1000)
 for args in [dict(held=1),dict(ctrl=1)]:assert run(k,0 if k==65 else 4,L,S,**args)==(L,S,1000)
print('screen and modifier guards passed')
def count(A,t):return sum(r[0] for r in A if r[1]==t)
a,b,g=run(67,4,L,S,(12,6))
assert count(a,2)==3 and count(b,2)==2 and count(a,6)==0 and g==1000,(a,b,g)
assert sum(r[4] for r in a+b)==2
a,b,g=run(68,4,L,S,(12,3))
assert count(a,6)==3 and count(b,6)==2 and count(a,2)==0 and a[-1][2]==1
a,b,g=run(67,4,L,S)
assert count(a,2)==5 and count(a,5)==2 and b==S[2:]
a,b,g=run(68,4,L,S)
assert count(a,6)==5 and b==S[:2]
for k in (67,68):assert run(k,4,L,S,(9,0))==(L,S,1000)
print('battle transfers and capacity passed')
# Execute both native experience functions. Supply deterministic responses to
# game_get_upgrade_xp instead of loading campaign scripts in the emulator.
thresholds={1:210,2:417,7:210,8:10001,3:210}
def xp_script():
 assert reg(UC_X86_REG_EDX)==43
 put(base+0x6dcc00,thresholds[reg(UC_X86_REG_R8D)])
 return 1
stub(0x10d480,xp_script)
# No row is ready at the start. Only the original tier receives XP.
put(troops+3*0xa28+0x138,5)
fresh=[row(0),row(1,8),row(2,7,p=1),row(5,2)]
a,b,g=run(65,0,fresh,S)
assert count(a,3)==8 and count(a,5)==2 and g==920 and b==S and row(2,7,p=1) in a,(a,g)
a,b,g=run(65,0,a,S,money=g)
assert count(a,3)==0 and count(a,5)==10 and g==840,(a,g)
put(troops+3*0xa28+0x138,0)
a,b,g=run(65,0,L,S,money=25)
assert count(a,1)==6 and count(a,3)==2 and g==5,(a,g)
a,b,g=run(65,0,[row(0),row(2,60,x=60),row(7,5,x=2)],[])
assert count(a,3)+count(a,4)==60 and count(a,7)==5 and g==400,(a,g)
print('upgrades passed',count(a,3),count(a,4))


for off in (0x138,0x13c):put(troops+8*0xa28+off,3+(off==0x13c))
a,b,g=run(65,0,[row(0),row(8,4,x=4)],[])
assert count(a,4)==4 and g==960
a,b,g=run(65,0,[row(0),row(1,1,x=1),row(2,7,x=3)],[])
assert count(a,1)==0 and count(a,2)==0 and g==920
a,b,g=run(65,0,L,S,money=0)
assert a==[row(0),row(1,8,x=8)] and b==S and g==0
for k in (67,68):
 cat=int(k==68)
 a,b,g=run(k,4,[row(0)],[row(7,p=cat),row(5,150,p=cat)],(200,200))
 assert count(a,5)==150 and count(b,7)==1 and count(a,7)==0
for k in (65,67,68):
 assert run(k,0 if k==65 else 4,[row(0)],[])==([row(0)],[],1000)
# A held key, either missing feature, or an absent keyboard gate does nothing.
for mask in (0x82, 0x90, 0x52, 0xef):
 put(base+0x859f00,mask,1)
 assert run(65,0,L,S)==(L,S,1000)
put(base+0x859f00,0x92,1)
a,b,g=run(65,0,[row(0),row(1,10)],[],money=35)
assert count(a,3)==3 and row(1,7,x=7) in a and g==5,(a,g)
put(base+0x859f00,255,1)
print('PASS: F7 one XP pass, next tier on second press, gold limits, hotkey gates and battle transfers')

# Party screen F8 (DIK 66): sell all regular prisoners at Pendor broker rate, preserve heroes and troops.
put(troops+5*0xa28+0x198,20)  # level 20 -> ((30*30)//6)*85//100 = 127
put(troops+6*0xa28+0x198,35)  # level 35 -> ((45*45)//6)*85//100 = 286
put(troops+9*0xa28+0x128,16)  # hero prisoner (tf_hero) -> must stay!
put(troops+9*0xa28+0x198,50)
put(base+0x859f02,255,1)
put(base+0x6dca10+0x4f68,0,4)
put(base+0x76c219,0,1)
mix=[row(0),row(1,8),row(5,4,p=1),row(9,1,p=1),row(6,3,p=1)]
a,b,g=run(66,0,mix,S,money=1000)
expected_gold=1000 + 4*127 + 3*286
assert a==[row(0),row(1,8),row(9,1,p=1)] and b==S and g==expected_gold,(a,g,expected_gold)
# Re-pressing F8 with only hero prisoner left does nothing.
assert run(66,0,a,S,money=g)==(a,S,g)
# Mode, modifier, hotkey, Sell feature bit, and multiplayer guards.
for m in range(1,8):assert run(66,m,mix,S,money=1000)==(mix,S,1000)
for args in [dict(held=1),dict(ctrl=1)]:assert run(66,0,mix,S,money=1000,**args)==(mix,S,1000)
put(base+0x859f02,255-64,1)  # Bit 14 (Sell) off
assert run(66,0,mix,S,money=1000)==(mix,S,1000)
put(base+0x859f02,255,1)
put(base+0x859f00,127,1)     # Bit 7 (Hotkeys) off
assert run(66,0,mix,S,money=1000)==(mix,S,1000)
put(base+0x859f00,255,1)
put(base+0x6dca10+0x4f68,1,4) # multiplayer
assert run(66,0,mix,S,money=1000)==(mix,S,1000)
put(base+0x6dca10+0x4f68,0,4)
print('PASS: F8 party-screen sell all regular prisoners, broker pricing, hero preservation, and all guards')


