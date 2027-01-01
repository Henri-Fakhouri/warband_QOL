"""Unicorn machine-code tests for the Always Capture Lords engine hooks (Bit 17)."""
from pathlib import Path
import re, struct
from build import *
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *

image = (root / target.name).read_bytes()
assert image == build()
exe = pefile.PE(data=image, fast_load=True)
base = exe.OPTIONAL_HEADER.ImageBase

u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, 0x900000)
u.mem_write(base, exe.get_memory_mapped_image())
u.mem_map(0x100000, 0x200000)

STATE      = base + 0x85a800
MASK_EXT   = base + 0x859f05
NET_MODE   = base + 0x6dca10 + 0x4f68
G_GAME     = base + 0x697e40
ORIG_READ  = base + 0x22d240
EXEC_ENTRY = base + 0x22d610
EXEC_CONT  = base + 0x22d615
W_MENU     = base + 0x861800
W_SCRIPT   = base + 0x861840
W_EXEC     = base + 0x861880
IS_VALID   = base + 0x10dcb0
GET_PARTY  = base + 0x10dd40

RET_TRAP   = 0x100000
GAME_PTR   = 0x110000
SLOTS_MEM  = 0x112000
PARTY_MEM  = 0x120000
BLOCK_MEM  = 0x160000
STR_MEM    = 0x150000
PARAMS_MEM = 0x158000
STACK_TOP  = 0x2f0000

def put(a, v, n=4): u.mem_write(a, (v % (1 << (8 * n))).to_bytes(n, 'little'))
def get(a, n=4): return int.from_bytes(u.mem_read(a, n), 'little')
def get_i64(a): return struct.unpack('<q', u.mem_read(a, 8))[0]

# Stub mbStatementBlock::readStream as a no-op ret (statements are pre-populated in memory).
u.mem_write(ORIG_READ, b'\xc3')

# Stub mbGame::isValidParty and mbGame::getParty cleanly in test memory:
# Valid test party IDs: 25 (player castle), 30 (player town), 35 (AI town), 40 (AI field party).
# Map party_id -> PARTY_MEM + slot * 0x6000 via tiny x64 stubs.
from features.ctrl_sweep import assemble
is_valid_stub = assemble("""
    cmp edx, 25
    je ok
    cmp edx, 30
    je ok
    cmp edx, 35
    je ok
    cmp edx, 40
    je ok
    xor eax, eax
    ret
ok:
    mov al, 1
    ret
""", 0x10dcb0)
get_party_stub = assemble(f"""
    mov eax, edx
    sub eax, 25
    imul rax, rax, 0x6000
    add rax, {PARTY_MEM}
    ret
""", 0x10dd40)
u.mem_write(IS_VALID, is_valid_stub)
u.mem_write(GET_PARTY, get_party_stub)

put(G_GAME, GAME_PTR, 8)
put(GAME_PTR + 0x42c, 0, 4)  # m_playerTroopId = 0 (trp_player)

def setup_party(pid, ptype, lord):
    p = PARTY_MEM + (pid - 25) * 0x6000
    s = SLOTS_MEM + (pid - 25) * 0x100
    put(p + 0x52d0, s, 8)
    put(p + 0x52d8, s + 16 * 8, 8)
    put(s + 0 * 8, ptype, 8)
    put(s + 7 * 8, lord, 8)

setup_party(25, 2, 0)    # player-owned castle
setup_party(30, 3, 0)    # player-owned town
setup_party(35, 3, 512)  # AI-owned town
setup_party(40, 0, 0)    # AI field party (not castle/town, slot[7] happens to be 0)

def write_block(addr, ops):
    """Write a mbStatementBlock at addr with its mbStatement array right after it."""
    stmts = addr + 0x40
    put(addr + 0, stmts, 8)
    put(addr + 8, len(ops), 4)
    for i, (op, args) in enumerate(ops):
        s = stmts + i * 0x110
        put(s + 0, op, 4)
        put(s + 4, len(args), 4)
        for k, a in enumerate(args):
            put(s + 8 + k * 8, a, 8)
    return stmts

def parse_compiled_ops(toks):
    n = int(toks[0])
    pos = 1
    out = []
    for _ in range(n):
        op = int(toks[pos]); pos += 1
        argc = int(toks[pos]); pos += 1
        args = [int(toks[pos + k]) for k in range(argc)]
        pos += argc
        out.append((op, args))
    return out

def call_read_wrapper(wrapper, block_addr, name_bytes, is_menu):
    u.mem_write(STR_MEM, name_bytes + b'\0')
    obj = STR_MEM + 0x200
    if is_menu:
        put(obj + 0x50, STR_MEM, 8)
        u.reg_write(UC_X86_REG_RBX, obj)
    else:
        put(obj + 8, STR_MEM, 8)
        u.reg_write(UC_X86_REG_RSI, obj)
    put(STACK_TOP, RET_TRAP, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, block_addr)
    u.reg_write(UC_X86_REG_RDX, 0)
    u.emu_start(wrapper, RET_TRAP, count=50000)
    assert u.reg_read(UC_X86_REG_RSP) == STACK_TOP + 8

def call_exec(block_addr, params=None):
    params = params or []
    for k, v in enumerate(params):
        put(PARAMS_MEM + k * 8, v, 8)
    put(STACK_TOP, RET_TRAP, 8)
    put(STACK_TOP + 0x28, PARAMS_MEM if params else 0, 8)
    put(STACK_TOP + 0x30, 0x11112222, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, block_addr)
    u.reg_write(UC_X86_REG_RDX, 7)
    u.reg_write(UC_X86_REG_R8, 2)
    u.reg_write(UC_X86_REG_R9, len(params))
    # Stop at either EXEC_CONT (continued into native execute) or RET_TRAP (short-circuited return)
    try:
        u.emu_start(EXEC_ENTRY, 0, count=50000)
    except Exception:
        pass
    rip = u.reg_read(UC_X86_REG_RIP)
    if rip == EXEC_CONT:
        assert u.reg_read(UC_X86_REG_RSP) == STACK_TOP
        assert u.reg_read(UC_X86_REG_RCX) == block_addr
        assert u.reg_read(UC_X86_REG_RDX) == 7
        assert u.reg_read(UC_X86_REG_R8) == 2
        assert u.reg_read(UC_X86_REG_R9) == len(params)
        assert get(STACK_TOP + 0x20, 4) == len(params)
        return 'continue', None
    assert rip == RET_TRAP, f'Unexpected RIP {hex(rip)}'
    assert u.reg_read(UC_X86_REG_RSP) == STACK_TOP + 8
    return 'returned', u.reg_read(UC_X86_REG_RAX) & 0xff

# Place a halt trap at EXEC_CONT and RET_TRAP so emu_start stops deterministically on either.
u.mem_write(EXEC_CONT, b'\x0f\x0b')
u.mem_write(RET_TRAP, b'\x0f\x0b')

# --- 1. Load real Pendor Enhanced menu_total_victory ---
pe_menus = Path(r'Modules\Pendor Enhanced\menus.txt').read_text(encoding='utf-8', errors='ignore')
m = re.search(r'(menu_total_victory\s+.*?)(?=\nmenu_|\Z)', pe_menus, re.S)
tv_ops = parse_compiled_ops(m.group(1).split()[4:])
tv_block = BLOCK_MEM
tv_stmts = write_block(tv_block, tv_ops)

call_read_wrapper(W_MENU, tv_block, b'menu_total_victory', is_menu=True)
assert get(STATE + 0, 8) == tv_block
assert get(STATE + 8, 8) == tv_stmts + 243 * 0x110
assert get_i64(STATE + 16) == 60
assert get_i64(tv_stmts + 243 * 0x110 + 16) == 60  # untouched until execute!

# Unrelated menu must not clobber cached tv_block
other_block = BLOCK_MEM + 0x50000
write_block(other_block, tv_ops[:10])
call_read_wrapper(W_MENU, other_block, b'menu_camp', is_menu=True)
assert get(STATE + 0, 8) == tv_block

# --- 2. Load real Native cf_check_hero_can_escape_from_player ---
nat_lines = Path(r'Modules\Native\scripts.txt').read_text(encoding='utf-8', errors='ignore').splitlines()
cf_idx = next(i for i in range(int(nat_lines[1])) if nat_lines[2 + 2 * i].split()[0] == 'cf_check_hero_can_escape_from_player')
cf_ops = parse_compiled_ops(nat_lines[2 + 2 * cf_idx + 1].split())
cf_block = BLOCK_MEM + 0x60000
cf_stmts = write_block(cf_block, cf_ops)

call_read_wrapper(W_SCRIPT, cf_block, b'cf_check_hero_can_escape_from_player', is_menu=False)
assert get(STATE + 24, 8) == cf_block
assert get(STATE + 32, 8) == cf_stmts + 21 * 0x110
assert get_i64(STATE + 40) == 70

# --- 3. Load randomly_make_prisoner_heroes_escape_from_party ---
party_block = BLOCK_MEM + 0x70000
write_block(party_block, [(21, [1]), (22, [2])])
call_read_wrapper(W_SCRIPT, party_block, b'randomly_make_prisoner_heroes_escape_from_party', is_menu=False)
assert get(STATE + 48, 8) == party_block

# --- 4. Test fast path on unrelated block ---
put(MASK_EXT, 0x03, 1)
put(NET_MODE, 0, 4)
res, _ = call_exec(other_block, [123, 456])
assert res == 'continue'

# --- 5. Test post-battle Pendor menu_total_victory (Bit 17 ON / OFF / MP) ---
res, _ = call_exec(tv_block)
assert res == 'continue' and get_i64(tv_stmts + 243 * 0x110 + 16) == 0

put(MASK_EXT, 0x01, 1)  # Bit 17 OFF
res, _ = call_exec(tv_block)
assert res == 'continue' and get_i64(tv_stmts + 243 * 0x110 + 16) == 60

put(MASK_EXT, 0x03, 1)  # Bit 17 ON, Multiplayer
put(NET_MODE, 2, 4)
res, _ = call_exec(tv_block)
assert res == 'continue' and get_i64(tv_stmts + 243 * 0x110 + 16) == 60

# --- 6. Test post-battle Native cf_check_hero_can_escape_from_player ---
put(NET_MODE, 0, 4)
res, _ = call_exec(cf_block, [500])
assert res == 'continue' and get_i64(cf_stmts + 21 * 0x110 + 16) == 0

put(MASK_EXT, 0x01, 1)
res, _ = call_exec(cf_block, [500])
assert res == 'continue' and get_i64(cf_stmts + 21 * 0x110 + 16) == 70

# --- 7. Test ongoing captivity escape (party_block) ---
put(MASK_EXT, 0x03, 1)
put(NET_MODE, 0, 4)
assert call_exec(party_block, [0, 400]) == ('returned', 1)     # p_main_party blocked
assert call_exec(party_block, [25, 200]) == ('returned', 1)    # player castle blocked
assert call_exec(party_block, [30, 200]) == ('returned', 1)    # player town blocked
assert call_exec(party_block, [35, 30]) == ('continue', None)  # AI town untouched
assert call_exec(party_block, [40, 100]) == ('continue', None) # AI field party untouched
assert call_exec(party_block, [999, 50]) == ('continue', None) # invalid party safe
assert call_exec(party_block, [0]) == ('continue', None)       # < 2 params safe

put(MASK_EXT, 0x01, 1)  # Bit 17 OFF -> p_main_party executes normally
assert call_exec(party_block, [0, 400]) == ('continue', None)

put(MASK_EXT, 0x03, 1)  # Bit 17 ON, MP -> p_main_party executes normally
put(NET_MODE, 1, 4)
assert call_exec(party_block, [0, 400]) == ('continue', None)

# --- 8. Verify Pendor PoP 3.9.5 menu_total_victory also matches ---
pop_menus = Path(r'Modules\Prophesy of Pendor V3.9.5\menus.txt').read_text(encoding='utf-8', errors='ignore')
m2 = re.search(r'(menu_total_victory\s+.*?)(?=\nmenu_|\Z)', pop_menus, re.S)
pop_ops = parse_compiled_ops(m2.group(1).split()[4:])
pop_block = BLOCK_MEM + 0x80000
pop_stmts = write_block(pop_block, pop_ops)
call_read_wrapper(W_MENU, pop_block, b'menu_total_victory', is_menu=True)
assert get(STATE + 0, 8) == pop_block and get_i64(STATE + 16) == 60

print('PASS: lord_capture_test (Pendor Enhanced, PoP 3.9.5, Native, captivity, SP/MP & toggle gates)')
