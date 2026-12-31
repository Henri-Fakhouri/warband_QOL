"""Run the native character snapshot, button, stat changes and reset."""
from button_test import *
for addr in (0x3941c0,0x80950,0x7f4a0,0x7f840,0x7f6d0):stub(addr,lambda:None)
u.mem_write(window,bytes(4096))
put(window+0x514,-1)
put(window+0x68,popup,8)
put(window+20,2)
put(game+0x13db4,1)
put(game+0x13de8,1)
put(game+0x13e78,4)
put(game+0x42c,0)
put(party+8,1)
put(party+12,0)
write(0,[row(0),row(2)])
put(base+0x6c1aa0,0x19e000,8)
put(base+0x6c1aa8,0x19e008,8)
put(0x19e000,popup,8)
t=troops+2*0xa28
put(t+0x128,0x10001011)
put(t+0xe8,text,8)
put(t+0xf4,14)
u.mem_write(text,b'trp_npc_leslie\0')
put(t+0x198,6)
put(t+0x184,12345)
u.mem_write(t+0x140,struct.pack('<4i',10,7,11,12))
u.mem_write(t+0x150,bytes.fromhex('150000001010100000000022222000002030030000000000'))
u.mem_write(t+0x168,struct.pack('<7f',86.23,60,60,60,60,60,2))
skills=[0,1,2,7,8,9,10,11,12,13,14,15,16,17,22,23,24,25,26,27,33,34,35,36]
put(window+0x508,len(skills))
for i,k in enumerate(skills):
 put(window+0x460+4*i,k)
 put(base+0x6d9928+224*k,10)
def tick():
 u.reg_write(UC_X86_REG_R13,window)
 u.reg_write(UC_X86_REG_R15,t)
 invoke(call_at(0x7e0f0+0xf7),base+0x6c1aa0)
invoke(call_at(0x7afb0+0x2eec),window)
before=u.mem_read(troops,4*0xa28)
for ptr,val in [(game+0x42c,2),(window+20,4),(window+20,1),(window+0x514,0),
                (t+0x128,0),(base+0x859f02,1),(base+0x859f00,0),
                (base+0x6dca10+0x4f68,1),(base+0x76c1c0+0x59,1),
                (base+0x6c1aa8,0x19e000),(0x19e000,0)]:
 old=get(ptr)
 put(ptr,val)
 tick()
 assert not get(state+40,8),hex(ptr)
 put(ptr,old)
tick()
assert u.mem_read(troops,len(before))==before
click(5)
tick()
expected=bytearray(before)
a=2*0xa28
struct.pack_into('<4i',expected,a+0x140,*([63]*4))
expected[a+0x150:a+0x168]=bytes.fromhex('aa0a00a0aaaaaaaaaa0000aaaaaa0000a0aa0a0000000000')
struct.pack_into('<7f',expected,a+0x168,*([699]*7))
assert u.mem_read(troops,len(before))==expected
assert get(window+0x798,1)==1
click(5)
tick()
assert u.mem_read(troops,len(before))==expected
invoke(0x828b0,window)
assert u.mem_read(troops,len(before))==before
# Actual hero flags from Pendor. No party membership, companion prefix or party pointer.
write(0,[row(0)])
for name,flags in [(b'trp_castle_16_seneschal',36880),(b'trp_town_1_seneschal_chest',4112),
                   (b'trp_knight_1_1',16),(b'trp_village_1_elder',36880)]:
 put(t+0x128,flags)
 put(t+0xf4,len(name))
 u.mem_write(text,name+bytes(1))
 invoke(call_at(0x7afb0+0x2eec),window)
 assert not get(state+40,8)
 original=bytes(u.mem_read(troops,4*0xa28))
 tick()
 assert u.mem_read(troops,len(original))==original
 click(5)
 tick()
 updated=bytearray(original)
 updated[a+0x140:a+0x184]=expected[a+0x140:a+0x184]
 assert u.mem_read(troops,len(original))==updated,name
 invoke(0x828b0,window)
 assert u.mem_read(troops,len(original))==original,name
print('PASS: companion, castle and town stewards, lord, village elder, player/shared troop and MP guards, click and reset')
