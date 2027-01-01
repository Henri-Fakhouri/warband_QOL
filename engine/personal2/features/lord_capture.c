/* Guaranteed capture of capturable lords/unique spawns + no escapes from player party or owned fiefs. */
#include <stdint.h>

#define STATE_RVA         0x85a800u
#define FIEF_STATE_RVA    0x85a840u
#define FIEF_DISPATCH_RVA 0x862400u
#define AUTO_STATE_RVA    0x85a6a0u
#define AUTO_DISPATCH_RVA 0x867000u
#define CKO_STATE_RVA     0x85a740u
#define CKO_DISPATCH_RVA  0x869000u
#define QOLF_MAGIC        0x514f4c46LL
#define MASK_EXT_RVA      0x859f05u
#define MASK_LORD_CAPTURE 0x02u /* Bit 17 */
#define NET_MODE_RVA      (0x6dca10u + 0x4f68u)
#define G_GAME_RVA        0x697e40u
#define FN_IS_VALID_PARTY 0x10dcb0u
#define FN_GET_PARTY      0x10dd40u

#define STMT_SIZE         0x110u
#define OP_NEG_GE         0x8000001eu
#define OP_VAL_ADD        2105u
#define OP_VAL_MUL        2107u
#define OP_ASSIGN         2133u
#define OP_RAND_RANGE     2136u
#define OP_SKILL_LVL      2170u
#define TRP_PLAYER        (5ULL << 56)

typedef struct {
    void    *tv_block;
    uint8_t *tv_stmt;
    int64_t  tv_orig;
    void    *cf_block;
    uint8_t *cf_stmt;
    int64_t  cf_orig;
    void    *party_block;
} CaptureState;

static int str_eq(const char *a, const char *b) {
    if (!a || !b) return 0;
    for (;;) {
        char ca = *a++;
        char cb = *b++;
        if (ca != cb) return 0;
        if (ca == 0) return 1;
    }
}

static inline uint32_t stmt_op(const uint8_t *s) { return *(const uint32_t *)(s + 0); }
static inline int32_t  stmt_argc(const uint8_t *s) { return *(const int32_t *)(s + 4); }
static inline int64_t  stmt_arg(const uint8_t *s, int k) { return *(const int64_t *)(s + 8 + k * 8); }

static uint8_t *find_escape_stmt(uint8_t *block, int allow_plain_rand) {
    if (!block) return 0;
    uint8_t *stmts = *(uint8_t **)(block + 0);
    int32_t count = *(int32_t *)(block + 8);
    if (!stmts || count < 3) return 0;

    for (int32_t i = 1; i + 1 < count; i++) {
        uint8_t *cur = stmts + (uintptr_t)i * STMT_SIZE;
        uint8_t *nxt = cur + STMT_SIZE;
        if (stmt_op(cur) != OP_NEG_GE || stmt_argc(cur) != 2) continue;
        int64_t thresh = stmt_arg(cur, 1);
        if (thresh < 1 || thresh > 99) continue;
        if (stmt_op(nxt) != OP_ASSIGN || stmt_argc(nxt) != 2 || stmt_arg(nxt, 1) != 1) continue;

        int64_t roll_var = stmt_arg(cur, 0);

        /* Pattern 1: PoP / Pendor Enhanced Prisoner Management roll:
         *   store_skill_level(pm, 2, trp_player)
         *   val_mul(pm, k)           [k > 0]
         *   val_add(roll, pm)
         *   neg|ge(roll, thresh)
         *   assign(escaped, 1)
         */
        if (i >= 3) {
            uint8_t *s_add = cur - STMT_SIZE;
            uint8_t *s_mul = s_add - STMT_SIZE;
            uint8_t *s_skl = s_mul - STMT_SIZE;
            if (stmt_op(s_skl) == OP_SKILL_LVL && stmt_argc(s_skl) == 3 &&
                stmt_arg(s_skl, 1) == 2 && (uint64_t)stmt_arg(s_skl, 2) == TRP_PLAYER &&
                stmt_op(s_mul) == OP_VAL_MUL && stmt_argc(s_mul) == 2 &&
                stmt_arg(s_mul, 0) == stmt_arg(s_skl, 0) && stmt_arg(s_mul, 1) > 0 &&
                stmt_op(s_add) == OP_VAL_ADD && stmt_argc(s_add) == 2 &&
                stmt_arg(s_add, 0) == roll_var && stmt_arg(s_add, 1) == stmt_arg(s_skl, 0)) {
                return cur;
            }
        }

        /* Pattern 2: Native cf_check_hero_can_escape_from_player:
         *   store_random_in_range(roll, 0, 100)
         *   neg|ge(roll, thresh)
         *   assign(escaped, 1)
         */
        if (allow_plain_rand) {
            uint8_t *s_rnd = cur - STMT_SIZE;
            if (stmt_op(s_rnd) == OP_RAND_RANGE && stmt_argc(s_rnd) == 3 &&
                stmt_arg(s_rnd, 0) == roll_var &&
                stmt_arg(s_rnd, 1) == 0 && stmt_arg(s_rnd, 2) == 100) {
                return cur;
            }
        }
    }
    return 0;
}

static int is_player_protected_party(uint8_t *base, int64_t party_id) {
    if (party_id == 0) return 1; /* p_main_party */
    if (party_id < 0 || party_id > 0x7fffffffLL) return 0;

    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return 0;

    typedef uint8_t (*is_valid_fn)(void *, int32_t);
    typedef uint8_t *(*get_party_fn)(void *, int32_t);
    if (!((is_valid_fn)(base + FN_IS_VALID_PARTY))(game, (int32_t)party_id)) return 0;

    uint8_t *party = ((get_party_fn)(base + FN_GET_PARTY))(game, (int32_t)party_id);
    if (!party) return 0;

    int64_t *slots_begin = *(int64_t **)(party + 0x52d0);
    int64_t *slots_end   = *(int64_t **)(party + 0x52d8);
    if (!slots_begin || slots_end <= slots_begin) return 0;
    if ((uintptr_t)(slots_end - slots_begin) <= 7u) return 0;

    int64_t ptype = slots_begin[0]; /* slot_party_type: 2 = spt_castle, 3 = spt_town */
    int64_t lord  = slots_begin[7]; /* slot_town_lord */
    int32_t player_trp = *(int32_t *)(game + 0x42c);
    if ((ptype == 2 || ptype == 3) && lord == (int64_t)player_trp) return 1;
    return 0;
}

/* mode 0: mbMenu::readStream(block, name, 0, base)
 * mode 1: mbScript::readStream(block, name, 0, base)
 * mode 2: mbStatementBlock::execute(block, params, num_params, base) -> 1 to skip execution & return true
 */
uint64_t lord_capture(uint32_t mode, void *block, void *arg3, uint32_t arg4, uint8_t *base) {
    if (!base || !block) return 0;
    CaptureState *st = (CaptureState *)(base + STATE_RVA);

    if (mode == 0) {
        const char *name = (const char *)arg3;
        if (str_eq(name, "menu_total_victory") || str_eq(name, "total_victory")) {
            uint8_t *stmt = find_escape_stmt((uint8_t *)block, 0);
            if (stmt) {
                st->tv_block = block;
                st->tv_stmt  = stmt;
                st->tv_orig  = stmt_arg(stmt, 1);
            }
        } else if (str_eq(name, "menu_center_improve") || str_eq(name, "center_improve")) {
            typedef uint64_t (*fief_fn)(uint32_t, uint64_t, uint64_t, uint64_t, uint8_t *);
            ((fief_fn)(base + FIEF_DISPATCH_RVA))(6, (uint64_t)(uintptr_t)block, (uint64_t)(uintptr_t)name, 0, base);
        }
        return 0;
    }

    if (mode == 1) {
        const char *name = (const char *)arg3;
        if (str_eq(name, "cf_check_hero_can_escape_from_player")) {
            uint8_t *stmt = find_escape_stmt((uint8_t *)block, 1);
            if (stmt) {
                st->cf_block = block;
                st->cf_stmt  = stmt;
                st->cf_orig  = stmt_arg(stmt, 1);
            }
        } else if (str_eq(name, "randomly_make_prisoner_heroes_escape_from_party")) {
            st->party_block = block;
        } else if (str_eq(name, "kt_party_calculate_strength")) {
            *(void **)(base + AUTO_STATE_RVA) = block;
        } else if (str_eq(name, "prepare_dummy_and_wardrobe_for_upgrade")) {
            typedef uint64_t (*cko_fn)(uint32_t, uint64_t, uint64_t, uint64_t, uint8_t *);
            ((cko_fn)(base + CKO_DISPATCH_RVA))(0, (uint64_t)(uintptr_t)block, 0, 0, base);
        }
        return 0;
    }

    if (mode == 2) {
        typedef uint64_t (*fief_fn)(uint32_t, uint64_t, uint64_t, uint64_t, uint8_t *);
        void *steward_blk = *(void **)(base + FIEF_STATE_RVA);
        if (block == steward_blk) {
            return ((fief_fn)(base + FIEF_DISPATCH_RVA))(4, (uint64_t)(uintptr_t)block, 0, 0, base);
        }
        void *kt_blk = *(void **)(base + AUTO_STATE_RVA);
        if (block == kt_blk) {
            return ((fief_fn)(base + AUTO_DISPATCH_RVA))(0, (uint64_t)(uintptr_t)arg3, (uint64_t)arg4, 0, base);
        }
        void *cko_blk = *(void **)(base + CKO_STATE_RVA);
        if (block == cko_blk) {
            return ((fief_fn)(base + CKO_DISPATCH_RVA))(1, (uint64_t)(uintptr_t)block, 0, 0, base);
        }
        if (block == st->cf_block && arg4 >= 2 && arg3) {
            int64_t *params = (int64_t *)arg3;
            if (params[0] == QOLF_MAGIC) {
                uint64_t a1 = arg4 >= 3 ? (uint64_t)params[2] : 0;
                uint64_t a2 = arg4 >= 4 ? (uint64_t)params[3] : 0;
                return ((fief_fn)(base + FIEF_DISPATCH_RVA))(5, (uint64_t)params[1], a1, a2, base);
            }
        }

        int active = ((*(uint8_t *)(base + MASK_EXT_RVA) & MASK_LORD_CAPTURE) != 0) &&
                     (*(uint32_t *)(base + NET_MODE_RVA) == 0);

        if (block == st->tv_block && st->tv_stmt) {
            *(int64_t *)(st->tv_stmt + 16) = active ? 0 : st->tv_orig;
            return 0;
        }
        if (block == st->cf_block && st->cf_stmt) {
            *(int64_t *)(st->cf_stmt + 16) = active ? 0 : st->cf_orig;
            return 0;
        }
        if (block == st->party_block && active) {
            int64_t *params = (int64_t *)arg3;
            if (arg4 >= 2 && params && is_player_protected_party(base, params[0])) {
                return 1;
            }
        }
    }

    return 0;
}
