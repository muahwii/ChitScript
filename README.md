# ChitScript (OpenMW Lua, YAML & Load Order Auditor)

**ChitScript** is a standalone static analyzer, load-order health auditor, and UTF-8 No-BOM editor built for **OpenMW 0.49, 0.50, and 0.51+**.

Whether you are a **mod author** verifying a release before uploading or a **player** troubleshooting a heavily modded setup, ChitScript catches silent script-breaking issues before you even launch the game.

---

## Real Problems ChitScript Catches & Fixes

* **Silent UTF-8 BOM Encoding Bugs (`CS010`, `CS014`):** Detects UTF-8 Byte Order Marks in `.lua`, `.yaml` (`l10n`), and `.omwscripts` files—a common issue that causes OpenMW's YAML parser to fail silently and display raw variable keys in-game—and strips them cleanly in UTF-8 No-BOM.
* **Broken `openmw.cfg` Paths & Typo Detection (`CS020`):** Flags missing `data=` folders immediately (such as `&&` vs `&` folder name typos or leftover uninstalled mod paths) so you know when OpenMW is silently skipping assets.
* **Unreferenced `.omwscripts` & Load-Order Checks (`CS050`):** Spots active mod folders containing `.omwscripts` files that aren't registered in `content=`, plus checks missing plugin masters and load-order conflicts.
* **OpenMW 0.49 vs. 0.50/0.51 API Compatibility (`CS001`–`CS005`):** Audits `.lua` scripts for version-specific OpenMW API calls, deprecated handlers, and `addOnHitHandler` hook compatibility.
* **VFS Override & Conflict Inspection:** Shows which mod wins file overrides across your active `data=` stack.
* **`openmw.log` Crash & Error Analyzer:** Parses your `openmw.log` to pinpoint which specific Lua script or plugin threw an error or warning.
* **Savegame Dependency Checker:** Inspects `.omwsave` files to verify required plugins against your active load order.
* **Built-In UTF-8 No-BOM Editor & One-Click Auto-Fixer:** Double-click any flagged line to jump straight to that file and line number, fix it in place, or batch-strip BOMs and export clean audit reports (`.txt` / `.json` / `.csv`).
* **Profile Switcher, Archive Installer & Game Launcher:** Switch `openmw.cfg` profiles, install mod archives (`.zip`, `.7z`, `.rar`), manage plugin load order, and launch OpenMW or the OpenMW Launcher directly from the toolbar.

---

## Quick Start

### Option A: Windows Standalone Executable (No Python Required)
1. Download `ChitScript-v1.3.1-Win64.zip` from [Releases](https://github.com).
2. Extract anywhere and run **`ChitScript.exe`**.
3. Select your **Mods Folder** (and optionally your **`openmw.cfg`**) and click **Scan**.

### Option B: Run from Source (Python 3.10+)
ChitScript uses only the Python standard library (`tkinter`), so no external `pip` packages are needed:
```bash
git clone https://github.com
cd ChitScript
python ChitScript.py
```

---

## License
MIT License — free to use, modify, and share.

## OpenMW_NativeLoader Support (v1.6.0)
- **CS070 (WARN):** Flags unguarded I.OpenMWNative calls missing an if I.OpenMWNative fallback check.
- **CS071 (ERROR):** Validates all 32 I.OpenMWNative method names against the OpenMW_NativeLoader v1.25.0 API.
- **CS072 (WARN):** Flags SDK v3/v4 calls (getPluginValue, sendPluginCommand) missing an I.OpenMWNative.version guard.
- **CS045 (ERROR):** Catches OpenMW Lua script context mismatches (e.g., requiring openmw.ui in GLOBAL or openmw.world in PLAYER/LOCAL).
