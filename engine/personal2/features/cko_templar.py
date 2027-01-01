"""Compile and place Templar CKO wardrobe, fast training, and chapter growth handler at 0x869000."""
from features.ctrl_sweep import compile_native, assemble

CKO_START = 0x869000


def install(pe, data):
    offset, body = compile_native('cko_templar')
    entry = CKO_START + 16 + offset
    dispatch = assemble(f'jmp {entry}', CKO_START)
    assert len(dispatch) <= 16, len(dispatch)
    block = dispatch.ljust(16, b'\x90') + body
    if len(block) > 4096:
        raise RuntimeError(f'CKO Templar native block too large: {len(block)}')
    return block.ljust(4096, b'\0')
