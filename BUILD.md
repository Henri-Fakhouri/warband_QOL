# Rebuild and recovery

Keep the installer, its checksum and this source tree. No original game executables, debug symbols, saves, assets, local shortcuts or settings belong in Git.

See the [signing and publishing guide](docs/signing.md) for the release workflow.

## Installer artwork

Setup reads the local Warband font texture and metrics for titles when available and falls back to Georgia. The original helmet artwork is generated from source. To regenerate the checked-in icon from the repository root, run these PowerShell commands before packaging.

```ps1
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo "/out:$env:TEMP\Helmet.exe" installer\Helmet.cs
& "$env:TEMP\Helmet.exe" installer\Templar.ico
```

## Required files

- Windows x64, .NET Framework 4.8 with the Framework64 v4 compiler and Windows PowerShell.
- Python x64 with the dependencies in requirements.txt, including Zig 0.13.0 for the native sweep handler.
- A local stock WSE2 x64 1.1.5.9 executable for Warband 1.174 and the supported Pendor Enhanced files for compiling the local import recipe.

| File | SHA-256 |
| --- | --- |
| Stock mb_warband_wse2_x64.exe | `4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49` |
| Tracker template with all options on | `a6f82b98598fb0c8bcbea7959bb31a5719202516cb20fb97442fb76bbc51722d` |

A fresh default installation (optional cheats off) has SHA-256 `5b93e3812c15875cece428f43f9e1ab47849abca7a464cb10d9cdc83f50b9707`. Selections and history affect the hash. Setup writes the active feature mask in bytes 0 and 2 at RVA 0x859f00 and the previous selection in bytes 1 and 3 (zero for a fresh install). Byte `0x859f04` holds the Personal Hunting Rifle DirectInput reload key scancode (default `20` / `T`). Setup verifies both masks and the PE checksum, then normalizes a memory copy to the all-on template (`mask = 16777215`) without history for SHA-256 verification. Changes use a same-folder temporary file and atomic replacement. Only the verified Tracker output is eligible for replacement. Bits 0 through 7 control Loot, Upgrade, Recruit, Capture, XP, Sweep, buttons and keyboard respectively. Bit 8 enables quest markers. Bit 9 enables Max Stats on non-player hero sheets. Bit 10 (`0x04` at RVA `0x859f02`) enables Multi Hit. Bit 11 (`0x08`) manages Knight Templar Equipment and its CKO integration (`engine/personal2/features/cko_templar.c` at `.qcode` `0x869000..0x869fff`, state at `.qstate` `0x85a740`). Bit 12 (`0x10`) enables Spartan Kick. Bit 13 (`0x20`) enables the Personal Hunting Rifle (`engine/personal2/features/rifle.c` at `.qcode` `0x860000..0x8617ff`, state at `.qstate` `0x85ae00`). Bit 14 enables party prisoner sales and bit 15 quadruples village offers. Bit 16 controls two-way garrison transfers (`0x01` at RVA `0x859f05`), Bit 17 (`0x02`) enables Always capture lords (`engine/personal2/features/lord_capture.c` at `.qcode` `0x861800..0x8623ff`, state at `.qstate` `0x85a800`), and Bit 18 (`0x04`) enables the Pendor Enhanced Fief & build queue manager (`engine/personal2/features/fief_manager.c` at `.qcode` `0x862400..0x865fff`, state at `.qstate` `0x85a840`, presentation compiled by `engine/personal2/fief_presentation.py` into `presentations.txt` via `installer/FiefManager.cs`), Bit 19 (`0x08`) prevents horse charge knockdowns on the player (`engine/personal2/features/horse_charge.py`), Bit 20 (`0x10`) enables the Lightsaber (`engine/personal2/features/saber.c` at `.qcode` `0x866000..0x866fff`), Bit 21 (`0x20`) enables Favored auto-battle (`engine/personal2/features/auto_battle.c` at `.qcode` `0x867000..0x867fff`, state at `.qstate` `0x85a6a0`), and Bit 22 (`0x40`) enables smooth Alt sprinting on foot (`engine/personal2/features/sprint.c` at `.qcode` `0x868000..0x8685ff`, state at `.qstate` `0x85a700`), and Bit 23 (`0x80`) adds the native Sort inventory button (`engine/personal2/features/inv_sort.c` at `.qcode` `0x868600..0x868fff`, button pointer at `.qstate` `0x85a160`). Their active and previous values occupy bytes 5 and 6 respectively. Defaults uses 8454639 (Bits 17..22 off, Bit 23 Sort inventory on). Legacy upgrades are preserved for prior 24-bit (`fb66e7c7…`, `c5a8cf93…`, `9075f621…`), 23-bit (`46957e9c…` at 7,637,504 bytes; `dd83c990…`, `54efa14d…`, `d41fc8e1…` at 7,633,408 bytes), 22-bit (`47818388…`, `446ef9b9…`, 7,629,312 bytes), 21-bit (`02a09b50…`, 7,625,216 bytes), 19-bit (`41fbd8f2…`, `adfcfc3a…`, 7,621,120 bytes), 18-bit (`70acd574…`, 7,604,736 bytes), 17-bit (`ac3fe117…`), Exchange (`b89a2c4b…`), F7 (`f8a57156…`), campaign (`831005d9…`), 14-bit (`2665853b…`), 13-bit Spartan Kick (`a27a57fe…`, 7,596,544 bytes), legacy standalone Rifle (`7701188d…`, 7,596,544 bytes), 12-bit Templar (`690c5fc1…`, 7,588,352 bytes), 11-bit Multi Hit (`78af6b28…`) and 10-bit base (`c9c0b23e…`). Equipment cheats (Templar & Rifle) are consolidated into a dedicated `menu_warband_qol` submenu accessed via a single **Camp → Warband QoL...** entry (`installer/QolMenu.cs`). Disabled handlers remain in the binary but cannot be triggered through the normal controls.

## From a checkout in PowerShell

```powershell
$game = 'C:\Games\Mount and Blade - Warband'
$root = (Get-Location).Path
py -3 -m venv .venv
$python = Join-Path $root '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
& $python installer\package.py $game
& $python installer\smoke_test.py $game
& $python installer\templar_test.py $game
& .\installer\test_form.ps1 -Game $game
Push-Location $game
try {
    & $python "$root\engine\personal2\test.py"
    & $python "$root\engine\personal2\party_test.py"
    & $python "$root\engine\personal2\multihit_test.py"
    & $python "$root\engine\personal2\templar_test.py"
    & $python "$root\engine\personal2\button_test.py"
    & $python "$root\engine\personal2\sweep_test.py"
    & $python "$root\engine\personal2\tracker_test.py"
    & $python "$root\engine\personal2\companion_test.py"
    & $python "$root\engine\personal2\spartan_kick_test.py"
    & $python "$root\engine\personal2\rifle_test.py"
    & $python "$root\engine\personal2\lord_capture_test.py"
    & $python "$root\engine\personal2\fief_manager_test.py"
} finally { Pop-Location }
```

The build produces a local, ignored game executable under engine/personal2. The package step embeds changed runs, extension sections and a Templar import recipe into the installer. Installer builds can differ in compiler metadata. Check the game output against the hash above. Use the original release checksum when verifying the downloaded installer.

For unattended use, pass `--verify`, `--install` or `--uninstall` followed by the quoted game folder. For a specific module, append its exact folder name as a third argument to `--install` or `--uninstall`. Omitting the module retains the legacy Tracker target. CLI operations do not create shortcuts. Install uses the defaults on a fresh copy and preserves existing choices. Use the graphical installer to change selections. Exit codes are 0 for success, 1 for failure and 2 for invalid usage.

## Party F7

The party handler checks keyboard, Upgrade All and Cheat XP bits. F7 enters mode 5, grants readiness to eligible stacks, refreshes the party window, then switches to mode 1 before rescanning for paid promotions. The XP pass cannot re-enter after a promotion. Mouse clicks retain modes 1 and 4. Run party_test.py and button_test.py for repeat presses, eligibility, cost and control gates.

## Map hook

The map frame wrapper replaces the call to updateCamera at RVA 0x14b4ae and preserves its arguments. The wrapper invokes the original once per frame. The map open hook clears popup references before WSE2 deletes old widgets. RGL owns all marker labels. The tracker reads the party hash vector and quest list, and only F5 and F6 write the map camera focus. It does not write quest or party records. The offline tracker test uses a sampled camera transform, synthetic quest records and stubs for rendering and the native camera update.

## Plugin investigation

For the supported x64 build, the installed SDK directory was empty. Inspection of the stock executable's strings and PDB symbols found no supported native plugin entry point for a standalone WarbandQoL.dll. The WSELuaManager::doMainScript routine references main.lua. That does not establish a native DLL interface for inventory and party frame callbacks. Tracker therefore uses the existing verified engine copy. No DLL loader, module scripts or runtime helper process are installed.

## Source history

- engine/build.initial.py and engine/build.py preserve the original Loot All and corrected v2.
- engine/v3 adds the party actions. engine/v4 adds the native buttons.
- engine/personal adds the XP action. engine/personal2 expands loot recognition and adds Ctrl + drag in the custom build. The frame hook calls the freestanding handler in features/ctrl_sweep.c before updateGridActions. The pricing bridge reuses the native quote for a matching sweep transfer so the pricing script runs once.
- Earlier snapshot builders and migration scripts are kept for reference. Do not run migration scripts on a modified source tree, as they regenerate files.
- engine/inspect_engine.py and engine/dump.py are development helpers for the locally installed PDB and PE. The inspector evaluates local Python expressions. Only use trusted input. Neither helper is required to install or rebuild the portable package.

Engine addresses and layouts are build-specific. A different engine requires a fresh review of its symbols, hooks, UI lifetimes and tests. Do not override the input hash to force installation.


## Native Multi Hit

The local SDK directory was empty. The [tagged 1.1.5.9 SDK](https://github.com/Ruslan-700/WSE2-Releases/blob/v1.1.5.9/Warband/WSE2%20SDK/header_operations_addon.py) and installed PDB agree on the operation IDs. The [changelog](https://github.com/Ruslan-700/WSE2-Releases/blob/master/CHANGELOG.MD) lists introduction in 1.1.4.7 and later duplicate-hit fixes. All addresses below are RVAs for the pinned x64 image.

| Operation | Verified implementation |
| --- | --- |
| 3353 agent_set_can_multihit(agent_no, value, [max_targets]) | mbStatement::executeWSE at 0x21fe46 checks the agent, writes nonzero value as true at mbAgent+0x92c9, and writes the nonnegative limit at +0x92cc. Omitted or zero means unlimited. |
| 3354 agent_has_multihit(agent_no) | At 0x21fe95 checks the agent and reads the boolean as a condition. It does not report the limit. |

There is no standalone setter call in that operation. Calling the statement dispatcher would require script context and leave agent state behind, including for thrusts. Instead, features/multihit.py intercepts only the two flag comparisons in mbMission::checkAttackCollision (0x173070). The hooks are position-independent and appended to .qcode. They never write the agent. Scripts querying 3354 still see the module setting. No trigger, SDK runtime, save migration or Pendor edit is involved.

* The human-target comparison at 0x17597e routes eligible swings to 0x1759a0. Native deliverBlow runs at the call site 0x175a00. The horse-target comparison at 0x176381 reloads R15 with the attack pointer and resumes at 0x1763ab. Both destinations are the original unlimited continuations. Otherwise the displaced comparison runs and resumes at its original conditional jump. Missile branches precede both sites.
* R15 holds the attacker. The stack frame holds the mission at RBP-0x50, attacker index at +0x2a38 and mbAttack pointer at +0x2a58. The mode must be zero (g_basicGame 0x6dca10 + 0x4f68, isSingleplayer 0x72ad0). g_mission at 0x697e48 must match the frame. The player index (+0xc0) must equal the attacker index and be in [0, mission+0xc count). As in isValidAgent 0x1707b0 and getPlayerAgent 0x1707f0, resolve the page table at +0x28, 16 entries per page, stride 0x9640. Require pointer equality, valid slot (+8), human (+0x28 = 0), alive (+0x30 = 1) and ac_player (+0x2a0 = 2).
* mbAttack+0 is the attack type. The PDB enum uses 1, 2 and 3 for right, left and overhead. Ranged and thrust share 0. The native flag reads themselves have no direction filter. The new checks use the current attack, with no weapon whitelist or mount restriction. Existing module behavior remains the fallback.
* Native target checks at 0x174050 and 0x17409f consult the bit vector at mbAttack+0x98. WSE2 records hits at 0x6fea0, counts at 0x6ff10 and clears at 0x6fe30 (called from melee update at 0x4e351). No extra damage or attack is dispatched.

The [TrueLoot and CutEveryone description](https://www.nexusmods.com/mbwarband/mods/6861?tab=description) requires a fresh campaign for initial installation on vanilla PoP and describes several compiled file replacements. Its files were unavailable. Its internal use of WSE2 and the reason for the save requirement remain unconfirmed. No code from it was used.

### Validation limits

The Unicorn test checks dispatcher entries, unchanged original code outside the two comparisons relative to a build without these hooks, mode and identity guards, synthetic mission and agent replacement, direction and mount values, native hit recording, duplicate skips, high IDs, reset and blow arguments. It supplies contacts after collision detection and skips deliverBlow. It cannot prove live damage, animation, weapon trajectories or outcomes.

Use the README battle check with each weapon family. Repeat in a field battle, siege, lair, village, town, tournament and arena. Check reinforcements, retreat and re-entry, mission restart, incapacitation, any control transfer, mounting and dismounting. Compare armor, shield and weapon blocks, crush-through, walls, stagger, blood, sounds, kill credit, XP and proficiency against the disabled build. These live cases remain untested. Pendor's installed variables include death camera state, which alone does not establish a playable replacement.

## Templar registration and recovery

The item file must normalize to SHA-256 c447d0bbdbac93608466651319df8849c1cde9fef8b45bea2248121f28ca8573 and module.ini to 4ff7ce4f8fec9cb35f18692a52aac0ce77b2b5859c5743cd9b9866f45081ce0b. The stock two-line camp block is checked independently of existing menu edits. Installer/templar.py builds a recipe of hash-checked local byte ranges, new names, item rows and original pennant geometry. Order.cs and Heraldry.cs reconstruct resources offline. Existing nonmatching output files are refused. Individual file replacements are atomic with timestamped .qol-*.bak backups. Assets precede registration, then the menu is published last. A failed operation may leave inert resources or an already registered compatibility tail. Retry with matching files. Never restore only the original items file on an extended campaign.

The 1,651 original item rows, including itm_items_end at 1650, retain their order. The new IDs are 1651 through 1660. The installed mbGame::loadItemKinds at RVA 0xfa810 rejects a saved item count above the loaded count and consumes the saved number of slot vectors. This is why removal retains registration. No troop, party, quest, script, faction or save file is patched. [Warband save format background](https://mbmodwiki.github.io/Savegame) describes an older engine. The local binary and a campaign copy were checked directly.

Camp checks capacity (2167) before each batch of ten troop_add_item operations. The old claim marker is ignored and left intact. The game uses native troop equipment eligibility.

The Pendor speed options in installer/Speed.cs use module flags 64 (ladder and tower preparation), 128 (tower movement) and 256 (book reading). The installer verifies the four siege menu lines separately from other menu patches. It recognizes both wage variants of scripts.txt with and without faster tower travel, and both reading variants of simple_triggers.txt for Fief Manager. Run `python installer/speed_test.py "<game folder>"` with clean Pendor Enhanced files to check the packaged edits and restoration in a temporary module.

The Pendor module settings in installer/Economy.cs use independent flags 16 (garrison wages) and 32 (merchant cash). They do not consume Tracker bits. Wages change the player subtotal in calculate_player_faction_wage and the budget report from /2 to ×3/20. Market funds modify two existing daily triggers without adding trigger IDs. The installer checks both original and modified file hashes, treating the Fief Manager presentation as a separate suffix.

The installer verifies the Pendor scripts hash before enabling the campaign tools. The prisoner choice mirrors the broker branch of game_get_prisoner_price and uses troop_add_gold after removing regular party stacks backwards. The stock sell_all_prisoners script can also sell center prisoners. The village menu quadruples its local count before calculating the displayed quote and passes that offer to village_recruit_volunteers_recruit only on purchase.

The rifle intercepts getAmmoValues at 0x4ea12 and 0x62cd7 only for the current single-player character wielding the custom rifle. It returns the registered cartridge kind with a virtual reserve and slot -1. The magazine still decrements after a successful shot and refills after a completed reload. Keep the cartridge definition for projectile metadata and save compatibility.

The version 3 compiled file stores decimal fields. WSE2 mbItemKind::readStream (0x141500) reads HP, difficulty and armor into 32-bit fields at +0x6e0, +0x6e4 and +0x6f0..+0x6f8. These are signed integer storage limits, not guarantees about practical gameplay maxima. Damage getters at 0x141be0 and 0x141c00 read 8 magnitude bits (0 to 255) and two type bits. Piercing adds 256. The remaining selected scalar ratings fit even an unsigned byte. No patch expands any stat. Native skill requirements and item categories are described in the [module system guide](https://mbmodwiki.github.io/Official_Module_System_Documentation%3A_Part_05).

The entry at 0x28ba70 retains native equip checks for all characters. In single-player the shield check at 0x141ab3 routes item 1655 with the itm_qolt_ prefix to the normal melee requirement path at 0x141a08. This remains active for existing gear after the Camp option is disabled.

### Validation

The packaging test checks actual installation, integrity refusal, reconfiguration, history, retained resources, original item bytes, menu operands, material references, all 44 mesh records, vertex and face bounds and DDS mip sizes. Unicorn tests cover equip branches using synthetic objects. An earlier test of the original single-claim version used a separate module and copied day 82 campaign on the pinned WSE2 build. Camp granted ten items. The new autosave contained 1,661 slot vectors with the claim marker in the first appended vector. Inventory rendered the equipment, showed the combined 120/180/200 armor totals, 10,000 HP shield, 500 HP horse and versatile 150c/120p sword. The final pennant angle was adjusted after that test and checked offline. Live reload of the extended save, insufficient-space UI, mounted combat, first-person view, AI bypasses, all LODs, animation clipping and blocking in battle remain unverified.

For follow-up testing, use disposable saves. Try nine and ten free slots, reopen Camp after claiming, save and reload, test a qualified companion, then check a mounted pass, dismount, running, a shield block, couching and sword swings in both camera modes. Disable acquisition and reload with all equipment intact. Never test a downgrade on the only copy of a campaign.

## Lightsaber

Bit 20 enables the player-only sweep in Pendor Enhanced. The installer generates an original BRF and DDS from installer/saber.py. Existing item IDs stay in place when equipment is added in a different order. The installer recognizes earlier 7,621,120-byte trackers and builds a 7,629,312-byte tracker with two additional 4 KiB code pages for the saber and auto-battle.

The wrapper at RVA 0x4e351 runs the original attack clear once and dispatches the release pulse. The call at 0x4e6be returns no contact for that weapon only. Other attacks use the original collision routine. Run engine/personal2/saber_test.py from a game fixture and installer/templar_test.py with a clean Pendor Enhanced fixture to check both installation orders and save-compatible toggling.

## No horse knockdowns

Bit 19 is opt-in. The hook at `mbAgent::updateBlow` RVA `0x47031` changes the temporary flags register for a player on foot hit by a horse charge (type 4, flag 0x10). Both WSE2 knockdown modes test bit 6 before selecting fall actions. The original blow stays intact. Run `engine/personal2/horse_charge_test.py` after building to exercise the WSE2 collision setup and both reaction branches.

## Spartan Kick architecture & verification

`engine/personal2/features/spartan_kick.c` is compiled by Zig (`-target x86_64-windows-gnu -Oz -ffreestanding`) into an 8 KB slot appended to `.qcode` (`0x85e000..0x85ffff`, expanding `.qcode` to `20,480` bytes and the patched executable to `7,596,544` bytes). Transient per-mission state lives in `.qstate` at `0x85ac00` and is unconditionally zeroed on `mbTacticalWindow::open`.

All six hooks patch verified instructions in WSE2 x64 1.1.5.9:

| Site RVA | Original instruction / callee | Purpose |
| --- | --- | --- |
| `0x4a589` | `call 0x583e0` (`mbAgent::kick`) | Shortens player kick cooldown at `[agent+0x9360]` to `now + 50,000` ticks (0.5 s at 100,000 ticks/s) without touching jump cooldown writes (`0x4a1cf`, `0x4a405`); arms monotonic kick sequence. |
| `0x2c6c4` | `movss [rbx+rdi+0x86c], xmm1` (9 B in `mbAgent::setAction`) | Multiplies player kick actions `20..25` on channel 0 by `2.5×` (capped at `10.0`) on the universal speed-store path reached by all actions (including kicks whose flags bypass `0x2c665`); leaves AI and non-kick actions untouched. |
| `0x2afec` | `call 0x4cb10` (`mbAgent::updateKicking`) | Runs Spartan Kick impact for the dismounted player in single-player; delegates all other agents/modes to stock `0x4cb10`. |
| `0x2b117` | `call 0x51c50` (`mbAgent::updateDynamics`) | Low-FPS overlap guard (`[prev_prog, prog]` vs `[0.5, 0.7)`), post-`updateBlow` knockdown/stagger enforcement (`440/441`, `425`, `394`) with channel priority clearing (`+0x85c`/`+0x894`), pre/post displacement measurement, wall-stop detection, and collision-based secondary crowd control (max 3 unique hostiles, zero damage/shield-break/recursion). |
| `0x529e6` | `call 0x2aa420` (`rglCharacterController::integrateMotion`) | Transparent pre-hook trampoline running AFTER `0x52187`'s grounded walking-velocity overwrite: injects primary knockback velocity and brief secondary shove velocity directly into `[cc+0x10..0x14]` (preserving `[cc+0x18]` gravity and all 6 call arguments via tail-jump) so native collision integration handles walls, props, stairs and ledges. |
| `0x252e9b` | `call 0x38fc80` (`rglWindowManager::clear`) | Resets all transient Spartan Kick state on mission open before delegating to stock `0x38fc80`. |

- **Native engine helpers called:** `mbAgent::setAction` (`0x2c2c0`, channel first), `mbAgent::aiIsBlockingWithShield` (`0x43640`), `mbAgent::damageShield` (`0x5bf50`), `mbMission::getObstructingObject` (`0x170090`), `mbMission::getAgentRelation` (`0x170520`, `-1` = hostile, `1` = ally), `mbMission::deliverBlow` (`0x170c80`), `mbAgent::playSound` (`0x57730`), and `mbMission::burstParticleSystem` (`0x17a110`).
- **Audio registration:** `installer/Spartan.cs` embeds the deterministic CC0 WAV generated by `engine/personal2/spartan_kick_assets.py` (`assets/spartan_kick/Sounds/qol_spartan_kick.wav`) and reversibly appends `qol_spartan_kick.wav 3232` / `snd_qol_spartan_kick 3232 1 <idx> 0 ` at the tail of `Modules/Pendor Enhanced/sounds.txt` (with `.qol-*.bak` backup). On modules without that entry, the engine automatically falls back to `snd_man_hit_blunt_strong` / `snd_blunt_hit`.
- **Camera shake omission:** `mbTacticalWindow::updateCamera` (`0x264730`) integrates mouse/look camera transforms directly into `[rcx+0x360]`. Rather than risking subtle aim drift or first-person camera jitter without live interactive calibration, camera shake is intentionally omitted.

### Validation limits

`engine/personal2/spartan_kick_test.py` executes the compiled machine code in Unicorn at a non-preferred ASLR base (`0x180000000`) and verifies binary isolation, WAV asset integrity, feature/SP/AI/mount guards, 2.5× speed & 0.5 s cooldown, 1.8 m forward geometry + wall/ally blocking, 15 FPS window overlap, STR 5..99 scaling, directional shield break + single body blow, post-`updateBlow` knockdown vs lethal death preservation, open-ground knockback (`0.5 / 1.5 / 3.0 / 5.0 m`) & wall-stop termination, secondary crowd control (max 3 unique hostiles, zero allies/damage/recursion), and mission-open reset. Because Unicorn stubs engine collision/animation/audio callees, live in-game verification in Warband / Pendor Enhanced (feel, visual timing, stairs/ledges, shield splinters, Multi Hit sword follow-ups, and audio loudness) must still be observed directly in play.
