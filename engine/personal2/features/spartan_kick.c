/* Freestanding x64 implementation of Spartan Kick (Feature Bit 12).
 * Compiled by Zig/Clang with -ffreestanding -Oz and linked into .qcode at 0x85e000.
 * All WSE2 x64 1.1.5.9 RVAs and struct offsets verified directly from binary & PDB.
 */
#include <stdint.h>

typedef uint8_t *Ptr;

/* Verified WSE2 x64 1.1.5.9 RVAs */
#define RVA_FEATURE_MASK_HI   0x859f02u
#define FEATURE_SPARTAN_BIT   0x10u      /* Bit 12 (1 << 12 = 4096) */
#define RVA_STATE             0x85ac00u  /* Inside .qstate (0x85a000..0x85afff) */

#define RVA_BASIC_GAME_MODE   (0x6dca10u + 0x4f68u)
#define RVA_NET_ACTIVE        (0x76c1c0u + 0x59u)
#define RVA_TIMERS_TOTAL      0x697e00u  /* uint64_t[16], 100,000 ticks/sec */
#define RVA_G_GAME            0x697e40u
#define RVA_G_MISSION         0x697e48u
#define RVA_PSYS_MGR_ARRAY    0x69abf8u  /* rglParticleSystem* (stride 0x138) */
#define RVA_PSYS_MGR_COUNT    0x69ac00u  /* int32_t */
#define RVA_SOUND_MGR_COUNT   0x69b0c0u  /* int32_t m_numSounds */
#define RVA_SOUND_MGR_ARRAY   0x69b0c8u  /* rglSound* m_sounds (stride 0x68) */

/* Verified callable engine functions */
#define RVA_SET_ACTION        0x02c2c0u  /* bool (mbAgent*, int channel, int actionNo) */
#define RVA_AI_BLOCK_SHIELD   0x043640u  /* bool (mbAgent*) */
#define RVA_UPDATE_KICKING    0x04cb10u  /* void (mbAgent*) */
#define RVA_UPDATE_DYNAMICS   0x051c50u  /* void (mbAgent*, float dt, uint8_t flag) */
#define RVA_PLAY_SOUND        0x057730u  /* void (mbAgent*, uint8_t net, int snd, uint8_t voice) */
#define RVA_AGENT_KICK        0x0583e0u  /* void (mbAgent*) */
#define RVA_DAMAGE_SHIELD     0x05bf50u  /* void (mbAgent*, int dmg, Vec4* pos, Vec4* dir) */
#define RVA_GET_OBSTRUCTING   0x170090u  /* float (mbMission*, Vec4* p1, Vec4* p2, void** bp, void** ent) */
#define RVA_GET_RELATION      0x170520u  /* int (mbMission*, int a, int b) -> -1 hostile, 1 ally */
#define RVA_DELIVER_BLOW      0x170c80u  /* float (mbMission*, int attacker, int victim, void* blow) */
#define RVA_BURST_PSYS        0x17a110u  /* void* (mbMission*, int psys, Transform* xf, int count) */
#define RVA_WM_CLEAR          0x38fc80u  /* void (rglWindowManager*) */

/* Verified Warband / Pendor Enhanced action indices */
#define ACT_PREPARE_KICK_MIN  20
#define ACT_KICK_RIGHT        24
#define ACT_KICK_LEFT         25
#define ACT_KICK_MAX          25
#define ACT_STAGGER_LIGHT     394        /* strike_abdomen_front */
#define ACT_STAGGER_HEAVY     425        /* strike3_abdomen_front */
#define ACT_KNOCKDOWN         440        /* strike_fall_back_rise */
#define ACT_KNOCKDOWN_UPPER   441        /* strike_fall_back_rise_upper */

#define MAX_KB_SLOTS          4
#define MAX_SECONDARY         3
#define MAX_SHOVE_SLOTS       6
#define KICK_COOLDOWN_TICKS   50000ULL   /* 0.5 s at 100,000 ticks/sec */

typedef struct {
    float x, y, z, w;
} Vec4;

typedef struct {
    Vec4 row0;
    Vec4 row1;
    Vec4 row2;
    Vec4 pos;
} Transform;

typedef struct {
    Ptr base;         /* +0x00 */
    Ptr agent;        /* +0x08 */
    uint64_t arg1;    /* +0x10 */
    uint64_t arg2;    /* +0x18 */
    uint64_t arg3;    /* +0x20 */
    float farg;       /* +0x28 */
    float fret;       /* +0x2c */
    int32_t op;       /* +0x30 (0=kick,1=speedStore,2=updateKicking,3=updateDynamics,4=missionOpen,5=preIntegrate) */
    int32_t pad;      /* +0x34 */
} SpartanCall;

typedef struct {
    int32_t active;
    int32_t agent_no;
    int32_t attacker_no;
    int32_t pending_reaction;  /* 0=none, 1=stagger, 2=strong stagger, 3=knockdown */
    float dir_x;
    float dir_y;
    float target_dist;
    float travelled;
    float elapsed;
    float max_speed;
    int32_t stall_frames;
    int32_t secondary_count;
    int32_t secondary_ids[MAX_SECONDARY];
    int32_t pad;
} KnockbackSlot;

typedef struct {
    int32_t active;
    int32_t agent_no;
    float vx;
    float vy;
    float rem_time;
    float total_time;
} SecondaryShoveSlot;

typedef struct {
    uint32_t kick_seq;
    uint32_t armed_seq;
    uint32_t consumed_seq;
    int32_t player_no;
    float prev_prog;
    int32_t saw_kick_anim;
    int32_t snd_cached;     /* 0=uncached, >0 = id+1, -1=none */
    int32_t psys_dust;      /* 0=uncached, >0 = id+1, -1=none */
    int32_t psys_sparks;    /* 0=uncached, >0 = id+1, -1=none */
    int32_t pad;
    KnockbackSlot kb[MAX_KB_SLOTS];
    SecondaryShoveSlot shoves[MAX_SHOVE_SLOTS];
} SpartanState;

/* Typed memory accessors */
static inline int32_t I32(Ptr p, uint32_t off) { return *(int32_t *)(p + off); }
static inline float F32(Ptr p, uint32_t off) { return *(float *)(p + off); }
static inline Ptr PTR(Ptr p, uint32_t off) { return *(Ptr *)(p + off); }
static inline void W32(Ptr p, uint32_t off, int32_t v) { *(int32_t *)(p + off) = v; }
static inline void W64(Ptr p, uint32_t off, uint64_t v) { *(uint64_t *)(p + off) = v; }
static inline void WF32(Ptr p, uint32_t off, float v) { *(float *)(p + off) = v; }

static inline float my_sqrtf(float x) {
    float r;
    if (x <= 0.0f) return 0.0f;
    __asm__("sqrtss %1, %0" : "=x"(r) : "x"(x));
    return r;
}

static inline float my_fabsf(float x) {
    return x < 0.0f ? -x : x;
}

static void zero_mem(void *dst, uint32_t n) {
    volatile uint8_t *p = (volatile uint8_t *)dst;
    for (uint32_t i = 0; i < n; i++) p[i] = 0;
}

static int feature_active(Ptr base) {
    if ((base[RVA_FEATURE_MASK_HI] & FEATURE_SPARTAN_BIT) == 0) return 0;
    if (I32(base, RVA_BASIC_GAME_MODE) != 0) return 0;
    if (base[RVA_NET_ACTIVE] != 0) return 0;
    return 1;
}

static Ptr get_agent_by_no(Ptr mission, int32_t no) {
    if (!mission || no < 0 || no >= I32(mission, 0x0c)) return 0;
    Ptr *chunks = (Ptr *)PTR(mission, 0x28);
    if (!chunks) return 0;
    Ptr chunk = chunks[no >> 4];
    if (!chunk) return 0;
    Ptr ag = chunk + (uint64_t)(no & 15) * 0x9640u;
    return I32(ag, 0x08) ? ag : 0;
}

static int is_dismounted_player(Ptr base, Ptr agent) {
    if (!agent) return 0;
    Ptr mission = PTR(base, RVA_G_MISSION);
    if (!mission) return 0;
    int32_t pno = I32(mission, 0xc0);
    if (pno < 0) return 0;
    if (I32(agent, 0x08) == 0) return 0;
    if (I32(agent, 0x0c) != pno) return 0;
    if (I32(agent, 0x28) != 0) return 0;   /* human */
    if (I32(agent, 0x30) != 1) return 0;   /* as_alive */
    if (I32(agent, 0x2a0) != 2) return 0;  /* ac_player */
    if (I32(agent, 0x110) >= 0) return 0;  /* dismounted only */
    return 1;
}

/* Force channel action safely by clearing current channel priority flags (+0x85c / +0x894)
 * so mbAgent::setAction's priority check (0x2c36d..0x2c399) cannot silently reject it. */
static void force_action(Ptr base, Ptr agent, int32_t channel, int32_t action_no) {
    typedef uint8_t (*SetActionFn)(Ptr, int32_t, int32_t);
    if (channel == 0) W32(agent, 0x85c, 0);
    else if (channel == 1) W32(agent, 0x894, 0);
    ((SetActionFn)(base + RVA_SET_ACTION))(agent, channel, action_no);
}

static int rgl_str_eq(Ptr rgl_str, const char *lit) {
    if (!rgl_str) return 0;
    int32_t n = I32(rgl_str, 0x14);
    Ptr s = PTR(rgl_str, 0x08);
    if (!s || n <= 0 || n > 128) return 0;
    for (int32_t i = 0; i < n; i++) {
        if (!lit[i] || (char)s[i] != lit[i]) return 0;
    }
    return lit[n] == 0;
}

static int32_t find_sound_by_name(Ptr base, const char *a, const char *b) {
    int32_t count = I32(base, RVA_SOUND_MGR_COUNT);
    Ptr arr = PTR(base, RVA_SOUND_MGR_ARRAY);
    if (!arr || count <= 0 || count > 16384) return -1;
    for (int32_t i = 0; i < count; i++) {
        Ptr entry = arr + (uint64_t)i * 0x68u;
        if (rgl_str_eq(entry, a) || (b && rgl_str_eq(entry, b))) return i;
    }
    return -1;
}

static int32_t get_kick_sound(Ptr base, SpartanState *st) {
    if (st->snd_cached > 0) return st->snd_cached - 1;
    if (st->snd_cached < 0) return -1;
    int32_t id = find_sound_by_name(base, "snd_qol_spartan_kick", "qol_spartan_kick");
    if (id < 0) id = find_sound_by_name(base, "snd_man_hit_blunt_strong", "man_hit_blunt_strong");
    if (id < 0) id = find_sound_by_name(base, "snd_blunt_hit", "blunt_hit");
    st->snd_cached = (id >= 0) ? (id + 1) : -1;
    return id;
}

static int32_t find_psys_by_name(Ptr base, const char *a, const char *b) {
    int32_t count = I32(base, RVA_PSYS_MGR_COUNT);
    Ptr arr = PTR(base, RVA_PSYS_MGR_ARRAY);
    if (!arr || count <= 0 || count > 4096) return -1;
    for (int32_t i = 0; i < count; i++) {
        Ptr entry = arr + (uint64_t)i * 0x138u;
        if (rgl_str_eq(entry, a) || (b && rgl_str_eq(entry, b))) return i;
    }
    return -1;
}

static int32_t get_dust_psys(Ptr base, SpartanState *st) {
    if (st->psys_dust > 0) return st->psys_dust - 1;
    if (st->psys_dust < 0) return -1;
    int32_t id = find_psys_by_name(base, "psys_game_hoof_dust", "game_hoof_dust");
    st->psys_dust = (id >= 0) ? (id + 1) : -1;
    return id;
}

static int32_t get_sparks_psys(Ptr base, SpartanState *st) {
    if (st->psys_sparks > 0) return st->psys_sparks - 1;
    if (st->psys_sparks < 0) return -1;
    int32_t id = find_psys_by_name(base, "psys_fire_sparks_1", "fire_sparks_1");
    st->psys_sparks = (id >= 0) ? (id + 1) : -1;
    return id;
}

static int32_t read_player_strength(Ptr base, Ptr player) {
    Ptr game = PTR(base, RVA_G_GAME);
    if (!game) return 10;
    Ptr troops = PTR(game, 0x13e70);
    int32_t troop_no = I32(player, 0x2c8);
    if (!troops || troop_no < 0) return 10;
    int32_t raw = I32(troops + (uint64_t)troop_no * 0xa28u, 0x140);
    if (raw < 10) return 10;
    if (raw > 63) return 63;
    return raw;
}

static void eval_strength_scaling(int32_t s, float *out_dmg, float *out_dist, int32_t *out_react) {
    if (s <= 20) {
        float t = (float)(s - 10) * 0.1f;
        *out_dmg = 20.0f + 20.0f * t;
        *out_dist = 0.5f + 1.0f * t;
        *out_react = (s >= 20) ? 2 : 1;
    } else if (s <= 30) {
        float t = (float)(s - 20) * 0.1f;
        *out_dmg = 40.0f + 20.0f * t;
        *out_dist = 1.5f + 1.5f * t;
        *out_react = (s >= 30) ? 3 : 2;
    } else {
        float t = (float)(s - 30) / 33.0f;
        *out_dmg = 60.0f + 40.0f * t;
        *out_dist = 3.0f + 2.0f * t;
        *out_react = 3;
    }
}

static KnockbackSlot *alloc_kb_slot(SpartanState *st, int32_t agent_no) {
    KnockbackSlot *free_slot = 0;
    KnockbackSlot *oldest = &st->kb[0];
    for (int i = 0; i < MAX_KB_SLOTS; i++) {
        if (st->kb[i].active && st->kb[i].agent_no == agent_no) return &st->kb[i];
        if (!st->kb[i].active && !free_slot) free_slot = &st->kb[i];
        if (st->kb[i].elapsed > oldest->elapsed) oldest = &st->kb[i];
    }
    return free_slot ? free_slot : oldest;
}

static SecondaryShoveSlot *alloc_shove_slot(SpartanState *st, int32_t agent_no) {
    SecondaryShoveSlot *free_slot = 0;
    SecondaryShoveSlot *oldest = &st->shoves[0];
    for (int i = 0; i < MAX_SHOVE_SLOTS; i++) {
        if (st->shoves[i].active && st->shoves[i].agent_no == agent_no) return &st->shoves[i];
        if (!st->shoves[i].active && !free_slot) free_slot = &st->shoves[i];
        if (st->shoves[i].rem_time < oldest->rem_time) oldest = &st->shoves[i];
    }
    return free_slot ? free_slot : oldest;
}

static float compute_kb_speed(const KnockbackSlot *slot, float step_dt) {
    float rem = slot->target_dist - slot->travelled;
    float v = (rem / 0.14f) * 1.05f;
    if (v > slot->max_speed) v = slot->max_speed;
    if (v < 2.2f) v = 2.2f;
    float cap_v = rem / step_dt;
    if (v > cap_v) v = cap_v;
    return v;
}

static void spartan_try_kick_impact(Ptr base, Ptr player) {
    SpartanState *st = (SpartanState *)(base + RVA_STATE);
    if (I32(player, 0x9114) == 0) return;
    if (st->armed_seq != 0 && st->consumed_seq == st->armed_seq) return;

    Ptr mission = PTR(base, RVA_G_MISSION);
    if (!mission) return;

    float fx = F32(player, 0x10);
    float fy = F32(player, 0x14);
    float flen = my_sqrtf(fx * fx + fy * fy);
    if (flen < 0.001f) return;
    float dir_x = fx / flen;
    float dir_y = fy / flen;

    float px = F32(player, 0x3c);
    float py = F32(player, 0x40);
    float pz = F32(player, 0x44);
    int32_t player_no = I32(player, 0x0c);
    int32_t cap = I32(mission, 0x0c);
    if (cap <= 0 || cap > 8192) return;

    typedef int32_t (*GetRelFn)(Ptr, int32_t, int32_t);
    typedef float (*GetObsFn)(Ptr, Vec4 *, Vec4 *, void **, void **);
    GetRelFn get_relation = (GetRelFn)(base + RVA_GET_RELATION);
    GetObsFn get_obstructing = (GetObsFn)(base + RVA_GET_OBSTRUCTING);

    /* Pass 1: find nearest live dismounted ally standing in the kick corridor */
    float nearest_ally_fwd = 999.0f;
    for (int32_t i = 0; i < cap; i++) {
        if (i == player_no) continue;
        Ptr ag = get_agent_by_no(mission, i);
        if (!ag) continue;
        if (I32(ag, 0x28) != 0 || I32(ag, 0x30) != 1 || I32(ag, 0x110) >= 0) continue;
        float dx = F32(ag, 0x3c) - px;
        float dy = F32(ag, 0x40) - py;
        float dz = F32(ag, 0x44) - pz;
        if (my_fabsf(dz) > 0.85f) continue;
        float fwd = dx * dir_x + dy * dir_y;
        if (fwd <= 0.10f || fwd > 1.80f) continue;
        float lat = my_fabsf(-dx * dir_y + dy * dir_x);
        if (lat > 0.42f) continue;
        if (get_relation(mission, player_no, i) == 1) {
            if (fwd < nearest_ally_fwd) nearest_ally_fwd = fwd;
        }
    }

    /* Pass 2: select the single nearest unobstructed valid hostile in the 1.8 m forward cone */
    Ptr best_victim = 0;
    float best_dist2 = 999.0f;
    for (int32_t i = 0; i < cap; i++) {
        if (i == player_no) continue;
        Ptr ag = get_agent_by_no(mission, i);
        if (!ag) continue;
        if (I32(ag, 0x28) != 0 || I32(ag, 0x30) != 1 || I32(ag, 0x110) >= 0) continue;
        float dx = F32(ag, 0x3c) - px;
        float dy = F32(ag, 0x40) - py;
        float dz = F32(ag, 0x44) - pz;
        if (my_fabsf(dz) > 0.85f) continue;
        float fwd = dx * dir_x + dy * dir_y;
        if (fwd <= 0.10f || fwd > 1.80f) continue;
        if (fwd >= nearest_ally_fwd) continue;
        float dist2 = dx * dx + dy * dy;
        if (dist2 > 3.24f || dist2 >= best_dist2) continue; /* 1.80^2 = 3.24 */
        float lat = my_fabsf(-dx * dir_y + dy * dir_x);
        if (lat > 0.48f) continue;
        float dist = my_sqrtf(dist2);
        if (dist < 0.001f || (fwd / dist) < 0.72f) continue;
        if (get_relation(mission, player_no, i) != -1) continue;

        /* Native wall/prop obstruction ray from kicker chest to victim chest */
        Vec4 p1 = { px, py, pz + 1.0f, 0.0f };
        Vec4 p2 = { F32(ag, 0x3c), F32(ag, 0x40), F32(ag, 0x44) + 1.0f, 0.0f };
        void *bp = 0;
        void *ent = 0;
        get_obstructing(mission, &p1, &p2, &bp, &ent);
        if (bp != 0 || ent != 0) continue;

        best_dist2 = dist2;
        best_victim = ag;
    }

    if (!best_victim) return; /* Pure miss: zero sound, zero particles, zero blow */

    /* Consume kick immediately BEFORE any engine callback to prevent reentrant double-hits */
    W32(player, 0x9114, 0);
    if (st->armed_seq != 0) st->consumed_seq = st->armed_seq;

    int32_t victim_no = I32(best_victim, 0x0c);
    int32_t strength = read_player_strength(base, player);
    float raw_dmg = 20.0f, kb_dist = 0.5f;
    int32_t reaction = 1;
    eval_strength_scaling(strength, &raw_dmg, &kb_dist, &reaction);

    float vx = F32(best_victim, 0x3c);
    float vy = F32(best_victim, 0x40);
    float vz = F32(best_victim, 0x44);
    Vec4 hit_pos = { vx, vy, vz + 1.0f, 0.0f };
    Vec4 hit_dir = { dir_x, dir_y, 0.0f, 0.0f };

    /* Active directional shield destruction via native mbAgent::damageShield */
    int broke_shield = 0;
    typedef uint8_t (*IsBlockShieldFn)(Ptr);
    typedef void (*DamageShieldFn)(Ptr, int32_t, Vec4 *, Vec4 *);
    IsBlockShieldFn is_blocking_shield = (IsBlockShieldFn)(base + RVA_AI_BLOCK_SHIELD);
    if (is_blocking_shield(best_victim) != 0) {
        float vfx = F32(best_victim, 0x10);
        float vfy = F32(best_victim, 0x14);
        float vflen = my_sqrtf(vfx * vfx + vfy * vfy);
        /* Victim must be facing roughly toward the kicker (carried/back-facing shields untouched) */
        if (vflen > 0.001f && ((vfx * (-dir_x) + vfy * (-dir_y)) / vflen) > 0.25f) {
            broke_shield = 1;
            DamageShieldFn damage_shield = (DamageShieldFn)(base + RVA_DAMAGE_SHIELD);
            damage_shield(best_victim, 99999, &hit_pos, &hit_dir);
        }
    }

    /* Revalidate victim after shield callback */
    Ptr victim_check = get_agent_by_no(mission, victim_no);
    if (!victim_check || I32(victim_check, 0x30) != 1) return;

    /* Deliver ONE native blunt body blow via mbMission::deliverBlow */
    uint8_t blow[0x90];
    zero_mem(blow, sizeof(blow));
    W32(blow, 0x00, 3);             /* m_type = bt_kick */
    W32(blow, 0x04, 0x83);          /* m_flags (matches native updateKicking) */
    W32(blow, 0x08, player_no);     /* m_agentNo */
    WF32(blow, 0x0c, hit_pos.x);    /* m_position */
    WF32(blow, 0x10, hit_pos.y);
    WF32(blow, 0x14, hit_pos.z);
    WF32(blow, 0x1c, dir_x);        /* m_rotation */
    WF32(blow, 0x20, dir_y);
    WF32(blow, 0x2c, dir_x);        /* m_direction */
    WF32(blow, 0x30, dir_y);
    W32(blow, 0x3c, 0);             /* m_boneNo */
    blow[0x40] = 1;                 /* m_rearHorse */
    WF32(blow, 0x44, raw_dmg);      /* m_rawDamage (STR-scaled blunt) */
    W32(blow, 0x50, 2);             /* m_damageType = dt_blunt */
    W32(blow, 0x54, -1);            /* m_item.m_itemNo = -1 */
    W32(blow, 0x8c, 2);             /* m_weaponClass */

    typedef float (*DeliverBlowFn)(Ptr, int32_t, int32_t, void *);
    DeliverBlowFn deliver_blow = (DeliverBlowFn)(base + RVA_DELIVER_BLOW);
    deliver_blow(mission, player_no, victim_no, blow);

    /* Revalidate victim after blow callback; queue knockback + post-updateBlow reaction */
    victim_check = get_agent_by_no(mission, victim_no);
    if (victim_check && I32(victim_check, 0x30) == 1) {
        KnockbackSlot *slot = alloc_kb_slot(st, victim_no);
        zero_mem(slot, sizeof(*slot));
        slot->active = 1;
        slot->agent_no = victim_no;
        slot->attacker_no = player_no;
        slot->pending_reaction = reaction;
        slot->dir_x = dir_x;
        slot->dir_y = dir_y;
        slot->target_dist = kb_dist;
        float vmax = kb_dist / 0.24f;
        slot->max_speed = (vmax > 5.0f) ? vmax : 5.0f;
    }

    /* Impact feedback on confirmed contact ONLY: positional THUMP + dust (+ sparks on shield/armor) */
    if (victim_check) {
        int32_t snd_id = get_kick_sound(base, st);
        if (snd_id >= 0) {
            typedef void (*PlaySoundFn)(Ptr, uint8_t, int32_t, uint8_t);
            PlaySoundFn play_sound = (PlaySoundFn)(base + RVA_PLAY_SOUND);
            play_sound(victim_check, 0, snd_id, 0);
        }

        Transform xf;
        zero_mem(&xf, sizeof(xf));
        xf.row0.x = 1.0f;
        xf.row1.y = 1.0f;
        xf.row2.z = 1.0f;
        xf.pos = hit_pos;

        typedef void *(*BurstPsysFn)(Ptr, int32_t, Transform *, int32_t);
        BurstPsysFn burst_psys = (BurstPsysFn)(base + RVA_BURST_PSYS);

        int32_t dust_id = get_dust_psys(base, st);
        if (dust_id >= 0) {
            burst_psys(mission, dust_id, &xf, (strength >= 30) ? 14 : 8);
        }
        int32_t body_armor = I32(victim_check, 0xaa0);
        if (broke_shield || body_armor >= 25) {
            int32_t sparks_id = get_sparks_psys(base, st);
            if (sparks_id >= 0) {
                burst_psys(mission, sparks_id, &xf, broke_shield ? 18 : 10);
            }
        }
    }
}

static void apply_secondary_crowd_control(
    Ptr base, Ptr mission, SpartanState *st, KnockbackSlot *slot,
    float x0, float y0, float x1, float y1, float pz
) {
    int32_t cap = I32(mission, 0x0c);
    if (cap <= 0 || cap > 8192) return;

    float sx = x1 - x0;
    float sy = y1 - y0;
    float seg_len2 = sx * sx + sy * sy;

    typedef int32_t (*GetRelFn)(Ptr, int32_t, int32_t);
    GetRelFn get_relation = (GetRelFn)(base + RVA_GET_RELATION);

    for (int32_t i = 0; i < cap && slot->secondary_count < MAX_SECONDARY; i++) {
        if (i == slot->agent_no || i == slot->attacker_no) continue;

        int dup = 0;
        for (int k = 0; k < slot->secondary_count; k++) {
            if (slot->secondary_ids[k] == i) { dup = 1; break; }
        }
        if (dup) continue;

        Ptr other = get_agent_by_no(mission, i);
        if (!other) continue;
        if (I32(other, 0x28) != 0 || I32(other, 0x30) != 1 || I32(other, 0x110) >= 0) continue;

        float oz = F32(other, 0x44);
        if (my_fabsf(oz - pz) > 1.20f) continue;

        float ox = F32(other, 0x3c);
        float oy = F32(other, 0x40);
        float t = 0.0f;
        if (seg_len2 > 1e-6f) {
            t = ((ox - x0) * sx + (oy - y0) * sy) / seg_len2;
            if (t < 0.0f) t = 0.0f;
            if (t > 1.0f) t = 1.0f;
        }
        float cx = x0 + t * sx;
        float cy = y0 + t * sy;
        float dx = ox - cx;
        float dy = oy - cy;
        if (dx * dx + dy * dy > 0.7225f) continue; /* 0.85^2 = 0.7225 m */

        if (get_relation(mission, slot->attacker_no, i) != -1) continue;

        slot->secondary_ids[slot->secondary_count++] = i;

        /* Weaker stagger + brief collision-aware shove ONLY:
         * NO deliverBlow (0 damage), NO damageShield, NO primary knockback slot (0 recursion). */
        if (I32(other, 0x840) != ACT_KNOCKDOWN) {
            force_action(base, other, 0, ACT_STAGGER_LIGHT);
        }
        float lat_sign = ((-slot->dir_y) * dx + slot->dir_x * dy >= 0.0f) ? 1.0f : -1.0f;
        SecondaryShoveSlot *sh = alloc_shove_slot(st, i);
        sh->active = 1;
        sh->agent_no = i;
        sh->vx = slot->dir_x * 3.4f + (-slot->dir_y) * lat_sign * 1.2f;
        sh->vy = slot->dir_y * 3.4f + slot->dir_x * lat_sign * 1.2f;
        sh->total_time = 0.14f;
        sh->rem_time = 0.14f;
    }
}

static void handle_on_kick(SpartanCall *call) {
    Ptr base = call->base;
    Ptr agent = call->agent;
    typedef void (*KickFn)(Ptr);
    ((KickFn)(base + RVA_AGENT_KICK))(agent);

    if (!feature_active(base) || !is_dismounted_player(base, agent)) return;

    int32_t tidx = I32(agent, 0x9358);
    if ((uint32_t)tidx >= 16u) tidx = 0;
    uint64_t now = ((uint64_t *)(base + RVA_TIMERS_TOTAL))[tidx];
    W64(agent, 0x9360, now + KICK_COOLDOWN_TICKS);

    SpartanState *st = (SpartanState *)(base + RVA_STATE);
    st->kick_seq++;
    if (st->kick_seq == 0) st->kick_seq = 1;
    st->armed_seq = st->kick_seq;
    st->prev_prog = -1.0f;
    st->saw_kick_anim = 0;
    st->player_no = I32(agent, 0x0c);
}

/* Hook at 0x2c6c4 (movss [rbx+rdi+0x86c], xmm1 inside mbAgent::setAction):
 * Runs for EVERY action including prepare_kick_0..3 and kick_right_leg/kick_left_leg! */
static void handle_speed_store(SpartanCall *call) {
    Ptr base = call->base;
    Ptr agent = call->agent;
    float speed = call->farg;
    int32_t action_no = (int16_t)(call->arg3 & 0xffffu);
    int32_t channel = (int16_t)((call->arg3 >> 16) & 0xffffu);
    if (feature_active(base) && channel == 0 &&
        action_no >= ACT_PREPARE_KICK_MIN && action_no <= ACT_KICK_MAX &&
        is_dismounted_player(base, agent)) {
        speed *= 2.5f;
        if (speed > 10.0f) speed = 10.0f;
    }
    call->fret = speed;
}

static void handle_update_kicking(SpartanCall *call) {
    Ptr base = call->base;
    Ptr agent = call->agent;
    if (feature_active(base) && is_dismounted_player(base, agent)) {
        spartan_try_kick_impact(base, agent);
        return;
    }
    typedef void (*UpdateKickFn)(Ptr);
    ((UpdateKickFn)(base + RVA_UPDATE_KICKING))(agent);
}

/* Hook at 0x529e6 (call 0x2aa420 rglCharacterController::integrateMotion):
 * Runs AFTER updateDynamics's 0x52187 ground-walking velocity overwrite, so
 * writing [cc + 0x10..0x14] feeds knockback & secondary shoves straight into
 * native wall/prop/stair/ledge collision integration while preserving gravity [cc+0x18]. */
static void handle_pre_integrate(SpartanCall *call) {
    Ptr base = call->base;
    Ptr agent = call->agent;
    Ptr cc = (Ptr)call->arg1;
    if (!feature_active(base) || !agent || !cc) return;
    if (I32(agent, 0x08) == 0 || I32(agent, 0x30) != 1 || I32(agent, 0x110) >= 0) return;

    float step_dt = call->farg;
    if (step_dt < 0.001f) step_dt = 0.001f;
    if (step_dt > 0.10f) step_dt = 0.10f;

    SpartanState *st = (SpartanState *)(base + RVA_STATE);
    int32_t ano = I32(agent, 0x0c);

    for (int i = 0; i < MAX_KB_SLOTS; i++) {
        KnockbackSlot *slot = &st->kb[i];
        if (slot->active && slot->agent_no == ano) {
            float rem = slot->target_dist - slot->travelled;
            if (rem > 0.02f && slot->elapsed < 0.55f) {
                float v = compute_kb_speed(slot, step_dt);
                WF32(cc, 0x10, slot->dir_x * v);
                WF32(cc, 0x14, slot->dir_y * v);
            }
            return;
        }
    }

    for (int i = 0; i < MAX_SHOVE_SLOTS; i++) {
        SecondaryShoveSlot *sh = &st->shoves[i];
        if (sh->active && sh->agent_no == ano) {
            if (sh->rem_time > 0.0f && sh->total_time > 0.0f) {
                float scale = sh->rem_time / sh->total_time;
                WF32(cc, 0x10, F32(cc, 0x10) + sh->vx * scale);
                WF32(cc, 0x14, F32(cc, 0x14) + sh->vy * scale);
                sh->rem_time -= step_dt;
                if (sh->rem_time <= 0.0f) sh->active = 0;
            } else {
                sh->active = 0;
            }
            return;
        }
    }
}

static void handle_update_dynamics(SpartanCall *call) {
    Ptr base = call->base;
    Ptr agent = call->agent;
    float dt = call->farg;
    uint8_t flag = (uint8_t)(call->arg2 & 0xffu);
    SpartanState *st = (SpartanState *)(base + RVA_STATE);
    int active = feature_active(base);

    /* (a) Low-FPS impact window overlap guard + chained-clip speed safety on player kick */
    if (active && is_dismounted_player(base, agent)) {
        int32_t act = I32(agent, 0x840);
        if (act >= ACT_PREPARE_KICK_MIN && act <= ACT_KICK_MAX) {
            float spd = F32(agent, 0x86c);
            if (spd > 0.05f && spd < 2.0f) {
                spd *= 2.5f;
                if (spd > 10.0f) spd = 10.0f;
                WF32(agent, 0x86c, spd);
            }
        }
        if (act == ACT_KICK_RIGHT || act == ACT_KICK_LEFT) {
            st->saw_kick_anim = 1;
            float prog = F32(agent, 0x864);
            if (st->armed_seq != 0 && st->consumed_seq != st->armed_seq && I32(agent, 0x9114) != 0) {
                float lo = (st->prev_prog >= 0.0f && st->prev_prog <= prog) ? st->prev_prog : prog;
                if (prog >= 0.5f && lo < 0.7f) {
                    spartan_try_kick_impact(base, agent);
                }
            }
            st->prev_prog = prog;
            if (prog >= 0.7f) st->armed_seq = 0;
        } else if (act >= ACT_PREPARE_KICK_MIN && act < ACT_KICK_RIGHT) {
            st->saw_kick_anim = 1;
            st->prev_prog = -1.0f;
        } else {
            if (st->armed_seq != 0 && st->consumed_seq != st->armed_seq &&
                st->saw_kick_anim && st->prev_prog < 0.7f &&
                I32(agent, 0x9114) != 0 && act < 380) {
                spartan_try_kick_impact(base, agent);
            }
            st->armed_seq = 0;
            st->prev_prog = -1.0f;
            st->saw_kick_anim = 0;
        }
    }

    /* (b) Active knockback victim: post-updateBlow reaction + pre-position capture */
    KnockbackSlot *slot = 0;
    int tracking = 0;
    float pre_x = 0.0f, pre_y = 0.0f;
    float expected_step = 0.0f;
    float step_dt = dt;
    if (step_dt < 0.001f) step_dt = 0.001f;
    if (step_dt > 0.10f) step_dt = 0.10f;

    if (active && agent && I32(agent, 0x08) != 0) {
        int32_t ano = I32(agent, 0x0c);
        for (int i = 0; i < MAX_KB_SLOTS; i++) {
            if (st->kb[i].active && st->kb[i].agent_no == ano) {
                slot = &st->kb[i];
                break;
            }
        }
        if (slot) {
            if (I32(agent, 0x30) != 1 || I32(agent, 0x110) >= 0) {
                slot->active = 0;
                slot = 0;
            } else {
                /* Apply guaranteed reaction once updateBlow clears m_hasBlow (+0x9168) */
                if (slot->pending_reaction != 0 && agent[0x9168] == 0) {
                    if (slot->pending_reaction == 3) {
                        if (I32(agent, 0x840) != ACT_KNOCKDOWN) {
                            force_action(base, agent, 0, ACT_KNOCKDOWN);
                            force_action(base, agent, 1, ACT_KNOCKDOWN_UPPER);
                        }
                    } else if (slot->pending_reaction == 2) {
                        force_action(base, agent, 0, ACT_STAGGER_HEAVY);
                    } else if (I32(agent, 0x840) < 380) {
                        force_action(base, agent, 0, ACT_STAGGER_LIGHT);
                    }
                    slot->pending_reaction = 0;
                }

                float rem = slot->target_dist - slot->travelled;
                if (rem > 0.02f && slot->elapsed < 0.55f) {
                    pre_x = F32(agent, 0x3c);
                    pre_y = F32(agent, 0x40);
                    expected_step = compute_kb_speed(slot, step_dt) * step_dt;
                    tracking = 1;
                } else if (slot->pending_reaction == 0) {
                    slot->active = 0;
                    slot = 0;
                }
            }
        }
    }

    /* Native dynamics -> calls 0x529e6 (our pre-integrate hook -> integrateMotion) */
    typedef void (*UpdateDynFn)(Ptr, float, uint8_t);
    ((UpdateDynFn)(base + RVA_UPDATE_DYNAMICS))(agent, dt, flag);

    /* Post-dynamics: measure actual motion, detect wall-stop, apply secondary crowd control */
    if (tracking && slot && slot->active) {
        if (I32(agent, 0x30) != 1) {
            slot->active = 0;
            return;
        }
        float post_x = F32(agent, 0x3c);
        float post_y = F32(agent, 0x40);
        float post_z = F32(agent, 0x44);
        float fwd_move = (post_x - pre_x) * slot->dir_x + (post_y - pre_y) * slot->dir_y;
        if (fwd_move > 0.0f) slot->travelled += fwd_move;
        slot->elapsed += step_dt;

        Ptr mission = PTR(base, RVA_G_MISSION);
        if (mission && fwd_move > 0.02f && slot->secondary_count < MAX_SECONDARY) {
            apply_secondary_crowd_control(base, mission, st, slot, pre_x, pre_y, post_x, post_y, post_z);
        }

        int wall_stopped = 0;
        if (expected_step > 0.03f && fwd_move < expected_step * 0.22f) {
            slot->stall_frames++;
            if (slot->stall_frames >= 2 || fwd_move <= 0.005f) {
                wall_stopped = 1;
            }
        } else {
            slot->stall_frames = 0;
        }

        if (wall_stopped || slot->travelled >= slot->target_dist - 0.02f || slot->elapsed >= 0.55f) {
            slot->travelled = slot->target_dist;
            if (slot->pending_reaction == 0) slot->active = 0;
        }
    }
}

static void handle_mission_open(SpartanCall *call) {
    Ptr base = call->base;
    /* Clear both SpartanState (0x85ac00) and RifleState (0x85ae00) on mission open */
    zero_mem(base + RVA_STATE, 0x400u);
    typedef void (*WmClearFn)(Ptr);
    ((WmClearFn)(base + RVA_WM_CLEAR))(call->agent);
}

void spartan_kick(SpartanCall *call) {
    switch (call->op) {
    case 0: handle_on_kick(call); break;
    case 1: handle_speed_store(call); break;
    case 2: handle_update_kicking(call); break;
    case 3: handle_update_dynamics(call); break;
    case 4: handle_mission_open(call); break;
    case 5: handle_pre_integrate(call); break;
    default: break;
    }
}
