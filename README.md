# Warband QoL Tracker

[Download the Windows installer](https://github.com/Henri-Fakhouri/warband_QOL/raw/refs/heads/main/dist/WarbandQoL-Setup.exe) | [SHA-256 checksum](dist/SHA256SUMS) | [Build and test](BUILD.md)

Choose from eight tracker features, four optional Pendor Enhanced cheats (including the Personal Hunting Rifle) and a steward dialogue fix for Mount & Blade: Warband 1.174 with WSE2 x64 1.1.5.9. Developed for Pendor Enhanced on Windows.

## Install or change features

If you have the earlier Tracker build, close the game and use its original installer to uninstall that copy first. Keep your existing shortcut. Both versions use the same executable name.

1. Keep the original `mb_warband_wse2_x64.exe` in the game folder. Setup requires that exact build and write access to the folder.
2. Run `WarbandQoL-Setup.exe` on Windows x64 with .NET Framework 4.8. The installer is unsigned and runs offline. No SDK or Python is required.
3. Choose the game folder and launch module. Check the features you want and click **Install**.
4. Choose **Play** to start the selected module and close setup. **Add shortcut** is optional. It creates a desktop shortcut for the selected module.

**Defaults** enables all six convenience features, buttons and hotkeys. **Cheat XP** and **Max Stats** are off by default. Both require buttons. Selecting either enables buttons and hiding buttons clears both cheats. Ctrl + drag works independently of both control options.

Setup adds one file to the game folder, `mb_warband_wse2_x64_QoL_Tracker.exe`. The original game and earlier QoL builds stay intact. Keep the installer anywhere you like. You can run the game through an optional shortcut without keeping setup open. Warband and its graphics backend may still produce their own logs.

To change features, close the tracker game and reopen setup. **Apply changes** updates all modules using the tracker copy. **Previous settings** previews the last saved selection. Click **Apply changes** to restore it. Setup leaves save data alone. Settings and one previous selection live inside the executable. The Pendor options are independent of tracker presets and Previous settings.

### Make them love you

Enable **Fiefs / 99 relation** in setup and apply. After restarting, enter a village or town and choose **CHEAT : Make them love you** just above Leave. It sets only that settlement's relation with you to 99 and reloads the menu. Castles are excluded. Saving makes the relation change permanent in that save, even if you later remove the option.

The Pendor options edit the installed module for all launchers. Each starts off on an unmodified installation. Setup disables unsupported edits and backs up each affected file before changes. Uninstall removes recognized edits.

### Character relations

Enable **Characters / 99 personal relation in dialogue** and restart Pendor Enhanced. In a conversation with a lord, lady, companion or another individual hero, select **CHEAT : Make them love you**. Click through the confirmation to return to the conversation. The cheat sets the speaker's base relation to 99. Honor and personality can modify the displayed value. Faction relations, courtship requirements and quest flags are separate.

Generic units with shared records and some scripted conversations have no option. This edit requires a recognized conversation.txt and scripts.txt. Setup backs up conversation.txt before changing it. Removing the option leaves any saved relation changes in place.

### Stuck steward dialogue

Check **Fix stuck steward building dialogue** to repair the missing fief choices and the broken exit after selecting an improvement. Setup offers this option only on the recognized affected Pendor Enhanced dialogue file or its installer-repaired version. If you already fixed it manually, the checkbox stays disabled and your fix survives uninstall. Restart Warband to load changes.

### One-day construction and repairs

Close Warband, check **One-day construction and repairs**, then click **Install** or **Apply changes**. This optional edit applies to `Modules/Pendor Enhanced/menus.txt` across all launchers, regardless of the launch module selected above. Setup reads the current setting from that file. Normal installations start unchecked. A missing or unrecognized construction menu disables the checkbox.

New projects cost the usual amount and are scheduled for 24 hours. Pendor checks completion every 12 hours. Existing projects keep their deadlines. Uncheck and apply to restore normal durations. Uninstall also restores recognized one-day timing, including a matching manual edit. Each change keeps the previous menu as a timestamped `menus.txt.qol-*.bak` beside the file.

Keep a copy of the exact supported WSE2 installation separately. The installer contains only the extension and patch data. It cannot restore the base game, modules, saves or WSE2 itself. Other modules are selectable but unverified. Menu IDs and interface layouts can vary.

## Max Stats

Enable **Max Stats** in setup. Ask a recruited companion to show their skills. Click **Max Stats** at the bottom center of their character sheet, then **Done**. **Reset Changes** restores the sheet as it was when opened, undoing manual allocations made since opening it.

The button raises attributes to 63, visible skills to their module caps and all seven weapon proficiencies to 699. Higher values stay intact. Level, XP, unspent points, current health, equipment and other troops are untouched. Changes persist when you save. The guard requires a hero in the player party with a trp_npc ID prefix, as used by Pendor Enhanced. Other modules may use different IDs.

## Quest markers

Enable **Quest markers** in setup and load a single-player campaign. On the world map, gold labels mark active objectives. Arrows at the edges point toward off-screen targets. Press **F6** to cycle the camera through targets without issuing movement orders. Press **F5** to cycle through quest givers. The hotkeys option controls both keys. Up to 24 labels are shown, with one label per party.

The tracker checks every active quest for its giver, including successful quests awaiting turn-in. Aqua labels show the giver's name. A Held prefix indicates the confirmed captor. The tracker checks the noble's current party, attached settlement, or captor roster and can match local officials to a town or village. When no live location can be verified, it skips the giver. A giver sharing an objective's location takes label priority. Both keys still work.

For objective markers the tracker recognizes 27 Pendor Enhanced quest IDs. It looks for the following targets when available.

- The assigned bandit lair, quest looter groups, troublesome bandits, tracked bandits, the ransom party, marauding Jatu, the merchant caravan, runaway serfs, the spy and the opening hostage quest's looters.
- The quest village for a fugitive, villages and towns for bandit problems, tax collection, deliveries and training. It cannot mark people inside a scene.
- The party led by the requested lord for message delivery, collecting debt, capturing a hero and reporting to the army. Rescue and prisoner-message quests use the current captor's roster.

Hidden objectives can be marked beyond spotting distance. Markers do not reveal parties to the campaign simulation, enable hidden lairs or change quest progress. Approach a hidden lair normally to discover it. A quest can still be in the journal when its parties have vanished. There is no marker for an absent objective or an unsupported stage. Other campaigns may use different slots and IDs.

## Ctrl + drag

Hold **either Ctrl key**, press and hold **left mouse** on an item, then sweep across the same panel. Release either input to stop. Start on the other side to reverse direction. Sweeping requires two inventory grids. It works in regular Inventory, loot, trade and chest screens. Equipment slots and single-grid screens are excluded.

**Regular Inventory uses a nine-slot discard panel.** Items moved there may be lost when you close the screen. Sweep from the left panel to take them back before closing.

The first click follows normal Warband rules. Further transfers use the native item actions, skip empty slots and visit each slot once per stroke. During trade, the sweep skips items that would exceed either trading balance and continues to the next slot. Scrolling, leaving the panel or running out of space ends the stroke. Start a fresh stroke to resume. Check the pending total before accepting a trade.

Between frames the handler traces a straight line. At low frame rates a sharp turn can cross an unintended slot. Try straight passes first. Buying and selling have been observed in play. Coverage of the other screens is based on offline tests.

## Controls

| Screen | Button | Key | Effect |
| --- | --- | --- | --- |
| Party | Upgrade All | F7 | Spends available gold immediately. Randomly chooses between enabled promotion paths for each soldier. |
| Loot | Loot All | F8 | Moves loot into free backpack slots, including off-screen items. |
| Battle results | Recruit All | F9 | Recruits rescued regular soldiers up to party capacity. |
| Battle results | Capture All | F10 | Takes regular prisoners up to prisoner capacity. |
| Party | Cheat XP | Click only | Makes eligible regular soldiers ready for one promotion. Upgrading still costs gold. |

Release Ctrl, Shift and the mouse buttons before using hotkeys. Leave heroes and companions to manual management. Loot All checks loot mode, menu and source. It supports the Pendor battle pool, slaughtered cattle, village raids, supplies and rewards, bandit lairs and the Noldor castle reward. Trade, chest and equipment screens are excluded.

## Removal and saves

Run the installer again, select the same game folder and choose **Uninstall**. Setup removes the verified tracker executable and reverts recognized Pendor edits. You can delete any optional desktop shortcuts manually. Alternatively, keep using your original launcher.

### Personal Hunting Rifle (Optional Cheat)

Enable **Personal Hunting Rifle — Exclusive semi-automatic cheat weapon** in setup (off by default) and click **Install** or **Apply changes**. The installer deploys the CC0 rifle meshes, DDS textures, WAV sounds and save-safe Pendor Enhanced edits (`item_kinds1.txt`, `menus.txt`, `sounds.txt`, `particle_systems.txt`, `module.ini`) with timestamped `.qol-*.bak` backups, while keeping `actions.txt` and the original `mb_warband_wse2_x64.exe` untouched.

**Obtaining the rifle in an existing campaign:**
1. Open the **Camp** menu on the world map with at least 2 free inventory slots.
2. Select **CHEAT : Acquire Personal Hunting Rifle**. This grants 1× **Personal Hunting Rifle** (STR 30 requirement, 6-round magazine, mounted & dismounted) and 1× **Rifle Cartridges** (120 reserve rounds). It does not appear in shops, loot tables, tournaments or NPC inventories.

**Controls and gameplay:**
- **Left-click**: Fires one round per click (~3 shots/sec max cadence) with recoil, muzzle flash, light smoke, visible brass casing ejection, gunshot/cycling audio and delayed casing clink.
- **T** (default reload key): Manually reloads the 6-round magazine (~2.5 s), preserving unused rounds during partial reloads. `R` is preserved for the native first/third-person camera toggle, and `V` was avoided because Pendor Enhanced binds `V` to ranged combat triggers in `mission_templates.txt`.
- **Auto-reload**: Clicking fire on an empty magazine plays a dry-fire click and automatically reloads if reserve cartridges remain.
- **Native HUD**: Displays `6 / 120` (and `[RELOAD]` while reloading) at the bottom-right only while the rifle is equipped.
- **Combat cheat (player-only, single-player only)**: Valid hostile combatants die in one hit through the native damage pipeline (preserving hit location, death animations, ragdolls, blood, kill attribution, XP, firearm proficiency and quest progression). Hostile shields shatter immediately with native effects and the same shot lethally strikes the bearer; terrain and scene obstacles continue to block shots normally.

**Safe removal and save compatibility:**
1. Before disabling or uninstalling the rifle, open the **Camp** menu and select **Safely Remove Personal Hunting Rifle** to strip the rifle and cartridges from your inventory and equipment, then save your game.
2. Unchecking the rifle or clicking **Uninstall** uses **save-compatible removal by default**: it removes the custom assets, camp menu entries and resource registration, and replaces the two appended `item_kinds1.txt` entries with inert `invalid_item` placeholders so existing item counts and indices never shift.

**Known limitations and manual in-game validation:**
- Automated offline tests verify the compiled x64 machine code (Unicorn emulation of firing, 6-round magazine accounting, partial/empty reload, interruption, HUD updates, multiplayer/player-only/hostile damage guards), BRF byte layout, module patcher, and installer UI. Visual alignment (hand positioning, 1st/3rd-person/mounted framing, casing trajectory, muzzle flash, smoke, audio sync and live Pendor combat) must be confirmed in-game by loading an existing Pendor Enhanced save, acquiring the rifle from Camp, firing/reloading mounted and dismounted, testing against ordinary and heavily armoured Pendor troops and shielded enemies, and verifying save-compatible removal.
- See [ASSET_LICENSES.md](ASSET_LICENSES.md) for full CC0 asset licences and attribution.

The installer never edits saves. In-game actions, including XP gains and money spent, persist when you save. Keep a separate save before trying new features.

## Project

The [current engine source](engine/personal2) and [installer](installer) are included alongside the earlier versions and offline tests. The installer has been tested on a disposable game copy. Setup verifies the selected settings, PE checksum and underlying build hash. Offline simulations cover the native handlers with stand-ins for some campaign and rendering services. They do not verify every screen or module in live play.

