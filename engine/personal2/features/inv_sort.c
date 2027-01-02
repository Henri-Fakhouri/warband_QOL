/* Sort player backpack (side 0, right panel) via a native Sort button on all inventory screens (Bit 23).
 * Category order: Rare/Valuables -> Books -> Food (+Morale) -> Trade Goods -> Weapons/Ammo/Shields
 * -> Armor (Helm/Body/Boots/Gloves) -> Horses -> Empty slots.
 * Preserves per-slot trade/session flags (+0x6d8) and stored prices (+0x9d8), then refreshes grid (0x13c620).
 */
#include <stdint.h>

typedef uint8_t *Ptr;
#define I(p, o) (*(int32_t *)((p) + (o)))
#define U(p, o) (*(uint32_t *)((p) + (o)))
#define Q(p, o) (*(uint64_t *)((p) + (o)))
#define P(p, o) (*(Ptr *)((p) + (o)))

#define SORT_BTN_STATE_RVA   0x85a160u
#define MASK_LO_RVA          0x859f00u
#define MASK_EXT_RVA         0x859f05u
#define MASK_BUTTONS         0x40u /* Bit 6 */
#define MASK_SORT_INV        0x80u /* Bit 23 */

#define G_ITEMKINDS_RVA      0x697e30u
#define G_GAME_RVA           0x697e40u
#define G_NUM_ITEMS_RVA      0x697e74u

#define FN_UPDATE_INV_GRID   0x13c620u
#define FN_GET_NUM_SLOTS     0x28c620u
#define FN_RGLSTR_CTOR       0x371f70u
#define FN_CREATE_SHORT_BTN  0x388920u

#define ITEM_SIZE            0x770u
#define TROOP_SIZE           0xa28u

typedef struct {
    uint64_t raw;
    uint32_t flags;
    int32_t  price;
    uint64_t key1; /* tier(8) | sub(8) | unique_inv(1) | inv_primary(23) | inv_val(24) */
    uint64_t key2; /* item_id(32) | inv_item_flags(32) */
} SortEntry;

static int64_t item_get_slot(const uint8_t *ik, int32_t slot) {
    const int64_t *beg = *(const int64_t *const *)(ik + 0x120);
    const int64_t *end = *(const int64_t *const *)(ik + 0x128);
    if (!beg || end <= beg) return 0;
    if ((uintptr_t)slot >= (uintptr_t)(end - beg)) return 0;
    return beg[slot];
}

static uint32_t clamp_u24(int32_t v) {
    if (v <= 0) return 0u;
    if (v >= 0xffffff) return 0xffffffu;
    return (uint32_t)v;
}

static void compute_keys(const uint8_t *items, int32_t num_items, uint64_t raw,
                         uint64_t *out1, uint64_t *out2) {
    int32_t id = (int32_t)(uint32_t)raw;
    uint32_t iflags = (uint32_t)(raw >> 32);
    if (id < 0 || id >= num_items) {
        *out1 = ~0ULL;
        *out2 = ~0ULL;
        return;
    }
    const uint8_t *ik = items + (uintptr_t)id * ITEM_SIZE;
    uint64_t props = *(const uint64_t *)(ik + 0x6c0);
    uint32_t type = (uint32_t)(props & 0xffu);
    int32_t val = *(const int32_t *)(ik + 0x6d0);
    int32_t food_bonus = (int32_t)item_get_slot(ik, 1); /* slot_item_food_bonus */
    int is_food = (food_bonus > 0) || ((props & 0x80000ULL) != 0);
    int is_unique = (props & 0x1000ULL) != 0;

    uint32_t tier = 7u, sub = 0u, primary = 0u, uniq_inv = 1u;
    if (is_food) {
        tier = 2u;
        primary = food_bonus > 0 ? (uint32_t)(food_bonus > 0xffff ? 0xffff : food_bonus) : 0u;
    } else if (type == 11u) {
        if (val >= 1500) {
            tier = 0u; /* Rare / Valuables: Qualis Gem, Diamonds, Gold Bar, Noldor Goods, Treasure */
        } else {
            tier = 3u; /* Trade Goods */
        }
    } else if (type == 20u || type == 19u) {
        tier = 1u; /* Books */
    } else if (type == 17u || type == 18u || (type >= 2u && type <= 10u)) {
        tier = 4u; /* Weapons, Ammo & Shields */
        uniq_inv = is_unique ? 0u : 1u;
        switch (type) {
            case 17u: sub = 0u; break; /* Musket / Rifle */
            case 18u: sub = 1u; break; /* Bullets / Ammo */
            case 2u:  sub = 2u; break; /* 1H */
            case 3u:  sub = 3u; break; /* 2H */
            case 4u:  sub = 4u; break; /* Polearm */
            case 8u:  sub = 5u; break; /* Bow */
            case 9u:  sub = 6u; break; /* Crossbow */
            case 10u: sub = 7u; break; /* Thrown */
            case 5u:  sub = 8u; break; /* Arrows */
            case 6u:  sub = 9u; break; /* Bolts */
            case 7u:  sub = 10u; break; /* Shield */
            default:  sub = 15u; break;
        }
    } else if (type >= 12u && type <= 15u) {
        tier = 5u; /* Armor: Helm(12) -> Body(13) -> Boots(14) -> Gloves(15) */
        sub = type - 12u;
        uniq_inv = is_unique ? 0u : 1u;
    } else if (type == 1u) {
        tier = 6u; /* Horses */
        uniq_inv = is_unique ? 0u : 1u;
    }

    uint32_t inv_primary = 0x7fffffu - (primary & 0x7fffffu);
    uint32_t inv_val = 0xffffffu - clamp_u24(val);
    *out1 = ((uint64_t)tier << 56) | ((uint64_t)sub << 48) |
            ((uint64_t)uniq_inv << 47) | ((uint64_t)inv_primary << 24) |
            (uint64_t)inv_val;
    *out2 = ((uint64_t)(uint32_t)id << 32) | (uint64_t)(0xffffffffu - iflags);
}

static int entry_less(const SortEntry *a, const SortEntry *b) {
    if (a->key1 != b->key1) return a->key1 < b->key1;
    return a->key2 < b->key2;
}

static int poll_sort_button(Ptr w, Ptr base) {
    Ptr popup = P(w, 0xce0);
    if (!popup) return 0;
    Ptr *slot = (Ptr *)(base + SORT_BTN_STATE_RVA);
    Ptr btn = *slot;
    if (!btn) {
        _Alignas(16) uint8_t label[0x48];
        for (int i = 0; i < (int)sizeof(label); i++) ((volatile uint8_t *)label)[i] = 0;
        const char txt[5] = { 'S', 'o', 'r', 't', 0 };
        ((void (*)(void *, const char *))(base + FN_RGLSTR_CTOR))(label, txt);
        /* Place right above Return/Done (0.512, 0.030) in the open bottom-center strip. */
        btn = ((Ptr (*)(void *, void *, float, float, float))(base + FN_CREATE_SHORT_BTN))(
            popup, label, 0.512f, 0.078f, 0.04f);
        *slot = btn;
        return 0;
    }
    // WSE2 checkState returns bool in AL. The upper bytes of EAX can be nonzero on idle frames.
    typedef _Bool (*poll_fn)(void *, uint32_t);
    Ptr vtbl = P(btn, 0);
    if (!vtbl) return 0;
    return ((poll_fn)P(vtbl, 0xb8))(btn, 0x10000u) != 0;
}

void inv_sort(Ptr w, Ptr base) {
    if (!w || !base) return;
    if (!(base[MASK_EXT_RVA] & MASK_SORT_INV) || !(base[MASK_LO_RVA] & MASK_BUTTONS)) return;
    if ((unsigned)I(w, 8) > 4u || I(w, 0xcd8) != 2) return;

    int clicked = poll_sort_button(w, base);
    if (!clicked) return;
    if (I(w, 0xea0) != 0 || I(w, 0xeb8) != -1 || I(w, 0xebc) != -1) return;

    Ptr game = P(base, G_GAME_RVA);
    Ptr items = P(base, G_ITEMKINDS_RVA);
    int32_t num_items = I(base, G_NUM_ITEMS_RVA);
    if (!game || !items || num_items <= 0) return;

    int32_t pid = I(game, 0x42c);
    int32_t ntroops = I(game, 0x13e78);
    Ptr troops = P(game, 0x13e70);
    if (!troops || (unsigned)pid >= (unsigned)ntroops) return;

    Ptr player = troops + (uintptr_t)pid * TROOP_SIZE;
    int32_t cap = ((int32_t (*)(void *))(base + FN_GET_NUM_SLOTS))(player);
    if (cap <= 1 || cap > 96) return;

    SortEntry buf[96];
    for (int32_t i = 0; i < cap; i++) {
        buf[i].raw = Q(player, 0x1a0 + (uintptr_t)i * 8u);
        buf[i].flags = U(w, 0x6d8 + (uintptr_t)i * 4u);
        buf[i].price = I(w, 0x9d8 + (uintptr_t)i * 4u);
        compute_keys(items, num_items, buf[i].raw, &buf[i].key1, &buf[i].key2);
    }

    /* Stable insertion sort (cap <= 96). */
    for (int32_t i = 1; i < cap; i++) {
        SortEntry cur = buf[i];
        int32_t j = i - 1;
        while (j >= 0 && entry_less(&cur, &buf[j])) {
            buf[j + 1] = buf[j];
            j--;
        }
        buf[j + 1] = cur;
    }

    for (int32_t i = 0; i < cap; i++) {
        Q(player, 0x1a0 + (uintptr_t)i * 8u) = buf[i].raw;
        U(w, 0x6d8 + (uintptr_t)i * 4u) = buf[i].flags;
        I(w, 0x9d8 + (uintptr_t)i * 4u) = buf[i].price;
    }

    ((void (*)(void *, int32_t))(base + FN_UPDATE_INV_GRID))(w, 0);
}
