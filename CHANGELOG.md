## v3.0.0
- **205 New Language Features, Properties, Verbs, & Stdlib Functions:**
  - **68 Engine Properties:** Full player.* attributes & skills (strength..rmorer, hp/max_hp/magicka/atigue/level/sneaking/unning/pos/cell/orward), camera.* (pos/yaw/pitch/ov), input.* (ttacking/jumping/crouching/moving_*), 	ime.* (hour/day/eal/sim), and ay.* (hit/ctor/object/pos/
ormal/dist).
  - **65 New Stdlib Functions:** Expanded math (sin, cos, 	an, tan2, sqrt, and, andf, ngle_diff, move_toward), entity (get_attr, set_attr, get_skill, set_skill, dd_spell, emove_spell, has_spell, set_ai_follow, set_ai_combat, kill, esurrect, calm, lee), combat (parry_window, ackstab_angle, oe_damage, cleave_damage, chain_lightning, life_steal, mana_burn, poison_dot, ignite, rost_slow, shock_stun, execute_damage, disarm, stagger), world (ay_forward, ground_z, set_time_scale, dvance_time, set_weather, set_hour, spawn_group, 
earest_enemy, 
earest_npc), inventory (dd, emove, equip, gold, dd_gold, spend_gold, weight), and ui (	oast, panel, progress, adge, clear_all).
  - **Compiler & Control Flow:** Default def parameters, ternary  if cond else b, null-coalescing ??, safe navigation ?., list slicing rr[a:b], dict literals { k: v }, f-string formatters {x:.2f}, multi-value case 1, 2:, once:, cooldown Ns:, fter Ns:, until cond:, orever:, plus 45 single-line gameplay verbs and chit stats / chit bench CLI commands.
## v2.11.0
- **100% Pure C++20 Codebase (Zero Python):** Ported the desktop GUI to native Win32 C++20 (src/chitscript_gui.cpp -> dist/ChitScript.exe), replaced the git pre-commit hook with a -Wall -Wextra -Werror C++20 gate, and removed all legacy .py files.
- **ChitLang Language & Compiler Upgrades:** Added match / case pattern matching, typed function parameter/return annotations (def calc(dmg: float) -> float:) with static type validation in chit lint, 
ative.lua_mem_kb() / 
ative.gc_step(), and chit emit <file.chit>.
- **Automated CI/CD Releases:** Added .github/workflows/release-chitlang.yml to compile both chitlang.exe and ChitScript.exe and publish ChitLang-<tag>-win64.zip + SHA256SUMS.txt on every * tag.
## v2.9.0
- **Native C++20 Compiler (chitlang.exe v2.9.0 -- Zero Python):** Added chit dev one-command auto-close + compile + chit doctor + windowed OpenMW launch + live log error watchdog.
- **Standard Library & LuaJIT Fixes:** Added inventory.snatch_from(target) (telekinetic loot extraction with Sneak/crouch detection & StartAIPackage Combat hostility), world.vfx(mesh, pos), local 'Hit' event dispatch in combat.apply_damage, LuaJIT userdata-safe ui / math stdlib shadowing, and dual key.code + key.symbol keybindings.
- **VS Code Extension (editors/chitlang-vscode):** Added TextMate grammar (chitlang.tmLanguage.json), language indentation rules, and code snippets (chitmod, chitcpp, chithit, chitkey).
- **GitHub Linguist Support:** Configured .gitattributes for .chit syntax highlighting and language bar detection.
## v2.8.1
- **Combined `CS070` + `CS072` Guard Priority Fix:** When a single `I.OpenMWNative` statement triggers both `CS070` and `CS072`, `auto_check_and_patch` now emits the full `if I.OpenMWNative and (I.OpenMWNative.version or 0) >= <N> then ... end` guard in one pass (`100/100` health).

## v2.8.0
- **Transactional Self-Healing Auto-Check & Patch Engine (`auto_check_and_patch` / `--auto-fix` / `Auto-Check & Patch...`):** Automatically wraps unguarded `I.OpenMWNative` calls (`CS070`), injects SDK version checks (`CS072`), stubs missing `l10n/<Domain>/en.yaml` keys (`CS081`), verifies zero post-patch `CS030` Lua syntax regressions, and rolls back automatically if any check fails.

## v2.7.1
- **CS081 `core.l10n('Domain')` False-Positive Fix:** Added a negative lookbehind `(?<!\.)` to `CS081` so `core.l10n('Domain')` loader calls are never misidentified as missing localization lookup keys.

## v2.7.0
- **Orphaned Lua Script (`CS080`) & Missing `l10n` Key (`CS081`) Static Rules (`30` Audit Rules Total):** Automatically detects `.lua` files inside `.omwscripts` mods that are never bound or `require()`d (`CS080`), and catches `core.l10n(...)` lookup keys missing from `l10n/<Domain>/en.yaml` (`CS081`).
- **OpenMW_NativeLoader v2.15.0 (SDK v16 - 61 Lua Symbols) Parity:** Added `submitAsyncTask` to `CS071` and enforced `(I.OpenMWNative.version or 0) >= 16` in `CS072`.

## v2.6.0
- **OpenMW_NativeLoader v2.12.0 (SDK v15 - 60 Lua Symbols) Parity & Live AOB/RVA Debugger:** Added `scanPattern` and `invokeRva` to `CS071`, enforced `(I.OpenMWNative.version or 0) >= 15` in `CS072`, and added live `Scan AOB` (`SCAN_PATTERN`) and `Invoke RVA` (`INVOKE_RVA`) controls inside `Live OpenMW`.
- **Live `openmw.log` Tail & Auto-Jump (`Watch openmw.log`):** Added a real-time background watcher in **Diagnostics & Config** (`watch_openmw_log_once()`) that monitors the active MO2/OneDrive `openmw.log` while OpenMW runs and automatically opens the offending `.lua` file right on the failing stack-trace line in ChitScript's editor.

﻿## v2.5.0
- Synced `verify_native_deployment` (`NAT05`) to check all 6 core `OpenMW_NativeLoader` binaries (`version.dll`, `OpenMW_NativeMonitor.exe`, `OpenMW_LuaBridge.dll`, `OpenMW_Overlay.dll`, `OpenMW_PhysicsEngine.dll`, and `OpenMW_MemoryLab.dll`).
- Added non-blocking GitHub Release update checker (`check_github_updates()` + **Check Updates** button under **Diagnostics & Config**) for `ChitScript` and `OpenMW_NativeLoader`.

## v2.4.0
- Added `auto_detect_openmw_paths()` in `core.py` to automatically discover active `openmw.cfg` and MO2/data mod directories across `Documents/My Games/OpenMW`, `OneDrive`, `LOCALAPPDATA\openmw`, and local MO2/OpenMW drives (`C:`, `D:`, `E:`).
- Wired automatic first-launch path detection and an **Auto-Detect Paths** button in `ChitScript.py` (`Diagnostics & Config`).

## v2.3.0
- **OpenMW_NativeLoader v2.9.0 (SDK v14 ? 58 Lua Symbols) Parity & `Call C++ GetUptimeSec` Live Action:** Added `callNative` and `bindNative` to `CS071`, enforced `(I.OpenMWNative.version or 0) >= 14` in `CS072`, and added live `lastNativeCall` readout + `Call C++ GetUptimeSec` button inside `Live OpenMW`.

## v2.2.0
- **Smart `openmw.log` MO2/OneDrive Auto-Discovery & Offending-Mod Resolver (`LOG01`):** Automatically selects the newest active `openmw.log` across MO2 profile folders, `Documents`, and `OneDrive`, and maps both `.lua:line` stack traces and `.omwscripts`/`.yaml`/`.esp`/`.omwaddon` load errors directly to the owning mod file on disk.

## v2.1.0
- **One-Click Modpack Bundle & Vector SVG Health Badge Exporter (`Export Modpack...`):** Added `export_modpack_bundle()` in `core.py` and `Export Modpack...` in `ChitScript.py` to generate a shields.io-style `ChitScript_Health_Badge.svg`, clean `loadorder.txt`, and `Modpack_Audit_Report.md` for Nexus Mods and Reddit sharing.

## v2.0.0
- **Major 2.0 Release ? Load-Order Snapshot/Restore, One-Click Mod Release `.zip` Packager & Launch README:** Added `Backup cfg` / `Restore cfg...` (`chitscript_cfg_backups/`), `Package Mod .zip...` clean release archiver, and a complete 2.0 launch `README.md`.

## v1.30.0
- **Live 2D Spatial Radar (120 Hz C++ Physics) & x64 PE/RVA Memory Lab (`Live OpenMW`):** Added a real-time 220x220 Tkinter Radar Canvas rendering player heading, active 120 Hz C++ rigid bodies (`physRadar`), velocity vectors, and solver step timing (`physStepUs`), plus a live x64 RVA Hex Byte Prober (`MEM_PEEK`), PE section viewer, VEH Crash-Guard monitor, and `Spawn 120Hz Projectile` test button.
- **OpenMW_NativeLoader v2.5.0 (SDK v13 ? 56 Lua Symbols) Parity (`CS071` / `CS072`):** Added `spawnPhysicsBody`, `applyPhysicsImpulse`, `getPhysicsSnapshot`, `peekMemoryRva`, and `getPeInfo` to `CS071` and enforced `(I.OpenMWNative.version or 0) >= 13` in `CS072`.

## v1.29.0
- **Interactive Live Lua REPL & Hot-Patch Editor Injector (`Live OpenMW`):** Added an interactive Lua REPL bar (`Run Lua`) and `Inject Editor Buffer` button inside ChitScript's `Live OpenMW` inspector window to execute arbitrary Lua snippets or the active UTF-8 editor script live inside `openmw.exe` (`LUA_EXEC`) and stream `lastLuaEval` results back at 4 Hz.
- **OpenMW_NativeLoader v2.3.0 (SDK v11 ? 51 Lua Symbols) Parity (`CS071` / `CS072`):** Added `execLua` to `CS071` and enforced `(I.OpenMWNative.version or 0) >= 11` in `CS072`.

## v1.28.0
- **Zero-Copy `Live OpenMW` Shared-Memory Inspector & Remote Command Bus:** Added `read_live_openmw_state()` and `send_live_plugin_command()` via Win32 `OpenFileMappingW` (`ctypes`) plus a 4 Hz `Live OpenMW` GUI inspector window displaying live FPS, frame time, RAM, loaded C++ `.dll` plugins, sub-microsecond Lua hotspots (`hotspotTop` / `hotspotUs`), and RPG career stats with remote `Ping C++ Plugin` and `Hot-Reload DLLs` controls.
- **OpenMW_NativeLoader v2.2.0 (SDK v10 ? 50 Lua Symbols) Parity (`CS071` / `CS072`):** Added `beginProfile`, `endProfile`, and `getHotspots` to `CS071` and enforced `(I.OpenMWNative.version or 0) >= 10` in `CS072`.

## v1.27.0
- **One-Click GUI `Self-Check NativeLoader` Button:** Added `Self-Check NativeLoader` to the ChitScript desktop toolbar to audit deployed `OpenMW_NativeLoader` installations directly in the GUI with live health scoring and batch auto-fix support.

## v1.23.0
- **Batch Fix Preview Modal (Batch Fix Preview...):** Added unified multi-file diff preview dialog in Diagnostics so you can inspect every planned auto-fix across your modlist before applying with .bak backups.
- **SDK v6 Telemetry Control Sync (CS071, CS072):** Added startTelemetryRecording, stopTelemetryRecording, and clearTelemetryLog (39 Lua bridge symbols) to CS071/CS072.

## v1.26.0
- **OpenMW_NativeLoader v2.0.0 (SDK v9) Parity (`CS071` / `CS072` & Docs):** Added `getLoadedPlugins`, `getCareerStats`, and `triggerHapticPulse` (`47` total Lua symbols) to `CS071`, enforced `(I.OpenMWNative.version or 0) >= 9` in `CS072`, and updated `README.md` to document all `47` SDK v9 methods.

## v1.25.0
- **OpenMW_NativeLoader SDK v8 & Reactive Event Router Parity (`CS071` / `CS072`):** Added `incrementPluginConfigInt`, `onEvent`, and `offEvent` (`44` total Lua symbols) to `CS071` and enforced `(I.OpenMWNative.version or 0) >= 8` in `CS072`.
- **Reactive `onEvent` Mod Scaffolder:** Updated `OpenMW_NativeBridge` mod scaffolding to generate event-driven `I.OpenMWNative.onEvent(...)` + `incrementPluginConfigInt(...)` mods on `onInit` instead of `onUpdate` polling.

## v1.24.0
- **OpenMW_NativeLoader SDK v7 Parity (`CS071` / `CS072` & Scaffolder):** Added `getPluginConfigInt` and `setPluginConfigInt` (41 total Lua symbols) to `CS071`, enforced `(I.OpenMWNative.version or 0) >= 7` in `CS072`, and updated `OpenMW_NativeBridge` mod scaffolding to target SDK v7.
- **Headless `--telemetry` CLI Mode:** Added `--telemetry <overlay_telemetry.csv>` to `ChitScript --cli` for terminal, JSON, and Markdown frame-time/1%-low/RAM reporting with `--fail-on-warn` support.
- **Selective Batch Auto-Fix Preview:** Added individual fix checkboxes plus `Select All` and `Clear All` buttons inside the Batch Auto-Fix Preview dialog.

## v1.22.0
- **Overlay Telemetry CSV Profiler (Analyze Telemetry (.csv)...):** Added nalyze_overlay_telemetry() in core.py and GUI Diagnostics button to summarize OpenMW_Plugins\overlay_telemetry.csv (Avg FPS, 1% Low FPS, Max Frame-Time Spike, Peak RAM, and TEL02 stutter detection).
- **keyRecord (F11 /  x7A) Sync (CS074 & Overlay Config...):** Added keyRecord hex validation/auto-fix in core.py and field support in the visual Overlay Config... customizer dialog.

## v1.21.3
- **Fix:** Cleaned up the indkey branch in udit_overlay_ini in core.py.

## v1.21.2
- **Fix:** Replaced escaped newline literals in the CS074 indKey validator in core.py.

## v1.21.1
- **Overlay Config Customizer (Overlay Config...):** Added the visual OpenMW_Overlay.dll configuration editor dialog to ChitScript.py to edit and hot-reload OpenMW_Plugins\overlay_config.ini across local OpenMW installs.

## v1.21.0
- **SDK v6 indKeyCommand & indKey Sync (CS071, CS072, CS074):** Added indKeyCommand (36 Lua bridge symbols) to CS071/CS072 and indKey hex virtual-key validation + auto-fix to CS074.
- **Overlay Config Customizer (Overlay Config...):** Added GUI editor in the Diagnostics tab to customize and hot-reload OpenMW_Plugins\overlay_config.ini across deployed OpenMW installs.

## v1.20.1
- **Fix:** Replaced escaped newline literals in 
un_cli_audit argument registration in core.py.

## v1.20.0
- **Live Deployment Verification Gate (--self-check & Verify NativeLoader Install):** Added erify_native_deployment() to audit deployed OpenMW_NativeLoader binaries (ersion.dll, OpenMW_NativeMonitor.exe, OpenMW_LuaBridge.dll, OpenMW_Overlay.dll), overlay_config.ini, and lua_mod\OpenMW_NativeBridge in one command or GUI click.

## v1.19.0
- **SDK v6 Sync (CS071, CS072, Scaffolder):** Added getPluginConfig and setPluginConfig (35 Lua bridge symbols) to CS071, required I.OpenMWNative.version >= 6 in CS072, and updated scaffold_native_bridge_mod to target SDK v6.
- **One-Click CS074 Auto-Fixer:** Added diff-previewed auto-fixing for OpenMW_Plugins\overlay_config.ini (clamping out-of-range integers, resetting invalid hex hotkeys to  x76– x79, and fixing non-numeric widgetMax values).

## v1.18.1
- **Docs:** Added CS073 and CS074 rows to the Audit Rule Reference table in README.md.

## v1.18.0
- **SDK v5/v6 & Overlay Config Rules (CS073, CS074):** Added CS073 to flag unversioned OpenMWNative_PluginEvent / OpenMWNative_SendCommand usage and CS074 (udit_overlay_ini) to validate OpenMW_Plugins\overlay_config.ini ranges, showEventToast, and hex virtual-key hotkeys.
- **OpenMW_NativeBridge Mod Scaffolder (Scaffold NativeBridge Mod...):** Added one-click UTF-8 No-BOM .omwscripts + player.lua + global.lua generator pre-wired with SDK v5+ version guards.

## v1.17.2
- **Fix:** Piped the -Test regression script via stdin ($tpy | python -) in uild.ps1 so Windows command-line argument parsing never strips nested quotes.

## v1.17.1
- **Fix:** Replaced escaped \x27 string literal in ChitScript.py VFS matrix export status message and updated README.md SDK v5 method count to 33.

## v1.16.0
- **OpenMW_NativeLoader Snapshot Cross-Analyzer (Analyze Native Snapshot...):** Added OpenMW_Monitor_Snapshot.txt inspection in **Diagnostics & Config** (NAT00–NAT04) to flag outdated SDK versions, loader/plugin errors, and missing OpenMW_Plugins\*.dll assemblies.

## v1.15.0
- **Automated Regression Test Suite (.\build.ps1 -Test):** Added end-to-end verification of the Lua comment/string lexer (CS030), .omwscripts context checks (CS045), SDK v5 pollPluginEvents validation (CS071/CS072), Smart Diagnostics explanations, and headless --cli exit codes in uild.ps1 and GitHub Actions CI.

## v1.14.0
- **Modlist Profile & Backup Diff (Compare Profiles...):** Added side-by-side openmw.cfg / .bak comparison in **Mods & Load Order** showing added/removed data= mods, added/removed content= plugins, and load-order index shifts with .txt export.

## v1.13.0
- **Custom Regex Rule Tester & Schema Validator (Test Custom Rule...):** Added live custom_rules.json JSON/regex validation and an interactive sandbox dialog in **Diagnostics & Config** to test regex patterns against sample Lua snippets.

## v1.12.0
- **Load-Order Preset Export/Import (Export .txt / Import .txt):** Added one-click content= plugin list preset export and import inside **Manage Plugin Load Order...** with automatic timestamped .bak backups.

## v1.11.0
- **VFS Override & Conflict Matrix Export (Export VFS Matrix...):** Added ranked Winner > Overridden mod-pair aggregation and one-click .csv / .md VFS conflict matrix export in **Diagnostics & Config**.

## v1.10.0
- **Backup Rollback Manager (Restore .bak Backup...):** Added a modal browser for timestamped .YYYYMMDD_HHMMSS.bak files across openmw.cfg and active mod folders with one-click restoration and .pre_restore.bak safety snapshots.

## v1.9.0
- **Headless CLI & CI Audit Mode (--cli):** Added `ChitScript.exe --cli <target> [--cfg <openmw.cfg>] [--active-only] [--json | --md] [--out <file>] [--auto-fix] [--fail-on-warn]` with parent-console attachment on Windows and CI exit codes (  clean, 1 errors/warnings, 2 invalid path).

## v1.8.7
- **OpenMW_NativeLoader v1.27.0 (SDK v5) Sync:** Added `pollPluginEvents` to `CS071` (33 Lua bridge symbols) and required `I.OpenMWNative.version >= 5` check in `CS072`.

## v1.8.6
- **Left-to-Right Lua Lexer (CS030) & Health Score Calibration:** Replaced multi-pass regex stripping with a single left-to-right Lua comment/string lexer (fixing -- [[ comment false positives) and capped per-rule Health Score deductions at 24 pts.

## v1.8.5
- **Parser Accuracy (CS030):** Stripped Lua block comments, long strings, and table-field .end / end = identifiers before block-depth verification.

## v1.8.4
- **Parser Accuracy (CS030):** Applied multiline Lua block-comment (--[[...]]) and long-string ([[...]]) stripping before block-depth analysis.

## v1.8.3
- **Parser Accuracy (CS030):** Normalized line endings so Lua block comments (--[[...]]) and long strings ([[...]]) are stripped cleanly before block-depth analysis.

## v1.8.2
- **Parser Accuracy (`CS030` & `CS045`):** Stripped Lua block comments (`--[[...]]`) and long strings (`[[...]]`) before block-depth analysis (`CS030`), and matched explicit `.omwscripts` entry contexts before flagging `CS045` `require()` mismatches.
## v1.8.1
- **Documentation:** Updated `README.md` Key Features to highlight Smart Diagnostics, Before/After diff preview modal, and Modlist Health Score.

## v1.8.0
- **Smart Diagnostics & Rule Explanations:** Added "Problem" and "Why OpenMW cares" explanations across all 26 audit rules (CS001–CS901).
- **Before/After Diff Preview & Timestamped Backups:** Added color-coded unified diff modal (Preview & Fix...) with automatic <file>.YYYYMMDD_HHMMSS.bak backups before applying changes.
- **Modlist Health Score & Scan History:** Added 0–100 overall + 5-category breakdown (Lua Scripts, Load Order, File Paths, Dependencies, Encoding / NativeLoader), persistent scan_history.json delta tracking, and .md/.json health report export.

## v1.7.0 - 2026-12-10
- Added embedded Windows PE FileVersion/ProductVersion metadata (version_info.txt), automated build.ps1 pipeline (-BumpVersion, -Clean, -Package, -Deploy with rule/doc verification gates and SHA256SUMS.txt), and GitHub Actions Windows CI + release automation.

## v1.6.0 - 2026-12-10
- Synced CS071 with all 32 I.OpenMWNative methods (getPluginValue, sendPluginCommand), added CS072 (SDK v3/v4 I.OpenMWNative.version check), and added CS045 (GLOBAL vs. PLAYER/LOCAL require('openmw.*') context mismatch detection).

## v1.5.0 - 2026-12-10
- Added OpenMW_NativeLoader (I.OpenMWNative) Lua audit rules CS070 and CS071.