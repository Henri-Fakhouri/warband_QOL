"""Run native equip entry guards and the shield requirement branch."""
from build import root, target, pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *

pe = pefile.PE(str(root/target.name),fast_load=True)
base = 0x180000000
cpu = Uc(UC_ARCH_X86,UC_MODE_64)
cpu.mem_map(base,0x900000)
cpu.mem_write(base,pe.get_memory_mapped_image())
cpu.mem_map(0x100000,0x500000)
troop,item,table,stack = 0x110000,0x120000,0x180000,0x410000

def write(ptr,val,n=4):
    cpu.mem_write(ptr,val.to_bytes(n,'little'))

def invoke(start,stop,rcx):
    cpu.reg_write(UC_X86_REG_RCX,rcx)
    cpu.reg_write(UC_X86_REG_RDX,item)
    cpu.reg_write(UC_X86_REG_RSP,stack)
    write(stack,base+stop,8)
    cpu.emu_start(base+start,base+stop,count=60)
    return cpu.reg_read(UC_X86_REG_RIP)-base

write(base+0x697e30,table,8)
write(base+0x697e74,1661)
write(troop+0xe8,troop+0x600,8)
for index in range(1650,1661):
    ptr=table+index*0x770
    write(ptr+0x98,ptr+0x300,8)
    write(item,index)
    for name in [b'itm_qolt_shield',b'itm_heater_shield']:
        cpu.mem_write(ptr+0x300,name+b'\0')
        for person in [b'trp_player',b'trp_npc1',b'trp_knight']:
            write(troop+0xf4,len(person))
            cpu.mem_write(troop+0x600,person+b'\0')
            for mode in [0,1]:
                write(base+0x6dca10+0x4f68,mode)
                assert invoke(0x28ba70,0x28ba75,troop)==0x28ba75
                denied=cpu.reg_read(UC_X86_REG_RSP)==stack+8
                assert denied==(index>1650 and name.startswith(b'itm_qolt_') and person!=b'trp_player' and mode==0)
                if denied:
                    assert cpu.reg_read(UC_X86_REG_RAX)==0
                cpu.reg_write(UC_X86_REG_R9,0x130000)
                cpu.reg_write(UC_X86_REG_R8,0x130008)
                # Compare routing by executing through the requirement stores.
                write(0x130000,0xdeadbeef)
                write(0x130008,0xdeadbeef)
                invoke(0x141ab3,0x141ab9,ptr)
                assert (cpu.reg_read(UC_X86_REG_RSP)==stack+8)==(
                    index==1655 and mode==0 and name.startswith(b'itm_qolt_'))
print('PASS: player, companion, unrelated item, shield requirement and multiplayer gates')
