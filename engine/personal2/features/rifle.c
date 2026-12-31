/* Warband 1.174 WSE2 x64 1.1.5.9 — Personal Semi-Automatic Hunting Rifle.
   Freestanding x64 native handler compiled into .qcode (zero external imports).
   Gated by Feature Bit 10 (base[0x859f02] & 4) and single-player only. */
typedef unsigned char *Ptr;
typedef unsigned long long U;
typedef struct {float x,y;} Vec;

#define A(t,p,o) (*(t*)((p)+(o)))
#define I(p,o)   A(int,p,o)
#define P(p,o)   A(Ptr,p,o)
#define F(p,o)   A(float,p,o)
#define FN(off,t) ((t)(base+(off)))

#define RIFLE_STATE_RVA    0x85ae00
#define MASK_HI_RVA        0x859f02
#define RELOAD_KEY_RVA     0x859f04
#define RIFLE_BIT          32      /* Bit 13 overall: (1 << (13 - 8)) = 0x20 */
#define DEFAULT_RELOAD_KEY 20      /* DirectInput DIK_T (conflict-free in Pendor; R preserved for camera) */
#define MAG_CAP            6
#define FIRE_INTERVAL      0.333f  /* ~3 shots/second */
#define RELOAD_DURATION    2.500f  /* 2.5 seconds */
#define CASING_DELAY       0.450f  /* brass casing clink delay */
#define BOLT_CYCLE_TIME    0.095f  /* bolt retraction duration */
#define LETHAL_DAMAGE      10000.0f
#define ACT_RELOAD_RIFLE   196     /* reload_pistol: hand-at-receiver reload (no ramrod) */

typedef void (*UpdateControlsFn)(Ptr,float,float);
typedef void (*UpdateReloadFn)(Ptr,Ptr);
typedef int  (*UseAmmoFn)(Ptr,int);
typedef void (*CalcDamageFn)(Ptr,Ptr,Ptr,float*,unsigned char*,int,int,Ptr,unsigned char);
typedef int  (*SpawnMissileFn)(Ptr);
typedef void (*PlaySoundFn)(Ptr,unsigned char,int,unsigned char);
typedef unsigned char (*SetActionFn)(Ptr,int,int);
typedef void (*SetActionProgFn)(Ptr,int,float);
typedef void (*SetVtxTimeFn)(Ptr,float);
typedef int  (*GetRelationFn)(Ptr,int,int);
typedef unsigned char (*KeyFn)(Ptr,int);
typedef void (*StrInitFn)(Ptr,const char*);
typedef Ptr  (*MakeTextFn)(Ptr,Ptr,Ptr,float,float,float);
typedef void (*OneFn)(Ptr);
typedef void (*ColorFn)(Ptr,unsigned);
typedef void (*TextFn)(Ptr,Vec*,Ptr);
typedef void (*MoveFn)(Ptr,Vec*);

typedef struct {
    Ptr popup;
    Ptr hudWidget;
    int rifleItemNo;
    int ammoItemNo;
    int sndShot;
    int sndEmpty;
    int sndMagOut;
    int sndMagIn;
    int sndReloadDone;
    int sndCasing;
    int resolved;
    int reloading;
    float reloadTimer;
    int reloadStage;       /* 0=none, 1=mag_out, 2=mag_in, 3=done */
    float fireCooldown;
    float casingTimer;
    int casingPending;
    float boltTimer;
    int boltPending;
    int lastHudMag;
    int lastHudRes;
    int lastHudRel;
    int hudVisible;
    int magCount;          /* 0..6 tracked magazine rounds */
    int magInit;           /* 1 once initialized for current mission */
} RifleState;

static int rstr_eq(Ptr s, const char *id){
    int n = I(s, 20);
    Ptr str = P(s, 8);
    if(!str || (unsigned)n > 64) return 0;
    for(int i = 0; i < n; i++) if(!id[i] || str[i] != (unsigned char)id[i]) return 0;
    return !id[n];
}

static int rifle_enabled(Ptr base){
    if(!(base[MASK_HI_RVA] & RIFLE_BIT)) return 0;
    /* Never activate in multiplayer */
    if(I(base, 0x6dca10 + 0x4f68) != 0) return 0;
    if(base[0x76c1c0 + 0x59]) return 0;
    return 1;
}

static Ptr get_agent(Ptr mission, int agentNo){
    if(!mission || agentNo < 0 || agentNo >= I(mission, 0xc)) return 0;
    Ptr chunks = P(mission, 0x28);
    if(!chunks) return 0;
    Ptr page = P(chunks, 8 * (agentNo >> 4));
    if(!page) return 0;
    Ptr ag = page + 0x9640 * (agentNo & 15);
    return I(ag, 8) ? ag : 0;
}

static void resolve_ids(Ptr base, RifleState *st){
    if(st->resolved) return;
    st->rifleItemNo = -1;
    st->ammoItemNo = -1;
    st->sndShot = st->sndEmpty = st->sndMagOut = st->sndMagIn = st->sndReloadDone = st->sndCasing = -1;

    Ptr items = P(base, 0x697e30);
    int nItems = I(base, 0x697e74);
    if(items && nItems > 0 && nItems < 65536){
        for(int i = nItems - 1; i >= 0; i--){
            Ptr it = items + (U)i * 0x770;
            if(st->rifleItemNo < 0 && rstr_eq(it + 0x90, "itm_personal_hunting_rifle"))
                st->rifleItemNo = i;
            else if(st->ammoItemNo < 0 && rstr_eq(it + 0x90, "itm_personal_rifle_cartridges"))
                st->ammoItemNo = i;
            if(st->rifleItemNo >= 0 && st->ammoItemNo >= 0) break;
        }
    }

    Ptr sm = base + 0x69b0b0;
    int nSnd = I(sm, 0x10);
    Ptr snds = P(sm, 0x18);
    if(snds && nSnd > 0 && nSnd < 65536){
        for(int i = nSnd - 1; i >= 0; i--){
            Ptr sd = snds + (U)i * 0x68;
            if(st->sndShot < 0 && rstr_eq(sd, "snd_qol_rifle_shot")) st->sndShot = i;
            else if(st->sndEmpty < 0 && rstr_eq(sd, "snd_qol_rifle_empty")) st->sndEmpty = i;
            else if(st->sndMagOut < 0 && rstr_eq(sd, "snd_qol_rifle_mag_out")) st->sndMagOut = i;
            else if(st->sndMagIn < 0 && rstr_eq(sd, "snd_qol_rifle_mag_in")) st->sndMagIn = i;
            else if(st->sndReloadDone < 0 && rstr_eq(sd, "snd_qol_rifle_reload_done")) st->sndReloadDone = i;
            else if(st->sndCasing < 0 && rstr_eq(sd, "snd_qol_rifle_casing")) st->sndCasing = i;
        }
    }

    st->resolved = 1;
}

static int find_ammo_slot(Ptr ag, int ammoItemNo){
    if(ammoItemNo < 0) return -1;
    for(int s = 0; s < 4; s++){
        if(I(ag, 0xa1c + s * 8) == ammoItemNo) return s;
    }
    return -1;
}

static int get_item_ammo(Ptr base, Ptr itemPtr){
    int kind = I(itemPtr, 0);
    if(kind < 0) return 0;
    Ptr items = P(base, 0x697e30);
    int maxA = I(items + (U)kind * 0x770, 0x704);
    int used = (int)(itemPtr[4]);
    int rem = maxA - used;
    return rem < 0 ? 0 : rem;
}

static void set_item_ammo(Ptr base, Ptr itemPtr, int val){
    int kind = I(itemPtr, 0);
    if(kind < 0) return;
    Ptr items = P(base, 0x697e30);
    int maxA = I(items + (U)kind * 0x770, 0x704);
    if(val < 0) val = 0;
    if(val > maxA) val = maxA;
    itemPtr[4] = (unsigned char)(maxA - val);
}

static int is_wielding_rifle(Ptr ag, int rifleItemNo){
    if(!ag || rifleItemNo < 0) return 0;
    if(I(ag, 0x30) != 1) return 0; /* mbAgent::isAlive: m_status == 1 (as_alive) */
    int slot = I(ag, 0xa78);
    if(slot < 0 || slot > 3) return 0;
    return I(ag, 0xa1c + slot * 8) == rifleItemNo;
}

static void play_agent_snd(Ptr base, Ptr ag, int sndId){
    if(sndId >= 0 && ag)
        FN(0x57730, PlaySoundFn)(ag, 0, sndId, 0);
}

static void set_bolt_frame(Ptr base, Ptr ag, float frameTime){
    if(!ag) return;
    int slot = I(ag, 0xa78);
    if(slot < 0 || slot > 3) return;
    Ptr mesh = P(ag, 0x938 + slot * 8);
    if(mesh) FN(0x3219e0, SetVtxTimeFn)(mesh, frameTime);
}

static int append_int(char *buf, int pos, int v){
    char tmp[12];
    int n = 0;
    if(v < 0) v = 0;
    if(v == 0){ buf[pos++] = '0'; return pos; }
    while(v > 0 && n < 10){ tmp[n++] = (char)('0' + (v % 10)); v /= 10; }
    while(n > 0) buf[pos++] = tmp[--n];
    return pos;
}

static void update_hud(Ptr base, Ptr pop, RifleState *st, int visible, int mag, int reserve, int reloading){
    if(!pop) return;
    if(!visible){
        if(st->hudWidget && st->hudVisible){
            FN(0x384b10, OneFn)(st->hudWidget);
            st->hudVisible = 0;
        }
        return;
    }
    U a[9], b[9];
    Vec size;
    StrInitFn sinit = FN(0x371f70, StrInitFn);
    float w = F(pop, 0x164), h = F(pop, 0x168);
    if(!(w > 0.5f && h > 0.3f)) return;
    Vec pos = { w - 0.145f, 0.115f };

    if(!st->hudWidget){
        sinit((Ptr)a, "");
        st->hudWidget = FN(0x385a70, MakeTextFn)(pop, (Ptr)a, (Ptr)a, pos.x, pos.y, 0.032f);
        if(!st->hudWidget) return;
        FN(0x384b30, OneFn)(st->hudWidget);
        FN(0x383730, ColorFn)(st->hudWidget, 0x10000);
        st->lastHudMag = -1;
        st->lastHudRes = -1;
        st->lastHudRel = -1;
    }

    if(st->lastHudMag != mag || st->lastHudRes != reserve || st->lastHudRel != reloading){
        char msg[32];
        int p = 0;
        p = append_int(msg, p, mag);
        msg[p++] = ' '; msg[p++] = '/'; msg[p++] = ' ';
        p = append_int(msg, p, reserve);
        if(reloading){
            const char *r = "  [RELOAD]";
            for(int i = 0; r[i] && p < 30; i++) msg[p++] = r[i];
        }
        msg[p] = 0;
        unsigned col = reloading ? 0xffffc44d : (mag == 0 ? 0xffff6b5b : 0xfff3ead8);
        FN(0x384780, ColorFn)(st->hudWidget, col);
        sinit((Ptr)b, msg);
        FN(0x3847c0, TextFn)(st->hudWidget, &size, (Ptr)b);
        st->lastHudMag = mag;
        st->lastHudRes = reserve;
        st->lastHudRel = reloading;
    }
    FN(0x384c10, MoveFn)(st->hudWidget, &pos);
    FN(0x384b20, OneFn)(st->hudWidget);
    st->hudVisible = 1;
}

static void start_reload(Ptr base, Ptr ag, RifleState *st){
    st->reloading = 1;
    st->reloadTimer = 0.0f;
    st->reloadStage = 1;
    if(ag){
        /* Verified ABI: mbAgent::setAction(ag, channel=1, actionNo=196) — channel FIRST! */
        I(ag, 0x911c) = ACT_RELOAD_RIFLE;
        I(ag, 0x90d4) = 5; /* native aa_reloading state */
        FN(0x2c2c0, SetActionFn)(ag, 1, ACT_RELOAD_RIFLE);
    }
    play_agent_snd(base, ag, st->sndMagOut);
}

/* Hook 1: Wraps mbTacticalWindow::updateControls (RVA 0x267c80, called at 0x255f39). */
static void do_tick(Ptr win, float dt, float a2, Ptr base){
    RifleState *st = (RifleState*)(base + RIFLE_STATE_RVA);
    UpdateControlsFn orig = FN(0x267c80, UpdateControlsFn);

    if(!rifle_enabled(base)){
        orig(win, dt, a2);
        return;
    }

    Ptr mission = P(base, 0x697e48);
    Ptr pop = win ? P(win, 0x68) : 0;
    if(st->popup != pop){
        st->popup = pop;
        st->hudWidget = 0;
        st->hudVisible = 0;
        st->reloading = 0;
        st->reloadTimer = 0.0f;
        st->fireCooldown = 0.0f;
        st->casingPending = 0;
        st->boltPending = 0;
        st->magInit = 0;
    }

    resolve_ids(base, st);
    Ptr player = mission ? get_agent(mission, I(mission, 0xc0)) : 0;
    int wielding = is_wielding_rifle(player, st->rifleItemNo);

    if(dt < 0.0f || dt > 0.25f) dt = 0.016f;
    if(st->fireCooldown > 0.0f){
        st->fireCooldown -= dt;
        if(st->fireCooldown < 0.0f) st->fireCooldown = 0.0f;
    }
    if(st->casingPending){
        st->casingTimer -= dt;
        if(st->casingTimer <= 0.0f){
            st->casingPending = 0;
            if(player && I(player, 0x30) == 1)
                play_agent_snd(base, player, st->sndCasing);
        }
    }
    if(st->boltPending){
        st->boltTimer -= dt;
        if(st->boltTimer <= 0.0f){
            st->boltPending = 0;
            if(wielding) set_bolt_frame(base, player, 2.0f);
        }
    }

    if(!wielding){
        if(st->reloading){
            st->reloading = 0;
            st->reloadTimer = 0.0f;
            st->reloadStage = 0;
        }
        update_hud(base, pop, st, 0, 0, 0, 0);
        orig(win, dt, a2);
        return;
    }

    int wSlot = I(player, 0xa78);
    Ptr rifleItem = player + 0xa1c + wSlot * 8;
    int aSlot = find_ammo_slot(player, st->ammoItemNo);
    Ptr ammoItem = (aSlot >= 0) ? (player + 0xa1c + aSlot * 8) : 0;
    int reserve = ammoItem ? get_item_ammo(base, ammoItem) : 0;

    if(!st->magInit){
        int m = get_item_ammo(base, rifleItem);
        if(m > MAG_CAP) m = MAG_CAP;
        st->magCount = m;
        st->magInit = 1;
    }
    int mag = st->magCount;

    if(!st->reloading){
        set_item_ammo(base, rifleItem, mag);
    }

    Ptr in = base + 0x6dbd10;
    int relKey = (int)base[RELOAD_KEY_RVA];
    if(relKey <= 0 || relKey > 220) relKey = DEFAULT_RELOAD_KEY;

    if(!st->reloading && mag < MAG_CAP && reserve > 0 && FN(0x306f70, KeyFn)(in, relKey)){
        start_reload(base, player, st);
    }

    int lmbClicked = FN(0x306f70, KeyFn)(in, 0xe0);
    if(lmbClicked && !st->reloading && mag == 0){
        play_agent_snd(base, player, st->sndEmpty);
        if(reserve > 0){
            start_reload(base, player, st);
        }
    }

    if(st->reloading){
        st->reloadTimer += dt;
        /* Keep upper-body reload animation smoothly synchronized across full 2.5s duration */
        float prog = st->reloadTimer / RELOAD_DURATION;
        if(prog < 0.0f) prog = 0.0f;
        if(prog > 0.99f) prog = 0.99f;
        I(player, 0x911c) = ACT_RELOAD_RIFLE;
        I(player, 0x90d4) = 5;
        if(I(player, 0x878) != ACT_RELOAD_RIFLE){
            FN(0x2c2c0, SetActionFn)(player, 1, ACT_RELOAD_RIFLE);
        }
        FN(0x2cd70, SetActionProgFn)(player, 1, prog);

        if(st->reloadStage < 2 && st->reloadTimer >= 1.35f){
            play_agent_snd(base, player, st->sndMagIn);
            st->reloadStage = 2;
        }
        if(st->reloadStage < 3 && st->reloadTimer >= 2.25f){
            play_agent_snd(base, player, st->sndReloadDone);
            st->reloadStage = 3;
        }
        if(st->reloadTimer >= RELOAD_DURATION){
            int needed = MAG_CAP - st->magCount;
            int loaded = needed < reserve ? needed : reserve;
            if(loaded > 0 && ammoItem){
                st->magCount += loaded;
                reserve -= loaded;
                set_item_ammo(base, ammoItem, reserve);
                set_item_ammo(base, rifleItem, st->magCount);
            }
            st->reloading = 0;
            st->reloadTimer = 0.0f;
            st->reloadStage = 0;
            I(player, 0x90d4) = 0;
            FN(0x2c2c0, SetActionFn)(player, 1, -1);
            mag = st->magCount;
        }
    }

    update_hud(base, pop, st, 1, mag, reserve, st->reloading);
    orig(win, dt, a2);
}

/* Hook 2: Wraps mbAgent::spawnMissile (RVA 0x62490, called at 0x4f977). */
static int do_spawn(Ptr agent, Ptr base){
    SpawnMissileFn orig = FN(0x62490, SpawnMissileFn);
    if(!rifle_enabled(base)) return orig(agent);

    RifleState *st = (RifleState*)(base + RIFLE_STATE_RVA);
    resolve_ids(base, st);
    Ptr mission = P(base, 0x697e48);
    Ptr player = mission ? get_agent(mission, I(mission, 0xc0)) : 0;

    if(agent != player || !is_wielding_rifle(agent, st->rifleItemNo))
        return orig(agent);

    if(st->reloading || st->fireCooldown > 0.0f || st->magCount <= 0)
        return -1;

    int res = orig(agent);
    if(res >= 0){
        if(st->magCount > 0) st->magCount--;
        int wSlot = I(agent, 0xa78);
        set_item_ammo(base, agent + 0xa1c + wSlot * 8, st->magCount);
        st->fireCooldown = FIRE_INTERVAL;
        st->casingPending = 1;
        st->casingTimer = CASING_DELAY;
        /* Mechanical bolt cycling vertex animation */
        set_bolt_frame(base, agent, 1.0f);
        st->boltPending = 1;
        st->boltTimer = BOLT_CYCLE_TIME;
    }
    return res;
}

/* Hook 3: Post-hook for mbMission::calculateDamage (RVA 0x1780d0). */
static void do_damage_post(Ptr mission, Ptr missile, float *damage, int attackerNo, int victimNo, Ptr base){
    if(!rifle_enabled(base) || !mission || !missile || !damage) return;
    RifleState *st = (RifleState*)(base + RIFLE_STATE_RVA);
    resolve_ids(base, st);
    if(st->rifleItemNo < 0) return;

    int playerNo = I(mission, 0xc0);
    if(attackerNo != playerNo || victimNo == playerNo || victimNo < 0) return;
    if(I(missile, 0x2030) != st->rifleItemNo) return;

    Ptr victim = get_agent(mission, victimNo);
    if(!victim || I(victim, 0x30) != 1) return;
    if(FN(0x170520, GetRelationFn)(mission, attackerNo, victimNo) != -1) return;

    *damage = LETHAL_DAMAGE;
}

/* Hook 4: Wraps mbAgent::updateReloadAction (RVA 0x61e90, called at 0x4ea1d).
   Prevents native musket ramrod reload (199) from replacing our non-ramrod reload (196). */
static void do_update_reload(Ptr agent, Ptr itemKind, Ptr base){
    FN(0x61e90, UpdateReloadFn)(agent, itemKind);
    if(!rifle_enabled(base) || !agent) return;
    RifleState *st = (RifleState*)(base + RIFLE_STATE_RVA);
    resolve_ids(base, st);
    Ptr mission = P(base, 0x697e48);
    Ptr player = mission ? get_agent(mission, I(mission, 0xc0)) : 0;
    if(agent == player && is_wielding_rifle(agent, st->rifleItemNo)){
        I(agent, 0x911c) = ACT_RELOAD_RIFLE;
    }
}

/* Hook 5: Wraps mbAgent::useAmmo (RVA 0x62d90, called at 0x4f997, 0x4fc8c, 0x4fe35).
   Suppresses native reserve-ammo deduction for the player's Personal Hunting Rifle so
   only our atomic reload completion transfers rounds from reserve into the 6-round magazine. */
static int do_use_ammo(Ptr agent, int amount, Ptr base){
    UseAmmoFn orig = FN(0x62d90, UseAmmoFn);
    if(!rifle_enabled(base) || !agent) return orig(agent, amount);
    RifleState *st = (RifleState*)(base + RIFLE_STATE_RVA);
    resolve_ids(base, st);
    Ptr mission = P(base, 0x697e48);
    Ptr player = mission ? get_agent(mission, I(mission, 0xc0)) : 0;
    if(agent == player && is_wielding_rifle(agent, st->rifleItemNo)){
        return 0;
    }
    return orig(agent, amount);
}

/* Single freestanding entry point with 5 opcodes (0=tick, 1=spawn, 2=damage_post, 3=update_reload, 4=use_ammo). */
long long rifle(int op, U a1, U a2, U a3, U a4, U a5, U a6){
    if(op == 0){
        union { U u; float f; } f1 = {a2}, f2 = {a3};
        do_tick((Ptr)a1, f1.f, f2.f, (Ptr)a4);
        return 0;
    }
    if(op == 1){
        return (long long)do_spawn((Ptr)a1, (Ptr)a2);
    }
    if(op == 2){
        do_damage_post((Ptr)a1, (Ptr)a2, (float*)a3, (int)a4, (int)a5, (Ptr)a6);
        return 0;
    }
    if(op == 3){
        do_update_reload((Ptr)a1, (Ptr)a2, (Ptr)a3);
        return 0;
    }
    if(op == 4){
        return (long long)do_use_ammo((Ptr)a1, (int)a2, (Ptr)a3);
    }
    return 0;
}
