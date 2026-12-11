![ChitLang](assets/badge-chitlang.svg) ![Compiler](assets/badge-compiler.svg)

# ChitScript (v2.11.0) -- Pure C++20 OpenMW Studio, ChitLang Compiler & Bug Fixer

**ChitScript** is a zero-dependency Windows standalone toolkit for **OpenMW 0.49, 0.50, and 0.51+**. It finds and auto-fixes broken mod setups before you launch the game, packages clean mod releases, and connects live to a running `openmw.exe` session via **[OpenMW_NativeLoader](https://github.com/muahwii/OpenMW_NativeLoader)**.

## What It Does for Players & Mod Authors
- **One-Click Load-Order & Script Auto-Fixer (`28` Audit Rules `CS001`-`CS901`):**
  - Automatically fixes wrong plugin master ordering (`openmw.cfg`), duplicate/missing `content=` entries, missing `data=` paths, unreferenced `.omwscripts`, deprecated enums (`ShortBlade`), handler casing (`OnUpdate` -> `onUpdate`), and silent UTF-8 BOM encoding bugs.
  - **Safe Snapshots & Rollback:** One-click **`Backup cfg`** and **`Restore cfg...`** plus automatic `.bak` backups before every batch fix.
- **Shareable Modpack & SVG Health Badge Exporter (`Export Modpack...`):**
  - Exports a ready-to-share `ChitScript_Health_Badge.svg` (`100/100` vector badge for Nexus/GitHub), clean `loadorder.txt`, and `Modpack_Audit_Report.md` in one click.
- **Mod Author Release Packager (`Package Mod .zip...`):**
  - Strips `.bak`, `.tmp`, `.git`, and cache files and exports a clean, upload-ready Nexus `.zip` archive in one click.
- **Zero-Copy `Live OpenMW` Engine Link (`SDK v16` -- `58` Lua Symbols):**
  - Attaches directly to a running `openmw.exe` at 4 Hz via Win32 shared memory to stream live FPS, frame time, RAM, 120 Hz C++ physics radar, x64 RVA hex bytes, and sub-microsecond Lua hotspots--plus an **Interactive Live Lua REPL & Editor Buffer Hot-Patcher** to run Lua code live without restarting OpenMW.
- **VFS Override, Savegame (`.omwsave`), `openmw.log` & Frame-Time CSV Profiler:**
  - Inspect mod file conflicts, missing `.omwsave` masters, MO2/OneDrive `openmw.log` errors (auto-mapped to offending mod files), and `overlay_telemetry.csv` 1%-low FPS metrics in GUI or headless CLI/CI mode.

## Quick Start
1. Download **`ChitScript-win64.zip`** from [GitHub Releases](https://github.com) (verify with `SHA256SUMS.txt`), extract it, and run **`ChitScript.exe`** (Windows x64, no Python install needed).
2. ChitScript automatically detects your **Mods Folder** and **`openmw.cfg`** on startup (or click **`Auto-Detect Paths`** under **Diagnostics & Config**), then press **`F5` (Scan)** and **`Batch Auto-Fix...`**.
3. While playing OpenMW with `OpenMW_NativeLoader`, click **`Live OpenMW`** to inspect live telemetry or hot-inject Lua snippets.

## Audit Rule Reference (v2.8.1)
- **CS001, CS002, CS003, CS004, CS005 (Lua API):** Raycast guards, HUD visibility tables, skill enums, frame raycasts, hit handlers.
- **CS010, CS011, CS012, CS013, CS014 (Encoding & Scripts):** UTF-8 BOM checks in Lua, YAML, and `.omwscripts` manifests.
- **CS020, CS021, CS022, CS023, CS050, CS051, CS060 (Load Order & CFG):** Data paths, content entries, archives, empty folders, master ordering.
- **CS030, CS040, CS044, CS045 (Lua Syntax & Context):** Block balance, handler casing, OS calls, script context rules.
- **CS070, CS071, CS072, CS073, CS074, CS900, CS901 (NativeLoader & Custom):** Guards, SDK v16 symbols, version checks, overlay INI, custom JSON rules.

## Troubleshooting
- **Windows SmartScreen prompt on first launch:** Click **More info -> Run anyway** (standalone PyInstaller executable; verify integrity anytime against `SHA256SUMS.txt`).
- **Custom or portable MO2 install not auto-detected:** Open **Diagnostics & Config**, click **Browse...** next to **Mods Folder** and **`openmw.cfg`**, or click **Auto-Detect Paths**.
- **`Live OpenMW` shows disconnected:** Ensure `OpenMW_NativeLoader` (`version.dll` + `OpenMW_NativeBridge`) is installed and `openmw.exe` is actively running in-game.

- **CS080 / CS081**: Orphaned `.lua` script file detection (`CS080`) and missing `l10n/<Domain>/en.yaml` key detection (`CS081`).

## ChitLang Native C++20 Compiler (`chitlang.exe` v2.11.0 -- Pure C++20)
Write expressive, indentation-based `.chit` gameplay scripts that compile ahead-of-time into nil-safe **OpenMW 0.51+ Lua** (`PLAYER` + `GLOBAL` + `.omwscripts` + `l10n`) and inline **C++20 `OpenMW_NativeLoader` `.dll` plugins**:
- **8 Tree-Shaken Standard Library Modules:** `math`, `entity`, `combat`, `world`, `native`, `events`, `ui`, and `inventory`.
- **Language Features:** Indentation blocks (`:`), OOP `class` metatables, persistent savegame `state`, list comprehensions, multi-file `include`, `raw_lua:` escape hatch, and inline `cpp_native` DLL compilation.
- **CLI Commands:** `chit new <ModName>`, `chit check <file.chit>`, `chit audit <file.chit>`, `chit build <file.chit>`, `chit pack <file.chit>`, and `chit watch <file.chit>`, and `chit dev [extra.chit]` (plus VS Code syntax extension in `editors/chitlang-vscode`).
