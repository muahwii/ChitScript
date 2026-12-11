import os, sys, re, json, time, ctypes, shutil, pathlib, traceback

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
mutex = kernel32.CreateMutexW(None, True, "Local\\OpenMW_PySelfHeal_Singleton")
if ctypes.get_last_error() == 183:
    sys.exit(0)

TARGETS = [
    r"C:\Morrowind Remastered\mods\PrecisionAndMomentum-KineticCombat-Hitbox-0.51-v1.1.0",
    r"C:\Morrowind Remastered\mods\OpenMW_NativeBridge",
    r"C:\Users\s9045\OneDrive\Desktop\ChitScript",
    r"C:\Users\s9045\OneDrive\Desktop\OpenMW_NativeLoader",
]
LOG_OUT = pathlib.Path(r"C:\Users\s9045\OneDrive\Desktop\auto_heal_daemon.log")
STATE_FILE = pathlib.Path(r"C:\Users\s9045\OneDrive\Desktop\.auto_heal_state.json")
BRIDGE_SRC = pathlib.Path(r"C:\Users\s9045\OneDrive\Desktop\OpenMW_NativeLoader\lua_mod\OpenMW_NativeBridge")
BRIDGE_MO2 = pathlib.Path(r"C:\Morrowind Remastered\mods\OpenMW_NativeBridge")
EXTS = {".lua", ".yaml", ".yml", ".py", ".cpp", ".h"}
SKIP = {".git", "build", "dist", "__pycache__"}
mtimes = {}
_log_cache = []
_log_cache_ts = 0.0

def load_state():
    try:
        if STATE_FILE.exists():
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"offsets": {}}

def save_state(state):
    try:
        STATE_FILE.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass

def check_single_file(file_path):
    p = pathlib.Path(file_path)
    if not p.is_file():
        return []
    fixes = []
    if p.suffix.lower() in (".lua", ".yaml", ".yml"):
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            p.write_bytes(raw[3:])
            fixes.append(f"[PREDICTIVE] Stripped latent UTF-8 BOM in {p.name}")
    if p.suffix.lower() == ".lua":
        txt = p.read_text(encoding="utf-8", errors="ignore")
        patched = re.sub(
            r"(?m)^(\s*)(local\s+pos\s*=\s*)(target|actor)\.position\b",
            r"\1if not \3 or not \3:isValid() then return end\n\1\2\3.position",
            txt
        )
        if patched != txt:
            p.write_text(patched, encoding="utf-8", newline="\n")
            fixes.append(f"[PREDICTIVE] Injected nil/isValid guard in {p.name}")
    return fixes

def get_cached_logs():
    global _log_cache, _log_cache_ts
    now = time.time()
    if not _log_cache or (now - _log_cache_ts) > 60.0:
        found = []
        for base in (pathlib.Path(r"C:\Morrowind Remastered\profiles"), pathlib.Path.home() / "Documents" / "My Games" / "OpenMW", pathlib.Path(r"C:\OpenMW 0.51.0")):
            if base.exists():
                found.extend(base.rglob("openmw.log"))
        _log_cache = found
        _log_cache_ts = now
    return _log_cache

def scan_openmw_logs():
    state = load_state()
    offsets = state.setdefault("offsets", {})
    fixes = []
    for log_path in get_cached_logs():
        if not log_path.exists():
            continue
        key = str(log_path)
        size = log_path.stat().st_size
        offset = offsets.get(key, max(0, size - 8192))
        if size < offset:
            offset = 0
        if size == offset:
            continue
        with log_path.open("r", encoding="utf-8", errors="ignore") as fh:
            fh.seek(offset)
            chunk = fh.read()
            offsets[key] = fh.tell()
        if not chunk:
            continue
        for m in re.finditer(r"l10n.*?key ['\"]([^'\"]+)['\"].*?not found", chunk, re.I):
            missing_key = m.group(1)
            for root in map(pathlib.Path, TARGETS):
                for yml in root.rglob("en.yaml"):
                    ytxt = yml.read_text(encoding="utf-8", errors="ignore")
                    if f"{missing_key}:" not in ytxt:
                        yml.write_text(ytxt.rstrip() + f"\n{missing_key}: \"{missing_key}\"\n", encoding="utf-8", newline="\n")
                        fixes.append(f"[LIVE-LOG] Auto-added missing l10n key '{missing_key}' to {yml.name}")
        if re.search(r"(Lua error|attempt to index|callTimer failed|stack traceback)", chunk, re.I):
            fixes.append(f"[LIVE-LOG] Early runtime anomaly in {log_path.name}")
        stalls = re.findall(r"(frame took|dt\s*=\s*0\.[0-9]+|stall)", chunk, re.I)
        if len(stalls) >= 3:
            fixes.append(f"[LIVE-LOG] Warning: {len(stalls)} frame-time spikes detected in {log_path.name}")
    save_state(state)
    return fixes

def sync_bridge_to_mo2(changed_paths):
    synced = []
    if not BRIDGE_SRC.exists() or not BRIDGE_MO2.exists():
        return synced
    for fp in changed_paths:
        p = pathlib.Path(fp)
        if not p.is_file():
            continue
        try:
            rel = p.relative_to(BRIDGE_SRC)
            dst = BRIDGE_MO2 / rel
            if dst.exists() and dst.stat().st_mtime >= (p.stat().st_mtime - 1.0):
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            synced.append(f"[MO2-SYNC] Mirrored {rel} -> OpenMW_NativeBridge")
        except (ValueError, OSError):
            pass
    return synced

def trim_daemon_log(max_lines=200):
    if LOG_OUT.exists():
        lines = LOG_OUT.read_text(encoding="utf-8", errors="ignore").splitlines()
        if len(lines) > max_lines:
            LOG_OUT.write_text("\n".join(lines[-max_lines:]) + "\n", encoding="utf-8")

OWNER_PID = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0
_owner_handle = kernel32.OpenProcess(0x00100000, False, OWNER_PID) if OWNER_PID else None  # SYNCHRONIZE

def owner_alive():
    if not _owner_handle:
        return False
    return kernel32.WaitForSingleObject(_owner_handle, 0) == 0x00000102  # WAIT_TIMEOUT (still running)

def log_fixes(items):
    if items:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with LOG_OUT.open("a", encoding="utf-8") as f:
            for item in items:
                f.write(f"[{stamp}] {item}\n")
        trim_daemon_log()

if BRIDGE_SRC.exists() and BRIDGE_MO2.exists():
    init_files = [str(p) for p in BRIDGE_SRC.rglob("*") if p.is_file() and p.suffix.lower() in EXTS]
    log_fixes(sync_bridge_to_mo2(init_files))

def log_daemon_error(context):
    try:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with LOG_OUT.open("a", encoding="utf-8") as f:
            f.write(f"[{stamp}] [ERROR] {context}\n")
            f.write(traceback.format_exc() + "\n")
        trim_daemon_log()
    except Exception:
        pass

_last_heartbeat = 0.0

while True:
    try:
        if not owner_alive():
            break

        fixes = []

        for root in TARGETS:
            rp = pathlib.Path(root)
            if not rp.exists():
                continue

            for dirpath, dirnames, filenames in os.walk(rp):
                dirnames[:] = [d for d in dirnames if d not in SKIP]

                for fn in filenames:
                    fp = os.path.join(dirpath, fn)

                    if os.path.splitext(fn)[1].lower() not in EXTS:
                        continue

                    try:
                        mt = os.path.getmtime(fp)

                        if fp in mtimes and mt > mtimes[fp]:
                            fixes.extend(check_single_file(fp))
                            fixes.extend(sync_bridge_to_mo2([fp]))

                        mtimes[fp] = mt

                    except Exception:
                        log_daemon_error(f"File scan failed: {fp}")

        try:
            fixes.extend(scan_openmw_logs())
        except Exception:
            log_daemon_error("OpenMW log scanner failed")

        log_fixes(fixes)

        now = time.monotonic()
        if now - _last_heartbeat >= 60:
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with LOG_OUT.open("a", encoding="utf-8") as f:
                f.write(f"[{stamp}] [HEARTBEAT] Monitoring active\n")
            trim_daemon_log()
            _last_heartbeat = now

    except Exception:
        log_daemon_error("Unexpected monitoring loop failure")

    time.sleep(3)
