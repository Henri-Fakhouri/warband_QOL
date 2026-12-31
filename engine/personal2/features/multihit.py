"""Use WSE2's unlimited continuation at the two native melee flag reads."""
from .ctrl_sweep import assemble

# Original compare, then the native limit <= 0 path. The second path needs
# the attack pointer normally reloaded between the flag and limit tests.
SITES = (
    (0x17597e, "cmp byte ptr [r15+0x92c9],r12b", "jmp 0x1759a0"),
    (0x176381, "cmp byte ptr [r15+0x92c9],0", "mov r15,[rbp+0x2a58]; jmp 0x1763ab"),
)


def install(pe, data, start):
    code = bytearray()
    for site, compare, unlimited in SITES:
        pos = pe.get_offset_from_rva(site)
        original = assemble(compare, site)
        if data[pos:pos+len(original)] != original:
            raise ValueError("Unexpected WSE2 multihit comparison")
        entry = start + len(code)
        data[pos:pos+len(original)] = assemble(f"jmp {entry}", site).ljust(len(original), b"\x90")
        # R15 is already a non-null attacker. Check the current mission and
        # resolve its player through the same paged array as getPlayerAgent.
        # No calls, agent writes, cached pointers or changes to the hit list.
        code.extend(assemble(f"""
            push rax
            push rdx
            lea rax,[rip-{entry+9}]
            test byte ptr [rax+0x859f02],4
            jz stock
            cmp dword ptr [rax+0x6dca10+0x4f68],0
            jne stock
            mov rdx,[rax+0x697e48]
            test rdx,rdx
            jz stock
            cmp rdx,[rbp-0x50]
            jne stock
            mov eax,[rdx+0xc0]
            test eax,eax
            js stock
            cmp eax,[rdx+0xc]
            jge stock
            cmp eax,[rbp+0x2a38]
            jne stock
            mov rdx,[rdx+0x28]
            test rdx,rdx
            jz stock
            shr eax,4
            mov rdx,[rdx+rax*8]
            test rdx,rdx
            jz stock
            mov eax,[rbp+0x2a38]
            and eax,15
            imul rax,rax,0x9640
            add rax,rdx
            cmp rax,r15
            jne stock
            cmp dword ptr [r15+8],0
            je stock
            cmp dword ptr [r15+0x28],0
            jne stock
            cmp dword ptr [r15+0x30],1
            jne stock
            cmp dword ptr [r15+0x2a0],2
            jne stock
            mov rax,[rbp+0x2a58]
            mov eax,[rax]
            dec eax
            cmp eax,2
            ja stock
            pop rdx
            pop rax
            {unlimited}
        stock:
            pop rdx
            pop rax
            {compare}
            jmp {site+len(original)}
        """, entry))
    return bytes(code)
