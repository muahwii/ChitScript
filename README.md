# ChitScript

**A Windows desktop command center for OpenMW mod auditing, diagnostics, mod updates, and configuration management.**

ChitScript brings several everyday OpenMW modding tasks into one lightweight desktop application. It can scan mod files and configuration, help repair selected issues, manage plugin order, inspect logs and save dependencies, and launch OpenMW tools.

> The application source currently reports version **1.3.1**.

## Features

### Mod auditing and script editing
- Scan Lua scripts, `.omwscripts` files, and OpenMW configuration for common issues.
- Check script references, selected Lua API usage patterns, handler naming, and Lua block balance.
- Check `openmw.cfg` data paths, duplicate or missing plugins, missing fallback archives, and plugin master order.
- Add optional checks through a local `custom_rules.json` file.
- Review findings by severity, filter results, open the affected file, and edit it in the built-in editor.
- Save scripts as UTF-8 without a byte-order mark (BOM), strip existing BOMs, and export scan reports.

### Mod updates and installation
- Read Nexus Mods IDs and installed versions from mod `meta.ini` files.
- Check for newer versions using your own Nexus Mods API key.
- Open the relevant Nexus Mods page from a finding.
- Install downloaded `.zip`, `.7z`, and `.rar` mod archives, including handling common nested `Data Files` folders.

**Archive note:** ZIP extraction is built in. Installing `.7z` and `.rar` archives requires 7-Zip to be installed.

### Diagnostics and mod management
- Analyze `openmw.log` for common error and crash-related entries.
- Check virtual file system (VFS) overrides between configured data directories.
- Inspect `.omwsave` files for plugin dependencies that are not active in the current configuration.
- View mod-folder file counts and sizes.
- Reorder and enable or disable `content=` entries in `openmw.cfg`.

### OpenMW configuration and launch tools
- Select the mods directory and `openmw.cfg` from the application.
- Launch `openmw.exe` or `openmw-launcher.exe`.
- Switch between detected OpenMW profiles.
- Edit `openmw.cfg`, `settings.cfg`, and custom audit rules.
- Create timestamped backups of `openmw.cfg` before saving load-order changes.
- Open the configured Mods and Saves folders.

## Getting started

### Option 1: Run the packaged application

If you downloaded a ChitScript Windows release, extract the archive to a folder you can write to and launch `ChitScript.exe`.

### Option 2: Run from source

1. Install **Python 3.10 or newer** for Windows, including Tkinter.
2. Download or clone this repository.
3. Open PowerShell in the project folder.
4. Run:

   ```powershell
   python ChitScript.py
   ```

ChitScript uses Python's standard library; no third-party Python packages are required for the core application.

## First-time setup

1. Open ChitScript.
2. In **Diagnostics & Config**, choose your OpenMW mods directory and the profile's `openmw.cfg`.
3. Use **Scan (F5)** to run the initial audit.
4. If you want to check Nexus Mods updates, choose **Set Nexus API Key...** and enter your own API key.
5. Use the tabs to review findings, manage load order, inspect logs or saves, and launch OpenMW.

ChitScript saves its local settings in `chitscript_config.json` beside the application.

## Important notes

- ChitScript is a helper and static-analysis tool. Review findings and proposed fixes before relying on them; static checks cannot understand every mod's intent or runtime behavior.
- Nexus update checking requires a valid personal Nexus Mods API key and usable Nexus metadata in the mod's `meta.ini` file.
- The application is designed for Windows and OpenMW modding workflows. The README's supported OpenMW targets are **0.49, 0.50, and 0.51**.
- Keep personal paths and API keys out of public commits. The local `chitscript_config.json` may contain machine-specific paths or credentials; do not publish a populated personal config file.

## License

ChitScript is distributed under the [MIT License](LICENSE).

---

ChitScript is an independent community tool and is not affiliated with or endorsed by OpenMW or Nexus Mods.
