"""Protect only the appended Templar IDs in the Tracker copy."""
from .ctrl_sweep import assemble


def install(pe, data, start):
    code = bytearray()

    def hook(site, displaced, body):
        entry = start + len(code)
        pos = pe.get_offset_from_rva(site)
        original = assemble(displaced, site)
        if data[pos:pos+len(original)] != original:
            raise ValueError('Unexpected Templar hook site')
        data[pos:pos+len(original)] = assemble(f'jmp {entry}', site).ljust(len(original), b'\x90')
        code.extend(assemble(f"""
            lea rax,[rip-{entry+7}]
            cmp dword ptr [rax+0x6dca10+0x4f68],0
            jne stock
            cmp dword ptr [rax+0x697e74],1661
            jb stock
            mov rax,[rax+0x697e30]
            test rax,rax
            jz stock
            {body}
        stock:
            {displaced}
            jmp {site+len(original)}
        """, entry))

    # Leave the native troop equip check intact for companions and the player.
    # Shield skill caps at ten. Route this shield to the native melee
    # requirement without setting itp_shield_no_parry or changing blocking.
    hook(0x141ab3, 'mov eax,[rcx+0x6c0]', """
        add rax,1655*0x770
        cmp rax,rcx
        jne stock
        mov rax,[rcx+0x98]
        test rax,rax
        jz stock
        cmp dword ptr [rax],0x5f6d7469
        jne stock
        cmp dword ptr [rax+4],0x746c6f71
        jne stock
        cmp byte ptr [rax+8],0x5f
        je 0x141a08
    """)
    return bytes(code)
