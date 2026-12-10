# ChitScript (OpenMW Lua, YAML & Load Order Auditor)

**ChitScript** is a standalone static analyzer, load-order health auditor, and UTF-8 No-BOM editor built for **OpenMW 0.49, 0.50, and 0.51+**.

Whether you are a **mod author** verifying a release before uploading or a **player** troubleshooting a heavily modded setup, ChitScript catches silent script-breaking issues before you even launch the game.

---

## Key Features

* **Silent UTF-8 BOM Encoding Fixes:** Detects and strips UTF-8 Byte Order Marks in `.lua`, `.yaml` (`l10n`), and `.omwscripts` files in UTF-8 No-BOM.
* **`openmw.cfg` & Master Dependency Auditing:** Flags missing `data=` folders, missing BSAs, duplicate or missing `content=` plugins, unreferenced `.omwscripts`, and out-of-order plugin masters with one-click auto-fixes.
* **OpenMW 0.49–0.51+ & `OpenMW_NativeLoader` Lua Auditing:** Validates OpenMW Lua API signatures, handler casing, `GLOBAL` vs. `PLAYER`/`LOCAL` `require()` contexts, and all 39 `I.OpenMWNative` methods.
* **VFS Override, `openmw.log` & Savegame Inspection:** Tracks VFS file overrides, pinpoints `openmw.log` script/plugin errors, and checks `.omwsave` plugin dependencies.
* **Built-In UTF-8 No-BOM Editor & Batch Auto-Fixer:** Jump directly to flagged lines, apply automated fixes with `.bak` backups, and export `.txt` / `.json` / `.csv` audit reports.

---

## Audit Rule Reference (v1.27.0)

| Rule | Severity | Description | Auto-Fix |
| :--- | :--- | :--- | :--- |
| **`CS001`** | `ERROR` | Unguarded `nearby.castRenderingRay()` outside input context | Wraps in `pcall()` |
| **`CS002`** | `ERROR` | `I.UI.setHudVisibility()` called with boolean instead of visibility table | Manual |
| **`CS003`** | `WARN` | Deprecated `Weapon.TYPE.ShortBlade` enum | Replaces with `ShortBladeOneHand` |
| **`CS004`** | `WARN` | Synchronous `nearby.castRay()` inside `onFrame` | Manual |
| **`CS005`** | `INFO` | `I.Combat.addOnHitHandler()` hook map signature reminder | Manual |
| **`CS010`** | `WARN` | `.lua` file contains a UTF-8 BOM | Strips BOM |
| **`CS011`** | `ERROR` | `.omwscripts` file contains a UTF-8 BOM | Strips BOM |
| **`CS012`** | `ERROR` | Malformed `.omwscripts` entry (missing `CONTEXT: path.lua`) | Manual |
| **`CS013`** | `ERROR` | Script path referenced in `.omwscripts` does not exist | Manual |
| **`CS014`** | `ERROR` | YAML `l10n` file contains a UTF-8 BOM | Strips BOM |
| **`CS020`** | `ERROR` | Missing `data=` directory in `openmw.cfg` | Repairs `&&` typos |
| **`CS021`** | `WARN` | Duplicate `content=` plugin entry in `openmw.cfg` | Removes duplicate |
| **`CS022`** | `ERROR` | Missing `content=` plugin file in active `data=` stack | Removes missing entry |
| **`CS023`** | `WARN` | Missing BSA archive (`fallback-archive=`) in `openmw.cfg` | Removes missing entry |
| **`CS030`** | `ERROR` | Unbalanced Lua control blocks (`function`/`if`/`for`/`while`/`repeat`/`end`) | Manual |
| **`CS040`** | `WARN` | Incorrect engine handler casing (e.g., `OnUpdate` vs. `onUpdate`) | Fixes handler casing |
| **`CS044`** | `ERROR` | Unsafe shell call (`os.execute` or `io.popen`) in OpenMW Lua | Manual |
| **`CS045`** | `ERROR` | Context mismatch (`openmw.ui`/`input`/`camera` in `GLOBAL`, or `openmw.world` in `PLAYER`/`LOCAL`) | Manual |
| **`CS050`** | `WARN` | Unreferenced `.omwscripts` in active mod folder not registered in `content=` | Appends `content=` |
| **`CS051`** | `INFO` | Empty `data=` directory with no files | Manual |
| **`CS060`** | `ERROR` | Plugin master loaded below dependent plugin in `openmw.cfg` | Reorders master above |
| **`CS070`** | `WARN` | Unguarded `I.OpenMWNative` call without `if I.OpenMWNative` check | Manual |
| **`CS071`** | `ERROR` | Unknown `I.OpenMWNative.<method>` name (validates all 39 SDK v6 methods) | Manual |
| **`CS072`** | `WARN` | `getPluginValue` (SDK v3+) or `sendPluginCommand` (SDK v4+) used without `I.OpenMWNative.version` check | Manual |
| **CS073** | WARN | OpenMWNative_PluginEvent or OpenMWNative_SendCommand used without SDK v5+ version check | Manual |
| **CS074** | WARN | Invalid value, range, or hex virtual key in OpenMW_Plugins\overlay_config.ini | Clamps / resets value |
| **`CS900`** | `CUSTOM` | Default rule ID for user-defined regex rules in `custom_rules.json` | Manual |
| **`CS901`** | `INFO` | Default sample custom rule flagging debug `print()` statements | Manual |

---

## Quick Start

### Option A: Windows Standalone Executable (No Python Required)
1. Download `ChitScript-v1.27.0-Win64.zip` from [Releases](https://github.com).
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


### Option C: Headless CLI / GitHub Actions CI Mode
```powershell
.\ChitScript.exe --cli "C:\Morrowind Remastered\mods" --cfg "C:\Morrowind Remastered\profiles\OpenMW\openmw.cfg" --active-only
.\ChitScript.exe --cli .\MyMod --json --out report.json
.\ChitScript.exe --cli --self-check
```

## License
MIT License — free to use, modify, and share.