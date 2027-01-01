"""Unicorn machine-code tests (at ASLR base 0x180000000) for Fief & Build Queue Manager (Bit 18)."""
from pathlib import Path
import re, struct
from build import *
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *
from features.ctrl_sweep import assemble

image = (root / target.name).read_bytes()
assert image == build()
exe = pefile.PE(data=image, fast_load=True)
# Test at a non-preferred ASLR base to prove 100% position independence!
base = 0x180000000

u = Uc(UC_ARCH_X86, UC_MODE_64)
u.mem_map(base, 0x900000)
u.mem_write(base, exe.get_memory_mapped_image())
u.mem_map(0x100000, 0x400000)

FIEF_STATE  = base + 0x85a840
MASK_EXT    = base + 0x859f05
NET_MODE    = base + 0x6dca10 + 0x4f68
G_GAME      = base + 0x697e40
G_REGS      = base + 0x6dcc80
G_STREGS    = base + 0x6df080
G_GLOBALS   = base + 0x6dcc68

W_MENU      = base + 0x861800
W_SCRIPT    = base + 0x861840
W_SENT      = base + 0x862410
W_PRSNT     = base + 0x862450
W_TREAD     = base + 0x862490
W_TEXEC     = base + 0x8624d0
EXEC_ENTRY  = base + 0x22d610
EXEC_CONT   = base + 0x22d615

RET_TRAP    = 0x100000
PUSH_LOG    = 0x100100
MSG_LOG     = 0x100200
GAME_PTR    = 0x110000
TROOPS_MEM  = 0x130000
GLOBALS_MEM = 0x150000
PARTY_MEM   = 0x160000
SLOTS_MEM   = 0x200000
STRBUF_MEM  = 0x240000
BLOCK_MEM   = 0x280000
PARAMS_MEM  = 0x350000
STACK_TOP   = 0x4f0000

def put(a, v, n=4): u.mem_write(a, (v % (1 << (8 * n))).to_bytes(n, 'little'))
def get(a, n=4): return int.from_bytes(u.mem_read(a, n), 'little')
def get_i64(a): return struct.unpack('<q', u.mem_read(a, 8))[0]
def get_sreg(idx):
    p = get(G_STREGS + idx * 0x48 + 8, 8)
    if not p: return ''
    return u.mem_read(p, 160).split(b'\0')[0].decode('latin1')

# Stub engine callees cleanly in memory
u.mem_write(base + 0x22d240, b'\xc3')  # mbStatementBlock::readStream
u.mem_write(base + 0x246250, b'\xc3')  # mbSimpleTriggerManager::readStream
u.mem_write(EXEC_CONT, b'\x0f\x0b')
u.mem_write(RET_TRAP, b'\x0f\x0b')

# Stub mbGame::pushNextWindow(game, winType, param) -> log to PUSH_LOG
u.mem_write(base + 0x10d340, assemble(f"""
    mov rax, {PUSH_LOG}
    mov dword ptr [rax], edx
    mov dword ptr [rax + 4], r8d
    inc dword ptr [rax + 8]
    ret
""", 0x10d340))

# Stub rglString::reallocate(rs, len) -> assign static scratch buffer per string register
u.mem_write(base + 0x3721f0, assemble(f"""
    cmp qword ptr [rcx + 8], 0
    jne done
    mov rax, {STRBUF_MEM}
    mov qword ptr [rcx + 8], rax
done:
    ret
""", 0x3721f0))

# Stub rglWindowManager::displayMessage -> increment counter at MSG_LOG
u.mem_write(base + 0x393d90, assemble(f"""
    mov rax, {MSG_LOG}
    inc dword ptr [rax]
    ret
""", 0x393d90))

# Pre-bind each string register s0..s35 to its own 256-byte buffer
for s in range(36):
    put(G_STREGS + s * 0x48 + 8, STRBUF_MEM + s * 256, 8)

# Valid test parties: 22 (Town), 45 (Castle), 80 (Village 1), 81 (Village 2, looted)
VALID_PIDS = [22, 45, 80, 81]
def party_addr(pid): return PARTY_MEM + VALID_PIDS.index(pid) * 0x6000
def slots_addr(pid): return SLOTS_MEM + VALID_PIDS.index(pid) * 0x1000

u.mem_write(base + 0x10dcb0, assemble("""
    cmp edx, 22
    je ok
    cmp edx, 45
    je ok
    cmp edx, 80
    je ok
    cmp edx, 81
    je ok
    xor eax, eax
    ret
ok:
    mov al, 1
    ret
""", 0x10dcb0))

u.mem_write(base + 0x10dd40, assemble(f"""
    cmp edx, 22
    jne c45
    mov rax, {party_addr(22)}
    ret
c45:
    cmp edx, 45
    jne c80
    mov rax, {party_addr(45)}
    ret
c80:
    cmp edx, 80
    jne c81
    mov rax, {party_addr(80)}
    ret
c81:
    mov rax, {party_addr(81)}
    ret
""", 0x10dd40))

# Stub mbSlots::set(slots*, idx, const int64_t* val_ptr)
u.mem_write(base + 0x24ea10, assemble("""
    mov rax, qword ptr [rcx]
    movsxd rdx, edx
    mov r9, qword ptr [r8]
    mov qword ptr [rax + rdx*8], r9
    ret
""", 0x24ea10))

# Stub mbGame::addGoldToTroop / removeGoldFromTroop (operate directly on player troop gold at TROOPS_MEM + 0x4a0)
u.mem_write(base + 0x113d90, assemble(f"""
    mov rax, {TROOPS_MEM}
    add dword ptr [rax + 0x4a0], edx
    ret
""", 0x113d90))
u.mem_write(base + 0x113f70, assemble(f"""
    mov rax, {TROOPS_MEM}
    sub dword ptr [rax + 0x4a0], edx
    ret
""", 0x113f70))

# Stub mbTroop::getSkill(mbTroop*, skill_id) -> read byte from troop + 0x150 + skill_id (simple test layout)
u.mem_write(base + 0x28b9d0, assemble("""
    movsxd rdx, edx
    movzx eax, byte ptr [rcx + rdx + 0x150]
    ret
""", 0x28b9d0))

# Setup g_game, globals, player troop (0), steward troops (10=town steward, 11=castle steward, 12=village steward)
put(G_GAME, GAME_PTR, 8)
put(GAME_PTR + 0x42c, 0, 4)          # player troop = 0
put(GAME_PTR + 0x13e70, TROOPS_MEM, 8)
put(GAME_PTR + 0x13e78, 32, 4)
put(GAME_PTR + 0x14008, 1000, 4)     # current_hours = 1000
put(TROOPS_MEM + 0x4a0, 50000, 4)    # player gold = 50,000

put(G_GLOBALS, GLOBALS_MEM, 8)
put(G_GLOBALS + 8, GLOBALS_MEM + 512 * 8, 8)
put(GLOBALS_MEM + 271 * 8, 22, 8)    # g_current_town = 22 (Ravenstern)

def set_steward_skill(trp, skl, lvl):
    put(TROOPS_MEM + trp * 0xa28 + 0x150 + skl, lvl, 1)

# Give Town Steward (10) high Eng=4, Spot=2, Tact=3, Trk=2, Path=2, Trd=4, Pers=4, Ldr=3, PrsM=2, Inv=4, Looting=3
for s, lv in [(0,4),(1,3),(2,2),(7,4),(8,4),(12,4),(13,2),(14,2),(15,3),(16,2),(17,4),(22,3)]:
    set_steward_skill(10, s, lv)
# Castle Steward (11): Eng=2, PrsM=2, Pers=3, Ldr=3, Tact=2, Trd=3
for s, lv in [(0,3),(1,3),(2,2),(7,3),(8,2),(13,2),(14,2),(15,2)]:
    set_steward_skill(11, s, lv)
# Village Steward (12): Eng=2, Spot=2, Path=2, Trn=2
for s, lv in [(8,2),(13,2),(14,2),(17,2)]:
    set_steward_skill(12, s, lv)

def setup_fief(pid, name, ptype, lord, steward, looted=0):
    p = party_addr(pid)
    s = slots_addr(pid)
    nb = STRBUF_MEM + 0x10000 + VALID_PIDS.index(pid) * 64
    u.mem_write(nb, name.encode('latin1') + b'\0')
    put(p + 0x18, nb, 8)
    put(p + 0x52d0, s, 8)
    put(p + 0x52d8, s + 450 * 8, 8)
    put(s + 0 * 8, ptype, 8)
    put(s + 7 * 8, lord, 8)
    put(s + 35 * 8, looted, 8)
    put(s + 293 * 8, steward, 8)

setup_fief(22, 'Ravenstern', 3, 0, 10)
setup_fief(45, 'Marleons',   2, 0, 11)
setup_fief(80, 'Rizi',       4, 0, 12)
setup_fief(81, 'Kwynn',      4, 0, 12, looted=1)

# Damage Blacksmith (262) in Marleons (40% damaged -> slot=4)
put(slots_addr(45) + 262 * 8, 4, 8)

def write_block(addr, ops):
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
    n = int(toks[0]); pos = 1; out = []
    for _ in range(n):
        op = int(toks[pos]); pos += 1
        argc = int(toks[pos]); pos += 1
        args = [int(toks[pos + k]) for k in range(argc)]
        pos += argc
        out.append((op, args))
    return out

def run_fn(addr, regs=None):
    put(STACK_TOP, RET_TRAP, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    for r, v in (regs or {}).items():
        u.reg_write(r, v)
    try: u.emu_start(addr, RET_TRAP, count=200000)
    except Exception: pass
    assert u.reg_read(UC_X86_REG_RIP) == RET_TRAP, hex(u.reg_read(UC_X86_REG_RIP) - base)
    assert u.reg_read(UC_X86_REG_RSP) == STACK_TOP + 8

# 1. Load Steward sentence via w_sent
sent_obj = BLOCK_MEM
sent_str = BLOCK_MEM + 0x400
u.mem_write(sent_str, b'dlga_steward_menu:villages_up\0')
put(sent_obj + 0x50, sent_str, 8)
put(sent_obj + 0x158, 1883, 4)
run_fn(W_SENT, {UC_X86_REG_RBX: sent_obj, UC_X86_REG_RCX: sent_obj + 0xf8})
assert get(FIEF_STATE + 0, 8) == sent_obj + 0xf8
assert get(FIEF_STATE + 8, 8) == sent_obj
assert get(FIEF_STATE + 16, 4) == 1883

# 2. Load prsnt_qol_fief_manager (index 61) via w_prsnt
prsnt_obj = BLOCK_MEM + 0x800
prsnt_str = BLOCK_MEM + 0x900
u.mem_write(prsnt_str, b'prsnt_qol_fief_manager\0')
put(prsnt_obj + 8, prsnt_str, 8)
run_fn(W_PRSNT, {UC_X86_REG_RDI: prsnt_obj, UC_X86_REG_RBX: 61})
assert get(FIEF_STATE + 20, 4) == 61

# 3. Load real Pendor Enhanced simple_trigger[76] via w_tread
st_lines = Path(r'Modules\Pendor Enhanced\simple_triggers.txt').read_text(encoding='utf-8', errors='ignore').splitlines()
t76_ops = parse_compiled_ops(st_lines[2 + 76].split()[1:])
trig_obj = BLOCK_MEM + 0x1000
write_block(trig_obj + 8, t76_ops)
run_fn(W_TREAD, {UC_X86_REG_RBP: trig_obj, UC_X86_REG_RCX: trig_obj + 8, UC_X86_REG_RDI: 76})
assert get(FIEF_STATE + 32, 8) == trig_obj + 8

# 4. Load real Pendor Enhanced menu_center_improve via w_menu (test 1-day auto-detection!)
pe_menus = Path(r'Modules\Pendor Enhanced\menus.txt').read_text(encoding='utf-8', errors='ignore')
m_imp = re.search(r'(menu_center_improve\s+.*?)(?=\nmenu_|\Z)', pe_menus, re.S)
imp_ops = parse_compiled_ops(m_imp.group(1).split()[4:])
imp_block = BLOCK_MEM + 0x10000
imp_stmts = write_block(imp_block, imp_ops)
menu_obj = BLOCK_MEM + 0x18000
menu_str = BLOCK_MEM + 0x18200
u.mem_write(menu_str, b'menu_center_improve\0')
put(menu_obj + 0x50, menu_str, 8)
run_fn(W_MENU, {UC_X86_REG_RBX: menu_obj, UC_X86_REG_RCX: imp_block})
assert get(FIEF_STATE + 24, 8) == imp_block

# 5. Load cf_check_hero_can_escape_from_player via w_script so QOLF bridge is armed
cf_block = BLOCK_MEM + 0x20000
write_block(cf_block, [(2136, [(17<<56), 0, 100]), (0x8000001e, [(17<<56), 70]), (2133, [(17<<56)|1, 1])])
cf_obj = BLOCK_MEM + 0x22000
cf_str = BLOCK_MEM + 0x22200
u.mem_write(cf_str, b'cf_check_hero_can_escape_from_player\0')
put(cf_obj + 8, cf_str, 8)
run_fn(W_SCRIPT, {UC_X86_REG_RSI: cf_obj, UC_X86_REG_RCX: cf_block})

def call_exec(block_addr, params=None):
    params = params or []
    for k, v in enumerate(params):
        put(PARAMS_MEM + k * 8, v, 8)
    put(STACK_TOP, RET_TRAP, 8)
    put(STACK_TOP + 0x28, PARAMS_MEM if params else 0, 8)
    u.reg_write(UC_X86_REG_RSP, STACK_TOP)
    u.reg_write(UC_X86_REG_RCX, block_addr)
    u.reg_write(UC_X86_REG_R9, len(params))
    try: u.emu_start(EXEC_ENTRY, 0, count=200000)
    except Exception: pass
    rip = u.reg_read(UC_X86_REG_RIP)
    if rip == EXEC_CONT: return 'continue', None
    assert rip == RET_TRAP, hex(rip - base)
    return 'returned', u.reg_read(UC_X86_REG_RAX) & 0xff

def bridge(cmd, a1=0, a2=0):
    res = call_exec(cf_block, [0x514f4c46, cmd, a1, a2])
    assert res == ('returned', 1)

# 6. Test Steward dialogue click: Bit 18 OFF -> stays 1883; Bit 18 ON + SP -> 998 & pushes window(15, 61)!
put(MASK_EXT, 0x03, 1)  # Bit 18 OFF
put(NET_MODE, 0, 4)
assert call_exec(sent_obj + 0xf8) == ('continue', None)
assert get(sent_obj + 0x158, 4) == 1883 and get(PUSH_LOG + 8, 4) == 0

put(MASK_EXT, 0x07, 1)  # Bit 18 ON
assert call_exec(sent_obj + 0xf8) == ('returned', 1)
assert get(sent_obj + 0x158, 4) == 998
assert get(base + 0x73eb30, 4) == 998  # g_conversationManager.m_curState updated immediately!
assert get(PUSH_LOG + 0, 4) == 15 and get(PUSH_LOG + 4, 4) == 61 and get(PUSH_LOG + 8, 4) == 1
assert get(FIEF_STATE + 40, 4) == 61  # pending_prsnt armed to survive 0x85855->0x85bc0 wipe!
assert get(FIEF_STATE + 44, 4) == 22  # pre-selected current town Ravenstern!

# 6b. Test mbConversationWindow::frameMove hook at 0x88959:
# Case A (REAL Steward path): 0x85855->0x85bc0 already cleared m_nextWindows to empty -> must consume pending_prsnt (61)!
NEXTWIN_BUF = 0x100400
PRSNT_WIN   = 0x100500
put(GAME_PTR + 0x4a8, NEXTWIN_BUF, 8)
put(GAME_PTR + 0x4b0, NEXTWIN_BUF, 8)  # EMPTY (wiped by 0x85855 -> 0x85bc0!)
put(base + 0x714680, PRSNT_WIN, 8)
put(PRSNT_WIN + 8, 0, 4)
put(PRSNT_WIN + 0x18, 0, 4)
u.reg_write(UC_X86_REG_RDI, 15)
u.reg_write(UC_X86_REG_RAX, 4)  # 15 - 0xb = 4 > 1
u.reg_write(UC_X86_REG_EFLAGS, 0)  # CF=0, ZF=0 -> ja taken
u.emu_start(base + 0x88959, base + 0x887be, count=1000)
assert u.reg_read(UC_X86_REG_RIP) == base + 0x887be
assert u.reg_read(UC_X86_REG_RDX) == 0x16
assert get(PRSNT_WIN + 8, 4) == 61
assert get(PRSNT_WIN + 0x18, 4) == 0xc
assert get(FIEF_STATE + 40, 4) == 0  # pending_prsnt consumed!

# Case B requires its own steward request.
assert call_exec(sent_obj + 0xf8) == ("returned", 1)
put(NEXTWIN_BUF + 0, 15, 4)
put(NEXTWIN_BUF + 4, 61, 4)
put(GAME_PTR + 0x4a8, NEXTWIN_BUF, 8)
put(GAME_PTR + 0x4b0, NEXTWIN_BUF + 8, 8)
put(PRSNT_WIN + 8, 0, 4)
put(PRSNT_WIN + 0x18, 0, 4)
u.reg_write(UC_X86_REG_RDI, 15)
u.reg_write(UC_X86_REG_RAX, 4)
u.reg_write(UC_X86_REG_EFLAGS, 0)
u.emu_start(base + 0x88959, base + 0x887be, count=1000)
assert u.reg_read(UC_X86_REG_RIP) == base + 0x887be
assert u.reg_read(UC_X86_REG_RDX) == 0x16
assert get(PRSNT_WIN + 8, 4) == 61
assert get(PRSNT_WIN + 0x18, 4) == 0xc
assert get(GAME_PTR + 0x4b0, 8) == NEXTWIN_BUF  # popped!

# 7. Test CMD_INIT, upfront build + queue, escrow, Move Up, and 100% Cancel Queue refund!
bridge(0, 0, 0)
assert get_i64(G_REGS + 0) == 4    # 4 owned fiefs
assert get_i64(G_REGS + 8) == 22   # Ravenstern selected
assert get_i64(G_REGS + 56) == 1   # 1 damaged building total (Marleons Blacksmith)
assert 'Ravenstern' in get_sreg(0) and 'Steward Eng: 4' in get_sreg(0)

# Cheapest available in Ravenstern: Town Crier (287, base 500, Eng 4 -> 500*16/20 = 400),
# Civic Patrols (288, base 800 -> 640), Chapel (273, base 1000 -> 800), Lamplighters (282, base 1000 -> 800)
gold0 = get(TROOPS_MEM + 0x4a0, 4)
bridge(3, 0, 0)  # GET_BLDG_ROW(0)
imp0, cost0 = get_i64(G_REGS + 0), get_i64(G_REGS + 8)
assert imp0 == 287 and cost0 == 400, (imp0, cost0)

# Click #0 -> starts IMMEDIATELY (active build in slot 124)
bridge(8, 0, 0)
assert get_i64(slots_addr(22) + 124 * 8) == 287
assert get_i64(slots_addr(22) + 400 * 8) == 0
assert get(TROOPS_MEM + 0x4a0, 4) == gold0 - 400

# Refresh list and queue next two buildings (#0 -> 288 Civic Patrols 640d, then #0 -> 273/282/292 800d)
bridge(0, 0, 0)
bridge(3, 0, 0); imp1, cost1 = get_i64(G_REGS + 0), get_i64(G_REGS + 8)
bridge(8, 0, 0)
bridge(0, 0, 0)
bridge(3, 0, 0); imp2, cost2 = get_i64(G_REGS + 0), get_i64(G_REGS + 8)
bridge(8, 0, 0)

assert get_i64(slots_addr(22) + 400 * 8) == 2
assert get_i64(slots_addr(22) + 401 * 8) == imp1 and get_i64(slots_addr(22) + 421 * 8) == cost1
assert get_i64(slots_addr(22) + 402 * 8) == imp2 and get_i64(slots_addr(22) + 422 * 8) == cost2
assert get(TROOPS_MEM + 0x4a0, 4) == gold0 - 400 - cost1 - cost2

# Move queue item 1 UP -> swaps BOTH imp and escrowed cost!
bridge(12, 1, 0)
assert get_i64(slots_addr(22) + 401 * 8) == imp2 and get_i64(slots_addr(22) + 421 * 8) == cost2
assert get_i64(slots_addr(22) + 402 * 8) == imp1 and get_i64(slots_addr(22) + 422 * 8) == cost1

# Change Steward Eng to 10 -> Cancel Queue MUST refund EXACT escrowed (cost1 + cost2), NOT recomputed, AND leave active 287 untouched!
set_steward_skill(10, 8, 10)
bridge(9, 0, 0)
assert get_i64(slots_addr(22) + 124 * 8) == 287   # active build untouched!
assert get_i64(slots_addr(22) + 400 * 8) == 0     # waiting queue cleared!
assert get(TROOPS_MEM + 0x4a0, 4) == gold0 - 400  # 100% exact escrow refund!

# 8. Test Repair All Fiefs -> starts Blacksmith repair in Marleons (base 5000 * 4/10 = 2000 * 18/20 = 1800)
gold_pre_rep = get(TROOPS_MEM + 0x4a0, 4)
bridge(11, 0, 0)
assert get_i64(slots_addr(45) + 124 * 8) == 262
assert get(TROOPS_MEM + 0x4a0, 4) == gold_pre_rep - 1800

# 9. Test Queue All Available + 12h auto-advance tick via w_texec!
set_steward_skill(10, 8, 4)
bridge(10, 0, 0)  # Queue All in Ravenstern (fills queue up to cap or eligible)
q_after_all = get_i64(slots_addr(22) + 400 * 8)
assert q_after_all >= 5
first_q_imp = get_i64(slots_addr(22) + 401 * 8)
gold_before_tick = get(TROOPS_MEM + 0x4a0, 4)

# Simulate simple_trigger[76] finishing Town Crier (slot 124 -> 0), then w_texec runs post-hook!
put(slots_addr(22) + 124 * 8, 0, 8)
# Also queue an item in Rizi (80) and mark Rizi conquered by enemy (lord = 512) -> must refund 100%!
put(slots_addr(80) + 400 * 8, 1, 8)
put(slots_addr(80) + 401 * 8, 251, 8)
put(slots_addr(80) + 421 * 8, 7200, 8)
put(slots_addr(80) + 7 * 8, 512, 8)
# Also queue an item in looted Kwynn (81) -> must stay paused!
put(slots_addr(81) + 400 * 8, 1, 8)
put(slots_addr(81) + 401 * 8, 251, 8)
put(slots_addr(81) + 421 * 8, 7200, 8)

# Temporarily make EXEC_CONT return 1 so w_texec's inner call 0x22d610 succeeds and returns into w_texec
u.mem_write(EXEC_CONT, b'\xb0\x01\xc3')
u.ctl_remove_cache(EXEC_CONT, EXEC_CONT + 4)
put(STACK_TOP + 0x20, 0, 8)
put(STACK_TOP + 0x28, 0, 8)
run_fn(W_TEXEC, {UC_X86_REG_RDI: trig_obj, UC_X86_REG_RCX: trig_obj + 8})
u.mem_write(EXEC_CONT, b'\x0f\x0b\x90')
u.ctl_remove_cache(EXEC_CONT, EXEC_CONT + 4)

# Verify: Ravenstern popped first_q_imp with 0 extra gold charged; Rizi refunded 7200; Kwynn stayed paused!
assert get_i64(slots_addr(22) + 124 * 8) == first_q_imp
assert get_i64(slots_addr(22) + 400 * 8) == q_after_all - 1
assert get_i64(slots_addr(80) + 400 * 8) == 0
assert get(TROOPS_MEM + 0x4a0, 4) == gold_before_tick + 7200
assert get_i64(slots_addr(81) + 400 * 8) == 1 and get_i64(slots_addr(81) + 124 * 8) == 0

# 10. Test Locked tab formatting (Cathedral needs Eng 5, Ldr 5, Pers 6; Mine needs Mineral Vein)
bridge(6, 1, 0)  # right_tab = 1 (Locked)
bridge(0, 0, 0)
locked_cnt = get_i64(G_REGS + 24)
assert locked_cnt >= 2
locked_texts = []
for i in range(locked_cnt):
    bridge(3, i, 0)
    locked_texts.append(get_sreg(0))
assert any('Cathedral' in t and 'Needs:' in t for t in locked_texts), locked_texts
assert any('Mine' in t and 'Mineral Vein' in t for t in locked_texts), locked_texts

# 11. Test button binding & click routing
bridge(0, 0, 0)
bridge(13, 77, 1 << 8)        # DONE
bridge(13, 88, (3 << 8) | 1)  # FILTER=Idle
bridge(14, 77, 0); assert get_i64(G_REGS + 0) == 2
bridge(14, 88, 0); assert get_i64(G_REGS + 0) == 1 and get(FIEF_STATE + 48, 4) == 1
bridge(14, 99, 0); assert get_i64(G_REGS + 0) == 0

# Empty Repairs and stale clicks must never charge an invisible target.
for pid in VALID_PIDS:
    for slot in [124, 125, *range(400, 437)]:
        put(slots_addr(pid) + slot*8, 0, 8)
put(TROOPS_MEM + 0x4a0, 50000)
bridge(6, 0)
put(slots_addr(45) + 262*8, 1, 8)
bridge(5, 2)
bridge(0)
assert [get_i64(G_REGS + i*8) for i in range(4)] == [0, 0, 0, 0]
bridge(13, 777, 6 << 8)
bridge(14, 777)
assert get(TROOPS_MEM + 0x4a0) == 50000 and not get_i64(slots_addr(22) + 124*8)
put(slots_addr(45) + 262*8, 4, 8)
put(slots_addr(45) + 124*8, 273, 8)
bridge(0)
assert get_i64(G_REGS + 8) == 45
put(slots_addr(45) + 262*8, 1, 8)
bridge(10)
assert get(TROOPS_MEM + 0x4a0) == 50000
put(slots_addr(45) + 262*8, 4, 8)
bridge(7)
bridge(0)
assert get_i64(G_REGS + 8) == 22 and get_i64(G_REGS + 40) == 1

# Full presentation with all centers, queue actions and buildings.
put(FIEF_STATE + 56, 148)
put(FIEF_STATE + 68 + 147, 45, 1)
for i in range(148):
    bridge(13, 100+i, (8 << 8) | i)
for i in range(65):
    bridge(13, 300+i, (10 << 8) | i)
bridge(13, 444, 5 << 8)
bridge(14, 247)
assert get(FIEF_STATE + 44) == 45
bridge(14, 444)
assert get_i64(G_REGS) == 1
bridge(0)
bridge(14, 100)
assert get_i64(G_REGS) == 0

# Partial registration must preserve the normal steward dialogue.
for addr in (FIEF_STATE + 32, FIEF_STATE + 24, base + 0x85a800 + 24):
    saved = get(addr, 8)
    put(addr, 0, 8)
    assert call_exec(sent_obj + 0xf8) == ('continue', None)
    assert get(sent_obj + 0x158) == 1883 and not get(FIEF_STATE + 40)
    put(addr, saved, 8)

# An unrelated, disabled, or multiplayer presentation follows the original branch.
for mask, net, pending, kind, pid in [(0,0,0,15,32), (0,0,61,15,61), (4,1,61,15,61),
                                      (4,0,0,15,61), (4,0,61,14,61), (4,0,61,15,32)]:
    put(MASK_EXT, mask, 1)
    put(NET_MODE, net)
    put(FIEF_STATE + 40, pending)
    put(NEXTWIN_BUF, kind)
    put(NEXTWIN_BUF + 4, pid)
    put(GAME_PTR + 0x4b0, NEXTWIN_BUF + 8, 8)
    put(PRSNT_WIN + 8, 0)
    u.reg_write(UC_X86_REG_RDI, 15)
    u.reg_write(UC_X86_REG_EFLAGS, 0)
    u.emu_start(base + 0x88959, base + 0x887ca, count=1000)
    assert u.reg_read(UC_X86_REG_RIP) == base + 0x887ca
    assert get(GAME_PTR + 0x4b0, 8) == NEXTWIN_BUF + 8 and get(PRSNT_WIN + 8) == 0
put(MASK_EXT, 7, 1)

# 12. Validate generated presentations.txt bytecode structure (balanced try_begin/try_end & containers)
from fief_presentation import render_presentation
prsnt_txt = render_presentation()
for line in prsnt_txt.splitlines()[1:]:
    if not line.strip(): continue
    toks = line.split()
    ops = parse_compiled_ops(toks[1:])
    depth = 0
    for op, _ in ops:
        base_op = op & 0x3fffffff
        if base_op in (4, 6): depth += 1
        elif base_op == 3: depth -= 1
        assert depth >= 0
    assert depth == 0, f"Unbalanced try block in {toks[0]}: depth={depth}"

print('PASS: fief_manager_test (ASLR 0x180000000, Steward hook, upfront escrow, 100% cancel refund, queue auto-advance, looted/conquered guards, locked skills & presentation bytecode)')
