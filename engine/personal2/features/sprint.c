/* Smooth Infinite Left/Right Alt Sprinting on foot (Bit 22, all modules, SP only).
 * Hooks mbAgent::calculateMaxSpeed at 0x49400 so native acceleration, collision, slopes,
 * jumps, Spartan Kick, and velocity-scaled running animations (up to 1.8x) stay 100% smooth.
 */
#include <stdint.h>

#define SPRINT_STATE_RVA   0x85a700u
#define MASK_EXT_RVA       0x859f05u
#define MASK_SPRINT        0x40u /* Bit 22 */
#define NET_MODE_RVA       (0x6dca10u + 0x4f68u)
#define IS_CLIENT_RVA      (0x76c1c0u + 0x59u)
#define G_TIMERS_RVA       0x697e00u
#define G_GAME_RVA         0x697e40u
#define G_MISSION_RVA      0x697e48u
#define G_INPUT_RVA        0x6dbd10u
#define FN_TROOP_GET_SKILL 0x28b9d0u

#define DIK_LALT           0x38u /* 56 */
#define DIK_RALT           0xb8u /* 184 */
#define SKL_ATHLETICS      25

typedef struct {
    uint64_t last_ticks;
    float    ramp;       /* 0.0..1.0 smooth sprint blend */
    uint32_t last_agent;
} SprintState;

typedef struct {
    float x;
    float y;
} Vec2;

static uint8_t *get_player_agent(uint8_t *mission) {
    if (!mission) return 0;
    int32_t idx = *(int32_t *)(mission + 0xc0);
    int32_t cnt = *(int32_t *)(mission + 0x0c);
    if (idx < 0 || idx >= cnt) return 0;
    uint8_t **pages = *(uint8_t ***)(mission + 0x28);
    if (!pages) return 0;
    uint8_t *page = pages[idx >> 4];
    if (!page) return 0;
    uint8_t *ag = page + (uintptr_t)(idx & 15) * 0x9640u;
    return *(int32_t *)(ag + 8) ? ag : 0;
}

static int32_t player_athletics(uint8_t *base, uint8_t *ag) {
    uint8_t *game = *(uint8_t **)(base + G_GAME_RVA);
    if (!game) return 0;
    int32_t tid = *(int32_t *)(ag + 0x2c8);
    uint8_t *troops = *(uint8_t **)(game + 0x13e70);
    int32_t ntroops = *(int32_t *)(game + 0x13e78);
    if (!troops || tid < 0 || tid >= ntroops) return 0;
    uint8_t *trp = troops + (uintptr_t)tid * 0xa28u;
    int32_t ath = ((int32_t (*)(void *, int32_t))(base + FN_TROOP_GET_SKILL))(trp, SKL_ATHLETICS);
    if (ath < 0) ath = 0;
    if (ath > 15) ath = 15;
    return ath;
}

Vec2 *sprint(uint8_t *ag, Vec2 *out_speed, uint8_t *base) {
    if (!base || !ag || !out_speed) return out_speed;
    if ((*(uint8_t *)(base + MASK_EXT_RVA) & MASK_SPRINT) == 0) return out_speed;
    if (*(uint32_t *)(base + NET_MODE_RVA) != 0 || *(uint8_t *)(base + IS_CLIENT_RVA) != 0) return out_speed;

    /* Player agent only: alive, human, ac_player, matches mission player agent. */
    if (*(int32_t *)(ag + 0x28) != 0 || *(int32_t *)(ag + 0x30) != 1 || *(int32_t *)(ag + 0x2a0) != 2) {
        return out_speed;
    }
    uint8_t *mission = *(uint8_t **)(base + G_MISSION_RVA);
    if (get_player_agent(mission) != ag) return out_speed;

    SprintState *st = (SprintState *)(base + SPRINT_STATE_RVA);
    uint32_t ag_id = *(uint32_t *)(ag + 0x0c);
    uint64_t now = *(uint64_t *)(base + G_TIMERS_RVA);
    float dt = 0.016f;
    if (st->last_agent == ag_id && now > st->last_ticks) {
        uint64_t diff = now - st->last_ticks;
        if (diff <= 10000u) { /* <= 0.1s at 100,000 ticks/sec */
            dt = (float)diff * 0.00001f;
            if (dt < 0.001f) dt = 0.001f;
        } else {
            st->ramp = 0.0f; /* new mission / pause gap -> reset cleanly */
        }
    } else if (st->last_agent != ag_id) {
        st->ramp = 0.0f;
        st->last_agent = ag_id;
    }
    st->last_ticks = now;

    /* Check Left Alt or Right Alt down via rglInputManager key state array (+0x18). */
    uint8_t *inp = base + G_INPUT_RVA;
    int alt_down = (*(int32_t *)(inp + 0x18u + DIK_LALT * 4u) != 0) ||
                   (*(int32_t *)(inp + 0x18u + DIK_RALT * 4u) != 0);

    int on_foot   = (*(int32_t *)(ag + 0x110) < 0);
    int moving_fw = (*(int32_t *)(ag + 0x928c) > 0);
    int walking   = ((*(uint32_t *)(ag + 0x952c) & 0x100u) != 0);
    int reloading = (*(int32_t *)(ag + 0x90d4) == 5);

    int want_sprint = alt_down && on_foot && moving_fw && !walking && !reloading;

    if (!on_foot) {
        st->ramp = 0.0f;
        return out_speed;
    }

    /* Smooth cubic-eased ramp: 0.18s accelerate, 0.22s decelerate. */
    float r = st->ramp;
    if (want_sprint) {
        r += dt / 0.18f;
        if (r > 1.0f) r = 1.0f;
    } else {
        r -= dt / 0.22f;
        if (r < 0.0f) r = 0.0f;
    }
    st->ramp = r;

    if (r > 0.0f) {
        float ease = r * r * (3.0f - 2.0f * r);
        int32_t ath = player_athletics(base, ag);
        float bonus = 0.55f + 0.02f * (float)ath; /* 1.55x at Ath 0 -> 1.85x at Ath 15 */
        float scale = 1.0f + ease * bonus;
        out_speed->x *= scale;
        out_speed->y *= scale;
    }

    return out_speed;
}
