"""Run both native melee call sites with simulated mission callbacks."""
from build import root, target, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
import struct

u = Uc(UC_ARCH_X86, UC_MODE_64)
base, stack, m, page, table = 0x180000000, 0x110000, 0x120000, 0x130000, 0x230000
u.mem_map(base, 0x900000)
u.mem_map(0x100000, 0x500000)
pe = pefile.PE(str(root/target.name),fast_load=True)
u.mem_write(base, pe.get_memory_mapped_image())


def put(at,value,n=4):
    u.mem_write(at,(value % (1<<(8*n))).to_bytes(n,"little"))


def agent(i):
    return page+0x9640*i


put(base+0x697e48,m,8)
put(base+0x697e30,table,8)
put(base+0x697e74,1665)
put(m+12,20)
put(m+40,m+512,8)
put(m+512,page,8)
put(m+520,agent(16),8)
put(m+192,0)
item=table+1663*0x770
damage, weapon = 1, 1663
key=b"itm_qol_lightsaber"
put(item+0x98,item+0x200,8)
put(item+0xa4,len(key))
u.mem_write(item+0x200,key)
put(page+0xa78,2)
put(page+0xa2c,1663)
put(page+0x2a0,2)
for i,(x,y,z) in enumerate([(0,0,0),(4,0,0),(-4,0,0),(0,4,0),(0,-4,0),
                            (4.8,0,0),(4.81,0,0),(3.5,3.5,0),(0,0,4),(1,0,0),
                            (-1,0,0),(0,1,0),(0,-1,0),(1,-1,0),(0,0,0),
                            (0,1,1.3),(1,-1,0),(0,0,0),(1,0,0),(0,1,0)]):
    a=agent(i)
    put(a+8,i!=11)
    put(a+12,i)
    put(a+0x30,4 if i==12 else 1)
    put(a+0x28,int(i in (13,17,18,19)))
    put(a+0xa7c,1 if i in (2,4,9,13) else -1)
    put(a+0x110,17 if i==0 else (13 if i==15 else -1))
    u.mem_write(a+0x3c,struct.pack("<fff",x,y,z))

events=[]
args=[UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9]
invalidate=False


def callback(cpu,pc,size,ctx):
    addr=pc-base
    rcx,rdx,r8,r9=map(cpu.reg_read,args)
    assert cpu.reg_read(UC_X86_REG_RSP)%16==8
    if addr==0x6fe30:
        assert rcx==page+0x1b8
        events.append("clear")
    elif addr==0x170520:
        assert (rcx,rdx)==(m,0)
        cpu.reg_write(UC_X86_REG_RAX,{9:1,10:0,18:1,19:0}.get(r8,-1))
    elif addr==0x5bf50:
        i=(rcx-page)//0x9640
        assert rdx>=9999
        events.append(("shield",i))
        if invalidate:
            put(rcx+8,0)
    elif addr==0x170c80:
        assert (rcx,rdx)==(m,0)
        hit=cpu.mem_read(r9,144)
        assert struct.unpack_from("<i",hit,8)[0]==0
        assert struct.unpack_from("<i",hit,0x3c)[0]==(0 if r8==13 else 8)
        assert struct.unpack_from("<f",hit,68)[0]>=9999
        assert struct.unpack_from("<ii",hit,80)==(damage,weapon)
        events.append(("hit",r8))
    else:
        assert addr==0x173070 and (rcx,rdx,r8,r9)==(m,0,table,0)
        assert cpu.reg_read(UC_X86_REG_RSP)==stack-8
        events.append("stock")
        cpu.reg_write(UC_X86_REG_RAX,6)


for site in (0x6fe30,0x170520,0x5bf50,0x170c80,0x173070):
    u.mem_write(base+site,b"\xc3")
    u.hook_add(UC_HOOK_CODE,callback,begin=base+site,end=base+site)


def run(site):
    events.clear()
    u.reg_write(UC_X86_REG_RBX,page)
    u.reg_write(UC_X86_REG_RSP,stack)
    for r,value in zip(args,[page+0x1b8 if site==0x4e351 else m,0,table,0]):
        u.reg_write(r,value)
    u.emu_start(base+site,base+site+5,count=50000)
    assert u.reg_read(UC_X86_REG_RIP)==base+site+5
    assert u.reg_read(UC_X86_REG_RSP)==stack
    return events[:]


expected=["clear",("hit",13),("hit",1),("shield",2),("hit",2),("hit",3),("shield",4),("hit",4)]
expected += [("hit",i) for i in (5,14,15,16)]
for mask in (16,31):
    put(base+0x859f05,mask,1)
    assert run(0x4e351)==expected, events
    for _ in range(3):
        assert run(0x4e6be)==[] and u.reg_read(UC_X86_REG_RAX)==0
for addr,val,n in [(base+0x859f05,15,1),(base+0x6e1978,1,4),(page+0x2a0,1,4),
                   (page+0xa2c,1662,4),(m+192,1,4),(item+0x200,0,1),(page+0x30,4,4)]:
    old=bytes(u.mem_read(addr,n))
    put(addr,val,n)
    assert run(0x4e351)==["clear"]
    assert run(0x4e6be)==["stock"] and u.reg_read(UC_X86_REG_RAX)==6
    u.mem_write(addr,old)
# Separate item IDs must select distinct damage types on consecutive attacks.
bonk = item + 0x770
bonk_key = b"itm_qol_giant_bonk"
put(bonk+0x98,bonk+0x200,8)
put(bonk+0xa4,len(bonk_key))
u.mem_write(bonk+0x200,bonk_key)
for damage,weapon in [(2,1664), (1,1663), (2,1664), (1,1663)]:
    put(page+0xa2c,weapon)
    assert run(0x4e351)==expected
    assert run(0x4e6be)==[] and u.reg_read(UC_X86_REG_RAX)==0
put(page+0xa2c,1664)
put(base+0x859f05,0,1)
assert run(0x4e351)==["clear"] and run(0x4e6be)==["stock"]
put(base+0x859f05,16,1)
put(page+0xa2c,1663)
print("PASS: Giant Bonk delivers only blunt blows, switching back restores piercing")
invalidate=True
assert run(0x4e351)==[e for e in expected if e not in (("hit",2),("hit",4))]
print("PASS: saber release, rear and side hits, radius, shield break, paged agents, allies, mounts, contact bypass and fallback")

# Reproduce the old belt override in WSE2 updateItemMetaMeshes. Only the renderer
# is stubbed. WSE2 chooses the attachment bone and processes the carry flags.
from pathlib import Path
src = (Path(__file__).resolve().parents[2]/"installer"/"Saber.cs").read_text()
row = next(line for line in src.splitlines() if " Lightsaber Lightsaber 1 " in line)
flags,caps = map(int,row.split("qol_arc_blade 0")[1].split()[:2])
mesh = 0x210000
put(page+0xab0,mesh+512,8)
put(mesh+512+0x108,mesh+1024,8)
put(page+0xa7c,-1)
put(page+0x878,-1)
put(page+0x880,-1)
put(item+0x6c0,flags,8)
attachments=[]


def on_attach(cpu,pc,size,ctx):
    assert cpu.reg_read(UC_X86_REG_R8)==mesh
    attachments.append(cpu.reg_read(UC_X86_REG_EDX))


u.hook_add(UC_HOOK_CODE,on_attach,begin=base+0x36ec70,end=base+0x36ec70)
for site in (0x2ea22,0x2ea32,0x2ea4d,0x2ea91,0x2ec46,0x2ec67):
    offset=struct.unpack("<i",u.mem_read(base+site+1,4))[0]
    u.mem_write(base+site+5+offset,b"\xc3")


def draw(slot,cap,held=True):
    attachments.clear()
    for j in range(4):
        put(page+0xa1c+j*8,1663 if slot==j else -1)
        put(page+0x938+j*8,mesh if slot==j else 0,8)
    put(page+0xa78,slot if held else -1)
    put(item+0x6c8,cap,8)
    u.reg_write(UC_X86_REG_RCX,page)
    u.reg_write(UC_X86_REG_RSP,stack-8)
    u.emu_start(base+0x2e770,base+0x2ecca,count=3000)
    assert u.reg_read(UC_X86_REG_RIP)==base+0x2ecca
    return attachments[:]


legacy=draw(3,9223635954298781951)
assert len(legacy)==2 and legacy[0]==19 and legacy[1]!=19, legacy
for slot in range(4):
    assert draw(slot,caps)==[19],attachments
    assert draw(slot,caps,False)==[]
print("PASS: original bones",legacy,"fixed right hand only in all four slots, hidden when sheathed")
