"""Player-only horse charge reaction in WSE2 1.1.5.9 mbAgent::updateBlow."""
from .ctrl_sweep import assemble

SITE = 0x47031
LOAD = "mov r11d, dword ptr [rsi+0x9174]"


def install(pe, data, start):
    original = assemble(LOAD, SITE)
    pos = pe.get_offset_from_rva(SITE)
    if data[pos:pos+len(original)] != original:
        raise ValueError("Unexpected WSE2 knockdown flags load")
    # updateAgentCollision at 0x568f5 sets mbBlow type 4 and flag 0x10.
    # Both adjusted and classic knockdown paths reject bit 6 in R11D.
    # Change only that temporary copy, after damage and death processing.
    code = assemble(f"""
        {LOAD}
        push rax
        lea rax,[rip-{start+len(original)+1+7}]
        test byte ptr [rax+0x859f05],8
        jz done
        cmp dword ptr [rax+0x6e1978],0
        jne done
        cmp dword ptr [rsi+0x9170],4
        jne done
        test r11b,0x10
        jz done
        mov rax,[rax+0x697e48]
        test rax,rax
        jz done
        mov eax,[rax+0xc0]
        test eax,eax
        js done
        cmp [rsi+0xc],eax
        jne done
        cmp dword ptr [rsi+8],0
        je done
        cmp dword ptr [rsi+0x28],0
        jne done
        cmp dword ptr [rsi+0x30],1
        jne done
        cmp dword ptr [rsi+0x2a0],2
        jne done
        cmp dword ptr [rsi+0x110],0
        jge done
        or r11d,0x40
    done:
        pop rax
        jmp {SITE+len(original)}
    """, start)
    data[pos:pos+len(original)] = assemble(f"jmp {start}", SITE).ljust(len(original), b"\x90")
    return code
