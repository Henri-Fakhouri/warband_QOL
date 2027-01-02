# Warband QoL

Spend less time moving items and troops. Take battlefield loot, promote your party and transfer a garrison in a few clicks. Gameplay cheats are optional and off by default.

[GitHub Releases](https://github.com/Henri-Fakhouri/warband_QOL/releases) · [Controls](#controls) · [Troubleshooting](#troubleshooting) · [Changelog](CHANGELOG.md) · [Build and test](BUILD.md)

**Download `WarbandQol.exe` from the Assets section of a release.** The source archives are for developers. The repository's [unsigned build](dist/WarbandQol.exe) has a [separate checksum](dist/SHA256SUMS).

## Requirements and compatibility

- Windows x64, .NET Framework 4.8 and Mount & Blade: Warband 1.174.
- **[Warband Script Enhancer 2](https://forums.taleworlds.com/index.php?threads/warband-script-enhancer-2.384882/) x64 1.1.5.9**, installed separately. Setup checks the original executable by SHA-256. A different build, even one with the same version label, may fail verification. Setup never downloads or installs WSE2.
- Single-player only. Native and Prophesy of Pendor 3.9.5 passed startup checks. Development and gameplay testing focused on Pendor Enhanced. Other modules may change how individual features work.

| QoL | Cheats |
| --- | --- |
| [![Quality of life options](docs/qolTab.png)](docs/qolTab.png) | [![Optional cheats](docs/cheatsTab.png)](docs/cheatsTab.png) |

Screenshots show a configured Pendor Enhanced installation. Fresh installations start with cheats off.

| Availability | Features |
| --- | --- |
| General single-player tools | Loot All, Ctrl + drag, Sort inventory (highest value first within each category, including quality modifiers), Upgrade All, Recruit All, Capture All, garrison transfers, Sprint on foot, Cheat XP, Max Stats, Multi Hit, No horse knockdowns and Always capture lords |
| Modules with matching kick and recovery animations | Spartan Kick. Outside Pendor Enhanced it uses the module’s own impact sounds. |
| Pendor Enhanced only | Quest markers, Fief & build queue manager, Prisoner tower 0% escape, No tax inefficiency, Steward Recruit Templars, Knight Templar equipment, rifle, lightsaber, Giant Bonk, favored auto-battle, prisoner sales, 4x village recruitment, 15% garrison wages, 3x market funds, faster sieges and reading, construction, two relation cheats and steward dialogue repair |

Choose **Game module** first. Greyed-out options are unavailable for that module. Hover over **(?)** for the reason. Switching modules reloads the saved selection, so apply any changes before switching.

## Install or change features

Close Warband. Setup recognizes the previous Tracker, Multi Hit, Templar, Spartan Kick and Personal Hunting Rifle releases and keeps your existing selections and shortcut. Choose the options you want and click **Apply changes** to upgrade. If Setup reports an unrecognized older copy, use that version’s installer to remove it first.

1. Keep the original `mb_warband_wse2_x64.exe` in the game folder. Setup requires that exact build and write access to the folder.
2. Run `WarbandQol.exe` from any writable folder. Setup runs offline. No SDK or Python is required.
3. Check the detected folder and select **Game module**. Use **Browse** if needed. Confirm the green WSE2 indicator, choose features and click **Install**. Back up your campaign before enabling equipment or campaign edits.
4. Choose **Play** to start the selected module and close setup. **Add shortcut** is optional. It creates a desktop shortcut for the selected module.

Use **QoL** for everyday tools and **Cheats** for equipment, combat and campaign options. Hover over or click any **(?)** for details.

**Defaults** enables six general convenience features, buttons and hotkeys. It also enables quest markers in Pendor Enhanced. Garrison transfers require buttons. **Cheat XP** and **Max Stats** are off by default. Max Stats requires buttons. Cheat XP also works with buttons hidden when Upgrade All and hotkeys are enabled. Ctrl + drag works independently of both control options.

Setup creates a separate executable per installed profile. Pendor Enhanced keeps its original Tracker filename. Other modules use `mb_warband_wse2_x64_QoL_<module>_SP.exe`. Use **Play** or **Add shortcut** to launch the correct module. Click **Add shortcut** again to update a shortcut from an older release. The original game and earlier QoL builds stay intact. Keep the installer anywhere you like. You can run the game through an optional shortcut without keeping setup open. Warband and its graphics backend may still produce their own logs.

To change features, close the tracker game and reopen setup. **Apply changes** updates the selected profile. **Previous settings** previews the last saved selection. Click **Apply changes** to restore it. Setup leaves save data alone. Settings and one previous selection live inside the executable. The earlier Pendor construction, dialogue and relations edits are independent of Tracker presets and Previous settings. Knight Templar Equipment participates in both.

### Garrison transfers

Enable **QoL → Garrison transfers** and **Show in-game buttons**. Existing installations retain their earlier selections, so check the new option when upgrading. Each click moves the chosen group immediately, including wounded soldiers. Heroes, companions and troops locked against transfer stay put. Each click stops after at most 8,192 actions. Post-battle recruitment and capture still have their own buttons.

### Fief & build queue manager (Pendor Enhanced)

Enable **QoL → Pendor Enhanced → Fief & build queue manager** (off in **Defaults**). Talk to any of your **Stewards** and select *"I want to build a fief improvement."* to open a unified native dashboard covering all towns, castles, and villages you own without getting kicked back to the world map.

- **All fiefs in one screen:** Filter by **All**, **Idle**, or **Repairs**, or click **Next Idle** to jump straight to the next fief with nothing building.
- **Upfront build queues (up to 16 per fief):** Clicking an upgrade starts it immediately if the fief is idle, or pays upfront into per-slot escrow and appends it to that fief's waiting queue. Use **[Up]** to reorder waiting items, **Queue All** to schedule all affordable upgrades on the current fief, or **Repair All Fiefs** to repair damaged buildings across all holdings.
- **Cancel waiting queue for a 100% refund:** Clicking **Cancel Queue** leaves the active build in progress untouched, clears the entire waiting queue, and refunds **100%** of the exact escrowed denars paid.
- **Automatic 12-hour queue progression:** When an active build finishes, the next queued upgrade starts automatically (respecting vanilla duration or **One-day construction**). Looted villages pause their queue until recovered; if an enemy conquers a fief, its waiting queue is automatically cancelled and refunded 100%.
- **Full Steward skill visibility:** Switch to **Locked** to see exact missing Steward skills (or Prospecting mineral vein requirements) for every locked improvement, and **Built** to review completed improvements.
- **Save-compatible & reversible:** Stores queues in unused high party slots (`400..436`) and only appends `prsnt_qol_fief_manager` to `presentations.txt` (zero edits to `scripts.txt`, `conversation.txt`, or `simple_triggers.txt`), restoring `presentations.txt` byte-for-byte on disable/uninstall.

### Always capture lords

Enable **Cheats → Always capture lords** (off in **Defaults**, on in **Select all**, available for all single-player modules with zero module file edits).

- **100% post-battle capture of capturable heroes:** Removes the post-battle escape roll for regular faction lords, kings and Prophesy of Pendor Unique Spawns (`trp[300..318]`) across both PoP/Pendor Enhanced (`menu_total_victory`) and Native-style modules (`cf_check_hero_can_escape_from_player`).
- **Preserves uncapturable special heroes:** Intentionally uncapturable quest leaders (such as Pendor's Quest 71 minor leaders outside the quest) and mercenary company leaders (`trp[1179..1189]`) still escape normally so campaign scripts remain intact.
- **No captivity escapes from your party or owned fiefs:** Suppresses the 48-hour hero escape check (`randomly_make_prisoner_heroes_escape_from_party`) for your party (`p_main_party`) and your owned castles and towns (`slot_town_lord == trp_player`), while leaving AI-held castles and towns untouched so world wars do not stall. Diplomacy peace releases, accepted ransom offers and losing a battle/fief still work normally.
- **Save-compatible and reversible:** Pure single-player engine hook with zero `.txt` edits; enable or disable mid-campaign at any time.

### Campaign options for Pendor Enhanced

- **Sell prisoners in Camp** adds **Sell all prisoners** under **Camp → Warband QoL** when your party has regular prisoners, and lets you press **F8** directly in the Party screen (when hotkeys are enabled) to sell all regular prisoners in your party immediately. The price uses Pendor’s level-based ransom broker rate. Heroes and prisoners held in centers stay put.
- **Max Stats (Camp → Warband QoL)** also adds **Max stats for all my villages and fiefs** in Pendor Enhanced, raising the village elder / steward of every village, castle, and town you own to 63 attributes, 10 in all active skills, and 699 proficiencies in one click.
- **Fief relations to 99 (Camp → Warband QoL)** also adds **Make all my faction's fiefs love you** in Pendor Enhanced, raising relations to 99 across every village, castle, and town belonging to your faction (owned by you, owned by your faction's lords, or unassigned) in one click without lowering any center already at 100.
- **4x siege construction** quarters the time for new ladder and siege tower preparations after Engineering. The estimate and actual timer both round up to a whole hour. Existing siege deadlines stay unchanged.
- **4x siege tower speed** shortens travel between waypoints while troops push the tower. Applies to attackers on either side, including quick sieges. The tower still needs a crew and the ramp deploys normally.
- **Prisoner tower 0% escape** sets the 48-hour hero escape chance to 0% for any town or castle that has a Prisoner Tower built (`slot 275 == 1`). Centers without a Prisoner Tower and field parties keep their normal escape rates.
- **No tax inefficiency** disables the weekly tax inefficiency penalty in the budget report (`prsnt_budget_report`), so owning many fiefs never reduces your rent and tariff income.
- **Recruit Templars (Steward)** adds a **Recruit Templars** dialogue option when talking to your Steward (`steward_menu`) that adds 25 Custom Knighthood Order Knights (`trp_player_knight`) and 25 Custom Knighthood Order Sergeants (`trp_player_sergeant`) directly to your party.
- **4x book reading** raises progress from 7 to 28 per eligible hour, so a fresh book takes 36 eligible hours. Existing progress, requirements and completion rewards are preserved.
- **15% garrison wages** reduces the player garrison rate from half to 15% of regular troop pay. The budget report uses the same rate. Field armies and spouse rates stay unchanged.
- **3x market funds** triples town and specialty merchants’ cash thresholds and daily refill ranges. At the next daily refresh, depleted goods merchants reach at least 10,500 denars, armorers, weaponsmiths and horse merchants 13,500, the Noldor merchant 18,000 and Quigfen 24,000. Balances do not compound. Item prices stay unchanged. Disabling restores normal refresh rules and leaves existing money in the save.
- **4x village recruits** multiplies each existing offer by four before applying the normal party capacity and 20 denars per recruit limits. Zero stays zero. Returning to the menu does not multiply the offer again. AI recruitment and troop quality stay unchanged.

Both options are off in Defaults. Their menu edits apply to all launchers of the same Pendor installation.

### Knight Templar Equipment

Enable **Knight Templar Equipment** in the installer. In Pendor Enhanced, open **Camp → Warband QoL → Give Crusader equipment**, **Give Templar equipment** or **Give TemplarBoss equipment** with ten free backpack slots. Each click grants a full set, including in saves with a previous claim. Transfer the gear through your companions’ equipment screens. Their normal stat requirements apply.

The original white set with red crosses keeps its item IDs under the name **Crusader**. **Templar** has black armor with white crosses. **TemplarBoss** has black armor with gold crosses. All three sets share the same stats.

Choose **Apply order colors** in the same menu to switch your order knights to Templar and sergeants to Crusader. This changes only pieces from these three sets. It leaves the player, companions and unrelated gear alone.

| Piece | Base statistics | Requirement |
| --- | --- | --- |
| Great Helm | 120 head armor, 2.5 weight | Strength 30 |
| Surcoat | 150 body and 100 leg armor, 8 weight | Strength 30 |
| Gauntlets | 30 body armor, 0.5 weight | Strength 30 |
| Chausses | 100 leg armor, 1 weight | Strength 30 |
| Shield | 10,000 HP, 100 resistance, 120 speed, 2 weight | Strength 30 in Tracker |
| Longsword | One or two hands, 150 cut, 120 pierce, 120 speed, 115 reach | Strength 30 |
| Greatsword | Two hands, 200 cut, 150 pierce, 115 speed, 140 reach | Strength 30 |
| Lance | Couchable, 150 pierce, 100 speed, 240 reach | Strength 30 |
| Banner | 150 cut on swings, 150 pierce on thrusts, 100 speed, 240 reach | Strength 30 |
| Warhorse | 500 HP, 100 armor, 60 speed, 60 maneuver, 80 charge | Riding 8 |

Use the **Templar Banner** with both hands for sweeping attacks. It uses Pendor’s Hafted Blade moves, including mounted slashes. With Multi Hit enabled, swings can hit multiple enemies. Use the **Templar Lance** for couching. Existing banners update on restart after applying the installer, with no new claim required. It leaves the map banner and faction heraldry alone. One ivory and crimson design is supplied. The cloth pennants are rigid. Both swords use normal combat and work with the independent Multi Hit setting. Base damage is subject to Warband combat calculations.

**Custom Knighthood Order (CKO) integration:** With Knight Templar Equipment enabled, all 30 pieces across the three sets (Great Helm, Surcoat, Gauntlets, Chausses, Shield, Longsword, Greatsword, Lance, Banner, and Warhorse) appear at the top of your Steward’s vanilla CKO Wardrobe categories (Mounts, Exceptional Body Armor, Exceptional Helms, Boots & Greaves, Gloves & Gauntlets, Quality One-Handed, Two-Handed, Polearms, and Durable Shields) with fast 1-day forge times and cheap (~1,875–3,000 denars) upgrade costs — both CKO Knights and CKO Sergeants can be equipped as full Templar cavalry. Assigning any companion to train your CKO accelerates training (+5 STR/AGI, +2 combat/riding skills, +60 weapon proficiencies per 18h, capped at the trainer’s stats up to 63/10/699) so both Knights and Sergeants reach STR 30 / Riding 8 in a few days and full companion-level stats in ~1–2 weeks. Each player-owned castle/town with a CKO Chapter also grows its garrison daily (+4 Knights and +6 Sergeants per day, capped at 100 each per chapter). Personal Hunting Rifle and Lightsaber remain strictly excluded from CKO.

The installer generates four DDS textures and a BRF from verified local Pendor resources. The Camp entry affects all launchers of that module. Use **Tracker** for the shield's Strength check. Other executables can interpret the shield as requiring Shield 30. The items stay outside the original item pools.

**Save compatibility matters even if you never claim the set.** Keep a copy of your campaign and supported module before enabling. Once enabled, clearing the checkbox or uninstalling hides the claim and **retains all 30 item definitions, module load lines and assets**. Existing gear stays in saves. Do not remove those files or switch a newer save back to an unextended module. For a full rollback, use a separate pre-install campaign and matching pre-install module backup. Keep later campaigns paired with the extended module. See [asset provenance](ASSETS.md) and [technical recovery notes](BUILD.md).

### Favored auto-battle (Pendor Enhanced)

Select **Cheats → Campaign cheats → Favored auto-battle** to include your fit commander and live companion stats when sending troops into combat. Tactics increases party attack, Surgery reduces deaths, and Ironflesh helps companions withstand multiple hits. Custom Knighthood Order knights and sergeants gain stronger ratings and a 50% chance to dodge a hit. Losses are still possible. Off by default.

### Lightsaber and Giant Bonk (Pendor Enhanced)

Select **Cheats → Equipment cheats → Lightsaber + Giant Bonk** and apply changes. With one free inventory slot, use **Camp → Warband QoL → Give Lightsaber** and equip it. It uses polearm animations on foot and horseback (matching the Templar Banner) with a 240 cm arc-blade pike mesh. Each swing or thrust releases one circular strike when you release the attack. No initial contact or Multi Hit setting is required.

The player breaks equipped enemy shields and deals 10,000 raw piercing damage to hostile human agents and enemy mounts within 4.8 metres horizontally and 2 metres vertically. This includes riders and their horses in the same swing. Facing and parries do not matter. The effect can reach through obstacles. Friendly units, your own horse, allied/riderless horses and neutral agents are excluded. Warband still decides death or unconsciousness for heroes and protected troops.

For prisoners, use **Camp → Warband QoL → Give Giant Bonk**. This oversized iron-bound oak polehammer uses the same 4.8 m pulse and shield break, with blunt damage on both the pulse and the item’s swing and thrust. A normal enemy knocked out in battle can be taken prisoner after victory, subject to campaign rules and capacity.

Discard unwanted items from your inventory as usual. Turning off the setting hides the Camp actions and stops the circular strike. The item and its resources stay registered to preserve saves.

### No horse knockdowns

Enable **Cheats → Gameplay cheats → No horse knockdowns** to stay upright when a horse charges into you on foot. You still take charge damage and can be knocked unconscious. Weapon hits, falls from the saddle and other troops retain their normal reactions. Off by default.

### Spartan Kick — Powerful kicks with shield destruction and crowd control

This optional single-player combat feature is off in **Defaults** and on in **Select all**. It uses your existing native kick key (**E**, or whatever you bound in Warband Controls), works dismounted only, applies only to the living human player, and never affects AI kicks, multiplayer, or friendly troops. Existing saves remain completely compatible. Live play has not yet been verified.

- **Responsive speed and cooldown:** Player kick actions (`prepare_kick_0..3`, `kick_right_leg`, `kick_left_leg`) play at **2.5×** speed (~0.28 s main kick clip) with a **0.5 s** player kick cooldown (jump cooldown is untouched). A low-FPS overlap guard ensures fast kicks never skip the hit window even during frame hitches.
- **Constrained forward reach:** ~**1.8 m** forward-facing cone with elevation check, native wall/prop obstruction (`getObstructingObject`), and solid-ally corridor blocking (never kicks through an ally or wall). Selects the single nearest valid hostile.
- **Strength scaling (piecewise-linear, clamped to STR 10–63):**

| Player Strength | Raw Blunt Damage | Open-Ground Knockback | Target Reaction |
| --- | --- | --- | --- |
| 10 | 20 | 0.5 m | Stagger |
| 20 | 40 | 1.5 m | Strong stagger |
| 30 | 60 | 3.0 m | Guaranteed knockdown (`strike_fall_back_rise`) |
| 63 | 100 | 5.0 m | Guaranteed knockdown (`strike_fall_back_rise`) |

- **Instant directional shield destruction:** Kicking an enemy who is actively blocking toward you with a shield immediately shatters their shield via native `mbAgent::damageShield` (preserving native break sound, splinters and inventory state) and delivers the blunt body blow in the same hit. Lowered, carried or back-facing shields are untouched.
- **Collision-aware displacement & secondary crowd control:** Knockback moves the victim smoothly through the engine's own `rglCharacterController::integrateMotion` (no teleporting; stops cleanly against walls and tumbles naturally off stairs/ledges). If the sliding victim collides with other hostile infantry along their path, up to **3 unique hostiles** receive a weaker stagger and gentle shove with zero secondary damage, zero shield breaking and no recursive chain.
- **Feedback on confirmed contact only:** Plays a custom positional low-frequency impact thump (`qol_spartan_kick.wav`, registered reversibly in Pendor's `sounds.txt` with automatic fallback to `snd_man_hit_blunt_strong` on other modules), plus native dust particles (`psys_game_hoof_dust`) and metallic sparks (`psys_fire_sparks_1`) on shields or armoured targets (`bodyArmor >= 25`). Pure misses produce zero audio or particles. Camera shake is intentionally omitted to avoid any risk of aim/look drift in first- or third-person combat.

**Quick battle check**

1. Enable **Spartan Kick** (and optionally **Multi Hit**), click **Install** or **Apply changes**, select Pendor Enhanced and click **Play**. Load a disposable save.
2. Dismount and press **E** on empty air: verify fast ~2.5× kick animation, ~0.5 s cooldown, normal jump cooldown, and zero thump/particles on miss.
3. Kick a front-facing enemy within 1.8 m (and verify misses beyond ~1.8 m, behind you, through a wall, or with an ally standing directly in front).
4. Kick a shield-blocking enemy facing you: verify instant native shield shatter + blunt damage + dust/sparks + thump sound in one kick; compare against kicking a non-blocking or back-turned shield bearer.
5. Test at STR 10, 20, 30 and 63 (open ground, near walls, near stairs/ledges, and into a tight cluster of enemies for secondary crowd control), then immediately follow a kick with a melee sword swing (with Multi Hit enabled).
6. Disable **Spartan Kick** or run **Uninstall** to revert `sounds.txt` and remove `Sounds/qol_spartan_kick.wav`.

### Multi Hit — Hit multiple enemies per melee swing

This optional single-player combat cheat is off in **Defaults** and on in **Select all**. It works automatically, even with both buttons and hotkeys off. Use the Tracker executable. No changes to Pendor files, character stats or campaign initialization are needed for Multi Hit. Existing saves are expected to work. Live play has not been verified.

WSE2 decides which targets the blade contacts. Right, left and overhead swings qualify on foot and horseback, including one- and two-handed swords, axes, maces, swing-capable polearms and other weapons using those attack types. Thrusts and missiles keep their original behavior. The enhancement adds no target cap or damage penalty. Reach, timing, armor, scenery, shield and weapon blocks, and native crush-through rules still matter. Distinct enemies can take different damage. Native horse collisions can also occur. The option never grants a horse the ability to cleave.

The attacker must be the current living, player-controlled human agent. A spectator camera grants nothing. A replacement qualifies once the engine assigns both player identity and player control. Modules with their own multihit settings keep those settings outside eligible swings.

**Quick battle check**

1. Enable **Multi Hit**, click **Install** or **Apply changes**, select Pendor Enhanced and click **Play**. Load a separate save of your current campaign and turn on damage reports.
2. On open ground, swing a long sword sideways through two or more closely spaced unshielded enemies. Check for separate damage events on distinct targets during one release. Watch a soldier behind you or beyond the tip as a control.
3. Repeat with a second swing, then try a thrust, a raised shield, a wall and a mounted pass. Check that the same target takes at most one weapon hit per swing. Animation alone is insufficient evidence.
4. Exit Warband, clear **Multi Hit**, apply and relaunch. Repeat the encounter to compare with normal single-hit combat. **Uninstall** removes the entire Tracker copy and reverts recognized Pendor edits.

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

Enable **Max Stats** in setup. Ask a companion, steward, lord or other non-player hero to show their skills. The button appears on the character sheet when the dialogue opens one. Click **Max Stats** at the bottom center of their character sheet, then **Done**. **Reset Changes** restores the sheet as it was when opened, undoing manual allocations made since opening it.

The button raises attributes to 63, visible skills to their module caps and all seven weapon proficiencies to 699. Higher values stay intact. Level, XP, unspent points, current health, equipment and other troops are untouched. Changes persist when you save. This applies to individual heroes in single-player, including those outside your party. Player and shared regular troop sheets are excluded. It adds no new dialogue choices.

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
| Inventory | Quick item transfer | Ctrl + left drag | Move items across the transfer screen. Items on the discard side are lost when you leave. |
| World map | Quest markers | F5 / F6 | Cycle through quest givers and objectives in Pendor Enhanced. |
| Party | Cheat XP + Upgrade All | F7 | Grants one round of XP, then buys available promotions. Requires both options and hotkeys. |
| Combat | Personal hunting rifle | T | Reload the equipped rifle in Pendor Enhanced. |
| Party | Upgrade All | Click only | Spends available gold immediately. Randomly chooses between enabled promotion paths for each soldier. |
| Loot | Loot All | F8 | Moves loot into free backpack slots, including off-screen items. |
| Party | Sell prisoners | F8 | Sells all regular prisoners in your party at Pendor broker rates (requires **Sell prisoners in Camp** and hotkeys). Heroes stay put. |
| Battle results | Recruit All | F9 | Recruits rescued regular soldiers up to party capacity. |
| Two-way garrison exchange | Give Troops / Give Prisoners | Click only | Move all eligible regulars of the chosen type into the garrison. |
| Two-way garrison exchange | Take Troops / Take Prisoners | Click only | Withdraw eligible regulars until the party or prisoner limit is reached. |
| Battle results | Capture All | F10 | Takes regular prisoners up to prisoner capacity. |
| Party | Cheat XP | Click only | Makes eligible regular soldiers ready for one promotion. Upgrading still costs gold. |

**F7** runs the two actions once per press. Unspent readiness remains if you run out of gold. Press again to train the next tier. Neither action has a separate hotkey.

Release Ctrl, Shift and the mouse buttons before using hotkeys. Leave heroes and companions to manual management. Loot All checks loot mode, menu and source. It supports the Pendor battle pool, slaughtered cattle, village raids, supplies and rewards, bandit lairs and the Noldor castle reward. Trade, chest and equipment screens are excluded.

## Removal and saves

Run the installer again, select the same game folder and module and choose **Uninstall**. Setup removes that profile. Removing Pendor Enhanced also reverts its recognized module edits. You can delete any optional desktop shortcuts manually. Alternatively, keep using your original launcher.

### Personal Hunting Rifle (Optional Cheat)

Enable **Personal Hunting Rifle** in setup (off by default) and click **Install** or **Apply changes**. The installer deploys the CC0 rifle meshes, DDS textures, WAV sounds and save-safe Pendor Enhanced edits (`item_kinds1.txt`, `menus.txt`, `sounds.txt`, `particle_systems.txt`, `module.ini`) with timestamped `.qol-*.bak` backups, while keeping `actions.txt` and the original `mb_warband_wse2_x64.exe` untouched.

**Obtaining the rifle in an existing campaign:**
1. Open **Camp → Warband QoL...** on the world map with at least one free inventory slot.
2. Select **Acquire Personal Hunting Rifle**. This grants 1× **Personal Hunting Rifle** (STR 30 requirement, 6-round magazine, mounted & dismounted). Reserve ammunition is unlimited. You may unequip any old cartridge stack and use the slot for another item. It does not appear in shops, loot tables, tournaments or NPC inventories.

**Controls and gameplay:**
- **Left-click**: Fires one round per click (~3 shots/sec max cadence) with recoil, muzzle flash, light smoke, visible brass casing ejection, gunshot/cycling audio and delayed casing clink.
- **T** (default reload key): Manually reloads the 6-round magazine (~2.5 s), preserving unused rounds during partial reloads. `R` is preserved for the native first/third-person camera toggle, and `V` was avoided because Pendor Enhanced binds `V` to ranged combat triggers in `mission_templates.txt`.
- **Auto-reload**: Clicking fire on an empty magazine plays a dry-fire click and automatically reloads.
- **Native HUD**: Displays `6 / INF` (and `[RELOAD]` while reloading) at the bottom-right only while the rifle is equipped.
- **Combat cheat (player-only, single-player only)**: Valid hostile combatants die in one hit through the native damage pipeline (preserving hit location, death animations, ragdolls, blood, kill attribution, XP, firearm proficiency and quest progression). Hostile shields shatter immediately with native effects and the same shot lethally strikes the bearer; terrain and scene obstacles continue to block shots normally.

**Safe removal and save compatibility:**
1. Before disabling or uninstalling the rifle, discard the rifle and any cartridges from your inventory/equipment and save your game.
2. Unchecking the rifle or clicking **Uninstall** uses **save-compatible removal by default**: it removes the custom assets, camp menu entry and resource registration, and replaces the two appended `item_kinds1.txt` entries with inert `invalid_item` placeholders so existing item counts and indices never shift.

**Known limitations and manual in-game validation:**
- Automated offline tests verify the compiled x64 machine code (Unicorn emulation of firing, 6-round magazine accounting, partial/empty reload, interruption, HUD updates, multiplayer/player-only/hostile damage guards), BRF byte layout, module patcher, and installer UI. Visual alignment (hand positioning, 1st/3rd-person/mounted framing, casing trajectory, muzzle flash, smoke, audio sync and live Pendor combat) must be confirmed in-game by loading an existing Pendor Enhanced save, acquiring the rifle from Camp, firing/reloading mounted and dismounted, testing against ordinary and heavily armoured Pendor troops and shielded enemies, and verifying save-compatible removal.
- See [ASSET_LICENSES.md](ASSET_LICENSES.md) for full CC0 asset licences and attribution.

The installer never edits saves. In-game actions, including XP gains and money spent, persist when you save. Keep a separate save before trying new features.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Folder missing or incorrect | Setup checks registered Windows and GOG installs, Steam libraries and common paths. Browse to the folder containing `Modules` and the original WSE2 executable. |
| WSE2 missing or version rejected | Click the WSE2 indicator for the project page. Check for the exact x64 1.1.5.9 build. Renaming another executable will fail the hash check. |
| No modules listed | Check that the selected folder contains `Modules\Native\module.ini` or another module with its own `module.ini`. |
| Wrong module starts | Select the module, apply any changes, then use **Play** or recreate the desktop shortcut with **Add shortcut**. |
| Apply fails | Close Warband, check write access and confirm that the original files match the supported versions. Leave unrecognized files in place. |
| Windows warns about the download | Compare `Get-FileHash .\WarbandQol.exe -Algorithm SHA256` with the checksum attached to the same release. Check the publisher under Properties → Digital Signatures for signed releases. Stop if verification fails. |

For [bug reports](https://github.com/Henri-Fakhouri/warband_QOL/issues), include your Warband and WSE2 versions, module version, enabled options and steps to reproduce. Remove personal paths from screenshots and logs.

## Project

The [current engine source](engine/personal2) and [installer](installer) are included alongside the earlier versions and offline tests. The installer has been tested on a disposable game copy. Setup verifies the selected settings, PE checksum and underlying build hash. Offline simulations cover the native handlers with stand-ins for some campaign and rendering services. They do not verify every screen or module in live play.

