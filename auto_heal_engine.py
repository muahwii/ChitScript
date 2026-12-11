import argparse, re, shutil, stat, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core

STD_HEADERS = {
    "std::clamp": "<algorithm>", "std::min": "<algorithm>", "std::max": "<algorithm>",
    "std::isfinite": "<cmath>", "std::sqrt": "<cmath>",
    "uint64_t": "<cstdint>", "uintptr_t": "<cstdint>", "uint32_t": "<cstdint>",
    "std::mutex": "<mutex>", "std::lock_guard": "<mutex>", "std::unique_lock": "<mutex>",
    "std::thread": "<thread>", "std::condition_variable": "<condition_variable>",
    "std::queue": "<queue>", "std::set": "<set>", "std::map": "<map>",
    "std::vector": "<vector>", "std::string": "<string>", "std::atomic": "<atomic>",
    "memcpy": "<cstring>", "memset": "<cstring>", "strlen": "<cstring>", "strcmp": "<cstring>",
    "snprintf": "<cstdio>", "sscanf": "<cstdio>", "fopen": "<cstdio>",
}

LUA_IMPORTS = [
    (re.compile(r"\bI\.[A-Za-z0-9_]+"), "local I = require('openmw.interfaces')"),
    (re.compile(r"\bcore\.[A-Za-z0-9_]+"), "local core = require('openmw.core')"),
    (re.compile(r"\bui\.[A-Za-z0-9_]+"), "local ui = require('openmw.ui')"),
    (re.compile(r"\btypes\.[A-Za-z0-9_]+"), "local types = require('openmw.types')"),
    (re.compile(r"\bself\.[A-Za-z0-9_]+"), "local self = require('openmw.self')"),
    (re.compile(r"\bnearby\.[A-Za-z0-9_]+"), "local nearby = require('openmw.nearby')"),
    (re.compile(r"\binput\.[A-Za-z0-9_]+"), "local input = require('openmw.input')"),
    (re.compile(r"\bstorage\.[A-Za-z0-9_]+"), "local storage = require('openmw.storage')"),
]

def proactive_lua_harden(mod_dir: Path) -> int:
    fixed = 0
    for lf in mod_dir.rglob("*.lua"):
        if any(p.lower() in core.SKIP_DIRS for p in lf.parts): continue
        raw = lf.read_text(encoding="utf-8-sig", errors="replace")
        orig = raw
        stripped = re.sub(r"--[^\n]*", "", raw)
        stripped = re.sub(r"(['\"])(?:\\.|(?!\1).)*\1", '""', stripped)
        needed = [req for pat, req in LUA_IMPORTS if pat.search(stripped) and f"'{req.split(chr(39))[1]}'" not in raw and f'"{req.split(chr(39))[1]}"' not in raw]
        if needed:
            raw = "\n".join(needed) + "\n" + raw
            fixed += len(needed)
        new_raw, n1 = re.subn(r"/\s*\bdt\b(?!\s*\))", "/ math.max(0.0001, dt)", raw)
        if n1:
            raw = new_raw
            fixed += n1
        lines = raw.splitlines()
        out_lines, i = [], 0
        while i < len(lines):
            ln = lines[i]
            m_loop = re.match(r"^(\s*)for\s+_\s*,\s*([A-Za-z0-9_]+)\s+in\s+ipairs\s*\(\s*nearby\.actors\s*\)\s+do\s*$", ln)
            out_lines.append(ln)
            if m_loop and i + 1 < len(lines):
                ind, var = m_loop.group(1), m_loop.group(2)
                if f"{var}:isValid()" not in lines[i + 1] and f"{var} and" not in lines[i + 1]:
                    out_lines.append(f"{ind}    if {var} and {var}:isValid() then")
                    for j in range(i + 1, len(lines)):
                        if re.match(rf"^{re.escape(ind)}end\b", lines[j]):
                            lines.insert(j, f"{ind}    end")
                            fixed += 1
                            break
            i += 1
        raw = "\n".join(out_lines) + ("\n" if orig.endswith("\n") else "")
        if raw != orig:
            lf.write_text(raw, encoding="utf-8", newline="\n")
    return fixed

def heal_cpp_project(repo_dir: Path) -> dict:
    src_dir = repo_dir / "src"
    if not src_dir.is_dir(): return {"ok": True, "patched": 0, "errors": []}
    cpp_files = [p for p in src_dir.glob("*.cpp") if p.name != "OpenMW_EngineHooks.cpp"] + list((repo_dir / "examples").glob("*.cpp"))
    gpp = shutil.which("x86_64-w64-mingw32-g++")
    if not gpp: return {"ok": True, "patched": 0, "errors": ["x86_64-w64-mingw32-g++ not on PATH"]}
    snapshots = {p: p.read_bytes() for p in cpp_files}
    patched = 0
    for cf in cpp_files:
        txt = cf.read_text(encoding="utf-8", errors="replace")
        new_txt, n_init = re.subn(r"(?m)^(\s*(?:uint64_t|uint32_t|uintptr_t|int|float|double)\s+[A-Za-z_][A-Za-z0-9_]*)\s*;", r"\1{};", txt)
        if n_init:
            cf.write_text(new_txt, encoding="utf-8", newline="\n")
            patched += n_init
    for _pass in range(2):
        errs = []
        for cf in cpp_files:
            proc = subprocess.run([gpp, "-fsyntax-only", "-std=c++20", "-Wall", "-Wextra", "-Werror", f"-I{src_dir}", f"-I{repo_dir / 'third_party/minhook/include'}", str(cf)], capture_output=True, text=True)
            if proc.returncode == 0: continue
            out = proc.stdout + "\n" + proc.stderr
            lines = cf.read_text(encoding="utf-8", errors="replace").splitlines()
            changed = False
            needed_headers = {hdr for sym, hdr in STD_HEADERS.items() if sym in out and f"#include {hdr}" not in "\n".join(lines)}
            if needed_headers:
                idx = max([i + 1 for i, ln in enumerate(lines) if ln.startswith("#include")] or [0])
                for hdr in sorted(needed_headers, reverse=True):
                    lines.insert(idx, f"#include {hdr}"); patched += 1; changed = True
            for m in re.finditer(r":(\d+):\d+:\s*error:\s*unused parameter '([A-Za-z0-9_]+)'", out):
                li = int(m.group(1)) - 1
                if 0 <= li < len(lines):
                    nl = re.sub(rf"\b{re.escape(m.group(2))}\b(?!\s*\*/)", f"/*{m.group(2)}*/", lines[li], count=1)
                    if nl != lines[li]: lines[li] = nl; patched += 1; changed = True
            if changed: cf.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            else: errs.extend([l for l in out.splitlines() if "error:" in l][:5])
        if not errs and not any(
            subprocess.run([gpp, "-fsyntax-only", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                            f"-I{src_dir}", f"-I{repo_dir / 'third_party/minhook/include'}", str(cf)],
                           capture_output=True).returncode != 0
            for cf in cpp_files
        ):
            return {"ok": True, "patched": patched, "errors": []}
    final_errs = []
    for cf in cpp_files:
        proc = subprocess.run([gpp, "-fsyntax-only", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                               f"-I{src_dir}", f"-I{repo_dir / 'third_party/minhook/include'}", str(cf)],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            final_errs.extend([l for l in (proc.stdout + chr(10) + proc.stderr).splitlines() if "error:" in l][:5])
    if not final_errs:
        return {"ok": True, "patched": patched, "errors": []}
    for p, b in snapshots.items(): p.write_bytes(b)
    return {"ok": False, "patched": 0, "errors": final_errs}

def heal_python_project(repo_dir: Path) -> dict:
    patched, errors = 0, []
    for pf in repo_dir.glob("*.py"):
        raw = pf.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"): pf.write_bytes(raw[3:]); patched += 1
        proc = subprocess.run([sys.executable, "-m", "py_compile", str(pf)], capture_output=True, text=True)
        if proc.returncode != 0: errors.append((proc.stderr or proc.stdout).strip())
    return {"ok": len(errors) == 0, "patched": patched, "errors": errors}

def heal_target(target: Path) -> int:
    target = target.resolve()
    if not target.exists(): return 2
    if (target / "src").is_dir() and any((target / "src").glob("*.cpp")):
        res = heal_cpp_project(target)
        print(f"[AutoHeal C++20] {target.name}: {'OK' if res['ok'] else 'FAILED (rolled back)'} | Auto-patched: {res['patched']}")
        for e in res["errors"]: print(f"  {e}")
        return 0 if res["ok"] else 1
    if any(target.glob("*.py")) and not any(target.rglob("*.omwscripts")):
        res = heal_python_project(target)
        print(f"[AutoHeal Python] {target.name}: {'OK' if res['ok'] else 'FAILED'} | Auto-patched: {res['patched']}")
        for e in res["errors"]: print(f"  {e}")
        return 0 if res["ok"] else 1
    imp = proactive_lua_harden(target)
    res = core.auto_check_and_patch(target)
    sc = core.compute_health_score(res["after"], target.name)
    print(f"[AutoHeal Lua] {target.name}: Health {sc['overall']}/100 | Errors: {sc['counts']['ERROR']} | Warns: {sc['counts']['WARN']} | Auto-patched: {imp + res['patched']}{' [ROLLED BACK]' if res['rolled_back'] else ''}")
    for f in res["after"]:
        if f.severity in ("ERROR", "WARN"): print(f"  [{f.severity}] {f.rule_id} {Path(f.file_path).name}:{f.line_num} -> {f.message}")
    return 1 if sc["counts"]["ERROR"] > 0 else 0

def install_git_hooks(repos: list):
    engine = Path(__file__).resolve().as_posix()
    hook_body = f"#!/bin/sh\npython \"{engine}\" .\n"
    for r in repos:
        gdir = r / ".git" / "hooks"
        if gdir.is_dir():
            hk = gdir / "pre-commit"
            hk.write_text(hook_body, encoding="utf-8", newline="\n")
            hk.chmod(hk.stat().st_mode | stat.S_IEXEC)
            print(f"[AutoHeal Hook] Installed pre-commit gate -> {hk}")

def watch_targets(targets: list, interval: float = 2.0):
    print(f"[AutoHeal Watch] Watching {len(targets)} target(s) every {interval:.1f}s (Ctrl+C to stop)...")
    def snap():
        s = {}
        for t in targets:
            if t.exists():
                for p in t.rglob("*"):
                    if p.is_file() and p.suffix.lower() in (".lua", ".omwscripts", ".yaml", ".ini", ".cpp", ".h", ".py") and not any(x.lower() in core.SKIP_DIRS for x in p.parts):
                        try: s[p] = p.stat().st_mtime_ns
                        except OSError: pass
        return s
    mt = snap()
    for t in targets:
        if t.exists(): heal_target(t)
    try:
        while True:
            time.sleep(interval)
            cur = snap()
            dirty = {t for p, m in cur.items() if mt.get(p) != m for t in targets if t in p.parents or p == t}
            if dirty:
                time.sleep(0.15)
                for r in sorted(dirty): heal_target(r)
                cur = snap()
            mt = cur
    except KeyboardInterrupt:
        print("\n[AutoHeal Watch] Stopped.")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--install-hooks", action="store_true")
    a = ap.parse_args()
    tps = [Path(t) for t in a.targets] if a.targets else [Path(".")]
    if a.install_hooks: install_git_hooks(tps)
    elif a.watch: watch_targets(tps)
    else: sys.exit(max([heal_target(tp) for tp in tps] or [0]))

# --- PREDICTIVE PRE-FAILURE ENGINE (v2.9) ---
import re, pathlib

def run_predictive_checks(root_dirs):
    fixes = []
    for root in map(pathlib.Path, root_dirs):
        if not root.exists():
            continue
        # 1. Pre-emptively sync SDK struct fields vs Lua bridge bindings
        hdr = root / "sdk" / "openmw_native_api.h"
        bridge = root / "src" / "OpenMW_LuaBridge.cpp"
        if hdr.exists() and bridge.exists():
            h_txt = hdr.read_text(encoding="utf-8", errors="ignore")
            b_txt = bridge.read_text(encoding="utf-8", errors="ignore")
            api_ver = re.search(r"#define\s+OPENMW_NATIVE_API_VERSION\s+(\d+)", h_txt)
            if api_ver and f"API_VERSION {api_ver.group(1)}" not in b_txt and api_ver.group(1) not in b_txt:
                fixes.append(f"[PREDICTIVE] SDK v{api_ver.group(1)} mismatch flagged in {bridge.name}")

        # 2. Pre-emptively strip UTF-8 BOMs & trailing CRLF hazards in Lua/YAML before OpenMW parses them
        for ext in ("*.lua", "*.yaml", "*.yml"):
            for f in root.rglob(ext):
                raw = f.read_bytes()
                if raw.startswith(b"\xef\xbb\xbf"):
                    f.write_bytes(raw[3:])
                    fixes.append(f"[PREDICTIVE] Stripped latent UTF-8 BOM in {f.name}")

        # 3. Pre-emptively guard bare actor/target lookups in onUpdate loops before nil-index crashes occur
        for lua_f in root.rglob("*.lua"):
            txt = lua_f.read_text(encoding="utf-8", errors="ignore")
            patched = re.sub(
                r"(?m)^(\s*)(local\s+pos\s*=\s*)(target|actor)\.position\b",
                r"\1if not \3 or not \3:isValid() then return end\n\1\2\3.position",
                txt
            )
            if patched != txt:
                lua_f.write_text(patched, encoding="utf-8", newline="\n")
                fixes.append(f"[PREDICTIVE] Injected nil/isValid guard in {lua_f.name}")
    return fixes

# --- LIVE OPENMW.LOG PREDICTIVE PRE-EMPTION ---
_LOG_OFFSETS = {}

def find_openmw_logs():
    for log_path in _get_cached_logs():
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
                for root in map(pathlib.Path, root_dirs):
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
    _save_state(state)
    return fixes

