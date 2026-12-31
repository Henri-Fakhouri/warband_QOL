# Rebuild and recovery

Keep the installer, its checksum and this source tree. No original game executables, debug symbols, saves, assets, local shortcuts or settings belong in Git.

## Required files

- Windows x64, .NET Framework 4.8 with the Framework64 v4 compiler and Windows PowerShell.
- Python x64 with the dependencies in requirements.txt, including Zig 0.13.0 for the native sweep handler.
- A local stock WSE2 x64 1.1.5.9 executable for Warband 1.174.

| File | SHA-256 |
| --- | --- |
| Stock mb_warband_wse2_x64.exe | `4cb88059839688ceac4f2b36c50825062d9b0ea148569510e5b1cca626b36a49` |
| Tracker template with all base options on | `7701188d4be5936042c13f9db16d712bd671e36608848f961ed237574b9c3265` |

A fresh default installation (Cheat XP, Max Stats and Personal Hunting Rifle off) has SHA-256 `9acc702109104a3c474071c3d164a09c398d12ab74873fe92d2d545749c06434`. Selections and history affect the hash. Setup writes the active feature mask in bytes 0 and 2 at RVA 0x859f00 and the previous selection in bytes 1 and 3 (zero for a fresh install). Setup verifies both masks and the PE checksum, then normalizes a memory copy to the template (`mask = 1023`) without history for SHA-256 verification. Changes use a same-folder temporary file and atomic replacement. Only the verified Tracker output is eligible for replacement. Bits 0 through 7 control Loot, Upgrade, Recruit, Capture, XP, Sweep, buttons and keyboard respectively. Bit 8 enables quest markers. Bit 9 enables Max Stats on companion sheets. Bit 10 enables the Personal Hunting Rifle runtime handler (`engine/personal2/features/rifle.c`, single-player only, disabled by default). Byte `0x859f04` holds an optional DirectInput reload key scancode (0 defaults to `20` / `T`). Disabled handlers remain in the binary but cannot be triggered through the normal controls.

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
    & $python "$root\engine\personal2\button_test.py"
    & $python "$root\engine\personal2\sweep_test.py"
    & $python "$root\engine\personal2\tracker_test.py"
    & $python "$root\engine\personal2\companion_test.py"
    & $python "$root\engine\personal2\rifle_test.py"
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

