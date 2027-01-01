"""Compile prsnt_qol_fief_manager into exact Warband presentations.txt format for Pendor Enhanced."""
from pathlib import Path

# Tag constants matching Warband compiled module format
TAG_REG   = 1 << 56
TAG_SCR   = 13 << 56
TAG_LOC   = 17 << 56
TAG_MESH  = 20 << 56
TAG_PRSNT = 21 << 56

NEG = 0x80000000
OR  = 0x40000000

# Verified Pendor Enhanced IDs
SCRIPT_BRIDGE = TAG_SCR | 472      # cf_check_hero_can_escape_from_player (intercepted on QOLF magic)
QOLF_MAGIC    = 0x514f4c46
PRSNT_INDEX   = 61                 # Appended right after Pendor Enhanced's 61 stock presentations (0..60)
PRSNT_ID      = TAG_PRSNT | PRSNT_INDEX
MESH_LOAD_WIN = 243                # mesh_load_window
MESH_WHITE    = TAG_MESH | 247     # mesh_white_plane

# Registers & locals helpers
def reg(n): return TAG_REG | n
def loc(n): return TAG_LOC | n

# Opcodes (all verified from Pendor Enhanced presentations.txt)
OP_CALL_SCRIPT   = 1
OP_TRY_END       = 3
OP_TRY_BEGIN     = 4
OP_ELSE_TRY      = 5
OP_TRY_FOR_RANGE = 6
OP_GE            = 30
OP_EQ            = 31
OP_GT            = 32
OP_KEY_CLICKED   = 71
OP_POS_SET_X     = 729
OP_POS_SET_Y     = 730
OP_START_PRSNT   = 900
OP_SET_DURATION  = 902
OP_CREATE_TEXT   = 910
OP_CREATE_MESH   = 911
OP_CREATE_BTN    = 912
OP_SET_COLOR     = 921
OP_SET_ALPHA     = 922
OP_SET_SIZE      = 925
OP_SET_POS       = 926
OP_SET_AREA_SIZE = 929
OP_CREATE_GBUTTON = 940
OP_SET_CONTAINER = 945
OP_TRIG_PARAM_1  = 2071
OP_VAL_ADD       = 2105
OP_VAL_SUB       = 2106
OP_VAL_MUL       = 2107
OP_STORE_MUL     = 2122
OP_SET_FIXED_MUL = 2124
OP_ASSIGN        = 2133

# Button action codes packed as (kind << 8) | idx (must match fief_manager.c CMD_ON_CLICK)
ACT_DONE        = (1 << 8)
ACT_NEXT_IDLE   = (2 << 8)
def ACT_FILTER(m): return (3 << 8) | m
def ACT_TAB(t):    return (4 << 8) | t
ACT_CANCEL_Q    = (5 << 8)
ACT_QUEUE_ALL   = (6 << 8)
ACT_REPAIR_ALL  = (7 << 8)
ACT_FIEF_BASE   = (8 << 8)
ACT_MOVEUP_BASE = (9 << 8)
ACT_BLDG_BASE   = (10 << 8)

# Colors (0xRRGGBB — rich dark ink palette for Warband's native parchment mesh_load_window)
COL_HEADER  = 0x3B2314   # Deep dark brown
COL_GOLD    = 0x8B2500   # Heraldic crimson / active highlight
COL_CREAM   = 0x261B12   # Dark ink
COL_MUTED   = 0x6B5B4B   # Muted sepia
COL_GREEN   = 0x1A5E2A   # Forest green (affordable / idle)
COL_AMBER   = 0x7A4B00   # Dark ochre (in progress)
COL_RED     = 0x9E1B1B   # Crimson (looted)
COL_ORANGE  = 0xA84300   # Burnt orange (needs repair)
COL_LOCKED  = 0x6E4C36   # Sepia brown (locked skills)
COL_BUILT   = 0x2E5D38   # Muted sage green (built)
COL_DIM     = 0x8A7C6E   # Faded ink (unaffordable)


class Builder:
    def __init__(self):
        self.ops = []

    def op(self, code, *args):
        self.ops.append((code, args))

    def bridge(self, cmd, a1=0, a2=0):
        self.op(OP_CALL_SCRIPT, SCRIPT_BRIDGE, QOLF_MAGIC, cmd, a1, a2)

    def set_pos(self, ovl, x, y, pos_reg=1):
        self.op(OP_POS_SET_X, pos_reg, x)
        self.op(OP_POS_SET_Y, pos_reg, y)
        self.op(OP_SET_POS, ovl, pos_reg)

    def set_size(self, ovl, sx, sy, pos_reg=1):
        self.op(OP_POS_SET_X, pos_reg, sx)
        self.op(OP_POS_SET_Y, pos_reg, sy)
        self.op(OP_SET_SIZE, ovl, pos_reg)

    def set_area(self, ovl, w, h, pos_reg=1):
        self.op(OP_POS_SET_X, pos_reg, w)
        self.op(OP_POS_SET_Y, pos_reg, h)
        self.op(OP_SET_AREA_SIZE, ovl, pos_reg)

    def text(self, str_reg, x, y, sx=800, sy=800, color=COL_CREAM, flags=0):
        self.op(OP_CREATE_TEXT, reg(20), str_reg, flags)
        self.op(OP_SET_COLOR, reg(20), color)
        self.set_size(reg(20), sx, sy)
        self.set_pos(reg(20), x, y)

    def btn(self, str_reg, x, y, act, sx=800, sy=800, color=COL_CREAM, flags=0):
        self.op(OP_CREATE_BTN, reg(20), str_reg, flags)
        self.op(OP_SET_COLOR, reg(20), color)
        self.set_size(reg(20), sx, sy)
        self.set_pos(reg(20), x, y)
        self.bridge(13, reg(20), act)

    def gbtn(self, str_reg, x, y, act, sx=800, sy=800):
        # create_game_button_overlay uses native framed Warband button; overlay_set_size is a fixed-point scale (1000=100%).
        self.op(OP_CREATE_GBUTTON, reg(20), str_reg)
        if sx != 1000 or sy != 1000:
            self.set_size(reg(20), sx, sy)
        self.set_pos(reg(20), x, y)
        self.bridge(13, reg(20), act)

    def encode(self):
        parts = [str(len(self.ops))]
        for code, args in self.ops:
            parts.append(str(code))
            parts.append(str(len(args)))
            parts.extend(str(a) for a in args)
        return ' '.join(parts)


def build_load_trigger():
    b = Builder()
    b.op(OP_SET_DURATION, 999999)
    b.op(OP_SET_FIXED_MUL, 1000)

    # Call CMD_INIT(0): populates fiefs, selected fief, queue, buildings, regs 0..9, s0..s3, s20..s33
    b.bridge(0, 0, 0)
    b.op(OP_ASSIGN, loc(0), reg(0))  # fief_count
    b.op(OP_ASSIGN, loc(1), reg(1))  # selected_fief
    b.op(OP_ASSIGN, loc(2), reg(2))  # queue_len
    b.op(OP_ASSIGN, loc(3), reg(3))  # row_count
    b.op(OP_ASSIGN, loc(4), reg(5))  # filter_mode
    b.op(OP_ASSIGN, loc(5), reg(6))  # right_tab
    b.op(OP_ASSIGN, loc(6), reg(7))  # total_damaged_all
    b.op(OP_ASSIGN, loc(7), reg(8))  # sel_is_looted

    # Top header bar: title (s20), treasury (s3), Next Idle (s21), Done (s22)
    b.text(20, 32, 700, sx=1050, sy=1050, color=COL_HEADER)
    b.text(3, 410, 702, sx=900, sy=900, color=COL_GOLD)
    b.gbtn(21, 755, 692, ACT_NEXT_IDLE, sx=850, sy=850)
    b.gbtn(22, 910, 692, ACT_DONE, sx=850, sy=850)

    # Left pane filter buttons: All (s23), Idle (s24), Repairs (s25)
    for m, sreg, fx in ((0, 23, 28), (1, 24, 110), (2, 25, 195)):
        b.op(OP_TRY_BEGIN)
        b.op(OP_EQ, loc(4), m)
        b.btn(sreg, fx, 644, ACT_FILTER(m), sx=850, sy=850, color=COL_GOLD)
        b.op(OP_ELSE_TRY)
        b.btn(sreg, fx, 644, ACT_FILTER(m), sx=850, sy=850, color=COL_MUTED)
        b.op(OP_TRY_END)

    # Left scrollable fief list container (x=22, y=72, w=304, h=564)
    b.op(OP_CREATE_TEXT, loc(10), 33, 8192)  # tf_scrollable
    b.set_pos(loc(10), 22, 72)
    b.set_area(loc(10), 304, 564)
    b.op(OP_SET_CONTAINER, loc(10))

    # Compute total content height = max(564, fief_count * 46)
    b.op(OP_STORE_MUL, loc(11), loc(0), 46)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GE, loc(11), 564)
    b.op(OP_ELSE_TRY)
    b.op(OP_ASSIGN, loc(11), 564)
    b.op(OP_TRY_END)

    # Loop fiefs 0..fief_count-1 top-to-bottom
    b.op(OP_TRY_FOR_RANGE, loc(12), 0, loc(0))
    b.bridge(1, loc(12), 0)  # GET_FIEF_ROW -> reg0=pid, reg1=sel, reg2=status_col, s0=name, s1=status
    b.op(OP_VAL_SUB, loc(11), 24)
    # Name button (gold if selected else cream)
    b.op(OP_ASSIGN, loc(13), ACT_FIEF_BASE)
    b.op(OP_VAL_ADD, loc(13), loc(12))
    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, reg(1), 1)
    b.btn(0, 6, loc(11), loc(13), sx=820, sy=820, color=COL_GOLD)
    b.op(OP_ELSE_TRY)
    b.btn(0, 6, loc(11), loc(13), sx=820, sy=820, color=COL_CREAM)
    b.op(OP_TRY_END)

    # Status line below name
    b.op(OP_VAL_SUB, loc(11), 20)
    b.op(OP_ASSIGN, loc(14), COL_GREEN)
    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, reg(2), 1)
    b.op(OP_ASSIGN, loc(14), COL_AMBER)
    b.op(OP_ELSE_TRY)
    b.op(OP_EQ, reg(2), 2)
    b.op(OP_ASSIGN, loc(14), COL_RED)
    b.op(OP_ELSE_TRY)
    b.op(OP_EQ, reg(2), 3)
    b.op(OP_ASSIGN, loc(14), COL_ORANGE)
    b.op(OP_TRY_END)
    b.text(1, 18, loc(11), sx=720, sy=720, color=loc(14))
    b.op(OP_VAL_SUB, loc(11), 2)
    b.op(OP_TRY_END)

    b.op(OP_SET_CONTAINER, -1)

    # Bottom-left Repair All Fiefs button (if any fief has damaged buildings)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GT, loc(6), 0)
    b.gbtn(31, 170, 22, ACT_REPAIR_ALL, sx=900, sy=850)
    b.op(OP_TRY_END)

    # Re-fetch s0..s2 for selected fief header without resetting bound buttons (a1=1)
    b.bridge(0, 1, 0)
    b.text(0, 356, 646, sx=920, sy=920, color=COL_HEADER)
    b.text(1, 356, 618, sx=800, sy=800, color=COL_AMBER)

    # Waiting Queue header + Cancel Queue button (if queue_len > 0)
    b.text(2, 356, 574, sx=850, sy=850, color=COL_GOLD)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GT, loc(2), 0)
    b.gbtn(26, 895, 566, ACT_CANCEL_Q, sx=850, sy=800)
    b.op(OP_TRY_END)

    # Waiting Queue scrollable container (x=352, y=440, w=624, h=124)
    b.op(OP_CREATE_TEXT, loc(10), 33, 8192)
    b.set_pos(loc(10), 352, 440)
    b.set_area(loc(10), 624, 124)
    b.op(OP_SET_CONTAINER, loc(10))

    b.op(OP_STORE_MUL, loc(11), loc(2), 28)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GE, loc(11), 124)
    b.op(OP_ELSE_TRY)
    b.op(OP_ASSIGN, loc(11), 124)
    b.op(OP_TRY_END)

    b.op(OP_TRY_FOR_RANGE, loc(12), 0, loc(2))
    b.bridge(2, loc(12), 0)  # GET_QUEUE_ROW -> s0
    b.op(OP_VAL_SUB, loc(11), 26)
    b.text(0, 8, loc(11), sx=800, sy=800, color=COL_CREAM)
    # Show [Up] button for items 1..queue_len-1
    b.op(OP_TRY_BEGIN)
    b.op(OP_GE, loc(12), 1)
    b.op(OP_ASSIGN, loc(13), ACT_MOVEUP_BASE)
    b.op(OP_VAL_ADD, loc(13), loc(12))
    b.btn(32, 520, loc(11), loc(13), sx=780, sy=780, color=COL_GOLD)
    b.op(OP_TRY_END)
    b.op(OP_VAL_SUB, loc(11), 2)
    b.op(OP_TRY_END)

    b.op(OP_SET_CONTAINER, -1)

    # Right-pane sub-tabs: Available (s27), Locked (s28), Built (s29)
    for t, sreg, tx in ((0, 27, 356), (1, 28, 495), (2, 29, 615)):
        b.op(OP_TRY_BEGIN)
        b.op(OP_EQ, loc(5), t)
        b.btn(sreg, tx, 394, ACT_TAB(t), sx=860, sy=860, color=COL_GOLD)
        b.op(OP_ELSE_TRY)
        b.btn(sreg, tx, 394, ACT_TAB(t), sx=860, sy=860, color=COL_MUTED)
        b.op(OP_TRY_END)

    # Right-pane scrollable buildings list (x=352, y=72, w=624, h=314)
    b.op(OP_CREATE_TEXT, loc(10), 33, 8192)
    b.set_pos(loc(10), 352, 72)
    b.set_area(loc(10), 624, 314)
    b.op(OP_SET_CONTAINER, loc(10))

    b.op(OP_STORE_MUL, loc(11), loc(3), 30)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GE, loc(11), 314)
    b.op(OP_ELSE_TRY)
    b.op(OP_ASSIGN, loc(11), 314)
    b.op(OP_TRY_END)

    b.op(OP_TRY_FOR_RANGE, loc(12), 0, loc(3))
    b.bridge(3, loc(12), 0)  # GET_BLDG_ROW -> reg3=afford, reg4=is_repair, s0=text
    b.op(OP_VAL_SUB, loc(11), 28)

    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, loc(5), 0)  # Available & Repairs tab
    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, reg(3), 1)
    b.op(OP_ASSIGN, loc(13), ACT_BLDG_BASE)
    b.op(OP_VAL_ADD, loc(13), loc(12))
    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, reg(4), 1)
    b.btn(0, 8, loc(11), loc(13), sx=820, sy=820, color=COL_ORANGE)
    b.op(OP_ELSE_TRY)
    b.btn(0, 8, loc(11), loc(13), sx=820, sy=820, color=COL_GREEN)
    b.op(OP_TRY_END)
    b.op(OP_ELSE_TRY)
    b.text(0, 8, loc(11), sx=820, sy=820, color=COL_DIM)
    b.op(OP_TRY_END)
    b.op(OP_ELSE_TRY)
    b.op(OP_EQ, loc(5), 1)  # Locked tab
    b.text(0, 8, loc(11), sx=780, sy=780, color=COL_LOCKED)
    b.op(OP_ELSE_TRY)       # Built tab
    b.text(0, 8, loc(11), sx=800, sy=800, color=COL_BUILT)
    b.op(OP_TRY_END)

    b.op(OP_VAL_SUB, loc(11), 2)
    b.op(OP_TRY_END)

    b.op(OP_SET_CONTAINER, -1)

    # Bottom-right Queue All Available button (if selected fief exists & not looted)
    b.op(OP_TRY_BEGIN)
    b.op(OP_GT, loc(1), 0)
    b.op(OP_EQ, loc(7), 0)
    b.gbtn(30, 445, 22, ACT_QUEUE_ALL, sx=900, sy=850)
    b.op(OP_TRY_END)

    return b.encode()


def build_run_trigger():
    # Escape or right-click closes presentation cleanly back to Steward dialogue
    b = Builder()
    b.op(OP_TRY_BEGIN)
    b.op(OR | OP_KEY_CLICKED, 1)      # key_escape
    b.op(OP_KEY_CLICKED, 248)         # key_right_mouse_button
    b.op(OP_SET_DURATION, 0)
    b.op(OP_TRY_END)
    return b.encode()


def build_click_trigger():
    # Route clicked overlay ID to fief_manager.c CMD_ON_CLICK(14)
    b = Builder()
    b.op(OP_TRIG_PARAM_1, loc(0))
    b.bridge(14, loc(0), 0)
    b.op(OP_TRY_BEGIN)
    b.op(OP_EQ, reg(0), 2)
    b.op(OP_SET_DURATION, 0)
    b.op(OP_ELSE_TRY)
    b.op(OP_EQ, reg(0), 1)
    # Do NOT set duration=0 before start_presentation: mbPresentationWindow::frameMove
    # checks elapsed > duration (0x1ac0ee) BEFORE checking m_nextWindows (0x1ac0f4)!
    b.op(OP_START_PRSNT, PRSNT_ID)
    b.op(OP_TRY_END)
    return b.encode()


def render_presentation():
    """Return exact presentations.txt entry block for prsnt_qol_fief_manager (index 61)."""
    t_load  = build_load_trigger()
    t_run   = build_run_trigger()
    t_click = build_click_trigger()
    return (
        f"prsnt_qol_fief_manager 0 {MESH_LOAD_WIN} 3\r\n"
        f"-60.000000  {t_load} \r\n"
        f"-61.000000  {t_run} \r\n"
        f"-62.000000  {t_click} \r\n\r\n"
    )


if __name__ == '__main__':
    txt = render_presentation()
    print(f"Generated prsnt_qol_fief_manager ({len(txt)} bytes)")
    for line in txt.splitlines():
        if line:
            toks = line.split()
            print(" ", toks[0], f"ops={toks[1]}" if line.startswith('-') else line)
