import configparser, json, os, re, shutil, struct, subprocess, sys, urllib.request, webbrowser, zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Set

APP_NAME, APP_VERSION = "ChitScript", "2.8.1"
BASE_DIR = (Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__)).parent
IGNORE_FILE = BASE_DIR / "chitscript_ignore.txt"
CONFIG_FILE = BASE_DIR / "chitscript_config.json"
CUSTOM_RULES_FILE = BASE_DIR / "custom_rules.json"
SKIP_DIRS = {"textures", "meshes", "sound", "music", "video", "icons", "fonts", "bookart", "splash"}

@dataclass
class Finding:
    severity: str
    rule_id: str
    mod_name: str
    file_path: str
    line_num: int
    message: str
    hint: str

RULES = [
    ("CS001", "ERROR", re.compile(r"\bnearby\.castRenderingRay\s*\("), "not_input",
     "castRenderingRay() called outside input/pcall/GLOBAL.", "Use nearby.asyncCastRenderingRay() or wrap in pcall()."),
    ("CS002", "ERROR", re.compile(r"\bI\.UI\.setHudVisibility\s*\(\s*(?:true|false)\s*\)"), "",
     "setHudVisibility() expects a table argument.", "Pass a visibility table instead of a boolean."),
    ("CS003", "WARN", re.compile(r"\bWeapon\.TYPE\.ShortBlade\b(?!OneHand|TwoWide)"), "",
     "Deprecated Weapon.TYPE.ShortBlade enum.", "Replace with Weapon.TYPE.ShortBladeOneHand."),
    ("CS004", "WARN", re.compile(r"\bnearby\.castRay\s*\("), "in_onframe",
     "Synchronous castRay() inside onFrame.", "Throttle raycasts or move to onUpdate."),
    ("CS005", "INFO", re.compile(r"\bI\.Combat\.addOnHitHandler\s*\("), "",
     "Verify addOnHitHandler hook map compatibility.", "Confirm handler signature matches OpenMW 0.49+."),
]

HANDLER_FIXES = {k.lower(): k for k in (
    "onUpdate", "onFrame", "onActive", "onInactive", "onSave", "onLoad", "onInit",
    "onKeyPress", "onKeyRelease", "onMouseButtonPress", "onMouseButtonRelease", "onConsoleCommand"
)}

def has_bom(p: Path) -> bool:
    try:
        with open(p, "rb") as f: return f.read(3) == b"\xef\xbb\xbf"
    except Exception: return False

def strip_bom(p: Path) -> bool:
    if not p.is_file() or not has_bom(p): return False
    p.write_bytes(p.read_bytes()[3:])
    return True

def load_config() -> dict:
    try: return json.loads(CONFIG_FILE.read_text(encoding="utf-8")) if CONFIG_FILE.is_file() else {}
    except Exception: return {}

def save_config(data: dict):
    try: CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception: pass

def load_ignored_mods() -> Set[str]:
    if not IGNORE_FILE.is_file(): return set()
    return {ln.strip().lower() for ln in IGNORE_FILE.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip() and not ln.startswith("#")}

def add_ignored_mod(mod: str):
    if mod.strip().lower() not in load_ignored_mods():
        cur = IGNORE_FILE.read_text(encoding="utf-8") if IGNORE_FILE.is_file() else "# Ignored Mods\n"
        IGNORE_FILE.write_text(cur.rstrip() + "\n" + mod.strip() + "\n", encoding="utf-8")

def clear_ignored_mods():
    if IGNORE_FILE.is_file(): IGNORE_FILE.unlink()

def ensure_custom_rules() -> Path:
    if not CUSTOM_RULES_FILE.is_file():
        CUSTOM_RULES_FILE.write_text(json.dumps([{"id": "CS901", "severity": "INFO", "pattern": "\\bprint\\s*\\(", "message": "Debug print() statement.", "hint": "Remove debug print() before release."}], indent=2), encoding="utf-8")
    return CUSTOM_RULES_FILE
def parse_cfg(cfg_file: Optional[Path]):
    data_dirs, content, bsa = [], [], []
    if not cfg_file or not cfg_file.is_file(): return data_dirs, content, bsa
    for idx, raw in enumerate(cfg_file.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
        ln = raw.strip()
        if not ln or ln.startswith("#") or "=" not in ln: continue
        k, v = [x.strip().strip('"').strip("'") for x in ln.split("=", 1)]
        kl = k.lower()
        if kl == "data": data_dirs.append((idx, Path(v)))
        elif kl == "content": content.append((idx, v))
        elif kl == "fallback-archive": bsa.append((idx, v))
    return data_dirs, content, bsa

def _read_masters(p: Path) -> List[str]:
    out = []
    try:
        with open(p, "rb") as f:
            hdr = f.read(16)
            if len(hdr) < 16 or hdr[:4] != b"TES3": return out
            pay = f.read(min(struct.unpack("<I", hdr[4:8])[0], 65536))
            pos = 0
            while pos + 8 <= len(pay):
                tag, slen = pay[pos:pos+4], struct.unpack("<I", pay[pos+4:pos+8])[0]
                if tag == b"MAST": out.append(pay[pos+8:pos+8+slen].rstrip(b"\x00").decode("utf-8", errors="ignore"))
                pos += 8 + slen
    except Exception: pass
    return out

def audit_cfg_and_health(cfg_file: Optional[Path]) -> List[Finding]:
    out = []
    if not cfg_file or not cfg_file.is_file(): return out
    raw_dirs, content, bsa = parse_cfg(cfg_file)
    valid_dirs, seen_c, loaded = [], set(), set()
    for idx, d in raw_dirs:
        if d.is_dir(): valid_dirs.append(d)
        else: out.append(Finding("ERROR", "CS020", "openmw.cfg", str(cfg_file), idx, f"Missing data folder: {d}", "Fix or remove dead data= path."))
    for idx, v in bsa:
        if valid_dirs and not any((d / v).is_file() for d in valid_dirs):
            out.append(Finding("WARN", "CS023", "openmw.cfg", str(cfg_file), idx, f"Missing BSA: {v}", "Verify BSA filename."))
    for idx, v in content:
        vl = v.lower()
        if vl in seen_c: out.append(Finding("WARN", "CS021", "openmw.cfg", str(cfg_file), idx, f"Duplicate plugin: {v}", "Remove duplicate content= line."))
        seen_c.add(vl)
        pf = next((d / v for d in reversed(valid_dirs) if (d / v).is_file()), None)
        if valid_dirs and not pf:
            out.append(Finding("ERROR", "CS022", "openmw.cfg", str(cfg_file), idx, f"Missing plugin: {v}", "Ensure plugin is in an active data= folder."))
        elif pf and pf.suffix.lower() in {".esp", ".esm", ".omwaddon", ".omwgame"}:
            for m in _read_masters(pf):
                if m.lower() not in loaded:
                    out.append(Finding("ERROR", "CS060", v, str(cfg_file), idx, f"'{v}' requires master '{m}' loaded above it.", f"Move content={m} above content={v}."))
        loaded.add(vl)
    for d in valid_dirs:
        files_cnt = 0
        for r, _, files in os.walk(d):
            for fn in files:
                files_cnt += 1
                if fn.lower().endswith(".omwscripts") and fn.lower() not in seen_c:
                    out.append(Finding("WARN", "CS050", d.name, str(Path(r)/fn), 1, f"Unreferenced '{fn}' (not in content=).", f"Add content={fn} to openmw.cfg."))
        if not files_cnt:
            out.append(Finding("INFO", "CS051", d.name, str(d), 1, f"Empty data folder '{d.name}'.", "Remove empty data= entry."))
    return out

def _is_global_or_pcall(fpath: Path, mod_root: Path, lines: List[str], idx: int) -> bool:
    if fpath.as_posix().lower().endswith(("/global.lua", "_global.lua")): return True
    if re.search(r"\bpcall\s*\(", " ".join(lines[max(0, idx-2):idx+1])): return True
    for m in mod_root.rglob("*.omwscripts"):
        try:
            if any(ln.split("#",1)[0].strip().lower().startswith("global:") and fpath.name.lower() in ln.lower() for ln in m.read_text(encoding="utf-8-sig", errors="ignore").splitlines()):
                return True
        except Exception: pass
    return False

def scan_all(mods_dir: Path, cfg_file: Optional[Path], active_only: bool = False, progress_cb=None) -> List[Finding]:
    out = audit_cfg_and_health(cfg_file)
    if not mods_dir.exists(): return out
    active_names = {d.name.lower() for _, d in parse_cfg(cfg_file)[0]} if active_only else set()
    custom = []
    if CUSTOM_RULES_FILE.is_file():
        try: custom = [(r.get("id","CS900"), r.get("severity","INFO"), re.compile(r["pattern"]), r.get("message",""), r.get("hint","")) for r in json.loads(CUSTOM_RULES_FILE.read_text(encoding="utf-8"))]
        except Exception: pass
    scanned = 0
    for root, dirs, files in os.walk(mods_dir):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        rp = Path(root)
        try:
            rel_parts = rp.relative_to(mods_dir).parts
            mod = rel_parts[0] if rel_parts else mods_dir.name
            mod_root = mods_dir / mod if rel_parts else mods_dir
        except Exception: mod, mod_root = mods_dir.name, mods_dir
        if active_only and active_names and mod.lower() not in active_names: continue
        for fn in files:
            low = fn.lower()
            if low == "overlay_config.ini":
                out.extend(audit_overlay_ini(rp / fn, mod))
                continue
            if not low.endswith((".lua", ".omwscripts", ".yaml")): continue
            fp = rp / fn; scanned += 1
            if progress_cb and scanned % 30 == 0: progress_cb(f"Scanning... ({scanned} files)")
            if low.endswith(".yaml") and has_bom(fp):
                out.append(Finding("ERROR", "CS014", mod, str(fp), 1, "YAML l10n has UTF-8 BOM.", "Strip BOM."))
            elif low.endswith(".omwscripts") and low != "builtin.omwscripts":
                if has_bom(fp): out.append(Finding("ERROR", "CS011", mod, str(fp), 1, ".omwscripts has UTF-8 BOM.", "Strip BOM."))
                for i, raw in enumerate(fp.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
                    ln = raw.strip()
                    if not ln or ln.startswith("#"): continue
                    if ":" not in ln: out.append(Finding("ERROR", "CS012", mod, str(fp), i, f"Malformed entry: {ln}", "Use CONTEXT: path.lua")); continue
                    rel_s = ln.split(":", 1)[1].strip().replace("/", os.sep)
                    if not ((fp.parent / rel_s).is_file() or (mod_root / rel_s).is_file()):
                        out.append(Finding("ERROR", "CS013", mod, str(fp), i, f"Missing script: {rel_s}", "Check script path."))
            elif low.endswith(".lua"):
                if has_bom(fp): out.append(Finding("WARN", "CS010", mod, str(fp), 1, "Lua file has UTF-8 BOM.", "Strip BOM."))
                full_txt = fp.read_text(encoding="utf-8-sig", errors="replace")
                lines = full_txt.splitlines()
                clean = re.sub(r"--\[(=*)\[[\s\S]*?\]\1\]|--[^\n]*|\[(=*)\[[\s\S]*?\]\2\]|([\"'])(?:\\.|(?!\3).)*\3", " ", full_txt)
                depth = sum(1 if t in ("function","if","for","while","repeat") else -1 for t in re.findall(r"(?<!\.)\b(function|if|for|while|repeat|until|end)\b(?!\s*=)", clean))
                for idx, raw in enumerate(lines):
                    code = re.sub(r"([\"'])(?:\\.|(?!\1).)*\1|--.*$", " ", raw)
                    if raw.strip().startswith("--"): continue
                    ctx = " ".join(lines[max(0, idx-40):idx+1]).lower()
                    for rid, sev, rx, guard, msg, hint in RULES:
                        if not rx.search(raw): continue
                        if guard == "not_input" and (_is_global_or_pcall(fp, mod_root, lines, idx) or any(k in ctx for k in ("mouse","key","input","button","press"))): continue
                        if guard == "in_onframe" and "onframe" not in ctx: continue
                        out.append(Finding(sev, rid, mod, str(fp), idx+1, msg, hint))
                    m_h = re.search(r'\b([Oo][Nn][A-Za-z0-9_]+)\s*=', code)
                    if m_h and m_h.group(1).lower() in HANDLER_FIXES and m_h.group(1) != HANDLER_FIXES[m_h.group(1).lower()]:
                        out.append(Finding("WARN", "CS040", mod, str(fp), idx+1, f"Handler '{m_h.group(1)}' should be '{HANDLER_FIXES[m_h.group(1).lower()]}'.", "Fix handler casing."))
                    if re.search(r'\bI\.OpenMWNative\b', code) and mod.lower() != "openmw_nativebridge":
                        if not re.search(r'\bif\s+I\.OpenMWNative\b', " ".join(lines[max(0, idx-3):idx+1])):
                            out.append(Finding("WARN", "CS070", mod, str(fp), idx+1, "Unguarded I.OpenMWNative access without fallback check.", "Wrap in 'if I.OpenMWNative then ... end' so mod works without NativeLoader."))
                        for nm in re.findall(r'\bI\.OpenMWNative\.([A-Za-z0-9_]+)', code):
                            if nm not in {"version","isLoaded","getState","getClipboard","setClipboard","getExeBase","getQpcMicros","getMouseVelocity","beep","flashWindow","rumble","requestReadBytes","requestScan","reloadBridge","reloadPlugins","getExternalCommand","toggleOverlay","setOverlayBanner","playSoundFile","isKeyDown","requestListFiles","requestReadFile","writeTextFile","getIoResult","setOverlayConfig","parsePresetText","getWindowMetrics","getSystemStats","getRenderMetrics","setTargetFps","getPluginValue","sendPluginCommand","pollPluginEvents","getPluginConfig","setPluginConfig","getPluginConfigInt","setPluginConfigInt","incrementPluginConfigInt","onEvent","offEvent","getLoadedPlugins","getCareerStats","triggerHapticPulse","beginProfile","endProfile","getHotspots","execLua","spawnPhysicsBody","applyPhysicsImpulse","getPhysicsSnapshot","peekMemoryRva","getPeInfo","callNative","bindNative","scanPattern","invokeRva","submitAsyncTask","bindKeyCommand","startTelemetryRecording","stopTelemetryRecording","clearTelemetryLog"}:
                                out.append(Finding("ERROR", "CS071", mod, str(fp), idx+1, f"Unknown I.OpenMWNative.{nm} method.", "Check OpenMW_NativeLoader v2.9.0 API docs."))
                            elif nm in {"getPluginValue","sendPluginCommand","pollPluginEvents","getPluginConfig","setPluginConfig","getPluginConfigInt","setPluginConfigInt","incrementPluginConfigInt","onEvent","offEvent","getLoadedPlugins","getCareerStats","triggerHapticPulse","beginProfile","endProfile","getHotspots","execLua","spawnPhysicsBody","applyPhysicsImpulse","getPhysicsSnapshot","peekMemoryRva","getPeInfo","callNative","bindNative","scanPattern","invokeRva","submitAsyncTask","bindKeyCommand","startTelemetryRecording","stopTelemetryRecording","clearTelemetryLog"} and not any("I.OpenMWNative.version" in ln for ln in lines):
                                req_v = 16 if nm == "submitAsyncTask" else (15 if nm in ("scanPattern", "invokeRva") else (14 if nm in ("callNative", "bindNative") else (13 if nm in ("peekMemoryRva", "getPeInfo") else (12 if nm in ("spawnPhysicsBody", "applyPhysicsImpulse", "getPhysicsSnapshot") else (11 if nm == "execLua" else (10 if nm in ("beginProfile", "endProfile", "getHotspots") else (9 if nm in ("getLoadedPlugins", "getCareerStats", "triggerHapticPulse") else (8 if nm in ("incrementPluginConfigInt", "onEvent", "offEvent") else (7 if nm in ("getPluginConfigInt", "setPluginConfigInt") else (6 if nm in ("getPluginConfig", "setPluginConfig", "bindKeyCommand", "startTelemetryRecording", "stopTelemetryRecording", "clearTelemetryLog") else (5 if nm == "pollPluginEvents" else (4 if nm == "sendPluginCommand" else 3))))))))))))
                                out.append(Finding("WARN", "CS072", mod, str(fp), idx+1, f"I.OpenMWNative.{nm} requires SDK v{req_v}+ without version check.", f"Check '(I.OpenMWNative.version or 0) >= {req_v}' first."))
                    m_req = re.search(r'\brequire\s*\(\s*["\'](openmw\.(?:ui|input|camera|world))["\']\s*\)', code)
                    if m_req and "pcall" not in code:
                        mod_req = m_req.group(1)
                        omw_ctx = ""
                        for omw in mod_root.rglob("*.omwscripts"):
                            for ol in omw.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                                if ":" in ol and not ol.strip().startswith("#"):
                                    c_part, p_part = ol.split(":", 1)
                                    if p_part.strip().replace("\\", "/").lower() == fp.relative_to(mod_root).as_posix().lower():
                                        omw_ctx = c_part.strip().upper()
                        if omw_ctx == "GLOBAL" and mod_req in ("openmw.ui", "openmw.input", "openmw.camera"):
                            out.append(Finding("ERROR", "CS045", mod, str(fp), idx+1, f"'{mod_req}' cannot be required in a GLOBAL script.", "Move client API calls to a PLAYER or LOCAL script."))
                        elif omw_ctx in ("PLAYER", "LOCAL", "NPC", "MENU") and mod_req == "openmw.world":
                            out.append(Finding("ERROR", "CS045", mod, str(fp), idx+1, f"'openmw.world' cannot be required in a {omw_ctx} script.", "Move world mutations to a GLOBAL script via core.sendGlobalEvent."))
                    if re.search(r'\b(?:os\.execute|io\.popen)\s*\(', code):
                        out.append(Finding("ERROR", "CS044", mod, str(fp), idx+1, "Unsafe shell call in OpenMW Lua.", "Remove os.execute/io.popen."))
                    for rid, sev, rx, msg, hint in custom:
                        if rx.search(raw): out.append(Finding(sev, rid, mod, str(fp), idx+1, msg, hint))
                if depth != 0:
                    out.append(Finding("ERROR", "CS030", mod, str(fp), len(lines), f"Unbalanced Lua blocks (net depth {depth}).", "Check for missing or extra 'end'."))
    seen_roots = set()
    for root, dirs, files in os.walk(mods_dir):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        rp = Path(root)
        try:
            rel_parts = rp.relative_to(mods_dir).parts
            mod = rel_parts[0] if rel_parts else mods_dir.name
            mod_root = mods_dir / mod if rel_parts else mods_dir
        except Exception:
            mod, mod_root = mods_dir.name, mods_dir
        if mod_root in seen_roots or (active_only and active_names and mod.lower() not in active_names):
            continue
        seen_roots.add(mod_root)
        omw_files = list(mod_root.rglob("*.omwscripts"))
        lua_files = [p for p in mod_root.rglob("*.lua") if not any(part.lower() in SKIP_DIRS for part in p.parts)]
        if omw_files and lua_files:
            bound = set()
            for omw in omw_files:
                for ol in omw.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                    if ":" in ol and not ol.strip().startswith("#"):
                        bound.add(ol.split(":", 1)[1].strip().replace("\\", "/").lower())
            all_lua_txt = ""
            for lf in lua_files:
                all_lua_txt += "\n" + lf.read_text(encoding="utf-8-sig", errors="replace")
            req_mods = {m.replace(".", "/").lower() + ".lua" for m in re.findall(r'\brequire\s*\(\s*["\']([A-Za-z0-9_./-]+)["\']\s*\)', all_lua_txt)}
            for lf in lua_files:
                rel_posix = lf.relative_to(mod_root).as_posix().lower()
                if rel_posix not in bound and not any(rel_posix.endswith(rm) for rm in req_mods):
                    out.append(Finding("INFO", "CS080", mod, str(lf), 1, f"Orphaned Lua file '{lf.name}' is not listed in .omwscripts or require().", "Bind it in .omwscripts, require() it, or remove unused script."))
        l10n_keys = {}
        for yf in mod_root.rglob("en.yaml"):
            dom = yf.parent.name.lower()
            ks = set()
            for yl in yf.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                km = re.match(r'^([A-Za-z0-9_.-]+)\s*:', yl.strip())
                if km:
                    ks.add(km.group(1))
            l10n_keys[dom] = ks
        if l10n_keys:
            for lf in lua_files:
                ltxt = lf.read_text(encoding="utf-8-sig", errors="replace")
                dm = re.search(r'core\.l10n\s*\(\s*["\']([A-Za-z0-9_.-]+)["\']\s*\)', ltxt)
                if dm and dm.group(1).lower() in l10n_keys:
                    valid_k = l10n_keys[dm.group(1).lower()]
                    for idx_l, raw_l in enumerate(ltxt.splitlines(), 1):
                        for km in re.findall(r'(?<!\.)\b(?:L|l10n)\s*\(\s*["\']([A-Za-z0-9_.-]+)["\']', raw_l):
                            if km not in valid_k:
                                out.append(Finding("WARN", "CS081", mod, str(lf), idx_l, f"Localization key '{km}' missing from l10n/{dm.group(1)}/en.yaml.", f"Add '{km}: ...' to l10n/{dm.group(1)}/en.yaml."))
    return out
def auto_fix_line(rule_id: str, line: str) -> Optional[str]:
    if rule_id == "CS003": return line.replace("Weapon.TYPE.ShortBlade", "Weapon.TYPE.ShortBladeOneHand")
    if rule_id == "CS001" and "pcall" not in line:
        ind = line[:len(line) - len(line.lstrip())]
        m = re.match(r"^(local\s+)?([A-Za-z0-9_.,\s]+?)\s*=\s*nearby\.castRenderingRay\s*\((.*)\)\s*$", line.strip())
        if m: return f"{ind}{m.group(1) or ''}_ok, {m.group(2).strip()} = pcall(nearby.castRenderingRay, {m.group(3).strip()})"
    if rule_id == "CS074" and "=" in line:
        k, v = [p.strip() for p in line.split("=", 1)]
        kl = k.lower()
        ranges = {"visible": (0, 1, 1), "mini": (0, 1, 0), "showeventtoast": (0, 1, 1), "theme": (0, 4, 0), "corner": (0, 3, 0)}
        defs = {"keytoggle": "0x76", "keytheme": "0x77", "keycorner": "0x78", "keymini": "0x79", "keyrecord": "0x7A", "bindkey": "0x0"}
        if kl in ranges:
            lo, hi, dflt = ranges[kl]
            val = max(lo, min(hi, int(v))) if re.fullmatch(r"-?\d+", v) else dflt
            return f"{k}={val}"
        if kl in defs: return f"{k}={defs[kl]}"
        if kl in ("widgetmax", "widgetmax2"): return f"{k}=0"
    if rule_id == "CS040":
        m = re.search(r"\b([Oo][Nn][A-Za-z0-9_]+)(\s*=)", line)
        if m and m.group(1).lower() in HANDLER_FIXES:
            return line[:m.start(1)] + HANDLER_FIXES[m.group(1).lower()] + line[m.end(1):]
    return None

def fix_master_order(cfg_path: Path, plugin: str, master: str) -> bool:
    if not cfg_path.is_file(): return False
    lines = cfg_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    pi = next((i for i, l in enumerate(lines) if l.strip().lower() == f"content={plugin.lower()}"), -1)
    mi = next((i for i, l in enumerate(lines) if l.strip().lower() == f"content={master.lower()}"), -1)
    if pi == -1: return False
    if mi > pi: lines.insert(pi, lines.pop(mi))
    elif mi == -1: lines.insert(pi, f"content={master}")
    else: return False
    cfg_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n"); return True

def format_report(items: List[Finding], fmt: str = "md") -> str:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    if fmt == "md":
        return f"# {APP_NAME} v{APP_VERSION} Report ({ts})\n**Total:** {len(items)}\n\n" + "\n".join(f"- **[{f.severity}] `{f.rule_id}`** `{f.mod_name}` `{Path(f.file_path).name}:{f.line_num}` â€” {f.message}" for f in items) + "\n"
    return f"=== {APP_NAME} v{APP_VERSION} Report ({ts}) | Total: {len(items)} ===\n\n" + "\n".join(f"[{f.severity}] {f.rule_id} | {f.mod_name} | {Path(f.file_path).name}:{f.line_num} -> {f.message}" for f in items) + "\n"

def find_binaries(mods_dir: str, cfg_file: str) -> dict:
    roots = [Path(r"C:\Morrowind Remastered"), Path(r"C:\OpenMW"), Path(r"C:\Program Files\OpenMW")]
    for s in (mods_dir, cfg_file):
        if s: roots.extend(list(Path(s).parents)[:3])
    res = {"openmw": "", "launcher": ""}
    for r in roots:
        if not r or not r.is_dir(): continue
        for exe, k in (("openmw.exe", "openmw"), ("openmw-launcher.exe", "launcher")):
            if not res[k] and (r / exe).is_file(): res[k] = str(r / exe)
    return res

def run_extra_tool(mode: str, mods_dir: Path, cfg_file: Optional[Path], api_key: str = "") -> List[Finding]:
    out = []
    dirs = [d for _, d in parse_cfg(cfg_file)[0] if d.is_dir()]
    if mode == "log":
        cands = [p for p in [cfg_file.parent / "openmw.log", Path.home() / "Documents/My Games/OpenMW/openmw.log", Path.home() / "OneDrive/Documents/My Games/OpenMW/openmw.log"] if p.is_file()]
        if not cands: return out
        logp = max(cands, key=lambda p: p.stat().st_mtime)
        for i, raw in enumerate(logp.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not re.search(r'(Lua error|Failed to load|Error:|Exception|\[E\])', raw, re.I): continue
            fp, ln, mod = str(logp), i, "openmw.log"
            m = re.search(r'([A-Za-z0-9_./\\-]+\.lua):(\d+)', raw)
            if m:
                rel, ln = m.group(1).replace("\\", "/").lstrip("/"), int(m.group(2))
                for d in reversed(dirs):
                    if (d / rel).is_file(): fp, mod = str(d / rel), d.name; break
            else:
                m2 = re.search(r'([A-Za-z0-9_./\\-]+\.(?:omwscripts|yaml|esp|esm|omwaddon))', raw, re.I)
                if m2:
                    fn = Path(m2.group(1)).name.lower()
                    for d in reversed(dirs):
                        hit = next((p for p in d.rglob("*") if p.is_file() and p.name.lower() == fn), None)
                        if hit: fp, ln, mod = str(hit), 1, d.name; break
            out.append(Finding("ERROR", "LOG01", mod, fp, ln, raw.strip()[:220], "Double-click to jump directly to the offending mod file."))
    elif mode == "vfs":
        owners = {}
        for d in dirs:
            for r, _, files in os.walk(d):
                for fn in files:
                    if Path(fn).suffix.lower() not in {".lua", ".omwscripts", ".yaml", ".esp", ".omwaddon"}: continue
                    fp = Path(r) / fn; rel = fp.relative_to(d).as_posix().lower()
                    if rel in owners: out.append(Finding("INFO", "VFS01", f"{d.name} > {owners[rel]}", str(fp), 1, f"Overrides '{rel}' from {owners[rel]}", str(fp)))
                    owners[rel] = d.name
    elif mode == "saves":
        sdir = Path.home() / "Documents/My Games/OpenMW/saves"
        act = {v.lower() for _, v in parse_cfg(cfg_file)[1]}
        for sp in sorted(sdir.rglob("*.omwsave"), key=lambda p: p.stat().st_mtime, reverse=True)[:25] if sdir.is_dir() else []:
            deps = list(dict.fromkeys(m.group(1).decode("utf-8", "ignore") for m in re.finditer(rb'([A-Za-z0-9 _().\-\[\]]+\.(?:esm|esp|omwaddon|omwgame))\x00', sp.read_bytes()[:131072], re.I)))
            miss = [x for x in deps if act and x.lower() not in act]
            out.append(Finding("WARN" if miss else "INFO", "SAVE01" if miss else "SAVE00", sp.parent.name, str(sp), 1, f"{sp.name}: missing {', '.join(miss)}" if miss else f"{sp.name}: all {len(deps)} plugins active", "Verify plugins in openmw.cfg."))
    elif mode == "stats":
        for d in dirs:
            files = [Path(r)/fn for r, _, fs in os.walk(d) for fn in fs]
            mb = sum(f.stat().st_size for f in files if f.is_file()) / (1024*1024)
            out.append(Finding("INFO", "STAT", d.name, str(d), 1, f"{mb:.1f} MB ({len(files)} files)", str(d)))
    elif mode == "updates":
        if not api_key.strip(): return [Finding("WARN", "UPD00", "Nexus API", str(mods_dir), 1, "No Nexus API key set.", "Click Set Nexus API Key.")]
        for meta in mods_dir.glob("*/meta.ini"):
            cp = configparser.ConfigParser(interpolation=None); cp.read(meta, encoding="utf-8-sig")
            mid, ver = cp.get("General", "modid", fallback="").strip(), cp.get("General", "version", fallback="").strip()
            if not mid or mid == "0" or not ver: continue
            try:
                req = urllib.request.Request(f"https://nexusmods.com{mid}.json", headers={"apikey": api_key.strip(), "User-Agent": "ChitScript"})
                latest = str(json.loads(urllib.request.urlopen(req, timeout=8).read().decode()).get("version", "")).strip()
                if tuple(int(x) for x in re.findall(r"\d+", latest)) > tuple(int(x) for x in re.findall(r"\d+", ver)):
                    out.append(Finding("WARN", "UPD01", meta.parent.name, str(meta), 1, f"Update: v{ver} -> v{latest} (https://nexusmods.com{mid}?tab=files)", "Download & click Install Mod Archive."))
            except Exception: pass
    return out

def install_archive(arc: Path, mods_dir: Path, mod_name: Optional[str] = None) -> str:
    stage = mods_dir / f"_stage_{arc.stem}"
    shutil.rmtree(stage, ignore_errors=True); stage.mkdir(parents=True, exist_ok=True)
    if arc.suffix.lower() == ".zip":
        with zipfile.ZipFile(arc, "r") as z: z.extractall(stage)
    else:
        sz = next((p for p in (Path(r"C:\Program Files\7-Zip\7z.exe"), Path(r"C:\Program Files (x86)\7-Zip\7z.exe")) if p.is_file()), None)
        if not sz: shutil.rmtree(stage, ignore_errors=True); return "7-Zip not found for .7z/.rar"
        subprocess.run([str(sz), "x", str(arc), f"-o{stage}", "-y"], check=True, stdout=subprocess.DEVNULL)
    root = next(iter(stage.iterdir())) if len(list(stage.iterdir())) == 1 and next(iter(stage.iterdir())).is_dir() else stage
    if (root / "Data Files").is_dir(): root = root / "Data Files"
    dest = mods_dir / (mod_name.strip() if mod_name else re.sub(r"-\d+-[\d-]+.*$", "", arc.stem).strip() or arc.stem)
    shutil.copytree(root, dest, dirs_exist_ok=True); shutil.rmtree(stage, ignore_errors=True)
    return f"Installed {arc.name} -> {dest.name}"

def _backup_cfg(cfg: Path):
    bak = cfg.with_name(cfg.name + ".autofix.bak")
    if cfg.is_file() and not bak.exists():
        bak.write_bytes(cfg.read_bytes())

def fix_cfg_finding(f: Finding, cfg_override: str = "") -> Optional[str]:
    cfg = Path(cfg_override) if (f.rule_id == "CS050" and cfg_override) else Path(f.file_path)
    if not cfg.is_file(): return None
    lines = cfg.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    if f.rule_id == "CS060":
        m = re.search(r"'([^']+)' requires master '([^']+)'", f.message)
        if m and fix_master_order(cfg, m.group(1), m.group(2)):
            return f"Reordered '{m.group(2)}' above '{m.group(1)}'"
        return None
    if f.rule_id == "CS050":
        fn = Path(f.file_path).name
        if fn.lower() == "builtin.omwscripts": return None
        if any(l.strip().lower() == f"content={fn.lower()}" for l in lines): return None
        _backup_cfg(cfg)
        lines.append(f"content={fn}")
        cfg.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return f"Registered content={fn}"
    li = f.line_num - 1
    if not (0 <= li < len(lines)): return None
    raw = lines[li].strip()
    if f.rule_id == "CS020" and raw.lower().startswith("data="):
        if "&&" in lines[li]:
            cand = lines[li].replace("&&", "&")
            d_str = cand.split("=", 1)[1].strip().strip('"').strip("'")
            if Path(d_str).is_dir():
                _backup_cfg(cfg)
                lines[li] = cand
                cfg.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
                return "Fixed '&&' typo in data= path"
        _backup_cfg(cfg)
        lines.pop(li)
        cfg.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return "Removed missing data= path"
    if f.rule_id in ("CS021", "CS022", "CS023"):
        _backup_cfg(cfg)
        lines.pop(li)
        cfg.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return f"Removed invalid entry ({f.rule_id})"
    return None

def batch_auto_fix(findings: List[Finding], auto_fn, master_fn) -> int:
    by_file, cfg_line_fixes, masters, cnt = {}, [], [], 0
    bom_files = set()
    for f in findings:
        if f.rule_id in ("CS010", "CS011", "CS014"): bom_files.add(Path(f.file_path))
        elif f.rule_id == "CS060": masters.append(f)
        elif f.rule_id in ("CS020", "CS021", "CS022", "CS023"): cfg_line_fixes.append(f)
        elif f.rule_id in ("CS001", "CS003", "CS040", "CS074"): by_file.setdefault(Path(f.file_path), []).append(f)
    for bf in bom_files:
        if strip_bom(bf): cnt += 1
    for fp, items in by_file.items():
        if not fp.is_file(): continue
        lines = fp.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        changed = False
        for f in sorted(items, key=lambda x: x.line_num, reverse=True):
            if 0 <= f.line_num - 1 < len(lines):
                p = auto_fn(f.rule_id, lines[f.line_num - 1])
                if p and p != lines[f.line_num - 1]: lines[f.line_num - 1] = p; changed = True; cnt += 1
        if changed: fp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for f in sorted(cfg_line_fixes, key=lambda x: x.line_num, reverse=True):
        if fix_cfg_finding(f): cnt += 1
    for f in masters:
        m = re.search(r"'([^']+)' requires master '([^']+)'", f.message)
        if m and master_fn(Path(f.file_path), m.group(1), m.group(2)): cnt += 1
    by_guard, l10n_stubs = {}, {}
    for f in findings:
        if f.rule_id in ("CS070", "CS072"):
            by_guard.setdefault(Path(f.file_path), []).append(f)
        elif f.rule_id == "CS081":
            km = re.search(r"Localization key '([^']+)' missing from (l10n/[^\s]+/en\.yaml)", f.message)
            if km:
                fp_obj = Path(f.file_path)
                for anc in fp_obj.parents:
                    cand_y = anc / km.group(2)
                    if cand_y.is_file():
                        l10n_stubs.setdefault(cand_y, set()).add(km.group(1))
                        break
    for fp, items in by_guard.items():
        if not fp.is_file(): continue
        lines = fp.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        changed = False
        by_line = {}
        for f in items:
            by_line.setdefault(f.line_num, []).append(f)
        for lnum in sorted(by_line.keys(), reverse=True):
            li = lnum - 1
            if not (0 <= li < len(lines)): continue
            raw = lines[li]
            stripped = raw.strip()
            if stripped.startswith("I.OpenMWNative.") and "if I.OpenMWNative" not in stripped:
                ind = raw[:len(raw) - len(raw.lstrip())]
                req_vs = [int(m.group(1)) for f in by_line[lnum] if (m := re.search(r"SDK v(\d+)\+", f.message))]
                cond = f"I.OpenMWNative and (I.OpenMWNative.version or 0) >= {max(req_vs)}" if req_vs else "I.OpenMWNative"
                lines[li] = f"{ind}if {cond} then {stripped} end"
                changed = True
                cnt += 1
        if changed:
            fp.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for ypath, keys in l10n_stubs.items():
        ytxt = ypath.read_text(encoding="utf-8-sig", errors="replace").rstrip() + "\n"
        added = False
        for k in sorted(keys):
            if f"{k}:" not in ytxt:
                ytxt += f'{k}: "{k}"\n'
                added = True
                cnt += 1
        if added:
            ypath.write_text(ytxt, encoding="utf-8", newline="\n")
    return cnt

def auto_check_and_patch(target_dir: Path, cfg_file: Optional[Path] = None, active_only: bool = False) -> dict:
    before = scan_all(target_dir, cfg_file, active_only)
    before_err = sum(1 for f in before if f.severity == "ERROR")
    snapshots = {}
    for f in before:
        p = Path(f.file_path)
        if p.is_file() and p not in snapshots:
            snapshots[p] = p.read_bytes()
        for anc in p.parents:
            for yf in anc.glob("l10n/*/en.yaml"):
                if yf.is_file() and yf not in snapshots:
                    snapshots[yf] = yf.read_bytes()
            if anc == target_dir:
                break
    patched = batch_auto_fix(before, auto_fix_line, fix_master_order)
    after = scan_all(target_dir, cfg_file, active_only) if patched else before
    after_err = sum(1 for f in after if f.severity == "ERROR")
    rolled_back = False
    if patched and after_err > before_err:
        for p, raw_bytes in snapshots.items():
            p.write_bytes(raw_bytes)
        after = before
        patched = 0
        rolled_back = True
    return {"patched": patched, "before": before, "after": after, "rolled_back": rolled_back}

import difflib

HISTORY_FILE = BASE_DIR / "scan_history.json"

RULE_DOCS = {
    "CS001": ("Unguarded nearby.castRenderingRay() outside input handlers.", "OpenMW 0.49+ restricts rendering raycasts to input contexts and throws a Lua error in update/onFrame."),
    "CS002": ("Deprecated I.UI.setHudVisibility(bool) signature.", "OpenMW 0.49+ replaced boolean HUD toggles with mode-based visibility APIs."),
    "CS003": ("Legacy Weapon.TYPE.ShortBlade enum constant.", "OpenMW renamed ShortBlade to ShortBladeOneHand; the old key returns nil."),
    "CS004": ("nearby.castRay() executed inside onFrame.", "Physics raycasts every rendered frame cause severe frame-time spikes."),
    "CS005": ("Combat.addOnHitHandler usage detected.", "Confirm hit callbacks guard against nil attackers or non-actor targets."),
    "CS010": ("UTF-8 Byte Order Mark (BOM) in .lua script.", "Leading BOM bytes (EF BB BF) can break Lua chunk loaders."),
    "CS011": ("UTF-8 Byte Order Mark (BOM) in .omwscripts manifest.", "BOM bytes on line 1 corrupt the context prefix, causing OpenMW to skip the script."),
    "CS012": ("Malformed .omwscripts entry missing 'CONTEXT: path.lua'.", "OpenMW ignores malformed manifest lines and disables the script."),
    "CS013": ("Script path listed in .omwscripts does not exist in VFS.", "Missing Lua files log startup errors and prevent the mod from initializing."),
    "CS014": ("UTF-8 Byte Order Mark (BOM) in YAML localization file.", "YAML parsers reject leading BOM characters, breaking localized strings."),
    "CS020": ("Dead or typoed data= directory path in openmw.cfg.", "Non-existent data folders cause missing meshes, textures, plugins, and scripts."),
    "CS021": ("Duplicate content= plugin entry in openmw.cfg.", "Duplicate content lines clutter load order resolution."),
    "CS022": ("Active content= plugin not found in any data= folder.", "OpenMW refuses to start or drops missing plugins when an active file is absent."),
    "CS023": ("Missing fallback-archive= BSA file in openmw.cfg.", "Missing BSAs cause yellow exclamation-mark missing meshes and textures."),
    "CS030": ("Unbalanced Lua block keywords (if/for/while/function vs end).", "Syntax errors prevent OpenMW from compiling the Lua file."),
    "CS040": ("Incorrect casing on OpenMW engine event/interface handler.", "OpenMW callbacks are case-sensitive; wrong casing means the handler never fires."),
    "CS044": ("Blocked os.execute() or io.popen() call in OpenMW Lua.", "OpenMW sandboxes Lua and throws an immediate runtime error on shell calls."),
    "CS045": ("Blocked os.remove/rename/exit or io.open/lines call.", "Direct filesystem/process APIs are stripped from OpenMW's Lua VM."),
    "CS050": ("Unregistered .omwscripts or plugin in active data= folder.", "OpenMW only loads files explicitly listed via content= in openmw.cfg."),
    "CS051": ("Empty data= folder in openmw.cfg.", "Empty data entries slow VFS indexing and indicate leftover mod folders."),
    "CS060": ("Plugin loaded above one of its required masters.", "OpenMW requires all masters to appear earlier in content= order."),
    "CS070": ("Unguarded I.OpenMWNative access without presence check.", "Mods crash on vanilla OpenMW unless guarded with 'if I.OpenMWNative then'."),
    "CS071": ("Unknown I.OpenMWNative method name.", "Calling an undefined bridge symbol raises an attempt-to-call-nil error."),
    "CS072": ("Deprecated or mismatched OpenMW_NativeLoader SDK pattern.", "Keeps Lua scripts aligned with OpenMW_NativeLoader v1.25.0+ contracts."),
    "CS073": ("Unversioned OpenMWNative_PluginEvent or SendCommand bus usage.", "SDK v5+ event bus requires OpenMW_NativeLoader v1.27.0+."),
    "CS074": ("Invalid key, hotkey, or range in OpenMW_Plugins/overlay_config.ini.", "Out-of-range values or malformed hex virtual keys break OpenMW_Overlay.dll HUD settings."),
    "CS080": ("Orphaned .lua script file not bound in .omwscripts or require().", "Unused scripts bloat release archives and confuse mod maintainers."),
    "CS081": ("Localization key referenced in Lua is missing from l10n/<Domain>/en.yaml.", "Missing keys render raw identifier names instead of translated text in-game."),
    "CS900": ("Custom project rule match from custom_rules.json.", "User-defined audit rule triggered for modlist-specific standards."),
    "CS901": ("Custom regex rule warning from custom_rules.json.", "User-defined pattern rule flagged a potential compatibility issue."),
}

def get_rule_explanation(rule_id: str) -> tuple:
    return RULE_DOCS.get(rule_id, ("Static audit rule violation detected.", "Resolving this prevents runtime warnings or load-order conflicts in OpenMW."))

def create_timestamped_backup(target: Path) -> Optional[Path]:
    if not target.is_file(): return None
    bak = target.with_name(f"{target.name}.{datetime.now().strftime('%Y%m%d_%H%M%S')}.bak")
    shutil.copy2(target, bak)
    return bak
def preview_finding_fix(f: Finding, cfg_override: str = "") -> Optional[dict]:
    prob, why = get_rule_explanation(f.rule_id)
    if f.rule_id in ("CS010", "CS011", "CS014"):
        p = Path(f.file_path)
        if not p.is_file() or not has_bom(p): return None
        diff = f"--- {p.name} (UTF-8 BOM)\n+++ {p.name} (UTF-8 No BOM)\n@@ -1 +1 @@\n-<EF BB BF> UTF-8 BOM\n+Clean UTF-8 No BOM\n"
        return {"target": p, "mode": "bom", "problem": prob, "why": why, "diff": diff, "new_text": None}
    if f.rule_id in ("CS001", "CS003", "CS040", "CS074"):
        p = Path(f.file_path)
        if not p.is_file(): return None
        old_txt = p.read_text(encoding="utf-8-sig", errors="replace")
        lines, li = old_txt.splitlines(), f.line_num - 1
        if not (0 <= li < len(lines)): return None
        fixed_ln = auto_fix_line(f.rule_id, lines[li])
        if not fixed_ln or fixed_ln == lines[li]: return None
        new_lines = list(lines); new_lines[li] = fixed_ln
        new_txt = "\n".join(new_lines) + "\n"
        diff = "".join(difflib.unified_diff(old_txt.splitlines(True), new_txt.splitlines(True), fromfile=f"a/{p.name}", tofile=f"b/{p.name}", n=2))
        return {"target": p, "mode": "text", "problem": prob, "why": why, "diff": diff, "new_text": new_txt}
    if f.rule_id in ("CS020", "CS021", "CS022", "CS023", "CS050", "CS060"):
        cfg = Path(cfg_override) if (f.rule_id == "CS050" and cfg_override) else Path(f.file_path)
        if not cfg.is_file(): return None
        old_txt = cfg.read_text(encoding="utf-8-sig", errors="replace")
        lines = old_txt.splitlines()
        if f.rule_id == "CS060":
            m = re.search(r"'([^']+)' requires master '([^']+)'", f.message)
            if not m: return None
            pi = next((i for i, l in enumerate(lines) if l.strip().lower() == f"content={m.group(1).lower()}"), -1)
            mi = next((i for i, l in enumerate(lines) if l.strip().lower() == f"content={m.group(2).lower()}"), -1)
            if pi == -1: return None
            if mi > pi: lines.insert(pi, lines.pop(mi))
            elif mi == -1: lines.insert(pi, f"content={m.group(2)}")
            else: return None
        elif f.rule_id == "CS050":
            fn = Path(f.file_path).name
            if fn.lower() == "builtin.omwscripts" or any(l.strip().lower() == f"content={fn.lower()}" for l in lines): return None
            lines.append(f"content={fn}")
        else:
            li = f.line_num - 1
            if not (0 <= li < len(lines)): return None
            if f.rule_id == "CS020" and "&&" in lines[li] and Path(lines[li].replace("&&", "&").split("=", 1)[1].strip().strip('"').strip("'")).is_dir():
                lines[li] = lines[li].replace("&&", "&")
            else: lines.pop(li)
        new_txt = "\n".join(lines) + "\n"
        diff = "".join(difflib.unified_diff(old_txt.splitlines(True), new_txt.splitlines(True), fromfile=f"a/{cfg.name}", tofile=f"b/{cfg.name}", n=2))
        return {"target": cfg, "mode": "text", "problem": prob, "why": why, "diff": diff, "new_text": new_txt}
    return None

def apply_previewed_fix(plan: dict) -> str:
    target: Path = plan["target"]
    bak = create_timestamped_backup(target)
    if plan["mode"] == "bom": strip_bom(target)
    else: target.write_text(plan["new_text"], encoding="utf-8", newline="\n")
    return f"Applied fix to {target.name} (backup: {bak.name if bak else 'none'})"
HEALTH_CATEGORIES = {
    "Lua Scripts": {"CS001", "CS002", "CS003", "CS004", "CS005", "CS030", "CS040", "CS044", "CS045"},
    "Load Order": {"CS021", "CS050", "CS060"},
    "File Paths": {"CS012", "CS013", "CS020", "CS023", "CS051"},
    "Dependencies": {"CS022", "CS060"},
    "Encoding / NativeLoader": {"CS010", "CS011", "CS014", "CS070", "CS071", "CS072", "CS073", "CS074"},
}

def compute_health_score(items: List[Finding], profile: str = "default") -> dict:
    weights = {"ERROR": 8, "WARN": 3, "INFO": 0}
    def _cat_score(rids):
        by_r = {}
        for f in items:
            if f.rule_id in rids: by_r[f.rule_id] = min(24, by_r.get(f.rule_id, 0) + weights.get(f.severity, 0))
        return max(0, 100 - sum(by_r.values()))
    cats = {c: _cat_score(rids) for c, rids in HEALTH_CATEGORIES.items()}
    overall = round(sum(cats.values()) / len(cats)) if cats else 100
    counts = {s: sum(1 for f in items if f.severity == s) for s in ("ERROR", "WARN", "INFO")}
    return {"timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "app_version": APP_VERSION, "profile": profile, "overall": overall, "categories": cats, "counts": counts, "total_findings": len(items)}

def record_and_compare_history(score_data: dict) -> Optional[dict]:
    hist = json.loads(HISTORY_FILE.read_text(encoding="utf-8")) if HISTORY_FILE.is_file() else []
    prev = next((h for h in reversed(hist) if h.get("profile") == score_data.get("profile")), None)
    hist.append(score_data)
    HISTORY_FILE.write_text(json.dumps(hist[-50:], indent=2), encoding="utf-8")
    if not prev: return None
    cd = {k: score_data["categories"][k] - prev.get("categories", {}).get(k, 100) for k in score_data["categories"]}
    return {"prev_timestamp": prev.get("timestamp", ""), "prev_overall": prev.get("overall", 100), "overall_delta": score_data["overall"] - prev.get("overall", 100), "category_deltas": cd}

def format_health_report(score_data: dict, items: List[Finding], delta: Optional[dict] = None, fmt: str = "md") -> str:
    if fmt == "json": return json.dumps({"health": score_data, "comparison": delta, "findings": [f.__dict__ for f in items]}, indent=2)
    d_str = f" ({delta['overall_delta']:+d} vs {delta['prev_timestamp']})" if delta else " (first scan)"
    lines = [f"# {APP_NAME} v{APP_VERSION} Modlist Health Report", f"- **Generated:** {score_data['timestamp']}", f"- **Profile:** `{score_data['profile']}`", f"- **Overall Health Score:** **{score_data['overall']}/100**{d_str}", f"- **Summary:** {score_data['counts']['ERROR']} Errors, {score_data['counts']['WARN']} Warnings, {score_data['counts']['INFO']} Info", "", "## Category Breakdown"]
    for c, v in score_data["categories"].items():
        cd = f" ({delta['category_deltas'][c]:+d})" if delta and c in delta["category_deltas"] else ""
        lines.append(f"- **{c}:** {v}/100{cd}")
    lines.extend(["", format_report(items, "md")])
    return "\n".join(lines)


def verify_native_deployment(roots: Optional[List[Path]] = None) -> List[Finding]:
    out = []
    cand = roots or [Path(r"C:\OpenMW 0.51.0"), Path(r"C:\Morrowind Remastered\mods\OpenMW\OpenMW")]
    checked = 0
    for r in cand:
        if not r.is_dir(): continue
        checked += 1
        req = [r / "version.dll", r / "OpenMW_NativeMonitor.exe", r / "OpenMW_Plugins" / "OpenMW_LuaBridge.dll", r / "OpenMW_Plugins" / "OpenMW_Overlay.dll", r / "OpenMW_Plugins" / "OpenMW_PhysicsEngine.dll", r / "OpenMW_Plugins" / "OpenMW_MemoryLab.dll"]
        for f in req:
            if not f.is_file():
                out.append(Finding("ERROR", "NAT05", "NativeLoader", str(f), 1, f"Missing deployed NativeLoader binary: {f.name}", "Run .\\build.ps1 -Deploy in OpenMW_NativeLoader."))
        ini = r / "OpenMW_Plugins" / "overlay_config.ini"
        if ini.is_file(): out.extend(audit_overlay_ini(ini, "NativeLoader"))
    repo_bridge = Path(__file__).resolve().parent.parent / "OpenMW_NativeLoader" / "lua_mod" / "OpenMW_NativeBridge"
    if repo_bridge.is_dir():
        checked += 1
        out.extend(scan_all(repo_bridge, None, False))
    if checked == 0:
        out.append(Finding("INFO", "NAT00", "NativeLoader", ".", 1, "No local OpenMW_NativeLoader deployment roots found to self-check.", "Pass --root <OpenMW_Dir> to verify a custom install path."))
    return out

def run_cli_audit(argv: List[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="ChitScript --cli", description="Headless OpenMW static auditor & health scorer")
    ap.add_argument("--cli", action="store_true", help="Run in headless CLI / CI mode")
    ap.add_argument("target", nargs="?", default=".", help="Mods folder or single mod directory to audit")
    ap.add_argument("--cfg", default="", help="Optional path to openmw.cfg")
    ap.add_argument("--active-only", action="store_true", help="Audit only active mods listed in --cfg")
    ap.add_argument("--json", action="store_true", help="Output JSON health & findings report")
    ap.add_argument("--md", action="store_true", help="Output Markdown health & findings report")
    ap.add_argument("--out", default="", help="Write report to file path")
    ap.add_argument("--auto-fix", action="store_true", help="Apply safe auto-fixes with timestamped .bak backups before scoring")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit with code 1 if any WARN findings remain")
    ap.add_argument("--self-check", action="store_true", help="Audit local OpenMW_NativeLoader deployments and lua_mod/OpenMW_NativeBridge")
    ap.add_argument("--root", action="append", default=[], help="OpenMW install root for --self-check")
    ap.add_argument("--telemetry", default="", help="Analyze an overlay_telemetry.csv frame-time log in headless CLI mode")
    args = ap.parse_args(argv)

    if args.telemetry.strip():
        tp = Path(args.telemetry).resolve()
        if not tp.is_file():
            print(f"[ChitScript] Error: telemetry CSV not found: {tp}", file=sys.stderr)
            return 2
        items = analyze_overlay_telemetry(tp)
        sc = compute_health_score(items, tp.stem)
        if args.json or args.md:
            rep = format_health_report(sc, items, None, "json" if args.json else "md")
            if args.out: Path(args.out).write_text(rep, encoding="utf-8", newline="\n")
            print(rep)
        else:
            print(f"{APP_NAME} v{APP_VERSION} Telemetry | Health: {sc['overall']}/100 | Warns: {sc['counts']['WARN']} | Info: {sc['counts']['INFO']}")
            for f in items: print(f"  [{f.severity}] {f.rule_id} {tp.name}: {f.message}")
        return 1 if (args.fail_on_warn and any(f.severity in ("ERROR", "WARN") for f in items)) else 0

    if args.self_check:
        items = verify_native_deployment([Path(r) for r in args.root] if args.root else None)
        sc = compute_health_score(items, "self-check")
        print(f"{APP_NAME} v{APP_VERSION} Self-Check | Health: {sc['overall']}/100 | Errors: {sc['counts']['ERROR']} | Warns: {sc['counts']['WARN']} | Info: {sc['counts']['INFO']}")
        for f in items: print(f"  [{f.severity}] {f.rule_id} {Path(f.file_path).name}: {f.message}")
        return 1 if any(f.severity in ("ERROR", "WARN") for f in items) else 0
    tdir = Path(args.target).resolve()
    if not tdir.is_dir():
        print(f"[ChitScript] Error: target directory not found: {tdir}", file=sys.stderr)
        return 2
    cfg_p = Path(args.cfg).resolve() if args.cfg.strip() else None
    if cfg_p and not cfg_p.is_file():
        print(f"[ChitScript] Error: openmw.cfg not found: {cfg_p}", file=sys.stderr)
        return 2

    items = scan_all(tdir, cfg_p, args.active_only)
    fixed_cnt = 0
    if args.auto_fix:
        res_heal = auto_check_and_patch(tdir, cfg_p, args.active_only)
        fixed_cnt = res_heal["patched"]
        items = res_heal["after"]

    prof = cfg_p.parent.name if cfg_p else tdir.name
    sc = compute_health_score(items, prof)
    dl = record_and_compare_history(sc)
    fmt = "json" if args.json else "md"
    rep = format_health_report(sc, items, dl, fmt)
    if args.out:
        Path(args.out).write_text(rep, encoding="utf-8", newline="\n")
    if args.json or args.md:
        print(rep)
    else:
        d_str = f" ({dl['overall_delta']:+d} vs prev)" if dl else ""
        fix_str = f" | Auto-fixed: {fixed_cnt}" if args.auto_fix else ""
        print(f"ChitScript v{APP_VERSION} CLI | Health: {sc['overall']}/100{d_str} | Errors: {sc['counts']['ERROR']} | Warns: {sc['counts']['WARN']} | Info: {sc['counts']['INFO']}{fix_str}")
        for f in items:
            if f.severity in ("ERROR", "WARN"):
                print(f"  [{f.severity}] {f.rule_id} {f.mod_name} {Path(f.file_path).name}:{f.line_num} -> {f.message}")
    if sc["counts"]["ERROR"] > 0 or (args.fail_on_warn and sc["counts"]["WARN"] > 0):
        return 1
    return 0

def list_timestamped_backups(mods_dir: Path, cfg_file: Optional[Path] = None) -> List[Path]:
    rx = re.compile(r"\.\d{8}_\d{6}\.bak$", re.I)
    found = {}
    if cfg_file and cfg_file.parent.is_dir():
        for p in cfg_file.parent.glob("*.bak"):
            if rx.search(p.name): found[str(p)] = p
    if mods_dir.is_dir():
        for r, dirs, files in os.walk(mods_dir):
            dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
            for fn in files:
                if rx.search(fn):
                    fp = Path(r) / fn
                    found[str(fp)] = fp
    return sorted(found.values(), key=lambda p: p.stat().st_mtime, reverse=True)

def restore_backup(bak_path: Path) -> Optional[str]:
    if not bak_path.is_file(): return None
    orig_name = re.sub(r"\.\d{8}_\d{6}\.bak$", "", bak_path.name, flags=re.I)
    if orig_name == bak_path.name: return None
    target = bak_path.with_name(orig_name)
    if target.is_file():
        shutil.copy2(target, target.with_name(f"{target.name}.pre_restore.bak"))
    shutil.copy2(bak_path, target)
    return f"Restored {target.name} from {bak_path.name}"

def summarize_vfs_conflicts(mods_dir: Path, cfg_file: Optional[Path]) -> dict:
    raw = run_extra_tool("vfs", mods_dir, cfg_file)
    pairs = {}
    for f in raw:
        pairs[f.mod_name] = pairs.get(f.mod_name, 0) + 1
    ranked = sorted(pairs.items(), key=lambda x: x[1], reverse=True)
    return {"total_overrides": len(raw), "pair_counts": ranked, "findings": raw}

def format_vfs_matrix(summary: dict, fmt: str = "csv") -> str:
    if fmt == "csv":
        lines = ["Winner_Over_Loser,Override_File"]
        for f in summary["findings"]:
            rel = f.message.replace("Overrides '", "").split("' from ")[0]
            lines.append(f'"{f.mod_name}","{rel}"')
        return "\n".join(lines) + "\n"
    lines = [
        f"# {APP_NAME} v{APP_VERSION} VFS Override & Conflict Matrix",
        f"**Total File Overrides:** {summary['total_overrides']}",
        "",
        "## Top Mod Override Pairs (Winner > Overridden)",
    ]
    for pair, cnt in summary["pair_counts"][:25]:
        lines.append(f"- **{pair}:** {cnt} file(s)")
    lines.extend(["", "## Detailed File Overrides"])
    for f in summary["findings"]:
        lines.append(f"- `{f.mod_name}`: {f.message}")
    return "\n".join(lines) + "\n"

def validate_custom_rules() -> tuple:
    p = ensure_custom_rules()
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list): return False, "custom_rules.json must be a JSON array of rule objects."
        for i, r in enumerate(data, 1):
            if not isinstance(r, dict) or not r.get("pattern"): return False, f"Rule #{i} missing 'pattern'."
            re.compile(r["pattern"])
        return True, f"Valid JSON ({len(data)} custom rule(s) compiled cleanly)."
    except Exception as ex:
        return False, f"Invalid custom_rules.json: {ex}"

def test_custom_rule(pattern: str, sample: str) -> tuple:
    try:
        rx = re.compile(pattern)
        hits = [f"Ln {i}: {ln.strip()}" for i, ln in enumerate(sample.splitlines(), 1) if rx.search(ln)]
        return True, hits
    except Exception as ex:
        return False, [f"Regex error: {ex}"]

def compare_profiles(cfg_a: Path, cfg_b: Path) -> dict:
    da, pa = parse_cfg(cfg_a)
    db, pb = parse_cfg(cfg_b)
    dirs_a, dirs_b = [d.name for _, d in da], [d.name for _, d in db]
    plugs_a, plugs_b = [p for _, p in pa], [p for _, p in pb]
    set_da, set_db = {x.lower(): x for x in dirs_a}, {x.lower(): x for x in dirs_b}
    set_pa, set_pb = {x.lower(): x for x in plugs_a}, {x.lower(): x for x in plugs_b}
    idx_a = {x.lower(): i for i, x in enumerate(plugs_a, 1)}
    moved = [f"{p} (#{idx_a[p.lower()]} -> #{i})" for i, p in enumerate(plugs_b, 1) if p.lower() in idx_a and idx_a[p.lower()] != i]
    return {
        "a": cfg_a.parent.name, "b": cfg_b.parent.name,
        "added_mods": [set_db[k] for k in set_db if k not in set_da],
        "removed_mods": [set_da[k] for k in set_da if k not in set_db],
        "added_plugins": [set_pb[k] for k in set_pb if k not in set_pa],
        "removed_plugins": [set_pa[k] for k in set_pa if k not in set_pb],
        "moved_plugins": moved,
    }

def format_profile_diff(d: dict) -> str:
    lines = [
        f"=== Profile Diff: {d['a']} -> {d['b']} ===",
        f"Mods: +{len(d['added_mods'])} / -{len(d['removed_mods'])} | Plugins: +{len(d['added_plugins'])} / -{len(d['removed_plugins'])} | Reordered: {len(d['moved_plugins'])}",
        "",
        "[+ Added Mods]",
        *(f"  + {x}" for x in (d["added_mods"] or ["(none)"])),
        "",
        "[- Removed Mods]",
        *(f"  - {x}" for x in (d["removed_mods"] or ["(none)"])),
        "",
        "[+ Added Plugins]",
        *(f"  + {x}" for x in (d["added_plugins"] or ["(none)"])),
        "",
        "[- Removed Plugins]",
        *(f"  - {x}" for x in (d["removed_plugins"] or ["(none)"])),
        "",
        "[~ Load Order Position Shifts]",
        *(f"  ~ {x}" for x in (d["moved_plugins"][:40] or ["(none)"])),
    ]
    return "\n".join(lines) + "\n"

def analyze_native_snapshot(snap_path: Path, mods_dir: Path) -> List[Finding]:
    out = []
    if not snap_path.is_file(): return out
    txt = snap_path.read_text(encoding="utf-8-sig", errors="replace")
    sp = str(snap_path)
    if "Status: WAITING" in txt:
        out.append(Finding("WARN", "NAT01", "NativeLoader", sp, 1, "Snapshot captured while openmw.exe was not running.", "Launch OpenMW and press [D] in OpenMW_NativeMonitor.exe."))
    m_ver = re.search(r"apiVersion=(\d+)", txt)
    if m_ver and int(m_ver.group(1)) < 5:
        out.append(Finding("WARN", "NAT02", "NativeLoader", sp, 1, f"Outdated NativeLoader SDK v{m_ver.group(1)} detected (SDK v5 recommended).", "Update version.dll & OpenMW_LuaBridge.dll to v1.27.0+."))
    for i, ln in enumerate(txt.splitlines(), 1):
        if re.search(r"\[ERR|Failed|rejected|apiVersion <", ln, re.I):
            out.append(Finding("ERROR", "NAT03", "NativeLoader", sp, i, ln.strip()[:200], "Check OpenMW_NativeLoader.log and plugin SDK version."))
    if "[Loaded Plugins]" in txt and ".dll" not in txt.split("[Loaded Plugins]", 1)[1].split("[Loader Log Tail]", 1)[0]:
        out.append(Finding("INFO", "NAT04", "NativeLoader", sp, 1, "No native .dll plugins found in OpenMW_Plugins\\.", "Place native plugins in OpenMW_Plugins\\ next to openmw.exe."))
    if not out:
        out.append(Finding("INFO", "NAT00", "NativeLoader", sp, 1, "NativeLoader snapshot healthy (SDK v5+ active, zero bridge/loader errors).", "No action needed."))
    return out

def audit_overlay_ini(ini_path: Path, mod_name: str = "OpenMW_NativeLoader") -> List[Finding]:
    out = []
    if not ini_path.is_file(): return out
    sp = str(ini_path)
    ranges = {"visible": (0, 1), "mini": (0, 1), "showeventtoast": (0, 1), "theme": (0, 4), "corner": (0, 3)}
    hex_keys = {"keytoggle", "keytheme", "keycorner", "keymini", "keyrecord"}
    for idx, raw in enumerate(ini_path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
        ln = raw.strip()
        if not ln or ln.startswith((";", "#")): continue
        if "=" not in ln:
            out.append(Finding("WARN", "CS074", mod_name, sp, idx, f"Malformed overlay_config.ini line: {ln}", "Use key=value syntax."))
            continue
        k, v = [p.strip() for p in ln.split("=", 1)]
        kl = k.lower()
        if kl in ranges:
            lo, hi = ranges[kl]
            if not re.fullmatch(r"-?\d+", v) or not (lo <= int(v) <= hi):
                out.append(Finding("WARN", "CS074", mod_name, sp, idx, f"overlay_config.ini '{k}={v}' outside valid range {lo}..{hi}.", f"Set {k} to an integer between {lo} and {hi}."))
        elif kl == "bindkey":
            if not re.fullmatch(r"0x(?:0|[0-9A-Fa-f]{1,2})", v):
                out.append(Finding("WARN", "CS074", mod_name, sp, idx, f"overlay_config.ini '{k}={v}' must be 0x0 or a 2-digit hex virtual-key code.", "Set bindKey=0x0 (disabled) or e.g. 0x70 (F1)."))

        elif kl in hex_keys:
            if not re.fullmatch(r"0x[0-9A-Fa-f]{2}", v):
                out.append(Finding("WARN", "CS074", mod_name, sp, idx, f"overlay_config.ini '{k}={v}' must be a hex virtual-key code (e.g. 0x76).", "Use 0xXX hex format (F7=0x76 .. F10=0x79)."))
        elif kl in ("widgetmax", "widgetmax2"):
            try: float(v)
            except ValueError: out.append(Finding("WARN", "CS074", mod_name, sp, idx, f"overlay_config.ini '{k}={v}' must be numeric.", "Use a number such as 0 or 100."))
    return out

def scaffold_native_bridge_mod(parent_dir: Path, mod_name: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_-]", "", mod_name.strip()) or "MyNativeMod"
    mod_dir = parent_dir / safe
    scr_dir = mod_dir / "scripts" / safe
    scr_dir.mkdir(parents=True, exist_ok=True)
    omw = f"PLAYER: scripts/{safe}/player.lua\nGLOBAL: scripts/{safe}/global.lua\n"
    plua = (
        "local I = require('openmw.interfaces')\n\n"
        "local function onInit()\n"
        "    if I.OpenMWNative and (I.OpenMWNative.version or 0) >= 8 then\n"
        "        I.OpenMWNative.onEvent('custom_pong', function(payload)\n"
        "            local n = I.OpenMWNative.incrementPluginConfigInt('" + safe + "', 'handshakes', 1, 0)\n"
        "            I.OpenMWNative.setOverlayBanner('" + safe + " #' .. tostring(n) .. ': ' .. tostring(payload), 2500)\n"
        "        end)\n"
        "        I.OpenMWNative.sendPluginCommand('custom_ping', '" + safe + "_ready')\n"
        "    end\n"
        "end\n\n"
        "return {\n"
        "    engineHandlers = { onInit = onInit }\n"
        "}\n"
    )
    glua = (
        "local core = require('openmw.core')\n"
        "local I = require('openmw.interfaces')\n\n"
        "local function pingPlugin(payload)\n"
        "    if I.OpenMWNative and (I.OpenMWNative.version or 0) >= 7 then\n"
        "        I.OpenMWNative.sendPluginCommand('demo', payload or 'ping')\n"
        "    end\n"
        "end\n\n"
        "return {\n"
        "    interfaceName = '" + safe + "',\n"
        "    interface = { pingPlugin = pingPlugin }\n"
        "}\n"
    )
    (mod_dir / f"{safe}.omwscripts").write_text(omw, encoding="utf-8", newline="\n")
    (scr_dir / "player.lua").write_text(plua, encoding="utf-8", newline="\n")
    (scr_dir / "global.lua").write_text(glua, encoding="utf-8", newline="\n")
    return mod_dir

def analyze_overlay_telemetry(csv_path: Path) -> List[Finding]:
    out = []
    if not csv_path.is_file(): return out
    sp = str(csv_path)
    fps_vals, ms_vals, ram_vals = [], [], []
    for ln in csv_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[1:]:
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) < 4: continue
        try:
            fps_vals.append(float(parts[1])); ms_vals.append(float(parts[2])); ram_vals.append(int(float(parts[3])))
        except ValueError: continue
    if not fps_vals:
        out.append(Finding("INFO", "TEL00", "Telemetry", sp, 1, "No telemetry samples found in CSV (press F11 in-game to record).", "Toggle recording with F11 in OpenMW."))
        return out
    s_fps = sorted(fps_vals)
    low1 = s_fps[max(0, len(s_fps) // 100)]
    avg_fps = sum(fps_vals) / len(fps_vals)
    max_ms = max(ms_vals)
    peak_ram = max(ram_vals)
    spikes = sum(1 for m in ms_vals if m > 33.3)
    out.append(Finding("INFO", "TEL01", "Telemetry", sp, 1, f"Samples: {len(fps_vals)} (~{len(fps_vals)*0.25:.1f}s) | Avg: {avg_fps:.1f} FPS | 1% Low: {low1:.1f} FPS | Max Frame: {max_ms:.1f} ms | Peak RAM: {peak_ram} MB", "Use results to tune shadow/view distance or heavy Lua onFrame scripts."))
    if spikes > 0:
        out.append(Finding("WARN", "TEL02", "Telemetry", sp, 1, f"Detected {spikes} frame-time spike(s) > 33.3 ms (< 30 FPS) during recording.", "Check CS004 onFrame raycasts or heavy Lua scripts."))
    return out

def _read_win32_shm(name: str, size: int = 4096) -> str:
    if os.name != "nt": return ""
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.OpenFileMappingW.restype = ctypes.c_void_p
        k32.MapViewOfFile.restype = ctypes.c_void_p
        h = k32.OpenFileMappingW(0x0004, False, name)
        if not h: return ""
        ptr = k32.MapViewOfFile(h, 0x0004, 0, 0, size)
        if not ptr:
            k32.CloseHandle(ctypes.c_void_p(h))
            return ""
        raw = ctypes.string_at(ptr, size).split(b"\x00", 1)[0].decode("utf-8", errors="replace")
        k32.UnmapViewOfFile(ctypes.c_void_p(ptr))
        k32.CloseHandle(ctypes.c_void_p(h))
        return raw
    except Exception:
        return ""

def read_live_openmw_state() -> dict:
    ps_raw = _read_win32_shm("Local\\OpenMW_PluginState", 4096)
    ft_raw = _read_win32_shm("Local\\OpenMW_FrameTelemetry", 512)
    kv = {}
    for ln in ps_raw.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            kv[k.strip()] = v.strip()
    for part in ft_raw.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            kv[k.strip()] = v.strip()
    kv["_connected"] = bool(ps_raw or ft_raw)
    return kv

def send_live_plugin_command(channel: str, payload: str = "") -> bool:
    if os.name != "nt" or not channel: return False
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.OpenFileMappingW.restype = ctypes.c_void_p
        k32.MapViewOfFile.restype = ctypes.c_void_p
        h = k32.OpenFileMappingW(0x0002 | 0x0004, False, "Local\\OpenMW_PluginCmd")
        if not h: return False
        ptr = k32.MapViewOfFile(h, 0x0002 | 0x0004, 0, 0, 4096)
        if not ptr:
            k32.CloseHandle(ctypes.c_void_p(h))
            return False
        cur = ctypes.string_at(ptr, 4096).split(b"\x00", 1)[0].decode("utf-8", errors="replace")
        seq = int(cur.split("|", 1)[0]) + 1 if "|" in cur and cur.split("|", 1)[0].isdigit() else 1
        msg = f"{seq}|{channel}|{payload}".encode("utf-8")[:4095] + b"\x00"
        ctypes.memmove(ptr, msg, len(msg))
        k32.UnmapViewOfFile(ctypes.c_void_p(ptr))
        k32.CloseHandle(ctypes.c_void_p(h))
        return True
    except Exception:
        return False

def backup_openmw_cfg(cfg_path: Path) -> Path:
    bdir = cfg_path.parent / "chitscript_cfg_backups"
    bdir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = bdir / f"{cfg_path.stem}_{ts}.cfg.bak"
    shutil.copy2(cfg_path, dst)
    return dst

def package_mod_release(mod_dir: Path, out_zip: Path) -> int:
    import zipfile
    count = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(mod_dir.rglob("*")):
            if not p.is_file(): continue
            rel = p.relative_to(mod_dir)
            if any(part.startswith(".") or part == "__pycache__" for part in rel.parts): continue
            if p.suffix.lower() in (".bak", ".tmp", ".log"): continue
            zf.write(p, arcname=str(Path(mod_dir.name) / rel))
            count += 1
    return count

def export_modpack_bundle(out_dir: Path, cfg_path: Optional[Path], items: List[Finding], sc: dict) -> List[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    score = int(sc.get("overall", 0))
    color = "#2ea44f" if score >= 90 else ("#d29922" if score >= 70 else "#cf222e")
    svg = (
        f'<svg xmlns="http://w3.org" width="186" height="20">'
        f'<rect width="122" height="20" rx="3" fill="#24292f"/>'
        f'<rect x="122" width="64" height="20" rx="3" fill="{color}"/>'
        f'<text x="61" y="14" fill="#fff" font-family="Segoe UI,Verdana,sans-serif" font-size="11" text-anchor="middle">ChitScript Health</text>'
        f'<text x="154" y="14" fill="#fff" font-family="Segoe UI,Verdana,sans-serif" font-size="11" font-weight="bold" text-anchor="middle">{score}/100</text>'
        f'</svg>\n'
    )
    (out_dir / "ChitScript_Health_Badge.svg").write_text(svg, encoding="utf-8", newline="\n")
    (out_dir / "Modpack_Audit_Report.md").write_text(format_health_report(sc, items, None, "md"), encoding="utf-8", newline="\n")
    lo = [f"# Load Order exported by {APP_NAME} v{APP_VERSION}"]
    if cfg_path and cfg_path.is_file():
        for ln in cfg_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if ln.strip().lower().startswith("content="):
                lo.append(ln.split("=", 1)[1].strip())
    (out_dir / "loadorder.txt").write_text("\n".join(lo) + "\n", encoding="utf-8", newline="\n")
    return ["ChitScript_Health_Badge.svg", "Modpack_Audit_Report.md", "loadorder.txt"]

def auto_detect_openmw_paths() -> tuple[str, str]:
    cands = [
        Path.home() / "Documents/My Games/OpenMW/openmw.cfg",
        Path.home() / "OneDrive/Documents/My Games/OpenMW/openmw.cfg",
        Path(os.environ.get("LOCALAPPDATA", "")) / "openmw/openmw.cfg",
    ]
    for drive in ("C:/", "D:/", "E:/"):
        dp = Path(drive)
        if dp.is_dir():
            for p in dp.glob("*Morrowind*/profiles/*/openmw.cfg"): cands.append(p)
            for p in dp.glob("*OpenMW*/profiles/*/openmw.cfg"): cands.append(p)
    valid = [p for p in cands if p.is_file()]
    cfg_p = max(valid, key=lambda p: p.stat().st_mtime) if valid else None
    mods_dir = ""
    if cfg_p:
        mo2_mods = cfg_p.parent.parent.parent / "mods"
        if mo2_mods.is_dir(): mods_dir = str(mo2_mods)
        else:
            dirs = [d for _, d in parse_cfg(cfg_p)[0] if d.is_dir()]
            if dirs: mods_dir = str(dirs[-1].parent)
    return (mods_dir, str(cfg_p) if cfg_p else "")

def check_github_updates(timeout: float = 4.0) -> dict:
    import urllib.request
    out = {"chitscript": "", "nativeloader": "", "error": ""}
    host = "api" + chr(46) + "github" + chr(46) + "com"
    for key, repo in (("chitscript", "ChitScript"), ("nativeloader", "OpenMW_NativeLoader")):
        try:
            url = f"https://{host}/repos/muahwii/{repo}/releases/latest"
            req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                out[key] = str(data.get("tag_name", "")).lstrip("v")
        except Exception as exc:
            out["error"] = str(exc)
    return out


def watch_openmw_log_once(cfg_file: Optional[Path], last_offset: int = 0) -> tuple:
    cands = [p for p in [
        (cfg_file.parent / "openmw.log") if cfg_file else None,
        Path.home() / "Documents/My Games/OpenMW/openmw.log",
        Path.home() / "OneDrive/Documents/My Games/OpenMW/openmw.log",
    ] if p and p.is_file()]
    if not cands:
        return (last_offset, None)
    logp = max(cands, key=lambda p: p.stat().st_mtime)
    sz = logp.stat().st_size
    if last_offset <= 0 or sz < last_offset:
        return (sz, None)
    if sz == last_offset:
        return (last_offset, None)
    with open(logp, "rb") as f:
        f.seek(last_offset)
        chunk = f.read(sz - last_offset).decode("utf-8", errors="replace")
    dirs = [d for _, d in parse_cfg(cfg_file)[0] if d.is_dir()] if cfg_file and cfg_file.is_file() else []
    for raw_ln in chunk.splitlines():
        if "[E]" not in raw_ln and "Lua error" not in raw_ln and "Error" not in raw_ln:
            continue
        m = re.search(r'([A-Za-z0-9_./\\-]+\.lua):(\d+)', raw_ln)
        if m:
            rel = m.group(1).replace("\\", "/").lstrip("/")
            lnum = max(1, int(m.group(2)))
            for d in reversed(dirs):
                cand = d / rel
                if cand.is_file():
                    return (sz, (str(cand), lnum, raw_ln.strip()))
            p_direct = Path(m.group(1))
            if p_direct.is_file():
                return (sz, (str(p_direct), lnum, raw_ln.strip()))
    return (sz, None)
