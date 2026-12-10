## v1.7.0 - 2026-12-10
- Added embedded Windows PE FileVersion/ProductVersion metadata (version_info.txt), automated build.ps1 pipeline (-BumpVersion, -Clean, -Package, -Deploy with rule/doc verification gates and SHA256SUMS.txt), and GitHub Actions Windows CI + release automation.

## v1.6.0 - 2026-12-10
- Synced CS071 with all 32 I.OpenMWNative methods (getPluginValue, sendPluginCommand), added CS072 (SDK v3/v4 I.OpenMWNative.version check), and added CS045 (GLOBAL vs. PLAYER/LOCAL require('openmw.*') context mismatch detection).

## v1.5.0 - 2026-12-10
- Added OpenMW_NativeLoader (I.OpenMWNative) Lua audit rules CS070 and CS071.