from party_test import *
from features.buttons import STATE,buttons
# Native short and image button factories, string creation, click state and
# original frame actions run. Stub GPU, allocator, parent container and sound.
state=base+STATE
popup=0x1b0000
put(popup,popup+0x100,8)
put(popup+0x340,base+0x850100,8)
created=[]
def add_child():
 assert reg(UC_X86_REG_RCX)==popup
 created.append(reg(UC_X86_REG_RDX))
def alloc():
 assert reg(UC_X86_REG_ECX)==0x298
 return 0x1c0000+len(created)*0x400
def widget_init():
 return reg(UC_X86_REG_RCX)
def copy():
 dest=reg(UC_X86_REG_RCX)
 u.mem_write(dest,bytes(u.mem_read(reg(UC_X86_REG_RDX),reg(UC_X86_REG_R8D))))
 return dest
def rva_at(a):return get(base+a,8)-base
def call_at(a):
 assert get(base+a,1)==232
 return a+5+struct.unpack('<i',u.mem_read(base+a+1,4))[0]
def vec():
 return struct.unpack('<ff',u.mem_read(reg(UC_X86_REG_RDX),8))
rects={}
labels={}
def pos():rects[reg(UC_X86_REG_RCX)]=vec()
def size():rects[reg(UC_X86_REG_RCX)]+=vec()
def label():
 s=reg(UC_X86_REG_RDX)
 labels[reg(UC_X86_REG_RCX)]=bytes(u.mem_read(get(s+8,8),get(s+20))).decode()
for a,f in [(0x850100,add_child),(0x4f3174,alloc),(0x381ec0,widget_init),(call_at(0x371f70+0x54),copy),(0x38eb40,label),(0x353660,lambda:0x1d0000),(0x314330,lambda:0x1d0000),(0x31ad00,lambda:None),(0x393c70,lambda:None),(0x384180,lambda:0),(0x38fc80,lambda:None)]:
 stub(a,f)
for offset,f in [(0x1f8,pos),(0xf0,size),(0x130,lambda:None),(0x190,lambda:None)]:
 stub(rva_at(0x5d4280+offset),f)
def invoke(addr,ptr=0,event=0):
 u.reg_write(UC_X86_REG_RSP,stack-8)
 put(stack-8,base+grid,8)
 u.reg_write(UC_X86_REG_RCX,ptr)
 u.reg_write(UC_X86_REG_EDX,event)
 u.emu_start(base+addr,base+grid,count=10000)
 assert reg(UC_X86_REG_RIP)==base+grid
def reset(site):
 invoke(call_at(site))
 assert not any(u.mem_read(state,40))
def button(i):
 w=get(state+i*8+(0x110 if i>=6 else 0),8)
 assert w in created and labels[w]==buttons[i][0]
 assert all(abs(a-b)<1e-5 for a,b in zip(rects[w],(*buttons[i][1:],.12,.04)))
 print(labels[w],[round(x,4) for x in rects[w]])
 return w
def click(i):
 w=button(i)
 invoke(0x369f00,w,16)
 assert not get(w+0xd8)&65536
 invoke(0x369f00,w,8)
 assert get(w+0xd8)&65536
def go(mode):return run(0,mode,L,S,parent=popup)
reset(0x1a1c5a)
for m in (2,3,5,7):assert go(m)==(L,S,1000)
assert not created
assert go(0)==go(0)==(L,S,1000)
assert len(created)==2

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

click(1)
a,b,g=go(0)
assert count(a,3)==5 and g==950
assert go(0)==(L,S,1000)
reset(0x1a1c5a)
assert go(4)==go(4)==(L,S,1000)
assert len(created)==4
click(2)
a,b,g=go(4)
assert count(a,2)==5 and count(a,5)==2 and b==S[2:]
click(3)
a,b,g=go(4)
assert count(a,6)==5 and b==S[:2]
reset(0x1363ad)
put(game+0x430,1)
put(loot+0x128,16)
def inv(**kw):test(key=0,parent=popup,live=True,**kw)
for m in (0,2,3,4):inv(mode=m,block=True)
inv(name='menu_camp',block=True)
assert len(created)==5  # 4 party buttons + Sort created once across inventory modes
inv(block=True)
inv(block=True)
assert len(created)==6  # + Loot All
click(0)
inv(mouse=1)
inv(block=True)
click(0)
inv(drag=1,block=True)
inv(block=True)
reset(0x1363ad)
inv(block=True)
assert len(created)==8  # reset recreated both Loot All and Sort
print('All native button tests passed')


cases=[
 ('menu_cattle_herd_kill',b'trp_temp_troop'),
 ('menu_cattle_herd_kill_end',b'trp_temp_troop'),
 ('menu_village_loot_complete',b'trp_temp_troop'),
 ('menu_close',b'trp_temp_troop'),
 ('menu_bandit_lair',b'trp_temp_troop'),
 ('menu_village_infestation_removed',b'trp_village_1_elder'),
 ('menu_village_take_food',b'trp_village_90_elder'),
 ('menu_train_peasants_against_bandits_success',b'trp_village_34_elder'),
 ('menu_village',b'trp_village_4_elder'),
 ('menu_auto_return_to_map',b'trp_village_10_elder'),
 ('menu_noldor_castle_victory',b'trp_elacrai_loot')]
for menu_id,source in cases:
 test(name=menu_id,source_id=source,live=True)
 test(name=menu_id,source_id=source,full=True)
 for mode_id in (2,3,4):
  test(mode=mode_id,name=menu_id,source_id=source,block=True)
 test(name=menu_id,source_id=b'trp_merchant',block=True)
 reset(0x1363ad)
 inv(name=menu_id,source_id=source,block=True)
 click(0)
 inv(name=menu_id,source_id=source)
for bad in (b'trp_village_0_elder',b'trp_village_91_elder',b'trp_village_3_elder_extra',b'trp_village__elder',b'trp_temp_troop'):
 test(name='menu_village',source_id=bad,block=True)
print('All 11 additional loot and redirect routes passed via both mouse and keyboard')

mask=base+0x859f00
for disabled in (1,2,4,8,16,64,128):
 put(mask,255-disabled,1)
 reset(0x1363ad)
 test(block=disabled in (1,128),parent=popup,live=True)
 assert bool(get(state,8))==(disabled not in (1,64))
 for mode in (0,4):
  reset(0x1a1c5a)
  assert go(mode)==(L,S,1000)
  for i in ((1,4) if mode==0 else (2,3)):
   assert bool(get(state+8*i,8))==(disabled not in (1<<i,64))
   if i!=4:
    result=run({1:65,2:67,3:68}[i],mode,L,S)
    assert (result==(L,S,1000))==(disabled in (1<<i,128) or (i==1 and disabled==16)),(disabled,i)
print('PASS: independent button, feature and keyboard gates')

# Exchange screen uses both source panels. Exercise the original doAction for every soldier.
put(mask,255,1)
reset(0x1a1c5a)
put(troops+10*0xa28+0x128,0x10000000)
put(troops+11*0xa28+0x128,16)
left=[row(0),row(1,4,w=2),row(7),row(10),row(11),row(6,5,p=1),row(11,p=1)]
right=[row(1,3),row(2,2),row(6,3,p=1),row(7,p=1),row(11,p=1)]
def exchange(button,cap=(100,100),ctrl=0):
 assert run(0,exchange_mode,left,right,parent=popup)==(left,right,1000)
 click(button)
 a,b,g=run(0,exchange_mode,left,right,cap=cap,parent=popup,ctrl=ctrl)
 assert g==1000
 for j in (0,7,10,11):
  for src,dst in [(left,a),(right,b)]:
   assert [r for r in src if r[1]==j]==[r for r in dst if r[1]==j]
 return a,b
# Live Almerra Castle is mode 6. Keep ordinary two-way exchanges in mode 1.
for exchange_mode in (6,1):
 reset(0x1a1c5a)
 a,b=exchange(6)
 assert count(a,1)==0 and count(b,1)==7 and count(a,6)==5 and sum(r[4] for r in b)==2,(a,b)
 a,b=exchange(7)
 assert count(a,6)==0 and count(b,6)==8 and count(a,1)==4,(a,b)
 a,b=exchange(8)
 assert count(a,1)==7 and count(a,2)==2 and count(b,6)==3,(a,b)
 a,b=exchange(9)
 assert count(a,6)==8 and count(b,6)==0 and count(b,2)==2,(a,b)
 a,b=exchange(8,(10,100))
 assert count(a,1)==6 and count(b,1)==1,(a,b)
 a,b=exchange(9,(100,7))
 assert count(a,6)==6 and count(b,6)==2,(a,b)
 assert exchange(8,(8,6))==(left,right)
 assert exchange(9,ctrl=1)==(left,right)
 for gate,value in [(mask+5,0),(mask,0),(base+0x6dca10+0x4f68,1)]:
  reset(0x1a1c5a)
  prior=get(gate,1)
  put(gate,value,1)
  assert go(exchange_mode)==(L,S,1000)
  assert not any(u.mem_read(state+0x140,32))
  put(gate,prior,1)
 print('PASS: all four native exchange buttons, merged stacks, heroes, blocked rows, wounded, limits and settings')
