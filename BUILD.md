# Rebuild and recovery

Keep the installer, its checksum and this source tree. No original game executables, debug symbols, saves, assets, local shortcuts or settings belong in Git.

## Required files

- Windows x64, .NET Framework 4.8 with the Framework64 v4 compiler and Windows PowerShell.
- Python x64 with the dependencies in requirements.txt, including Zig 0.13.0 for the native sweep handler.
- A local stock WSE2 x64 1.1.5.9 executable for Warband 1.174.

| File | SHA-256 |
| --- | --- |
| Stock mb_warband_wse2_x64.exe | `4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49` |
| Tracker template with all options on | `78af6b28cb1357e4878bed097102b67ee35f6a72e66845b8dc98dc96c1c9253c` |

A fresh default installation (all three cheats off) has SHA-256 1b7f089158563aa5bdab839c73a5ec8a87aefc1af1418be19d977af1c1da1379. Selections and history affect the hash. Setup writes the active feature mask in bytes 0 and 2 at RVA 0x859f00 and the previous selection in bytes 1 and 3 (zero for a fresh install). Setup verifies both masks and the PE checksum, then normalizes a memory copy to the all-on template without history for SHA-256 verification. Changes use a same-folder temporary file and atomic replacement. Only the verified Tracker output is eligible for replacement. Bits 0 through 7 control Loot, Upgrade, Recruit, Capture, XP, Sweep, buttons and keyboard respectively. Bit 8 enables quest markers. Bit 9 enables Max Stats on companion sheets. Bit 10 (0x04 at RVA 0x859f02) enables Multi Hit. The all-on mask is 2047, Defaults stays 495. Legacy masks and history must fit ten bits and normalize to the previous c9c0b23ea3c14cfd5d85233b61c0d7cf5145e414974eecda761c078bb7e2e7ee template. A settings change upgrades that copy atomically. Disabled handlers remain in the binary but cannot be triggered through the normal controls.

## From a checkout in PowerShell

```powershell
$game = 'C:\Games\Mount and Blade - Warband'
$root = (Get-Location).Path
py -3 -m venv .venv
$python = Join-Path $root '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
& $python installer\package.py $game
& $python installer\smoke_test.py $game
& .\installer\test_form.ps1 -Game $game
Push-Location $game
try {
    & $python "$root\engine\personal2\test.py"
    & $python "$root\engine\personal2\party_test.py"
    & $python "$root\engine\personal2\multihit_test.py"
    & $python "$root\engine\personal2\button_test.py"
    & $python "$root\engine\personal2\sweep_test.py"
    & $python "$root\engine\personal2\tracker_test.py"
    & $python "$root\engine\personal2\companion_test.py"
} finally { Pop-Location }
```

The build produces a local, ignored game executable under engine/personal2. The package step embeds only changed runs and the new extension sections into the installer. Installer builds can differ in compiler metadata. Check the game output against the hash above. Use the original release checksum when verifying the downloaded installer.

For unattended use, pass `--verify`, `--install` or `--uninstall` followed by the quoted game folder. CLI operations do not create shortcuts. Install uses the defaults on a fresh copy and preserves existing choices. Use the graphical installer to change selections. Exit codes are 0 for success, 1 for failure and 2 for invalid usage.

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
