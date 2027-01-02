/* Templar Custom Knighthood Order integration (Bit 11, Pendor Enhanced, single-player only):
 * - Exposes all 10 itm_qolt_* items in the vanilla Steward CKO Wardrobe (top-tier categories)
 *   with cheap (~1,875-3,000d) & fast (1-day) forge cost/time via native item slots 65..67.
 * - Accelerates vanilla companion CKO training (simple_trigger[10], 18h) so both CKO Knights
 *   and CKO Sergeants train smoothly up to companion-level stats (63 STR/AGI, 10 combat/riding
 *   skills, 699 weapon proficiencies) in ~1-2 in-game weeks.
 * - Adds steady daily CKO Chapter garrison growth (+4 Knights, +6 Sergeants/day per player-owned
 *   CKO Chapter, capped at 100 each) during simple_trigger[18] (24h).
 * - Leaves Rifle/Lightsaber strictly excluded (prefix check "itm_qolt_"), zero edits to scripts.txt.
 */
#include <stdint.h>

#define CKO_STATE_RVA        0x85a740u
#define MASK_HI_RVA          0x859f02u
#define MASK_TEMPLAR         0x08u /* Bit 11 */
#define NET_MODE_RVA         (0x6dca10u + 0x4f68u)
#define G_GAME_RVA           0x697e40u
#define G_ITEMKINDS_RVA      0x697e30u
#define G_NUM_ITEMS_RVA      0x697e74u

#define FN_IS_VALID_PARTY    0x10dcb0u
#define FN_GET_PARTY         0x10dd40u
#define FN_FORCE_ADD_MEMBERS 0x1fa8c0u
#define FN_SLOTS_SET         0x24ea10u
#define FN_TROOP_GET_SKILL   0x28b9d0u
#define FN_TROOP_SET_SKILL   0x28c040u

#define STMT_SIZE            0x110u
#define ITEM_SIZE            0x770u
#define TROOP_SIZE           0xa28u
#define STACK_SIZE           0x1cu

#define TRP_CKO_KNIGHT       347
#define TRP_CKO_SERGEANT     404
#define TRP_COMP_FIRST       505
#define TRP_COMP_END         525
#define TRP_CKO_KNIGHT_SAVE  1166
#define TRP_CKO_SERG_SAVE    1167

#define TOWN_CASTLE_FIRST    22
#define TOWN_CASTLE_END      80
#define CHAPTER_CAP          100

typedef struct {
    void    *wardrobe_block;    /* +0  (0x85a740) */
    uint8_t *wardrobe_stmt;     /* +8  (0x85a748) */
    int64_t  wardrobe_orig_end; /* +16 (0x85a750) */
    void    *train_trig_block;  /* +24 (0x85a758) */
    void    *daily_trig_block;  /* +32 (0x85a760) */
} CkoState;
_Static_assert(sizeof(CkoState) <= 0x85a800u - CKO_STATE_RVA, "Overlaps CaptureState");

static inline uint32_t stmt_op(const uint8_t *s) { return *(const uint32_t *)(s + 0) & 0x3fffffffu; }
static inline int32_t  stmt_argc(const uint8_t *s) { return *(const int32_t *)(s + 4); }
static inline int64_t  stmt_arg(const uint8_t *s, int k) { return *(const int64_t *)(s + 8 + k * 8); }

static int is_qolt_item(const uint8_t *item_kind) {
    const char *id = *(const char *const *)(item_kind + 0x98);
    if (!id) return 0;
    const char pref[] = "itm_qolt_";
    for (int i = 0; i < 9; i++) {
        if (id[i] != pref[i]) return 0;
    }
    return 1;
}

static int64_t vec_get_slot(const uint8_t *slots_vec, int32_t slot) {
    if (!slots_vec || slot < 0) return 0;
    const int64_t *beg = *(const int64_t *const *)(slots_vec + 0);
    const int64_t *end = *(const int64_t *const *)(slots_vec + 8);
    if (!beg || end <= beg) return 0;
    if ((uintptr_t)slot >= (uintptr_t)(end - beg)) return 0;
    return beg[slot];
}

static void vec_set_slot(uint8_t *base, uint8_t *slots_vec, int32_t slot, int64_t val) {
    if (!slots_vec || slot < 0) return;
    ((void (*)(void *, int32_t, const int64_t *))(base + FN_SLOTS_SET))(slots_vec, slot, &val);
}

static uint8_t *get_troop(uint8_t *base, int32_t id) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game || id < 0) return 0;
    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t n = *(int32_t *)(game + 0x13e78);
    if (!troops || id >= n) return 0;
    return troops + (uintptr_t)id * TROOP_SIZE;
}

static void prepare_wardrobe_hook(uint8_t *base, CkoState *st, int active) {
    if (!st->wardrobe_stmt) return;
    if (!active) {
        *(int64_t *)(st->wardrobe_stmt + 24) = st->wardrobe_orig_end;
        return;
    }
    uint8_t *items = *(uint8_t **)(base + G_ITEMKINDS_RVA);
    int32_t count = *(int32_t *)(base + G_NUM_ITEMS_RVA);
    if (!items || count <= 1651 || count > 8192) {
        *(int64_t *)(st->wardrobe_stmt + 24) = st->wardrobe_orig_end;
        return;
    }
    *(int64_t *)(st->wardrobe_stmt + 24) = (int64_t)((4ULL << 56) | (uint64_t)(uint32_t)count);
    for (int32_t id = 1651; id < count; id++) {
        uint8_t *ik = items + (uintptr_t)id * ITEM_SIZE;
        if (!is_qolt_item(ik)) continue;
        /* High value places all 10 Templar pieces at the top of the Steward's top-tier
           wardrobe categories; slots 65..67 unlock them and keep forge cost cheap (~2k) & fast (1d). */
        *(int32_t *)(ik + 0x6d0) = 95000;
        vec_set_slot(base, ik + 0x120, 65, 1);
        vec_set_slot(base, ik + 0x120, 66, 250);
        vec_set_slot(base, ik + 0x120, 67, 250);
    }
}

static void train_one_cko_troop(uint8_t *base, uint8_t *trainer, uint8_t *live, uint8_t *save) {
    typedef int32_t (*get_skl_fn)(void *, int32_t);
    typedef void (*set_skl_fn)(void *, int32_t, int32_t);
    get_skl_fn get_skl = (get_skl_fn)(base + FN_TROOP_GET_SKILL);
    set_skl_fn set_skl = (set_skl_fn)(base + FN_TROOP_SET_SKILL);

    /* Raise STR & AGI by +5 per 18h tick up to trainer's value (capped at 63). */
    for (int a = 0; a < 2; a++) {
        int32_t cap = *(int32_t *)(trainer + 0x140 + a * 4);
        if (cap > 63) cap = 63;
        int32_t cur = *(int32_t *)(live + 0x140 + a * 4);
        if (cur < cap) {
            cur += 5;
            if (cur > cap) cur = cap;
            *(int32_t *)(live + 0x140 + a * 4) = cur;
        }
        *(int32_t *)(save + 0x140 + a * 4) = *(int32_t *)(live + 0x140 + a * 4);
    }
    /* Sync INT & CHA into save too */
    for (int a = 2; a < 4; a++) {
        *(int32_t *)(save + 0x140 + a * 4) = *(int32_t *)(live + 0x140 + a * 4);
    }

    /* Raise combat, riding, and trainer skills by +2 per 18h tick up to trainer's skill (max 10). */
    static const uint8_t skills[10] = { 17, 23, 24, 25, 26, 27, 33, 34, 35, 36 };
    for (int i = 0; i < 10; i++) {
        int32_t s = skills[i];
        int32_t cap = get_skl(trainer, s);
        if (cap > 10) cap = 10;
        int32_t cur = get_skl(live, s);
        if (cur < cap) {
            cur += 2;
            if (cur > cap) cur = cap;
            set_skl(live, s, cur);
        }
        set_skl(save, s, get_skl(live, s));
    }

    /* Raise all 7 weapon proficiencies by +60 per 18h tick up to trainer's proficiency (max 699). */
    for (int w = 0; w < 7; w++) {
        float cap = *(float *)(trainer + 0x168 + w * 4);
        if (cap > 699.0f) cap = 699.0f;
        float cur = *(float *)(live + 0x168 + w * 4);
        if (cur < cap) {
            cur += 60.0f;
            if (cur > cap) cur = cap;
            *(float *)(live + 0x168 + w * 4) = cur;
        }
        *(float *)(save + 0x168 + w * 4) = *(float *)(live + 0x168 + w * 4);
    }
}

static void fast_train_cko_tick(uint8_t *base) {
    uint8_t *trainer = 0;
    for (int32_t id = TRP_COMP_FIRST; id < TRP_COMP_END; id++) {
        uint8_t *t = get_troop(base, id);
        if (t && vec_get_slot(t + 0xa08, 152) == 9) {
            trainer = t;
            break;
        }
    }
    if (!trainer) return;
    uint8_t *kn = get_troop(base, TRP_CKO_KNIGHT);
    uint8_t *kns = get_troop(base, TRP_CKO_KNIGHT_SAVE);
    uint8_t *sg = get_troop(base, TRP_CKO_SERGEANT);
    uint8_t *sgs = get_troop(base, TRP_CKO_SERG_SAVE);
    if (kn && kns) train_one_cko_troop(base, trainer, kn, kns);
    if (sg && sgs) train_one_cko_troop(base, trainer, sg, sgs);
}

static int32_t count_party_members(const uint8_t *party, int32_t troop_no) {
    const uint8_t *stacks = *(const uint8_t *const *)(party + 0x160);
    int32_t n = *(const int32_t *)(party + 0x178);
    if (!stacks || n <= 0) return 0;
    int32_t total = 0;
    for (int32_t i = 0; i < n; i++) {
        const uint8_t *st = stacks + (uintptr_t)i * STACK_SIZE;
        if (*(const int32_t *)(st + 4) == troop_no && *(const uint32_t *)(st + 8) == 0u) {
            total += *(const int32_t *)(st + 0);
        }
    }
    return total;
}

static void chapter_growth_tick(uint8_t *base) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return;
    int32_t player_trp = *(int32_t *)(game + 0x42c);
    typedef uint8_t (*is_valid_fn)(void *, int32_t);
    typedef uint8_t *(*get_party_fn)(void *, int32_t);
    typedef void (*add_members_fn)(void *, int32_t, int32_t, int32_t, int32_t);
    is_valid_fn is_valid = (is_valid_fn)(base + FN_IS_VALID_PARTY);
    get_party_fn get_party = (get_party_fn)(base + FN_GET_PARTY);
    add_members_fn add_members = (add_members_fn)(base + FN_FORCE_ADD_MEMBERS);

    for (int32_t pid = TOWN_CASTLE_FIRST; pid < TOWN_CASTLE_END; pid++) {
        if (!is_valid(game, pid)) continue;
        uint8_t *party = get_party(game, pid);
        if (!party) continue;
        int64_t ptype = vec_get_slot(party + 0x52d0, 0);
        if (ptype != 2 && ptype != 3) continue; /* castle or town */
        if (vec_get_slot(party + 0x52d0, 7) != (int64_t)player_trp) continue;
        if (vec_get_slot(party + 0x52d0, 289) != (int64_t)TRP_CKO_KNIGHT) continue; /* CKO Chapter */

        int32_t cur_k = count_party_members(party, TRP_CKO_KNIGHT);
        if (cur_k < CHAPTER_CAP) {
            int32_t add_k = CHAPTER_CAP - cur_k;
            if (add_k > 4) add_k = 4;
            add_members(party, TRP_CKO_KNIGHT, add_k, 0, 0);
        }
        int32_t cur_s = count_party_members(party, TRP_CKO_SERGEANT);
        if (cur_s < CHAPTER_CAP) {
            int32_t add_s = CHAPTER_CAP - cur_s;
            if (add_s > 6) add_s = 6;
            add_members(party, TRP_CKO_SERGEANT, add_s, 0, 0);
        }
    }
}

static uint64_t sell_regular_prisoners(uint8_t *base, uint8_t *game, uint8_t *party) {
    if (!game || !party) return 0;
    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t n_troops = *(int32_t *)(game + 0x13e78);
    if (!troops || n_troops <= 0) return 0;
    typedef void *(*remove_stack_fn)(void *, void *, int32_t, void *);
    remove_stack_fn remove_stack = (remove_stack_fn)(base + 0x1f9c10u);

    int64_t total_gold = 0;
    int32_t idx = *(int32_t *)(party + 0x178);
    while (--idx >= 0) {
        uint8_t *stacks = *(uint8_t **)(party + 0x160);
        if (!stacks) break;
        uint8_t *st = stacks + (uintptr_t)idx * STACK_SIZE;
        if ((*(uint32_t *)(st + 8) & 1u) == 0u) continue;
        int32_t tid = *(int32_t *)(st + 4);
        if (tid < 0 || tid >= n_troops) continue;
        uint8_t *trp = troops + (uintptr_t)tid * TROOP_SIZE;
        if ((*(uint64_t *)(trp + 0x128) & 0x10ULL) != 0ULL) continue;
        int32_t qty = *(int32_t *)(st + 0);
        if (qty <= 0) continue;
        int32_t lvl = *(int32_t *)(trp + 0x198);
        int32_t p = lvl + 10;
        int32_t price = (((p * p) / 6) * 85) / 100;
        total_gold += (int64_t)price * (int64_t)qty;
        uint8_t removed[STACK_SIZE];
        remove_stack(party, removed, idx, 0);
    }
    if (total_gold <= 0) return 0;
    int32_t player_id = *(int32_t *)(game + 0x42c);
    if (player_id >= 0 && player_id < n_troops) {
        uint8_t *player = troops + (uintptr_t)player_id * TROOP_SIZE;
        int64_t gold = (int64_t)(*(int32_t *)(player + 0x4a0)) + total_gold;
        if (gold > 0x7fffffffLL) gold = 0x7fffffffLL;
        *(int32_t *)(player + 0x4a0) = (int32_t)gold;
    }
    return (uint64_t)total_gold;
}

/* mode 0: mbScript::readStream for prepare_dummy_and_wardrobe_for_upgrade (a1=block)
 * mode 1: pre-exec of prepare_dummy_and_wardrobe_for_upgrade (a1=block) -> always returns 0
 * mode 2: mbSimpleTrigger::readStream (a1=block, a2=trig_idx)
 * mode 3: post-exec of cached CKO simple trigger (a1=block)
 * mode 4: Party screen F8 sell all regular prisoners (a1=game, a2=party)
 */
uint64_t cko_templar(uint32_t mode, uint64_t a1, uint64_t a2, uint64_t a3, uint8_t *base) {
    (void)a3;
    if (!base) return 0;
    if (mode == 4) {
        return sell_regular_prisoners(base, (uint8_t *)(uintptr_t)a1, (uint8_t *)(uintptr_t)a2);
    }
    CkoState *st = (CkoState *)(base + CKO_STATE_RVA);

    if (mode == 0) {
        uint8_t *blk = (uint8_t *)(uintptr_t)a1;
        if (!blk) return 0;
        uint8_t *stmts = *(uint8_t **)(blk + 0);
        int32_t count = *(int32_t *)(blk + 8);
        if (!stmts || count < 10) return 0;
        for (int32_t i = 0; i < count; i++) {
            uint8_t *s = stmts + (uintptr_t)i * STMT_SIZE;
            if (stmt_op(s) == 6u && stmt_argc(s) == 3 &&
                stmt_arg(s, 1) == 0 && ((uint64_t)stmt_arg(s, 2) & 0xffffffffULL) == 1572ULL) {
                st->wardrobe_block = blk;
                st->wardrobe_stmt = s;
                st->wardrobe_orig_end = stmt_arg(s, 2);
                break;
            }
        }
        return 0;
    }

    if (mode == 2) {
        uint8_t *blk = (uint8_t *)(uintptr_t)a1;
        if (!blk) return 0;
        uint8_t *stmts = *(uint8_t **)(blk + 0);
        int32_t count = *(int32_t *)(blk + 8);
        if (!stmts || count <= 0) return 0;
        if (a2 == 10u && count >= 140 && count <= 170) {
            int has_trainer = 0, has_knight_raise = 0;
            for (int32_t i = 0; i < count; i++) {
                uint8_t *s = stmts + (uintptr_t)i * STMT_SIZE;
                uint32_t op = stmt_op(s);
                int32_t argc = stmt_argc(s);
                if (op == 540u && argc == 3 && stmt_arg(s, 1) == 152 && stmt_arg(s, 2) == 9) has_trainer = 1;
                if (op == 1520u && argc == 3 && ((uint64_t)stmt_arg(s, 0) == ((5ULL << 56) | (uint64_t)TRP_CKO_KNIGHT))) has_knight_raise = 1;
            }
            if (has_trainer && has_knight_raise) st->train_trig_block = blk;
        } else if (a2 == 18u && count >= 30 && count <= 60) {
            for (int32_t i = 0; i < count; i++) {
                uint8_t *s = stmts + (uintptr_t)i * STMT_SIZE;
                if (stmt_op(s) == 1u && stmt_argc(s) >= 3 &&
                    ((uint64_t)stmt_arg(s, 0) == ((13ULL << 56) | 689ULL)) &&
                    ((uint64_t)stmt_arg(s, 1) == ((5ULL << 56) | (uint64_t)TRP_CKO_KNIGHT)) &&
                    ((uint64_t)stmt_arg(s, 2) == ((5ULL << 56) | (uint64_t)TRP_CKO_KNIGHT_SAVE))) {
                    st->daily_trig_block = blk;
                    break;
                }
            }
        }
        return 0;
    }

    int active = ((*(uint8_t *)(base + MASK_HI_RVA) & MASK_TEMPLAR) != 0) &&
                 (*(uint32_t *)(base + NET_MODE_RVA) == 0);

    if (mode == 1) {
        prepare_wardrobe_hook(base, st, active);
        return 0;
    }

    if (mode == 3 && active) {
        void *blk = (void *)(uintptr_t)a1;
        if (blk && blk == st->train_trig_block) {
            fast_train_cko_tick(base);
        } else if (blk && blk == st->daily_trig_block) {
            chapter_growth_tick(base);
        }
    }

    return 0;
}
