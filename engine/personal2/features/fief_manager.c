/* Pendor Enhanced Fief & Build Queue Manager (Bit 18).
 * - Opens prsnt_qol_fief_manager when clicking Steward's "I want to build a fief improvement."
 * - Upfront payment with exact per-slot escrow (party slots 400..436).
 * - Cancel Queue cancels entire waiting queue (active build untouched) and refunds 100%.
 * - Auto-advances queued improvements right after simple_trigger[76] completes builds.
 */
#include <stdint.h>

#define FIEF_STATE_RVA       0x85a840u
#define CKO_DISPATCH_RVA     0x869000u
#define MASK_EXT_RVA         0x859f05u
#define MASK_FIEF_MANAGER    0x04u /* Bit 18 */
#define NET_MODE_RVA         (0x6dca10u + 0x4f68u)
#define G_GAME_RVA           0x697e40u
#define G_REGS_RVA           0x6dcc80u
#define G_STREGS_RVA         0x6df080u
#define G_GLOBALS_RVA        0x6dcc68u
#define G_WINMGR_RVA         0x6c1aa0u
#define G_CONV_STATE_RVA     0x73eb30u

#define FN_PUSH_WINDOW       0x10d340u
#define FN_IS_VALID_PARTY    0x10dcb0u
#define FN_GET_PARTY         0x10dd40u
#define FN_ADD_GOLD          0x113d90u
#define FN_REM_GOLD          0x113f70u
#define FN_SLOTS_SET         0x24ea10u
#define FN_TROOP_GET_SKILL   0x28b9d0u
#define FN_RGLSTR_REALLOC    0x3721f0u
#define FN_DISPLAY_MSG       0x393d90u

#define STMT_SIZE            0x110u
#define CENTER_FIRST         22
#define CENTER_END           170
#define MAX_QUEUE            16

#define SLOT_PARTY_TYPE      0
#define SLOT_TOWN_LORD       7
#define SLOT_VILLAGE_STATE   35
#define SLOT_CUR_IMP         124
#define SLOT_IMP_END_HR      125
#define SLOT_MINE_VEIN       291
#define SLOT_STEWARD_TRP     293

#define SLOT_Q_LEN           400
#define SLOT_Q_IMP_BASE      401 /* 401..416 */
#define SLOT_Q_COST_BASE     421 /* 421..436 */

#define TYPE_V               1u
#define TYPE_C               2u
#define TYPE_T               4u
#define TYPE_ALL             7u
#define TYPE_VC              3u
#define TYPE_CT              6u

#define BFLAG_PROSPECT       1u
#define BFLAG_MINE           2u

typedef struct {
    uint16_t ovl;
    uint16_t act;
} BtnBind;

typedef struct {
    void    *steward_conseq_block;
    uint8_t *steward_sentence;
    int32_t  steward_orig_out;
    int32_t  prsnt_idx;
    void    *improve_menu_block;
    void    *build_trigger_block;
    int32_t  pending_prsnt;        /* offset +40 (0x85a868): survives 0x85855->0x85bc0 m_nextWindows clear */
    int32_t  selected_fief;
    int32_t  filter_mode;  /* 0=All, 1=Idle, 2=Repairs */
    int32_t  right_tab;    /* 0=Available, 1=Locked, 2=Built */
    int32_t  fief_count;
    int32_t  row_count;
    int32_t  btn_count;
    uint8_t  fief_ids[152];
    uint16_t row_imps[48];
    /* Fief action index is implicit. Reserve separate space for all other
       controls (5 header/filter, 3 global, 15 moves, 3 tabs, 40 builds). */
    uint16_t fief_overlay[152];
    BtnBind  btns[80];
} FiefState;
_Static_assert(sizeof(FiefState) <= 0x85ac00u - FIEF_STATE_RVA, "Overlaps Spartan Kick");

typedef struct {
    uint16_t slot;
    uint16_t cost;
    uint8_t  types;
    uint8_t  flags;
    uint8_t  sk[3];   /* 0xff = unused */
    uint8_t  lv[3];
    char     name[20];
} BldgDef;

static const BldgDef BLDGS[40] = {
    {292,  1000, TYPE_ALL, BFLAG_PROSPECT, { 8, 13, 0xff}, {1, 1, 0}, "Prospecting"},
    {274,  8000, TYPE_CT,  0,              {17, 27, 0xff}, {4, 5, 0}, "Training Grounds"},
    {251,  8000, TYPE_V,   0,              { 8, 0xff,0xff},{2, 0, 0}, "Manor"},
    {250,  5000, TYPE_V,   0,              { 9, 11, 0xff}, {3, 3, 0}, "Herbalist"},
    {252,  6000, TYPE_V,   0,              { 8, 13, 0xff}, {1, 2, 0}, "Fish Pond"},
    {270,  3000, TYPE_ALL, 0,              { 7, 11, 0xff}, {3, 3, 0}, "Shrine"},
    {253,  5000, TYPE_V,   0,              { 8, 13, 0xff}, {1, 2, 0}, "Watch Tower"},
    {254,  9000, TYPE_V,   0,              {17, 0xff,0xff},{2, 0, 0}, "School"},
    {255,  7000, TYPE_V,   0,              {12, 0xff,0xff},{2, 0, 0}, "Renderers"},
    {256,  5000, TYPE_V,   0,              {12, 15, 0xff}, {4, 3, 0}, "Crop Rotation"},
    {257,  3000, TYPE_V,   0,              {16, 14, 0xff}, {3, 3, 0}, "Hunting Lodge"},
    {263, 10000, TYPE_ALL, 0,              { 8, 14, 0xff}, {3, 4, 0}, "Improved Roads"},
    {280,  3000, TYPE_T,   0,              {12,  0, 0xff}, {4, 2, 0}, "Warehouse"},
    {258,  3000, TYPE_V,   0,              {14, 16, 0xff}, {3, 4, 0}, "Foresters"},
    {259,  5000, TYPE_V,   0,              {17, 16, 15},   {3, 2, 3}, "Sheriff"},
    {288,   800, TYPE_T,   0,              {13, 16, 15},   {2, 2, 1}, "Civic Patrols"},
    {275,  7000, TYPE_CT,  0,              { 2,  8, 0xff}, {2, 2, 0}, "Prison Tower"},
    {260, 10000, TYPE_VC,  0,              { 7,  0, 22},   {2, 5, 2}, "Market"},
    {262,  5000, TYPE_ALL, 0,              {15,  0, 0xff}, {2, 3, 0}, "Blacksmith"},
    {264,  3000, TYPE_ALL, 0,              {15,  8, 13},   {3, 2, 2}, "Sanitation"},
    {265,  7000, TYPE_ALL, 0,              { 7,  8,  1},   {5, 3, 5}, "Church"},
    {261,  8000, TYPE_VC,  0,              { 7,  9, 15},   {3, 2, 4}, "Winery"},
    {266,  2000, TYPE_ALL, 0,              {22, 0xff,0xff},{3, 0, 0}, "Tax Office"},
    {267,  3000, TYPE_ALL, 0,              {14, 13, 0xff}, {2, 2, 0}, "Fire Brigade"},
    {268,  6000, TYPE_ALL, 0,              { 7, 15,  0},   {2, 3, 4}, "Skilled Craftsmen"},
    {283,  2500, TYPE_T,   0,              {13, 0xff,0xff},{2, 0, 0}, "Well Cleaners"},
    {284,  2000, TYPE_T,   0,              {16, 0xff,0xff},{2, 0, 0}, "Street Sweepers"},
    {285,  7000, TYPE_T,   0,              {15, 13, 0xff}, {2, 2, 0}, "Inspectors"},
    {269,  3000, TYPE_ALL, BFLAG_MINE,     { 8, 15,  0},   {4, 3, 4}, "Mine"},
    {271,  5000, TYPE_ALL, 0,              { 7, 17, 0xff}, {4, 4, 0}, "Monastery"},
    {272,  4000, TYPE_ALL, 0,              { 8, 14, 0xff}, {2, 2, 0}, "Messenger Post"},
    {273,  1000, TYPE_CT,  0,              { 7,  1, 0xff}, {3, 3, 0}, "Chapel"},
    {276, 10000, TYPE_T,   0,              {15, 10,  7},   {3, 5, 3}, "Hospital"},
    {277, 10000, TYPE_T,   0,              { 8, 17,  7},   {4, 5, 4}, "University"},
    {278, 20000, TYPE_T,   0,              { 8,  1,  7},   {5, 5, 6}, "Cathedral"},
    {279,  8000, TYPE_T,   0,              { 2, 15,  7},   {2, 4, 5}, "Court System"},
    {281, 15000, TYPE_T,   0,              { 0, 15,  7},   {5, 5, 5}, "Organized Guilds"},
    {282,  1000, TYPE_T,   0,              {14, 0xff,0xff},{2, 0, 0}, "Lamplighters"},
    {286, 10000, TYPE_T,   0,              {22, 15,  7},   {5, 5, 2}, "Thieves Guild"},
    {287,   500, TYPE_T,   0,              {13, 0xff,0xff},{2, 0, 0}, "Town Crier"},
};

#define NOINLINE __attribute__((noinline))

static NOINLINE const char *skill_short(uint8_t s) {
    switch (s) {
        case 0: return "Trd"; case 1: return "Ldr"; case 2: return "PrsM";
        case 7: return "Pers"; case 8: return "Eng"; case 9: return "FAid";
        case 10: return "Surg"; case 11: return "WT"; case 12: return "Inv";
        case 13: return "Spot"; case 14: return "Path"; case 15: return "Tact";
        case 16: return "Trk"; case 17: return "Trn"; case 22: return "Loot";
        case 27: return "WM";
        default: return "Skl";
    }
}

static NOINLINE int str_eq(const char *a, const char *b) {
    if (!a || !b) return 0;
    for (;;) {
        char ca = *a++, cb = *b++;
        if (ca != cb) return 0;
        if (!ca) return 1;
    }
}

static NOINLINE int buf_add(char *buf, int pos, int cap, const char *s) {
    if (!s) return pos;
    while (*s && pos + 1 < cap) buf[pos++] = *s++;
    buf[pos] = 0;
    return pos;
}

static NOINLINE int buf_add_int(char *buf, int pos, int cap, int64_t v) {
    char tmp[24];
    int n = 0;
    if (v < 0) {
        if (pos + 1 < cap) buf[pos++] = '-';
        v = -v;
    }
    if (v == 0) tmp[n++] = '0';
    else while (v > 0 && n < 22) { tmp[n++] = (char)('0' + (v % 10)); v /= 10; }
    while (n > 0 && pos + 1 < cap) buf[pos++] = tmp[--n];
    buf[pos] = 0;
    return pos;
}

static NOINLINE void set_str_reg(uint8_t *base, int idx, const char *s) {
    uint8_t *rs = base + G_STREGS_RVA + (uintptr_t)idx * 0x48u;
    int len = 0;
    while (s[len]) len++;
    ((void (*)(void *, int32_t))(base + FN_RGLSTR_REALLOC))(rs, len);
    char *dst = *(char **)(rs + 8);
    if (dst) {
        for (int i = 0; i < len; i++) dst[i] = s[i];
        dst[len] = 0;
    }
    *(int32_t *)(rs + 0x14) = len;
}

static NOINLINE void display_msg(uint8_t *base, const char *s, uint32_t argb) {
    set_str_reg(base, 15, s);
    uint8_t *rs = base + G_STREGS_RVA + 15u * 0x48u;
    ((void (*)(void *, void *, uint32_t))(base + FN_DISPLAY_MSG))(base + G_WINMGR_RVA, rs, argb);
}

static NOINLINE uint8_t *get_party(uint8_t *base, int32_t pid) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game || pid < 0) return 0;
    if (!((uint8_t (*)(void *, int32_t))(base + FN_IS_VALID_PARTY))(game, pid)) return 0;
    return ((uint8_t *(*)(void *, int32_t))(base + FN_GET_PARTY))(game, pid);
}

static NOINLINE const char *party_name(uint8_t *party) {
    if (!party) return "?";
    const char *s = *(const char **)(party + 0x18);
    return (s && s[0]) ? s : "?";
}

static NOINLINE int64_t party_get_slot(uint8_t *party, int32_t slot) {
    if (!party || slot < 0) return 0;
    int64_t *beg = *(int64_t **)(party + 0x52d0);
    int64_t *end = *(int64_t **)(party + 0x52d8);
    if (!beg || end <= beg) return 0;
    if ((uintptr_t)slot >= (uintptr_t)(end - beg)) return 0;
    return beg[slot];
}

static NOINLINE void party_set_slot(uint8_t *base, uint8_t *party, int32_t slot, int64_t val) {
    if (!party || slot < 0) return;
    ((void (*)(void *, int32_t, const int64_t *))(base + FN_SLOTS_SET))(party + 0x52d0, slot, &val);
}

static int32_t player_troop_id(uint8_t *base) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    return game ? *(int32_t *)(game + 0x42c) : 0;
}

static int32_t player_gold(uint8_t *base) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return 0;
    int32_t ptrp = *(int32_t *)(game + 0x42c);
    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t ntroops = *(int32_t *)(game + 0x13e78);
    if (!troops || ptrp < 0 || ptrp >= ntroops) return 0;
    return *(int32_t *)(troops + (uintptr_t)ptrp * 0xa28u + 0x4a0u);
}

static void add_player_gold(uint8_t *base, int32_t amount) {
    if (amount <= 0) return;
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return;
    ((void (*)(void *, int32_t, int32_t))(base + FN_ADD_GOLD))(game, amount, player_troop_id(base));
}

static void remove_player_gold(uint8_t *base, int32_t amount) {
    if (amount <= 0) return;
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return;
    ((void (*)(void *, int32_t, int32_t))(base + FN_REM_GOLD))(game, amount, player_troop_id(base));
}

static NOINLINE int32_t troop_skill(uint8_t *base, int32_t trp_id, int32_t skl_id) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return 0;
    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t ntroops = *(int32_t *)(game + 0x13e78);
    if (!troops || trp_id < 0 || trp_id >= ntroops) return 0;
    uint8_t *trp = troops + (uintptr_t)trp_id * 0xa28u;
    return ((int32_t (*)(void *, int32_t))(base + FN_TROOP_GET_SKILL))(trp, skl_id);
}

static int32_t current_hours(uint8_t *base) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    return game ? *(int32_t *)(game + 0x14008) : 0;
}

static int is_one_day_enabled(const FiefState *st) {
    uint8_t *blk = (uint8_t *)st->improve_menu_block;
    if (!blk) return 0;
    uint8_t *stmts = *(uint8_t **)(blk + 0);
    int32_t count = *(int32_t *)(blk + 8);
    if (!stmts || count < 26) return 0;
    /* Scan for assign(reg(6), 1) vs assign(reg(6), loc[5]) at end of menu_center_improve */
    for (int32_t i = count - 1; i >= 0 && i >= count - 6; i--) {
        uint8_t *s = stmts + (uintptr_t)i * STMT_SIZE;
        uint32_t op = *(uint32_t *)(s + 0);
        int32_t argc = *(int32_t *)(s + 4);
        int64_t a0 = *(int64_t *)(s + 8);
        int64_t a1 = *(int64_t *)(s + 16);
        if (op == 2133u && argc == 2 && (uint64_t)a0 == ((1ULL << 56) | 6ULL)) {
            return a1 == 1 ? 1 : 0;
        }
    }
    return 0;
}

static uint8_t party_type_mask(uint8_t *party) {
    int64_t pt = party_get_slot(party, SLOT_PARTY_TYPE);
    if (pt == 4) return TYPE_V;
    if (pt == 2) return TYPE_C;
    if (pt == 3) return TYPE_T;
    return 0;
}

static int is_village_looted(uint8_t *party) {
    return (party_get_slot(party, SLOT_PARTY_TYPE) == 4 &&
            party_get_slot(party, SLOT_VILLAGE_STATE) != 0);
}

static int is_player_fief(uint8_t *base, uint8_t *party) {
    if (!party) return 0;
    if (party_type_mask(party) == 0) return 0;
    return party_get_slot(party, SLOT_TOWN_LORD) == (int64_t)player_troop_id(base);
}

static const BldgDef *find_bldg(int32_t imp_slot) {
    for (int i = 0; i < 40; i++) {
        if (BLDGS[i].slot == (uint16_t)imp_slot) return &BLDGS[i];
    }
    return 0;
}

static NOINLINE int32_t bldg_cost(uint8_t *base, uint8_t *party, const BldgDef *b) {
    int64_t cost = (int64_t)b->cost;
    int64_t val = party_get_slot(party, b->slot);
    if (val > 1) cost = (cost * val) / 10;
    int32_t stw = (int32_t)party_get_slot(party, SLOT_STEWARD_TRP);
    int32_t eng = troop_skill(base, stw, 8);
    if (eng < 0) eng = 0;
    if (eng > 15) eng = 15;
    cost = (cost * (20 - eng)) / 20;
    if (cost < 1) cost = 1;
    return (int32_t)cost;
}

static int32_t bldg_days(const FiefState *st, int32_t cost) {
    if (is_one_day_enabled(st)) return 1;
    int32_t d = ((cost / 250) * 67) / 80;
    return d < 1 ? 1 : d;
}

static int is_in_queue(uint8_t *party, int32_t imp_slot) {
    int64_t qlen = party_get_slot(party, SLOT_Q_LEN);
    if (qlen < 0) qlen = 0;
    if (qlen > MAX_QUEUE) qlen = MAX_QUEUE;
    for (int32_t i = 0; i < (int32_t)qlen; i++) {
        if (party_get_slot(party, SLOT_Q_IMP_BASE + i) == (int64_t)imp_slot) return 1;
    }
    return 0;
}

/* Status: 0=not applicable, 1=built, 2=active/queued, 3=locked, 4=available, 5=repair */
static NOINLINE int eval_bldg(uint8_t *base, uint8_t *party, const BldgDef *b) {
    uint8_t tm = party_type_mask(party);
    if ((b->types & tm) == 0) return 0;

    int64_t val = party_get_slot(party, b->slot);
    if (b->flags & BFLAG_PROSPECT) {
        if (val != 0 || party_get_slot(party, 269) != 0) return 0;
    } else if (val == 1) {
        return 1;
    }

    if (party_get_slot(party, SLOT_CUR_IMP) == (int64_t)b->slot || is_in_queue(party, b->slot)) {
        return 2;
    }

    int32_t stw = (int32_t)party_get_slot(party, SLOT_STEWARD_TRP);
    for (int k = 0; k < 3; k++) {
        if (b->sk[k] == 0xff) break;
        if (troop_skill(base, stw, b->sk[k]) < (int32_t)b->lv[k]) return 3;
    }
    if ((b->flags & BFLAG_MINE) && party_get_slot(party, SLOT_MINE_VEIN) < 5) {
        return 3;
    }
    return (val > 1) ? 5 : 4;
}

static int count_damaged(uint8_t *base, uint8_t *party) {
    int n = 0;
    for (int i = 0; i < 40; i++) {
        if (eval_bldg(base, party, &BLDGS[i]) == 5) n++;
    }
    return n;
}

static int32_t cancel_fief_queue(uint8_t *base, uint8_t *party) {
    int64_t qlen = party_get_slot(party, SLOT_Q_LEN);
    if (qlen <= 0) return 0;
    if (qlen > MAX_QUEUE) qlen = MAX_QUEUE;
    int64_t refund = 0;
    for (int32_t i = 0; i < (int32_t)qlen; i++) {
        int64_t c = party_get_slot(party, SLOT_Q_COST_BASE + i);
        if (c > 0) refund += c;
        party_set_slot(base, party, SLOT_Q_IMP_BASE + i, 0);
        party_set_slot(base, party, SLOT_Q_COST_BASE + i, 0);
    }
    party_set_slot(base, party, SLOT_Q_LEN, 0);
    if (refund > 0x7fffffffLL) refund = 0x7fffffffLL;
    if (refund > 0) add_player_gold(base, (int32_t)refund);
    return (int32_t)refund;
}

static NOINLINE int start_or_queue_imp(uint8_t *base, const FiefState *st, uint8_t *party, int32_t imp_slot) {
    if (!is_player_fief(base, party) || is_village_looted(party)) return 0;
    const BldgDef *b = find_bldg(imp_slot);
    if (!b) return 0;
    int ev = eval_bldg(base, party, b);
    if (ev != 4 && ev != 5) return 0;

    int32_t cost = bldg_cost(base, party, b);
    if (player_gold(base) < cost) return 0;

    int64_t cur = party_get_slot(party, SLOT_CUR_IMP);
    if (cur <= 0) {
        remove_player_gold(base, cost);
        int32_t days = bldg_days(st, cost);
        party_set_slot(base, party, SLOT_CUR_IMP, (int64_t)imp_slot);
        party_set_slot(base, party, SLOT_IMP_END_HR, (int64_t)current_hours(base) + (int64_t)days * 24);
        return 1;
    }

    int64_t qlen = party_get_slot(party, SLOT_Q_LEN);
    if (qlen < 0) qlen = 0;
    if (qlen >= MAX_QUEUE) return 0;
    remove_player_gold(base, cost);
    party_set_slot(base, party, SLOT_Q_IMP_BASE + (int32_t)qlen, (int64_t)imp_slot);
    party_set_slot(base, party, SLOT_Q_COST_BASE + (int32_t)qlen, (int64_t)cost);
    party_set_slot(base, party, SLOT_Q_LEN, qlen + 1);
    return 1;
}

static void pop_queue_head(uint8_t *base, uint8_t *party, int32_t qlen) {
    for (int32_t i = 1; i < qlen; i++) {
        party_set_slot(base, party, SLOT_Q_IMP_BASE + i - 1, party_get_slot(party, SLOT_Q_IMP_BASE + i));
        party_set_slot(base, party, SLOT_Q_COST_BASE + i - 1, party_get_slot(party, SLOT_Q_COST_BASE + i));
    }
    party_set_slot(base, party, SLOT_Q_IMP_BASE + qlen - 1, 0);
    party_set_slot(base, party, SLOT_Q_COST_BASE + qlen - 1, 0);
    party_set_slot(base, party, SLOT_Q_LEN, (int64_t)(qlen - 1));
}

static NOINLINE void advance_queues_tick(uint8_t *base, const FiefState *st) {
    char msg[160];
    for (int32_t pid = CENTER_FIRST; pid < CENTER_END; pid++) {
        uint8_t *party = get_party(base, pid);
        if (!party) continue;
        int64_t qlen64 = party_get_slot(party, SLOT_Q_LEN);
        if (qlen64 <= 0) continue;

        /* Enemy captured the fief -> refund 100% of escrowed queue immediately. */
        if (!is_player_fief(base, party)) {
            int32_t ref = cancel_fief_queue(base, party);
            if (ref > 0) {
                int p = 0;
                p = buf_add(msg, p, sizeof(msg), "Lost fief build queue cancelled: refunded ");
                p = buf_add_int(msg, p, sizeof(msg), ref);
                p = buf_add(msg, p, sizeof(msg), " denars.");
                display_msg(base, msg, 0xffffbb44u);
            }
            continue;
        }

        if (is_village_looted(party)) continue;
        if (party_get_slot(party, SLOT_CUR_IMP) > 0) continue;

        int32_t qlen = (int32_t)(qlen64 > MAX_QUEUE ? MAX_QUEUE : qlen64);
        while (qlen > 0) {
            int32_t imp = (int32_t)party_get_slot(party, SLOT_Q_IMP_BASE);
            int32_t paid = (int32_t)party_get_slot(party, SLOT_Q_COST_BASE);
            pop_queue_head(base, party, qlen);
            qlen--;

            const BldgDef *b = find_bldg(imp);
            int valid = 0;
            if (b) {
                int64_t val = party_get_slot(party, b->slot);
                if (b->flags & BFLAG_PROSPECT) {
                    valid = (val == 0 && party_get_slot(party, 269) == 0);
                } else {
                    valid = (val != 1);
                }
                if (valid && (b->flags & BFLAG_MINE) && party_get_slot(party, SLOT_MINE_VEIN) < 5) {
                    valid = 0;
                }
            }

            if (!valid) {
                if (paid > 0) add_player_gold(base, paid);
                continue;
            }

            int32_t days = bldg_days(st, paid > 0 ? paid : bldg_cost(base, party, b));
            party_set_slot(base, party, SLOT_CUR_IMP, (int64_t)imp);
            party_set_slot(base, party, SLOT_IMP_END_HR, (int64_t)current_hours(base) + (int64_t)days * 24);

            int p = 0;
            p = buf_add(msg, p, sizeof(msg), "Started queued ");
            p = buf_add(msg, p, sizeof(msg), b->name);
            p = buf_add(msg, p, sizeof(msg), " in ");
            p = buf_add(msg, p, sizeof(msg), party_name(party));
            p = buf_add(msg, p, sizeof(msg), " (");
            p = buf_add_int(msg, p, sizeof(msg), days);
            p = buf_add(msg, p, sizeof(msg), days == 1 ? " day)." : " days).");
            display_msg(base, msg, 0xff88ff88u);
            break;
        }
    }
}

static NOINLINE void populate_lists(uint8_t *base, FiefState *st) {
    int32_t total_owned = 0, total_dmg = 0, fcnt = 0;
    int32_t sel_valid = 0;

    /* Order: Towns (3), Castles (2), Villages (4) */
    const int64_t order[3] = {3, 2, 4};
    for (int oi = 0; oi < 3; oi++) {
        for (int32_t pid = CENTER_FIRST; pid < CENTER_END; pid++) {
            uint8_t *party = get_party(base, pid);
            if (!is_player_fief(base, party)) continue;
            if (party_get_slot(party, SLOT_PARTY_TYPE) != order[oi]) continue;
            total_owned++;
            int dmg = count_damaged(base, party);
            total_dmg += dmg;
            int idle = (!is_village_looted(party) && party_get_slot(party, SLOT_CUR_IMP) <= 0);
            int pass = (st->filter_mode == 0) ||
                       (st->filter_mode == 1 && idle) ||
                       (st->filter_mode == 2 && dmg > 0);
            if (pass && fcnt < 152) {
                st->fief_ids[fcnt++] = (uint8_t)pid;
                if (pid == st->selected_fief) sel_valid = 1;
            }
        }
    }
    if (!sel_valid) {
        st->selected_fief = fcnt > 0 ? (int32_t)st->fief_ids[0] : 0;
    }
    st->fief_count = fcnt;

    /* Populate right-pane buildings for selected fief */
    int32_t rcnt = 0;
    uint8_t *sel = st->selected_fief > 0 ? get_party(base, st->selected_fief) : 0;
    if (sel && is_player_fief(base, sel)) {
        if (st->right_tab == 0) {
            /* Repairs first, then new builds sorted cheapest-first */
            for (int pass = 0; pass < 2; pass++) {
                int want = pass == 0 ? 5 : 4;
                int32_t start = rcnt;
                for (int i = 0; i < 40; i++) {
                    if (eval_bldg(base, sel, &BLDGS[i]) == want && rcnt < 48) {
                        st->row_imps[rcnt++] = BLDGS[i].slot;
                    }
                }
                /* Insertion sort slice by actual discounted cost */
                for (int32_t a = start + 1; a < rcnt; a++) {
                    uint16_t key = st->row_imps[a];
                    int32_t kc = bldg_cost(base, sel, find_bldg(key));
                    int32_t b = a - 1;
                    while (b >= start && bldg_cost(base, sel, find_bldg(st->row_imps[b])) > kc) {
                        st->row_imps[b + 1] = st->row_imps[b];
                        b--;
                    }
                    st->row_imps[b + 1] = key;
                }
            }
        } else if (st->right_tab == 1) {
            for (int i = 0; i < 40; i++) {
                if (eval_bldg(base, sel, &BLDGS[i]) == 3 && rcnt < 48) {
                    st->row_imps[rcnt++] = BLDGS[i].slot;
                }
            }
        } else {
            for (int i = 0; i < 40; i++) {
                if (eval_bldg(base, sel, &BLDGS[i]) == 1 && rcnt < 48) {
                    st->row_imps[rcnt++] = BLDGS[i].slot;
                }
            }
        }
    }
    st->row_count = rcnt;

    int64_t *regs = (int64_t *)(base + G_REGS_RVA);
    regs[0] = fcnt;
    regs[1] = st->selected_fief;
    regs[2] = sel ? party_get_slot(sel, SLOT_Q_LEN) : 0;
    if (regs[2] < 0) regs[2] = 0;
    if (regs[2] > MAX_QUEUE) regs[2] = MAX_QUEUE;
    regs[3] = rcnt;
    regs[4] = player_gold(base);
    regs[5] = st->filter_mode;
    regs[6] = st->right_tab;
    regs[7] = total_dmg;
    regs[8] = (sel && is_village_looted(sel)) ? 1 : 0;
    regs[9] = total_owned;

    char buf[160];
    int p;
    /* s3: Treasury */
    p = 0;
    p = buf_add(buf, p, sizeof(buf), "Treasury: ");
    p = buf_add_int(buf, p, sizeof(buf), regs[4]);
    p = buf_add(buf, p, sizeof(buf), " denars");
    set_str_reg(base, 3, buf);

    if (!sel) {
        set_str_reg(base, 0, total_owned ? "No matching fiefs" : "No fiefs owned");
        set_str_reg(base, 1, "");
        set_str_reg(base, 2, "Build Queue (Empty)");
        return;
    }

    /* s0: Selected fief full header */
    int64_t pt = party_get_slot(sel, SLOT_PARTY_TYPE);
    int32_t stw = (int32_t)party_get_slot(sel, SLOT_STEWARD_TRP);
    int32_t eng = troop_skill(base, stw, 8);
    p = 0;
    p = buf_add(buf, p, sizeof(buf), party_name(sel));
    p = buf_add(buf, p, sizeof(buf), pt == 3 ? "  (Town)  |  Steward Eng: " : (pt == 2 ? "  (Castle)  |  Steward Eng: " : "  (Village)  |  Steward Eng: "));
    p = buf_add_int(buf, p, sizeof(buf), eng);
    p = buf_add(buf, p, sizeof(buf), is_one_day_enabled(st) ? "  |  1-Day Build" : "");
    set_str_reg(base, 0, buf);

    /* s1: Active build status */
    int64_t cur = party_get_slot(sel, SLOT_CUR_IMP);
    p = 0;
    if (is_village_looted(sel)) {
        p = buf_add(buf, p, sizeof(buf), "Status: LOOTED (construction & queue paused until recovery)");
    } else if (cur > 0) {
        const BldgDef *cb = find_bldg((int32_t)cur);
        int64_t rem = party_get_slot(sel, SLOT_IMP_END_HR) - (int64_t)current_hours(base);
        int64_t days = rem / 24;
        if (days < 1) days = 1;
        p = buf_add(buf, p, sizeof(buf), "In Progress: ");
        p = buf_add(buf, p, sizeof(buf), cb ? cb->name : "Improvement");
        p = buf_add(buf, p, sizeof(buf), " - ");
        p = buf_add_int(buf, p, sizeof(buf), days);
        p = buf_add(buf, p, sizeof(buf), days == 1 ? " day left (cannot cancel)" : " days left (cannot cancel)");
    } else {
        p = buf_add(buf, p, sizeof(buf), "Status: IDLE - click any upgrade below to start immediately");
    }
    set_str_reg(base, 1, buf);

    /* s2: Queue header + escrowed gold */
    int64_t qesc = 0;
    for (int32_t i = 0; i < (int32_t)regs[2]; i++) {
        qesc += party_get_slot(sel, SLOT_Q_COST_BASE + i);
    }
    p = 0;
    p = buf_add(buf, p, sizeof(buf), "Waiting Queue (");
    p = buf_add_int(buf, p, sizeof(buf), regs[2]);
    p = buf_add(buf, p, sizeof(buf), "/16)");
    if (regs[2] > 0) {
        p = buf_add(buf, p, sizeof(buf), " - Paid Escrow: ");
        p = buf_add_int(buf, p, sizeof(buf), qesc);
        p = buf_add(buf, p, sizeof(buf), " d");
    }
    set_str_reg(base, 2, buf);
}

static NOINLINE void handle_bridge_cmd(uint8_t *base, FiefState *st, int32_t cmd, int32_t a1, int32_t a2) {
    (void)a2;
    int64_t *regs = (int64_t *)(base + G_REGS_RVA);
    char buf[160];

    if (cmd == 0) { /* INIT (a1==0 resets button table; a1==1 only refreshes header strings) */
        if (a1 == 0) {
            st->btn_count = 0;
            for (int i = 0; i < 152; ++i) st->fief_overlay[i] = 0;
        }
        populate_lists(base, st);
        set_str_reg(base, 20, "Fief & Build Queue Manager");
        set_str_reg(base, 21, "Next Idle");
        set_str_reg(base, 22, "Done");
        set_str_reg(base, 23, "All");
        set_str_reg(base, 24, "Idle");
        set_str_reg(base, 25, "Repairs");
        set_str_reg(base, 26, "Cancel Queue");
        set_str_reg(base, 27, "Available");
        set_str_reg(base, 28, "Locked");
        set_str_reg(base, 29, "Built");
        set_str_reg(base, 30, "Queue All");
        set_str_reg(base, 31, "Repair All Fiefs");
        set_str_reg(base, 32, "[Up]");
        set_str_reg(base, 33, "");
        return;
    }
    if (cmd == 1) { /* GET_FIEF_ROW(idx) */
        if (a1 < 0 || a1 >= st->fief_count) { regs[0] = -1; return; }
        int32_t pid = (int32_t)st->fief_ids[a1];
        uint8_t *party = get_party(base, pid);
        regs[0] = pid;
        regs[1] = (pid == st->selected_fief) ? 1 : 0;
        int64_t pt = party_get_slot(party, SLOT_PARTY_TYPE);
        int64_t cur = party_get_slot(party, SLOT_CUR_IMP);
        int64_t qlen = party_get_slot(party, SLOT_Q_LEN);
        int dmg = count_damaged(base, party);
        int looted = is_village_looted(party);

        int p0 = 0;
        p0 = buf_add(buf, p0, sizeof(buf), pid == st->selected_fief ? "> " : "  ");
        p0 = buf_add(buf, p0, sizeof(buf), pt == 3 ? "[T] " : (pt == 2 ? "[C] " : "[V] "));
        p0 = buf_add(buf, p0, sizeof(buf), party_name(party));
        set_str_reg(base, 0, buf);
        int p = 0;
        if (looted) {
            regs[2] = 2;
            p = buf_add(buf, p, sizeof(buf), "LOOTED");
        } else if (cur > 0) {
            regs[2] = 1;
            const BldgDef *cb = find_bldg((int32_t)cur);
            int64_t days = (party_get_slot(party, SLOT_IMP_END_HR) - (int64_t)current_hours(base)) / 24;
            if (days < 1) days = 1;
            p = buf_add(buf, p, sizeof(buf), cb ? cb->name : "Building");
            p = buf_add(buf, p, sizeof(buf), " (");
            p = buf_add_int(buf, p, sizeof(buf), days);
            p = buf_add(buf, p, sizeof(buf), "d)");
        } else {
            regs[2] = dmg > 0 ? 3 : 0;
            p = buf_add(buf, p, sizeof(buf), dmg > 0 ? "IDLE [! Repair]" : "IDLE");
        }
        if (qlen > 0) {
            p = buf_add(buf, p, sizeof(buf), " [+");
            p = buf_add_int(buf, p, sizeof(buf), qlen);
            p = buf_add(buf, p, sizeof(buf), " Q]");
        }
        set_str_reg(base, 1, buf);
        return;
    }
    if (cmd == 2) { /* GET_QUEUE_ROW(qidx) */
        uint8_t *sel = get_party(base, st->selected_fief);
        int64_t qlen = sel ? party_get_slot(sel, SLOT_Q_LEN) : 0;
        if (!sel || a1 < 0 || a1 >= (int32_t)qlen) { regs[0] = 0; return; }
        int32_t imp = (int32_t)party_get_slot(sel, SLOT_Q_IMP_BASE + a1);
        int32_t paid = (int32_t)party_get_slot(sel, SLOT_Q_COST_BASE + a1);
        const BldgDef *b = find_bldg(imp);
        regs[0] = imp;
        regs[1] = paid;
        int p = 0;
        p = buf_add_int(buf, p, sizeof(buf), a1 + 1);
        p = buf_add(buf, p, sizeof(buf), ". ");
        p = buf_add(buf, p, sizeof(buf), b ? b->name : "Improvement");
        p = buf_add(buf, p, sizeof(buf), "  (");
        p = buf_add_int(buf, p, sizeof(buf), paid);
        p = buf_add(buf, p, sizeof(buf), " d)");
        set_str_reg(base, 0, buf);
        return;
    }
    if (cmd == 3) { /* GET_BLDG_ROW(ridx) */
        uint8_t *sel = get_party(base, st->selected_fief);
        if (!sel || a1 < 0 || a1 >= st->row_count) { regs[0] = 0; return; }
        int32_t imp = (int32_t)st->row_imps[a1];
        const BldgDef *b = find_bldg(imp);
        if (!b) { regs[0] = 0; return; }
        int32_t cost = bldg_cost(base, sel, b);
        int32_t days = bldg_days(st, cost);
        int64_t val = party_get_slot(sel, b->slot);
        int32_t afford = (player_gold(base) >= cost && !is_village_looted(sel)) ? 1 : 0;
        int64_t cur = party_get_slot(sel, SLOT_CUR_IMP);
        if (cur > 0 && party_get_slot(sel, SLOT_Q_LEN) >= MAX_QUEUE) afford = 0;

        regs[0] = imp;
        regs[1] = cost;
        regs[2] = days;
        regs[3] = afford;
        regs[4] = (val > 1) ? 1 : 0;

        int p = 0;
        if (st->right_tab == 0) {
            if (val > 1) {
                p = buf_add(buf, p, sizeof(buf), "[Repair ");
                p = buf_add_int(buf, p, sizeof(buf), val * 10);
                p = buf_add(buf, p, sizeof(buf), "%] ");
            }
            p = buf_add(buf, p, sizeof(buf), b->name);
            p = buf_add(buf, p, sizeof(buf), " - ");
            p = buf_add_int(buf, p, sizeof(buf), cost);
            p = buf_add(buf, p, sizeof(buf), " d, ");
            p = buf_add_int(buf, p, sizeof(buf), days);
            p = buf_add(buf, p, sizeof(buf), "d   ");
            if (afford) {
                p = buf_add(buf, p, sizeof(buf), cur > 0 ? "[+ Queue]" : "[Build]");
            } else {
                p = buf_add(buf, p, sizeof(buf), is_village_looted(sel) ? "(Looted)" : (cur > 0 && party_get_slot(sel, SLOT_Q_LEN) >= MAX_QUEUE ? "(Queue Full)" : "(Low Gold)"));
            }
            set_str_reg(base, 0, buf);
            set_str_reg(base, 1, "");
        } else if (st->right_tab == 1) {
            p = buf_add(buf, p, sizeof(buf), b->name);
            p = buf_add(buf, p, sizeof(buf), " - Needs: ");
            int32_t stw = (int32_t)party_get_slot(sel, SLOT_STEWARD_TRP);
            int first = 1;
            for (int k = 0; k < 3; k++) {
                if (b->sk[k] == 0xff) break;
                int32_t have = troop_skill(base, stw, b->sk[k]);
                if (have < (int32_t)b->lv[k]) {
                    if (!first) p = buf_add(buf, p, sizeof(buf), ", ");
                    first = 0;
                    p = buf_add(buf, p, sizeof(buf), skill_short(b->sk[k]));
                    p = buf_add(buf, p, sizeof(buf), " ");
                    p = buf_add_int(buf, p, sizeof(buf), b->lv[k]);
                    p = buf_add(buf, p, sizeof(buf), "(");
                    p = buf_add_int(buf, p, sizeof(buf), have);
                    p = buf_add(buf, p, sizeof(buf), ")");
                }
            }
            if ((b->flags & BFLAG_MINE) && party_get_slot(sel, SLOT_MINE_VEIN) < 5) {
                if (!first) p = buf_add(buf, p, sizeof(buf), ", ");
                p = buf_add(buf, p, sizeof(buf), "Mineral Vein (Prospect first)");
            }
            set_str_reg(base, 0, buf);
            set_str_reg(base, 1, "");
        } else {
            p = buf_add(buf, p, sizeof(buf), b->name);
            p = buf_add(buf, p, sizeof(buf), "  (Built)");
            set_str_reg(base, 0, buf);
            set_str_reg(base, 1, "");
        }
        return;
    }
    if (cmd == 4) { /* SELECT_FIEF(idx) */
        if (a1 >= 0 && a1 < st->fief_count) st->selected_fief = (int32_t)st->fief_ids[a1];
        return;
    }
    if (cmd == 5) { /* SET_FILTER(mode) */
        if (a1 >= 0 && a1 <= 2) st->filter_mode = a1;
        return;
    }
    if (cmd == 6) { /* SET_TAB(tab) */
        if (a1 >= 0 && a1 <= 2) st->right_tab = a1;
        return;
    }
    if (cmd == 7) { /* NEXT_IDLE */
        int32_t cur_sel = st->selected_fief;
        int32_t first_idle = 0, next_idle = 0, passed = 0;
        for (int32_t pid = CENTER_FIRST; pid < CENTER_END; pid++) {
            uint8_t *party = get_party(base, pid);
            if (!is_player_fief(base, party)) continue;
            if (pid == cur_sel) { passed = 1; continue; }
            if (!is_village_looted(party) && party_get_slot(party, SLOT_CUR_IMP) <= 0) {
                if (!first_idle) first_idle = pid;
                if (passed && !next_idle) next_idle = pid;
            }
        }
        if (next_idle || first_idle) {
            st->selected_fief = next_idle ? next_idle : first_idle;
            if (st->filter_mode == 2) st->filter_mode = 1;
        }
        return;
    }
    /* A click may arrive after ownership, construction or damage changed. */
    if ((cmd >= 8 && cmd <= 10) || cmd == 12) {
        if (st->selected_fief <= 0) return;
        uint8_t *target = get_party(base, st->selected_fief);
        if (!is_player_fief(base, target)) return;
        if (st->filter_mode == 1 && (is_village_looted(target) || party_get_slot(target, SLOT_CUR_IMP) > 0)) return;
        if (st->filter_mode == 2 && !count_damaged(base, target)) return;
    }
    if (cmd == 8) { /* BUILD_OR_QUEUE(ridx) */
        uint8_t *sel = get_party(base, st->selected_fief);
        if (sel && a1 >= 0 && a1 < st->row_count) {
            start_or_queue_imp(base, st, sel, (int32_t)st->row_imps[a1]);
        }
        return;
    }
    if (cmd == 9) { /* CANCEL_QUEUE (waiting queue only, 100% refund) */
        uint8_t *sel = get_party(base, st->selected_fief);
        if (sel && is_player_fief(base, sel)) {
            int32_t ref = cancel_fief_queue(base, sel);
            if (ref > 0) {
                int p = 0;
                p = buf_add(buf, p, sizeof(buf), "Queue cancelled: refunded ");
                p = buf_add_int(buf, p, sizeof(buf), ref);
                p = buf_add(buf, p, sizeof(buf), " denars (100%).");
                display_msg(base, buf, 0xffffdd66u);
            }
        }
        return;
    }
    if (cmd == 10) { /* QUEUE_ALL_AVAILABLE (selected fief) */
        uint8_t *sel = get_party(base, st->selected_fief);
        if (!sel || !is_player_fief(base, sel) || is_village_looted(sel)) return;
        st->right_tab = 0;
        populate_lists(base, st);
        int added = 0;
        for (int32_t i = 0; i < st->row_count; i++) {
            if (start_or_queue_imp(base, st, sel, (int32_t)st->row_imps[i])) added++;
        }
        if (added > 0) {
            int p = 0;
            p = buf_add(buf, p, sizeof(buf), "Scheduled ");
            p = buf_add_int(buf, p, sizeof(buf), added);
            p = buf_add(buf, p, sizeof(buf), " upgrade(s).");
            display_msg(base, buf, 0xff88ff88u);
        }
        return;
    }
    if (cmd == 11) { /* REPAIR_ALL_FIEFS */
        int repaired = 0;
        for (int32_t pid = CENTER_FIRST; pid < CENTER_END; pid++) {
            uint8_t *party = get_party(base, pid);
            if (!is_player_fief(base, party) || is_village_looted(party)) continue;
            for (int i = 0; i < 40; i++) {
                if (eval_bldg(base, party, &BLDGS[i]) == 5) {
                    if (start_or_queue_imp(base, st, party, BLDGS[i].slot)) repaired++;
                }
            }
        }
        if (repaired > 0) {
            int p = 0;
            p = buf_add(buf, p, sizeof(buf), "Scheduled ");
            p = buf_add_int(buf, p, sizeof(buf), repaired);
            p = buf_add(buf, p, sizeof(buf), " repair(s) across your fiefs.");
            display_msg(base, buf, 0xff88ff88u);
        }
        return;
    }
    if (cmd == 12) { /* MOVE_QUEUE_UP(qidx) */
        uint8_t *sel = get_party(base, st->selected_fief);
        if (!sel || !is_player_fief(base, sel)) return;
        int64_t qlen = party_get_slot(sel, SLOT_Q_LEN);
        if (a1 >= 1 && a1 < (int32_t)qlen) {
            int64_t imp_a = party_get_slot(sel, SLOT_Q_IMP_BASE + a1);
            int64_t imp_b = party_get_slot(sel, SLOT_Q_IMP_BASE + a1 - 1);
            int64_t cst_a = party_get_slot(sel, SLOT_Q_COST_BASE + a1);
            int64_t cst_b = party_get_slot(sel, SLOT_Q_COST_BASE + a1 - 1);
            party_set_slot(base, sel, SLOT_Q_IMP_BASE + a1, imp_b);
            party_set_slot(base, sel, SLOT_Q_IMP_BASE + a1 - 1, imp_a);
            party_set_slot(base, sel, SLOT_Q_COST_BASE + a1, cst_b);
            party_set_slot(base, sel, SLOT_Q_COST_BASE + a1 - 1, cst_a);
        }
        return;
    }
    if (cmd == 13) { /* BIND_BTN(overlay_id, action_code) */
        if (a1 < 0 || a1 >= 65535) return;
        if ((a2 >> 8) == 8) {
            int idx = a2 & 255;
            if (idx < st->fief_count) st->fief_overlay[idx] = (uint16_t)(a1 + 1);
        } else if (st->btn_count < 80) {
            st->btns[st->btn_count].ovl = (uint16_t)a1;
            st->btns[st->btn_count].act = (uint16_t)a2;
            st->btn_count++;
        }
        return;
    }
    if (cmd == 14) { /* ON_CLICK(overlay_id) -> reg0: 0=none, 1=refresh, 2=close */
        regs[0] = 0;
        if (a1 < 0 || a1 >= 65535) return;
        for (int32_t i = 0; i < st->fief_count; i++) {
            if (st->fief_overlay[i] == a1 + 1) {
                st->selected_fief = st->fief_ids[i];
                regs[0] = 1;
                return;
            }
        }
        for (int32_t i = 0; i < st->btn_count; i++) {
            if (st->btns[i].ovl == (uint16_t)a1) {
                uint16_t act = st->btns[i].act;
                int32_t kind = (int32_t)(act >> 8);
                int32_t idx  = (int32_t)(act & 0xffu);
                if (kind == 1) { regs[0] = 2; return; } /* DONE */
                if (kind == 2) { handle_bridge_cmd(base, st, 7, 0, 0); regs[0] = 1; return; } /* NEXT_IDLE */
                if (kind == 3) { handle_bridge_cmd(base, st, 5, idx, 0); regs[0] = 1; return; } /* FILTER */
                if (kind == 4) { handle_bridge_cmd(base, st, 6, idx, 0); regs[0] = 1; return; } /* TAB */
                if (kind == 5) { handle_bridge_cmd(base, st, 9, 0, 0); regs[0] = 1; return; } /* CANCEL_QUEUE */
                if (kind == 6) { handle_bridge_cmd(base, st, 10, 0, 0); regs[0] = 1; return; } /* QUEUE_ALL */
                if (kind == 7) { handle_bridge_cmd(base, st, 11, 0, 0); regs[0] = 1; return; } /* REPAIR_ALL */
                if (kind == 9) { handle_bridge_cmd(base, st, 12, idx, 0); regs[0] = 1; return; } /* MOVE_UP */
                if (kind == 10) { handle_bridge_cmd(base, st, 8, idx, 0); regs[0] = 1; return; } /* BUILD_OR_QUEUE */
                return;
            }
        }
        return;
    }
}

/* mode 0: mbSentence::readStream(sentence, name_ptr, 0, base)
 * mode 1: mbPresentation::readStream(prsnt_idx, name_ptr, 0, base)
 * mode 2: mbSimpleTrigger::readStream(block, trig_idx, 0, base)
 * mode 3: mbSimpleTrigger::execute post-call(block, 0, 0, base)
 * mode 4: Steward consequence intercepted(block, 0, 0, base) -> 1 if handled
 * mode 5: Bridge command from prsnt_qol_fief_manager(cmd, arg1, arg2, base)
 * mode 6: mbMenu::readStream(block, name_ptr, 0, base) -> cache menu_center_improve
 */
uint64_t fief_manager(uint32_t mode, uint64_t a1, uint64_t a2, uint64_t a3, uint8_t *base) {
    if (!base) return 0;
    FiefState *st = (FiefState *)(base + FIEF_STATE_RVA);

    if (mode == 0) { /* mbSentence::readStream */
        uint8_t *sent = (uint8_t *)a1;
        const char *name = (const char *)a2;
        if (sent && str_eq(name, "dlga_steward_menu:villages_up")) {
            st->steward_sentence = sent;
            st->steward_conseq_block = sent + 0xf8;
            st->steward_orig_out = *(int32_t *)(sent + 0x158);
        }
        return 0;
    }

    if (mode == 1) { /* mbPresentation::readStream */
        const char *name = (const char *)a2;
        if (str_eq(name, "prsnt_qol_fief_manager") || str_eq(name, "qol_fief_manager")) {
            st->prsnt_idx = (int32_t)a1;
        }
        return 0;
    }

    if (mode == 2) { /* mbSimpleTrigger::readStream: match 12h improvement trigger by signature */
        uint8_t *blk = (uint8_t *)a1;
        if (!blk) return 0;
        uint8_t *stmts = *(uint8_t **)(blk + 0);
        int32_t count = *(int32_t *)(blk + 8);
        if (stmts && count >= 12 && count <= 30) {
            int has_124 = 0, has_125 = 0, has_607 = 0;
            for (int32_t i = 0; i < count; i++) {
                uint8_t *s = stmts + (uintptr_t)i * STMT_SIZE;
                uint32_t op = *(uint32_t *)(s + 0) & 0x3fffffffu;
                int32_t argc = *(int32_t *)(s + 4);
                if (op == 521u && argc == 3 && *(int64_t *)(s + 24) == 124) has_124 = 1;
                if (op == 521u && argc == 3 && *(int64_t *)(s + 24) == 125) has_125 = 1;
                if (op == 1u && argc >= 1 && (*(uint64_t *)(s + 8) == ((13ULL << 56) | 607ULL))) has_607 = 1;
            }
            if (has_124 && has_125 && has_607) {
                st->build_trigger_block = blk;
            }
        }
        typedef uint64_t (*cko_fn)(uint32_t, uint64_t, uint64_t, uint64_t, uint8_t *);
        ((cko_fn)(base + CKO_DISPATCH_RVA))(2, a1, a2, 0, base);
        return 0;
    }

    if (mode == 6) { /* mbMenu::readStream */
        const char *name = (const char *)a2;
        if (str_eq(name, "menu_center_improve") || str_eq(name, "center_improve")) {
            st->improve_menu_block = (void *)a1;
        }
        return 0;
    }

    int active = ((*(uint8_t *)(base + MASK_EXT_RVA) & MASK_FIEF_MANAGER) != 0) &&
                 (*(uint32_t *)(base + NET_MODE_RVA) == 0);

    /* CaptureState.cf_block is registered only after the script signature matches. */
    int ready = active && st->prsnt_idx == 61 && st->build_trigger_block &&
                st->improve_menu_block && *(void **)(base + 0x85a800u + 24);
    if (mode == 3) { /* Post simple_trigger */
        if (active && (void *)a1 == st->build_trigger_block) {
            advance_queues_tick(base, st);
        } else {
            typedef uint64_t (*cko_fn)(uint32_t, uint64_t, uint64_t, uint64_t, uint8_t *);
            ((cko_fn)(base + CKO_DISPATCH_RVA))(3, a1, 0, 0, base);
        }
        return 0;
    }

    if (mode == 4) { /* Steward "I want to build a fief improvement." clicked */
        if (!st->steward_sentence) return 0;
        st->pending_prsnt = 0;
        if (ready && st->steward_orig_out == 1883 && *(void **)(base + G_GAME_RVA)) {
            *(int32_t *)(st->steward_sentence + 0x158) = 998; /* steward_menu2 */
            *(int32_t *)(base + G_CONV_STATE_RVA) = 998;      /* 0x85c1e already copied outputState before calling consequences */
            /* Default selection to current town (global 271) if player owns it */
            int64_t *gbeg = *(int64_t **)(base + G_GLOBALS_RVA);
            int64_t *gend = *(int64_t **)(base + G_GLOBALS_RVA + 8);
            if (gbeg && gend > gbeg && (uintptr_t)(gend - gbeg) > 271u) {
                int32_t cur_town = (int32_t)gbeg[271];
                uint8_t *tp = get_party(base, cur_town);
                if (is_player_fief(base, tp)) st->selected_fief = cur_town;
            }
            st->filter_mode = 0;
            st->right_tab = 0;
            st->pending_prsnt = st->prsnt_idx;
            uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
            if (game) {
                ((void (*)(void *, int32_t, int32_t))(base + FN_PUSH_WINDOW))(game, 15, st->prsnt_idx);
            }
            return 1;
        }
        *(int32_t *)(st->steward_sentence + 0x158) = st->steward_orig_out;
        return 0;
    }

    if (mode == 5) { /* Bridge call from prsnt_qol_fief_manager */
        if (ready) {
            handle_bridge_cmd(base, st, (int32_t)a1, (int32_t)a2, (int32_t)a3);
        }
        return 1;
    }

    return 0;
}
