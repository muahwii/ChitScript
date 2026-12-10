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