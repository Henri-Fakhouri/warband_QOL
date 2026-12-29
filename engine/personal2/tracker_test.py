"""Replay Pendor world-map records through the compiled map hook.
UI allocation, text rendering and the camera tick are stubbed."""
from test import *
u.mem_map(0x200000,0x200000)
pop,qs,templates,pages,parties=0x200000,0x210000,0x240000,0x260000,0x270000
wm=base+0x6c1aa0
def ptr(at,v):put(at,v,8)
def floats(at,*x):u.mem_write(at,struct.pack('<%df'%len(x),*x))
def xy(at):return struct.unpack('<ff',u.mem_read(at,8))
def string(at,t):
 ptr(at+8,at+24)
 put(at+20,len(t))
 u.mem_write(at+24,t.encode()+b'\0')
def quest(i,t,target=0,idx=8):
 a=qs+i*0x6b8
 string(a+0x170,'qst_'+t)
 put(a+0x1b8,0x100)
 slots=0x230000+i*256
 ptr(a+0x6a0,slots)
 ptr(a+0x6a8,slots+256)
 ptr(slots+idx*8,target)
 return a
def party(i,num,kind,x,y,z,flags=0,status=1):
 a=parties+i*0x5810
 put(a+8,status);put(a+12,num);put(a+0x134,kind)
 put(a+0x158,flags);floats(a+0xa8,x,y,z)
 put(game+0x4f8+num*8,num);put(game+0x4fc+num*8,i)
 return a
u.mem_write(window,bytes(4096))
u.mem_write(base+0x6dbd10+24,bytes(2048))
ptr(wm,pop+0x400);ptr(wm+8,pop+0x408);ptr(wm+24,0)
ptr(pop+0x400,pop);ptr(pop,base+0x5d09f0);floats(pop+0x164,1,.75)
ptr(window+104,pop)
put(window+0x184,1,1)
floats(window+0x24c,1,0,0,0,0,.6053,.796,0,0,-.796,.6053,0,40.6349,-93.6348,20.069,0,-.1294,.1294,.0728,-.0728,.2,300,.6981)
ptr(game+0x13ed0,qs);put(game+0x13ed8,78)
ptr(game+0x13dd0,pages);ptr(pages,parties)
put(game+0x13db4,16);put(game+0x13de8,1500)
ptr(base+0x697eb0,templates);put(base+0x697e6c,167)
string(templates+166*0x128+0x48,'pt_looters_quest')
string(templates+6*0x128+0x48,'pt_looters')
q=quest(61,'destroy_bandit_lair',323)
l=quest(34,'deal_with_looters')
p=party(2,323,158,57.8822,-83.2833,.7831,0x24056f)
party(3,332,159,16,2,1.67,0x20056f)
party(4,111,6,40,-69,2)
for i in range(5):party(5+i,1394+i,166,40+i,-69,2,status=2)
widgets={}
frames=[]
def stub(rva,fn):
 def handle(cpu,addr,size,data):fn()
 u.mem_write(base+rva,b'\xc3')
 u.hook_add(UC_HOOK_CODE,handle,begin=base+rva,end=base+rva)
reg=u.reg_read
def make():
 assert reg(UC_X86_REG_RCX)==pop
 a=0x340000+len(widgets)*0x400
 widgets[a]=''
 u.reg_write(UC_X86_REG_RAX,a)
def label():
 a=reg(UC_X86_REG_R8)
 widgets[reg(UC_X86_REG_RCX)]=bytes(u.mem_read(get(a+8,8),get(a+20))).decode()
stub(0x14c5d0,lambda:frames.append(reg(UC_X86_REG_RCX)))
stub(0x385a70,make)
stub(0x383730,lambda:None)
stub(0x3847c0,label)
stub(0x38fc80,lambda:None)
stub(0x384c10,lambda:floats(reg(UC_X86_REG_RCX)+0x154,*xy(reg(UC_X86_REG_RDX))))
def call(site):
 u.reg_write(UC_X86_REG_RSP,stack)
 u.reg_write(UC_X86_REG_RCX,window)
 u.emu_start(base+site,base+site+5,count=500000)
 assert reg(UC_X86_REG_RIP)==base+site+5 and reg(UC_X86_REG_RSP)==stack
def tick(f6=0,f5=0):
 put(base+0x6dbd10+24+63*4,f5)
 put(base+0x6dbd10+24+64*4,f6)
 n=len(frames)
 call(0x149dd0+0x16de)
 assert len(frames)==n+1 and frames[-1]==window
 return [v for a,v in widgets.items() if not get(a+0x174)&1]
before=bytes(u.mem_read(p,0x5810))
assert tick(1)==['> Lair'],widgets
assert xy(window+0x2a8)==xy(p+0xa8)
assert bytes(u.mem_read(p,0x5810))==before
floats(p+0xa8,40.6349,-69.749,1.9077)
assert tick()==['v Lair']
x,y=xy(next(iter(widgets))+0x154)
assert abs(x-.494)<.001 and abs(y-.383)<.001,(x,y)
for i in range(5):put(parties+(5+i)*0x5810+8,1)
assert tick(1).count('v Looters')==5
assert xy(window+0x2a8)==(40,-69)
put(q+0x1b8,0x500);put(l+0x1b8,0x900)
assert tick()==[]
put(q+0x1b8,0x100);put(p+12,888)
assert tick()==[]
quest(6,'hunt_down_fugitive',111,1)
assert tick()==['v Fugitive']
quest(60,'rescue_prisoner',2,2)
ptr(p+0x160,0x360000);put(p+0x178,1)
put(p+0x158,0)
put(0x360000,1);put(0x360004,2);put(0x360008,1)
assert 'v Prisoner' in tick()
put(0x360008,0)
assert 'v Prisoner' not in tick()
quest(0,'deliver_message',2,2)
ptr(troops+2*0xa28+0xa08,0x361000)
ptr(troops+2*0xa28+0xa10,0x361100)
ptr(0x361050,888)
put(game+0x4f8+888*8,888);put(game+0x4fc+888*8,2)
put(p+0x1ac,0,1)
assert 'v Lord' in tick()
put(0x360004,3)
assert 'v Lord' not in tick()
call(0x148ea0+0xcc)
assert get(base+0x85a200,8)==0
put(base+0x859f02,0,1)
tick()
assert get(base+0x85a200,8)==0
put(base+0x859f02,1,1)
u.mem_write(qs,bytes(0x6b8*78))
u.mem_write(parties,bytes(16*0x5810))
def case(name,expected,idx=8,template='merchant_caravan'):
 a=quest(0,name,2 if idx==2 else 888,idx)
 string(templates+50*0x128+0x48,'pt_'+template)
 p=party(2,888,50,40,-69,2)
 ptr(p+0x160,0x360000);put(p+0x178,1)
 put(0x360004,2);put(0x360008,int(expected=='Prisoner'))
 assert tick()==['v '+expected],(name,widgets)
 put(a+0x1b8,0x1100)
 assert tick()==[]
# A fresh popup has no surviving widgets in the native game.
widgets.clear()
for name,expected,template in [('deal_with_looters','Looters','looters_quest'),
 ('bring_back_runaway_serfs','Serfs','runaway_serfs'),('follow_spy','Spy','spy'),
 ('learn_where_merchant_brother_is','Hostages','leaded_looters'),
 ('kidnapped_girl','Ransom','bandits_awaiting_ransom')]:
 case(name,expected,8,template)
for name,expect in [('destroy_bandit_lair','Lair'),('track_down_bandits','Bandits'),
 ('troublesome_bandits','Bandits'),('marauding_jatu','Jatu'),('escort_merchant_caravan','Caravan')]:
 case(name,expect)
for name in ['hunt_down_fugitive','deal_with_night_bandits','deliver_cattle',
 'deal_with_bandits_at_lords_village','collect_taxes','deliver_wine','move_cattle_herd',
 'train_peasants_against_bandits','eliminate_bandits_infesting_village']:
 case(name,'Fugitive' if name=='hunt_down_fugitive' else 'Quest',1)
for name in ['deliver_message','deliver_message_to_enemy_lord','collect_debt','capture_enemy_hero','report_to_army']:
 case(name,'Lord',2)
for name in ['rescue_prisoner','rescue_lord_by_replace','deliver_message_to_prisoner_lord']:
 case(name,'Prisoner',2)
# Unknown quest IDs use the native giver, even after success before turn-in.
a=quest(0,'custom_task',0)
put(a+0x694,2)
t=troops+2*0xa28
string(t+8,'Lord Fabius')
put(0x360008,0)
assert tick(f5=1)==['v Lord Fabius']
assert xy(window+0x2a8)==(40,-69)
put(a+0x1b8,0x1500)
floats(p+0xa8,41,-70,2)
assert tick(f5=1)==['v Lord Fabius']
assert xy(window+0x2a8)==(41,-70)
ptr(0x361050,-1)
ptr(0x361040,888)
put(0x360008,1)
assert tick()==['v Held: Lord Fabius']
put(0x360004,3)
assert tick()==[]
ptr(p+0x52d0,0x370000);ptr(p+0x52d8,0x370100)
ptr(0x370000,3);ptr(0x370000+25*8,2)
string(t+8,'Guildmaster')
assert tick()==['v Guildmaster']
put(a+0x1b8,0)
assert tick()==[]
print('PASS: unknown quest, F5, moving giver, turn-in, captive, stale roster, guildmaster')
print('PASS: all 27 quest ID mappings and removal on conclusion')
print('PASS: hidden lair, stale parties, five live looters, F6, projection, quest end, popup reset and feature gate')
