# ChitScript (v2.4.0) -- OpenMW Modding Suite, Bug Fixer & Live Engine Link

**ChitScript** is a zero-dependency Windows standalone toolkit for **OpenMW 0.49, 0.50, and 0.51+**. It finds and auto-fixes broken mod setups before you launch the game, packages clean mod releases, and connects live to a running `openmw.exe` session via **[OpenMW_NativeLoader](https://github.com/muahwii/OpenMW_NativeLoader)**.

## What It Does for Players & Mod Authors
- **One-Click Load-Order & Script Auto-Fixer (`28` Audit Rules `CS001`-`CS901`):**
  - Automatically fixes wrong plugin master ordering (`openmw.cfg`), duplicate/missing `content=` entries, missing `data=` paths, unreferenced `.omwscripts`, deprecated enums (`ShortBlade`), handler casing (`OnUpdate` -> `onUpdate`), and silent UTF-8 BOM encoding bugs.
  - **Safe Snapshots & Rollback:** One-click **`Backup cfg`** and **`Restore cfg...`** plus automatic `.bak` backups before every batch fix.
- **Shareable Modpack & SVG Health Badge Exporter (`Export Modpack...`):**
  - Exports a ready-to-share `ChitScript_Health_Badge.svg` (`100/100` vector badge for Nexus/GitHub), clean `loadorder.txt`, and `Modpack_Audit_Report.md` in one click.
- **Mod Author Release Packager (`Package Mod .zip...`):**
  - Strips `.bak`, `.tmp`, `.git`, and cache files and exports a clean, upload-ready Nexus `.zip` archive in one click.
- **Zero-Copy `Live OpenMW` Engine Link (`SDK v13` -- `56` Lua Symbols):**
  - Attaches directly to a running `openmw.exe` at 4 Hz via Win32 shared memory to stream live FPS, frame time, RAM, 120 Hz C++ physics radar, x64 RVA hex bytes, and sub-microsecond Lua hotspots--plus an **Interactive Live Lua REPL & Editor Buffer Hot-Patcher** to run Lua code live without restarting OpenMW.
- **VFS Override, Savegame (`.omwsave`), `openmw.log` & Frame-Time CSV Profiler:**
  - Inspect mod file conflicts, missing `.omwsave` masters, MO2/OneDrive `openmw.log` errors (auto-mapped to offending mod files), and `overlay_telemetry.csv` 1%-low FPS metrics in GUI or headless CLI/CI mode.

## Quick Start
1. Download **`ChitScript-v2.4.0-Win64.zip`** from [GitHub Releases](https://github.com) and run **`ChitScript.exe`** (no Python install needed).
2. Select your **Mods Folder** and **`openmw.cfg`**, then press **`F5` (Scan)** and **`Batch Auto-Fix...`**.
3. While playing OpenMW with `OpenMW_NativeLoader`, click **`Live OpenMW`** to inspect live telemetry or hot-inject Lua snippets.

## Audit Rule Reference (v2.4.0)
- **CS001, CS002, CS003, CS004, CS005 (Lua API):** Raycast guards, HUD visibility tables, skill enums, frame raycasts, hit handlers.
- **CS010, CS011, CS012, CS013, CS014 (Encoding & Scripts):** UTF-8 BOM checks in Lua, YAML, and `.omwscripts` manifests.
- **CS020, CS021, CS022, CS023, CS050, CS051, CS060 (Load Order & CFG):** Data paths, content entries, archives, empty folders, master ordering.
- **CS030, CS040, CS044, CS045 (Lua Syntax & Context):** Block balance, handler casing, OS calls, script context rules.
- **CS070, CS071, CS072, CS073, CS074, CS900, CS901 (NativeLoader & Custom):** Guards, SDK v14 symbols, version checks, overlay INI, custom JSON rules.
