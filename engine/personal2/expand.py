from pathlib import Path
import sys
v=Path(sys.argv[1])
orig=v.parent/'personal'
def change(name,fn):
 (v/name).write_text(fn((orig/name).read_text()))
def loot(t):
 t=t[:t.index('    # Exact')]+'''    # Map the loot menu (including Pendor's queued return menu) to its
    # expected source class. Each entry is [kind,length,bytes including NUL].
    menus={1:['total_victory','manage_loot_pool','cattle_herd_kill',
              'cattle_herd_kill_end','village_loot_complete','close','bandit_lair'],
           2:['village_infestation_removed','village_take_food',
              'train_peasants_against_bandits_success','village','auto_return_to_map'],
           3:['noldor_castle_victory']}
    def table(groups):
        raw=bytearray()
        for kind,names in groups.items():
            for n in names:
                b=n.encode()+bytes(1)
                raw.extend(bytes([kind,len(b)])+b)
        raw.append(0)
        return '.byte '+','.join(map(str,raw))
    menu_table=table(menus)
    sources=table({1:['trp_temp_troop'],3:['trp_elacrai_loot']})
    '''+t[t.index('# Win64'):]
 t=t.replace('    {allowed(menus)}\n    jmp done\n    approved:',"""    cmp dword ptr [rdx],0x756e656d
    jne lookup
    cmp byte ptr [rdx+4],95
    jne lookup
    add rdx,5
    lookup:
    lea r11,[rip+menu_names]
    lookup_loop:
    movzx r12d,byte ptr [r11]
    test r12d,r12d
    jz done
    movzx ecx,byte ptr [r11+1]
    lea rsi,[r11+2]
    lea r11,[rsi+rcx]
    mov rdi,rdx
    repe cmpsb
    jne lookup_loop""")
 t=t[:t.index('    cmp byte ptr [rdx+0]')]+"""    cmp r12d,2
    je elder
    lea r11,[rip+source_names]
    source_loop:
    movzx eax,byte ptr [r11]
    test eax,eax
    jz done
    movzx ecx,byte ptr [r11+1]
    add r11,2
    cmp eax,r12d
    je compare_source
    add r11,rcx
    jmp source_loop
    compare_source:
    mov al,[rdx]
    cmp al,[r11]
    jne done
    inc rdx
    inc r11
    dec ecx
    jnz compare_source
    jmp eligible
    elder:
    cmp dword ptr [rdx],0x5f707274
    jne done
    movabs rax,0x5f6567616c6c6976
    cmp [rdx+4],rax
    jne done
    add rdx,12
    xor eax,eax
    digit:
    movzx ecx,byte ptr [rdx]
    sub ecx,48
    cmp ecx,9
    ja suffix
    imul eax,eax,10
    add eax,ecx
    test eax,eax
    jz done
    cmp eax,90
    ja done
    inc rdx
    jmp digit
    suffix:
    test eax,eax
    jz done
    cmp dword ptr [rdx],0x646c655f
    jne done
    cmp word ptr [rdx+4],0x7265
    jne done
    cmp byte ptr [rdx+6],0
    jne done
    eligible:
"""+t[t.index('    mov rcx,[rbp+0xce0]'):]
 return t.replace('    jmp {grid}',"""    jmp {grid}
    menu_names:
    {menu_table}
    source_names:
    {sources}""")
change('features/loot_all.py',loot)
change('build.py',lambda s:s.replace('QoL_Personal.exe','QoL_Personal2.exe'))
extra="""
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
"""
change('button_test.py',lambda s:s+extra)

