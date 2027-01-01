"""Wrap the melee release and contact calls in mbAgent::updateMeleeAttackAction."""
from .ctrl_sweep import assemble, compile_native

RELEASE = 0x4e351
CONTACT = 0x4e6be


def install(pe, data, start):
    offset, body = compile_native("saber")
    handler = start + 192 + offset
    # At both sites RBX is the current agent. Preserve the native attack reset.
    release = assemble(f"""
        sub rsp,40
        call 0x6fe30
        lea rcx,[rip-{start+16}]
        mov rdx,rbx
        mov r8d,1
        call {handler}
        add rsp,40
        ret
    """, start)
    # Tail call preserves all seven collision arguments, including stack references.
    second = start + 64
    contact = assemble(f"""
        push rcx
        push rdx
        push r8
        push r9
        sub rsp,40
        lea rcx,[rip-{second+17}]
        mov rdx,rbx
        xor r8d,r8d
        call {handler}
        add rsp,40
        pop r9
        pop r8
        pop rdx
        pop rcx
        test eax,eax
        jz 0x173070
        xor eax,eax
        ret
    """, second)
    assert len(release)<=64 and len(contact)<=128
    for site, old, target in [(RELEASE,0x6fe30,start),(CONTACT,0x173070,second)]:
        pos = pe.get_offset_from_rva(site)
        if data[pos:pos+5] != assemble(f"call {old}",site):
            raise ValueError("Unexpected melee action call")
        data[pos:pos+5] = assemble(f"call {target}",site)
    return release.ljust(64,b"\x90")+contact.ljust(128,b"\x90")+body
