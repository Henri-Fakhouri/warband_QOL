"""Link the freestanding x64 handler in a separate read/execute section."""
import struct, subprocess, sys, tempfile
from pathlib import Path
import keystone,pefile

START=0x85b000
QUOTE=0x85a100
PRICE=0x13d560
SITE=0x13e210+0x783
def assemble(text,addr):
    return bytes(keystone.Ks(keystone.KS_ARCH_X86,keystone.KS_MODE_64).asm(text,addr)[0])

def compile_native(name):
    zig=[sys.executable,'-m','ziglang']
    with tempfile.TemporaryDirectory() as work:
        source=Path(__file__).with_name('ctrl_sweep.c' if name=='sweep' else name+'.c')
        subprocess.run(zig+['cc','-target','x86_64-windows-gnu','-Oz','-ffreestanding',
            '-fno-stack-protector','-fno-sanitize=all','-fno-asynchronous-unwind-tables',
            '-fno-ident','-g0','-c',str(source),'-o','sweep.obj'],cwd=work,check=True)
        subprocess.run(zig+['lld-link','/entry:'+name,'/subsystem:windows','/nodefaultlib',
            '/fixed','/merge:.rdata=.text','/out:sweep.exe','sweep.obj'],cwd=work,check=True)
        linked=pefile.PE(data=(Path(work)/'sweep.exe').read_bytes())
    text=linked.sections[0]
    # .pdata contains linker unwind metadata, not executable dependencies.
    if text.Name.rstrip(b'\0')!=b'.text' or any(
            s.Name.rstrip(b'\0')!=b'.pdata' for s in linked.sections[1:]) or hasattr(linked,'DIRECTORY_ENTRY_IMPORT'):
        raise ValueError('Native handler must be self-contained')
    return linked.OPTIONAL_HEADER.AddressOfEntryPoint-text.VirtualAddress,text.get_data()

def install(pe,data):
    offset,body=compile_native('sweep')
    # No absolute references. Base is the second argument from the loot wrapper.
    entry=START+128+offset
    jump=assemble(f'jmp {entry}',START)
    # Use the exact native preflight quote once during the matching drop.
    # All unrelated calls go directly to the stock pricing routine.
    gate=START+16
    bridge=assemble(f"""
        lea r10,[rip-7]
        add r10,{QUOTE-gate}
        cmp [r10],rcx
        jne stock
        cmp [r10+12],r8d
        jne stock
        mov r11,[rdx]
        cmp [r10+16],r11
        jne stock
        mov eax,[r10+8]
        mov qword ptr [r10],0
        ret
        stock:
        jmp {PRICE}
    """,gate)
    offset=pe.get_offset_from_rva(SITE)
    if data[offset:offset+5]!=assemble(f'call {PRICE}',SITE) or len(bridge)>112:
        raise ValueError('Pricing call mismatch')
    data[offset:offset+5]=assemble(f'call {gate}',SITE)
    return (jump.ljust(16,b'\x90')+bridge).ljust(128,b'\x90')+body
