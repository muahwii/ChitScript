# ChitScript v1.3.0 ? All-in-One OpenMW Command Center

**ChitScript** is a standalone OpenMW Lua/YAML/VFS static auditor, mod update checker & archive installer, savegame dependency inspector, plugin load-order manager, `openmw.log` crash analyzer, profile switcher, game launcher, and UTF-8 (No BOM) script editor for **OpenMW 0.49 / 0.50 / 0.51**.

## Everything Included in v1.3.0
- **Mod Update Checker & One-Click Archive Installer**: Reads `meta.ini` mod IDs/versions to check Nexus Mods for outdated mods (`UPD01`), opens the mod's Nexus download page from right-click, and installs downloaded `.zip`/`.7z` updates cleanly (`Install Mod...`) with automatic `Data Files/` folder unwrapping.
- **Full Diagnostics & One-Click Batch Repair**: Runs static Lua/YAML/VFS rules (`CS001`?`CS060` + `custom_rules.json`), `openmw.log` crash analysis (`LOG01`), VFS override checks (`VFS01`), and `.omwsave` dependency checks (`SAVE01`) in a single pass?or batch-repairs safe issues with `Auto-Fix All Safe Issues`.
- **Direct Game & Launcher Integration**: Launch `openmw.exe` or `openmw-launcher.exe` from the top toolbar, switch `openmw.cfg` profiles, create timestamped config backups, edit `settings.cfg`, or open your Saves folder.
- **Interactive Plugin Load-Order Manager**: Reorder (`Move Up` / `Move Down`), enable/disable `content=` plugins, and auto-fix `CS060` master order issues.
