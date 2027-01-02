/* Sort player backpack (side 0, right panel) via a native Sort button on all inventory screens (Bit 23).
 * Category order: Rare/Valuables -> Books -> Food (+Morale) -> Trade Goods -> Weapons/Ammo/Shields
 * -> Armor -> Horses -> Empty slots. Within a category, highest modified value first.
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

#define FN_ITEM_VALUE        0x13fb90u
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
    uint64_t key; /* category, then descending item value */
} SortEntry;

static int64_t item_get_slot(const uint8_t *ik, int32_t slot) {
    const int64_t *beg = *(const int64_t *const *)(ik + 0x120);
    const int64_t *end = *(const int64_t *const *)(ik + 0x128);
    if (!beg || end <= beg) return 0;
    if ((uintptr_t)slot >= (uintptr_t)(end - beg)) return 0;
    return beg[slot];
}

static uint64_t sort_key(Ptr base, const uint8_t *items, int32_t num_items, uint64_t raw) {
    int32_t id = (int32_t)raw;
    if (id < 0 || id >= num_items) return UINT64_MAX;
    const uint8_t *ik = items + (uintptr_t)id * ITEM_SIZE;
    uint64_t props = *(const uint64_t *)(ik + 0x6c0);
    uint32_t type = (uint32_t)(props & 0xffu);
    int32_t val = *(const int32_t *)(ik + 0x6d0);
    int32_t food_bonus = (int32_t)item_get_slot(ik, 1); /* slot_item_food_bonus */
    int is_food = (food_bonus > 0) || ((props & 0x80000ULL) != 0);

    /* Keep trade goods in their original category regardless of quality. */
    uint32_t tier = 7u;
    if (is_food) tier = 2u;
    else if (type == 11u) tier = val >= 1500 ? 0u : 3u;
    else if (type == 20u || type == 19u) tier = 1u;
    else if (type == 17u || type == 18u || (type >= 2u && type <= 10u)) tier = 4u;
    else if (type >= 12u && type <= 15u) tier = 5u;
    else if (type == 1u) tier = 6u;

    /* WSE2's item value includes the modifier, before trader-specific adjustments.
       Equal values keep their original order via stable insertion sort. */
    typedef int32_t (*value_fn)(const uint64_t *);
    int32_t value = ((value_fn)(base + FN_ITEM_VALUE))(&raw);
    return ((uint64_t)tier << 32) | (UINT32_MAX - (uint32_t)(value > 0 ? value : 0));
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
        /* Center in the gap between the gear panel and armor stats, above the footer. */
        btn = ((Ptr (*)(void *, void *, float, float, float))(base + FN_CREATE_SHORT_BTN))(
            popup, label, 0.515f, 0.222f, 0.04f);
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
        buf[i].key = sort_key(base, items, num_items, buf[i].raw);
    }

    /* Stable insertion sort (cap <= 96). */
    for (int32_t i = 1; i < cap; i++) {
        SortEntry cur = buf[i];
        int32_t j = i - 1;
        while (j >= 0 && cur.key < buf[j].key) {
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
