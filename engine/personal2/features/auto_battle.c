/* Player Auto-Battle Overhaul (Bit 19):
 * - Includes the player (trp_player) and scales companions from all live attributes,
 *   combat skills, and peak weapon proficiency (with soft caps so STR 1000 stays strong
 *   without turning every fight into a 100% curb stomp).
 * - Secret Custom Knighthood Order (CKO) boost (trp_player_knight 347 & trp_player_sergeant 404):
 *   live-stat rating x2.2 / x1.75, high defense floor, and 2x strike dodge.
 * - Real party Surgery (skl 10) in inflictCasualtiesToPartyGroup for p_main_party.
 * - Fixes companion 1-hit KO (0x115f2a) to scale HP damage with Ironflesh.
 * - Applies party Tactics (skl 15) (+3%/lvl) and strength-weighted armor mitigation.
 * - Leaves Noldor (fac_27) multipliers, enemy parties, and AI-vs-AI battles 100% untouched.
 */
#include <stdint.h>

#define AUTO_STATE_RVA       0x85a6a0u
#define MASK_EXT_RVA         0x859f05u
#define MASK_AUTO_BATTLE     0x20u /* Bit 21 */
#define NET_MODE_RVA         (0x6dca10u + 0x4f68u)
#define G_GAME_RVA           0x697e40u
#define G_REGS_RVA           0x6dcc80u

#define FN_IS_VALID_PARTY    0x10dcb0u
#define FN_GET_PARTY         0x10dd40u
#define FN_PARTY_GET_SKILL   0x1f26f0u
#define FN_TROOP_GET_SKILL   0x28b9d0u

#define SKL_SURGERY          10
#define SKL_TACTICS          15
#define SKL_HORSE_ARCHERY    23
#define SKL_RIDING           24
#define SKL_ATHLETICS        25
#define SKL_SHIELD           26
#define SKL_WEAPON_MASTER    27
#define SKL_POWER_DRAW       33
#define SKL_POWER_THROW      34
#define SKL_POWER_STRIKE     35
#define SKL_IRONFLESH        36

#define TRP_CKO_KNIGHT       347
#define TRP_CKO_SERGEANT     404

typedef struct {
    void    *kt_calc_block; /* +0  (0x85a6a0) */
    uint32_t rng_state;     /* +8  (0x85a6a8) */
} AutoState;

static inline int32_t clamp_i32(int32_t v, int32_t lo, int32_t hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

static inline int32_t soft_cap_attr(int32_t v) {
    if (v < 0) return 0;
    if (v <= 63) return v;
    int32_t extra = (v - 63) / 20;
    if (extra > 37) extra = 37;
    return 63 + extra; /* STR 63 -> 63, STR 1000 -> 100 */
}

static int64_t troop_get_slot(uint8_t *trp, int32_t slot) {
    if (!trp || slot < 0) return 0;
    int64_t *beg = *(int64_t **)(trp + 0xa08);
    int64_t *end = *(int64_t **)(trp + 0xa10);
    if (!beg || end <= beg) return 0;
    if ((uintptr_t)slot >= (uintptr_t)(end - beg)) return 0;
    return beg[slot];
}

static int32_t troop_skill(uint8_t *base, uint8_t *trp, int32_t skl) {
    int32_t v = ((int32_t (*)(void *, int32_t))(base + FN_TROOP_GET_SKILL))(trp, skl);
    return clamp_i32(v, 0, 15);
}

static int32_t troop_peak_prof(uint8_t *trp) {
    float best = 0.0f;
    float *profs = (float *)(trp + 0x168);
    for (int i = 0; i < 7; i++) {
        if (profs[i] > best) best = profs[i];
    }
    int32_t p = (int32_t)best;
    return clamp_i32(p, 0, 700);
}

static void score_live_troop(uint8_t *base, uint8_t *trp, int32_t *out_atk, int32_t *out_def) {
    int32_t lvl = clamp_i32(*(int32_t *)(trp + 0x198), 1, 65);
    int32_t str = soft_cap_attr(*(int32_t *)(trp + 0x140));
    int32_t agi = soft_cap_attr(*(int32_t *)(trp + 0x144));

    int32_t ifl = troop_skill(base, trp, SKL_IRONFLESH);
    int32_t ps  = troop_skill(base, trp, SKL_POWER_STRIKE);
    int32_t pd  = troop_skill(base, trp, SKL_POWER_DRAW);
    int32_t pt  = troop_skill(base, trp, SKL_POWER_THROW);
    int32_t sh  = troop_skill(base, trp, SKL_SHIELD);
    int32_t ath = troop_skill(base, trp, SKL_ATHLETICS);
    int32_t rid = troop_skill(base, trp, SKL_RIDING);
    int32_t ha  = troop_skill(base, trp, SKL_HORSE_ARCHERY);
    int32_t wm  = troop_skill(base, trp, SKL_WEAPON_MASTER);
    int32_t prf = troop_peak_prof(trp);

    int32_t best_pwr = ps;
    if (pd > best_pwr) best_pwr = pd;
    if (pt > best_pwr) best_pwr = pt;
    int32_t sec_pwr = clamp_i32((ps + pd + pt) - best_pwr, 0, 15);
    int32_t mob = rid > ath ? rid : ath;

    int32_t atk = 30
        + lvl * 4
        + str * 3
        + agi * 2
        + best_pwr * 22
        + sec_pwr * 6
        + wm * 10
        + mob * 10
        + ha * 6
        + (prf * 3) / 5;

    int32_t def = 20
        + lvl / 2
        + str / 4
        + ifl * 3
        + sh * 2
        + mob;

    *out_atk = atk;
    *out_def = clamp_i32(def, 10, 90);
}

static uint64_t calc_player_party_strength(uint8_t *base, int64_t *params, uint32_t num_params) {
    if (!params || num_params < 3) return 0;
    int64_t party_id = params[0];
    int64_t skip_leader = params[1];
    int64_t is_siege = params[2];

    /* Only intercept player auto-battle calls: p_main_party (0) with skip_leader == 1. */
    if (party_id != 0 || skip_leader != 1) return 0;

    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return 0;
    if (!((uint8_t (*)(void *, int32_t))(base + FN_IS_VALID_PARTY))(game, 0)) return 0;
    uint8_t *party = ((uint8_t *(*)(void *, int32_t))(base + FN_GET_PARTY))(game, 0);
    if (!party) return 0;

    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t ntroops = *(int32_t *)(game + 0x13e78);
    int32_t ptrp_id = *(int32_t *)(game + 0x42c);
    if (!troops || ntroops <= 0) return 0;

    uint8_t *stacks = *(uint8_t **)(party + 0x160);
    int32_t nstacks = *(int32_t *)(party + 0x178);
    if (!stacks || nstacks <= 0) return 0;

    int64_t total_atk = 0;
    int64_t weighted_def_num = 0;
    int64_t total_fit = 0;

    for (int32_t i = 0; i < nstacks; i++) {
        uint8_t *st = stacks + (uintptr_t)i * 0x1cu;
        int32_t num = *(int32_t *)(st + 0x00);
        int32_t tid = *(int32_t *)(st + 0x04);
        int32_t wnd = *(int32_t *)(st + 0x10);
        if (tid < 0 || tid >= ntroops) continue;

        uint8_t *trp = troops + (uintptr_t)tid * 0xa28u;
        uint64_t flags = *(uint64_t *)(trp + 0x128);
        int is_hero = (int)((flags >> 4) & 1u);

        int32_t fit = num - wnd;
        if (is_hero) {
            float hp = *(float *)(trp + 0x188);
            fit = (num > 0 && hp >= 15.0f) ? 1 : 0;
        }
        if (fit <= 0) continue;

        int64_t stack_atk = 0;
        int64_t unit_def = 0;

        if (tid == ptrp_id) {
            /* Player commander: live stats (STR/AGI soft-capped at 100) x 1.5 commander factor. */
            int32_t a = 0, d = 0;
            score_live_troop(base, trp, &a, &d);
            stack_atk = ((int64_t)a * 3) / 2;
            unit_def = d;
        } else if (is_hero) {
            /* Companions: full live attributes + combat skills + peak proficiency. */
            int32_t a = 0, d = 0;
            score_live_troop(base, trp, &a, &d);
            if (!is_siege && troop_skill(base, trp, SKL_RIDING) >= 3) {
                a = (a * 115) / 100;
            }
            stack_atk = (int64_t)a;
            unit_def = d;
        } else if (tid == TRP_CKO_KNIGHT || tid == TRP_CKO_SERGEANT) {
            /* Secret Custom Knighthood Order boost: live stats scaled & multiplied. */
            int32_t a = 0, d = 0;
            score_live_troop(base, trp, &a, &d);
            int64_t cko_base = ((int64_t)a * 45) / 100;
            if (tid == TRP_CKO_KNIGHT) {
                stack_atk = (cko_base * 22) / 10; /* x2.2 */
                if (d < 82) d = 82;
            } else {
                stack_atk = (cko_base * 7) / 4;   /* x1.75 */
                if (d < 76) d = 76;
            }
            if (!is_siege && troop_skill(base, trp, SKL_RIDING) >= 3) {
                stack_atk = (stack_atk * 115) / 100;
            }
            stack_atk *= (int64_t)fit;
            unit_def = clamp_i32(d, 0, 90);
        } else {
            /* Regular troops: exact Pendor kt_party_calculate_strength formula. */
            int64_t s_atk = troop_get_slot(trp, 169);
            int64_t s_def = 0;
            int64_t s_bon = 0;
            int64_t s_cls = 0;
            if (s_atk != 0) {
                s_def = troop_get_slot(trp, 170);
                s_bon = troop_get_slot(trp, 171);
                s_cls = troop_get_slot(trp, 172);
                if (s_cls == 3) s_bon /= 2;
                s_atk *= (int64_t)fit;
                s_def *= (int64_t)fit;
                s_bon *= (int64_t)fit;
            } else {
                int32_t lvl = *(int32_t *)(trp + 0x198);
                s_atk = (int64_t)(lvl * 3 + 25) * (int64_t)fit;
                s_def = (int64_t)(lvl * 2 + 10) * (int64_t)fit;
            }

            if (!is_siege) {
                if (s_cls == 3) {
                    s_def = (s_def * 3) / 2;
                    s_atk = (s_atk * 5) / 4;
                } else if (s_cls == 1) {
                    s_atk = (s_atk * 3) / 2 + s_bon;
                    s_def = (s_def * 3) / 2;
                }
                s_atk += s_bon;
            } else {
                if (s_cls == 2 || s_cls == 3) {
                    s_atk = (s_atk * 3) / 2;
                }
            }
            stack_atk = s_atk;
            unit_def = clamp_i32((int32_t)(s_def / (int64_t)fit), 0, 90);
        }

        if (stack_atk < 1) stack_atk = 1;
        total_atk += stack_atk;
        weighted_def_num += unit_def * stack_atk;
        total_fit += (int64_t)fit;
    }

    if (total_fit < 1) total_fit = 1;

    /* Apply party Tactics bonus (+3% attack per effective Tactics level). */
    int32_t tactics = ((int32_t (*)(void *, int32_t))(base + FN_PARTY_GET_SKILL))(party, SKL_TACTICS);
    tactics = clamp_i32(tactics, 0, 14);
    total_atk = (total_atk * (100 + tactics * 3)) / 100;

    int32_t avg_def = total_atk > 0 ? (int32_t)(weighted_def_num / total_atk) : 0;
    avg_def = clamp_i32(avg_def, 0, 90);

    int64_t *regs = (int64_t *)(base + G_REGS_RVA);
    regs[0] = total_atk;
    regs[1] = (int64_t)(100 - avg_def);
    regs[2] = total_fit;
    return 1;
}

/* mode 0: kt_party_calculate_strength intercept(params, num_params, 0, base) -> 1 if handled
 * mode 1: CKO strike dodge check(troop_id, party_id, 0, base) -> 1 to dodge (cancel hit), 0 keep hit
 * mode 2: Companion/hero multi-hit damage(troop_ptr, party_id, 0, base) -> 1 if KO (<15 HP), 0 still fit
 * mode 3: Surgery kill threshold(party_ptr, party_id, 0, base) -> returns float bits in uint32_t
 */
uint64_t auto_battle(uint32_t mode, uint64_t a1, uint64_t a2, uint64_t a3, uint8_t *base) {
    (void)a3;
    if (!base) return 0;

    int active = ((*(uint8_t *)(base + MASK_EXT_RVA) & MASK_AUTO_BATTLE) != 0) &&
                 (*(uint32_t *)(base + NET_MODE_RVA) == 0);

    if (mode == 0) {
        if (!active) return 0;
        return calc_player_party_strength(base, (int64_t *)a1, (uint32_t)a2);
    }

    if (mode == 1) { /* CKO 50% dodge (2x survivability) for p_main_party only */
        if (!active || (int32_t)a2 != 0) return 0;
        int32_t tid = (int32_t)a1;
        if (tid != TRP_CKO_KNIGHT && tid != TRP_CKO_SERGEANT) return 0;
        AutoState *st = (AutoState *)(base + AUTO_STATE_RVA);
        uint32_t x = st->rng_state;
        if (x == 0) x = 0x9e3779b9u;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        st->rng_state = x;
        return (x & 1u) ? 1u : 0u;
    }

    if (mode == 2) { /* Companion HP damage scaled by Ironflesh instead of instant 1-hit KO */
        uint8_t *trp = (uint8_t *)a1;
        if (!trp) return 1;
        int32_t ifl = troop_skill(base, trp, SKL_IRONFLESH);
        int32_t dmg_i = 35 - ifl * 2;
        if (dmg_i < 12) dmg_i = 12;
        float hp = *(float *)(trp + 0x188) - (float)dmg_i;
        if (hp < 0.0f) hp = 0.0f;
        *(float *)(trp + 0x188) = hp;
        return (hp < 15.0f) ? 1u : 0u;
    }

    if (mode == 3) { /* Surgery kill probability for p_main_party */
        float thresh = 0.65f;
        if (active && (int32_t)a2 == 0 && a1) {
            int32_t surg = ((int32_t (*)(void *, int32_t))(base + FN_PARTY_GET_SKILL))((void *)a1, SKL_SURGERY);
            surg = clamp_i32(surg, 0, 14);
            thresh = 0.65f - 0.04f * (float)surg;
            if (thresh < 0.15f) thresh = 0.15f;
        }
        union { float f; uint32_t u; } cvt;
        cvt.f = thresh;
        return (uint64_t)cvt.u;
    }

    return 0;
}
