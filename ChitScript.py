import os, re, shutil, sys, threading, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, filedialog, simpledialog
from core import *

def _open_lo_dialog(parent, cfg_str, on_saved):
    cp = Path(cfg_str)
    if not cp.is_file(): return
    other, plugs = [], []
    for ln in cp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        st = ln.strip()
        if st.lower().startswith("content="): plugs.append([True, st.split("=",1)[1].strip()])
        elif st.lower().startswith("#content="): plugs.append([False, st.split("=",1)[1].strip()])
        else: other.append(ln)
    w = tk.Toplevel(parent); w.title(f"Load Order - {cp.name}"); w.geometry("540x500")
    lb = tk.Listbox(w, font=("Consolas", 10)); lb.pack(fill="both", expand=True, padx=10, pady=8)
    def ref(s=None):
        lb.delete(0, "end")
        for i, (en, nm) in enumerate(plugs): lb.insert("end", f"{i:03d} [{'x' if en else ' '}] {nm}")
        if s is not None and 0 <= s < len(plugs): lb.selection_set(s); lb.see(s)
    def mv(d):
        s = lb.curselection()
        if s and 0 <= s[0]+d < len(plugs): i = s[0]; plugs[i], plugs[i+d] = plugs[i+d], plugs[i]; ref(i+d)
    def tog():
        s = lb.curselection()
        if s: plugs[s[0]][0] = not plugs[s[0]][0]; ref(s[0])
    def sav():
        shutil.copy2(cp, cp.with_name(f"openmw.cfg.{datetime.now().strftime('%Y%m%d_%H%M%S')}.bak"))
        cp.write_text("\n".join(other + [f"{'' if e else '#'}content={n}" for e, n in plugs]) + "\n", encoding="utf-8", newline="\n")
        if on_saved: on_saved()
        w.destroy()
    b = ttk.Frame(w, padding=8); b.pack(fill="x")
    ttk.Button(b, text="Up", command=lambda: mv(-1)).pack(side="left")
    ttk.Button(b, text="Down", command=lambda: mv(1)).pack(side="left", padx=4)
    ttk.Button(b, text="Toggle", command=tog).pack(side="left")
    def _exp_lo():
        if sp := filedialog.asksaveasfilename(defaultextension=".txt", initialfile="loadorder_preset.txt", filetypes=[("Text Preset", "*.txt")]): export_load_order(cp, Path(sp))
    def _imp_lo():
        if sp := filedialog.askopenfilename(filetypes=[("Text Preset", "*.txt")]):
            if import_load_order(cp, Path(sp)): w.destroy(); on_saved()
    ttk.Button(b, text="Export .txt", command=_exp_lo).pack(side="left", padx=(6, 0))
    ttk.Button(b, text="Import .txt", command=_imp_lo).pack(side="left", padx=4)
    ttk.Button(b, text="Save", command=sav).pack(side="right")
    ref(0)
def _open_diff_modal(parent, f: Finding, cfg_str: str, on_applied):
    plan = preview_finding_fix(f, cfg_str)
    prob, why = get_rule_explanation(f.rule_id)
    w = tk.Toplevel(parent); w.title(f"Smart Fix Preview - {f.rule_id}"); w.geometry("760x520"); w.transient(parent); w.grab_set()
    info = ttk.Frame(w, padding=10); info.pack(fill="x")
    ttk.Label(info, text=f"[{f.severity}] {f.rule_id}  ({Path(f.file_path).name}:{f.line_num})", font=("Consolas", 10, "bold")).pack(anchor="w")
    ttk.Label(info, text=f"Problem: {prob}", wraplength=720).pack(anchor="w", pady=(4, 2))
    ttk.Label(info, text=f"Why OpenMW cares: {why}", wraplength=720, foreground="#1d4ed8").pack(anchor="w")
    box = tk.Text(w, bg="#1e1e1e", fg="#d4d4d4", font=("Consolas", 10), wrap="none", padx=8, pady=6); box.pack(fill="both", expand=True, padx=10, pady=4)
    box.tag_configure("add", foreground="#4ade80"); box.tag_configure("del", foreground="#f87171"); box.tag_configure("hdr", foreground="#38bdf8")
    diff_txt = plan["diff"] if plan else f"No automatic patch available for {f.rule_id}.\nManual fix: {f.hint}"
    for ln in diff_txt.splitlines(True):
        tag = "add" if ln.startswith("+") and not ln.startswith("+++") else ("del" if ln.startswith("-") and not ln.startswith("---") else ("hdr" if ln.startswith(("@@", "---", "+++")) else ""))
        box.insert("end", ln, tag)
    box.config(state="disabled")
    bar = ttk.Frame(w, padding=10); bar.pack(fill="x")
    if plan:
        ttk.Label(bar, text=f"Backup: {plan['target'].name}.<timestamp>.bak", foreground="#6b7280").pack(side="left")
        ttk.Button(bar, text="Create .bak & Apply Fix", command=lambda: (msg := apply_previewed_fix(plan), w.destroy(), on_applied(msg))).pack(side="right")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right", padx=6)

def _open_backup_manager(parent, mods_str: str, cfg_str: str, on_restored):
    baks = list_timestamped_backups(Path(mods_str), Path(cfg_str) if cfg_str.strip() else None)
    w = tk.Toplevel(parent); w.title(f"Timestamped Backups ({len(baks)})"); w.geometry("680x420"); w.transient(parent); w.grab_set()
    lb = tk.Listbox(w, font=("Consolas", 9)); lb.pack(fill="both", expand=True, padx=10, pady=8)
    for b in baks: lb.insert("end", f"{b.name}   [{b.parent.name}]")
    if not baks: lb.insert("end", "(No timestamped .bak backups found yet — created automatically by Preview & Fix)")
    bar = ttk.Frame(w, padding=8); bar.pack(fill="x")
    def _do_restore():
        sel = lb.curselection()
        if not sel or not baks: return
        msg = restore_backup(baks[sel[0]])
        if msg: w.destroy(); on_restored(msg)
    ttk.Button(bar, text="Restore Selected Backup", command=_do_restore).pack(side="right")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right", padx=6)

def _open_rule_tester(parent):
    ok, vmsg = validate_custom_rules()
    w = tk.Toplevel(parent); w.title("Custom Regex Rule Tester"); w.geometry("680x460"); w.transient(parent); w.grab_set()
    ttk.Label(w, text=f"custom_rules.json: {vmsg}", foreground="#15803d" if ok else "#b91c1c").pack(anchor="w", padx=10, pady=(8, 4))
    top = ttk.Frame(w, padding=(10, 2)); top.pack(fill="x")
    ttk.Label(top, text="Regex Pattern:").pack(side="left")
    pat_var = tk.StringVar(value=r"\bprint\s*\(")
    ttk.Entry(top, textvariable=pat_var).pack(side="left", fill="x", expand=True, padx=6)
    sample = tk.Text(w, height=8, font=("Consolas", 10), bg="#1e1e1e", fg="#d4d4d4", insertbackground="#ffffff"); sample.pack(fill="both", expand=True, padx=10, pady=4)
    sample.insert("1.0", "local function onUpdate(dt)\n    print('debug tick')\nend\n")
    out = tk.Text(w, height=6, font=("Consolas", 9), wrap="word"); out.pack(fill="x", padx=10, pady=(0, 6))
    def _run_test():
        valid, hits = test_custom_rule(pat_var.get(), sample.get("1.0", "end-1c"))
        out.delete("1.0", "end")
        out.insert("1.0", "\n".join(hits) if hits else ("No matches." if valid else "Invalid regex."))
    bar = ttk.Frame(w, padding=8); bar.pack(fill="x")
    ttk.Button(bar, text="Run Regex Test", command=_run_test).pack(side="right")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right", padx=6)
    _run_test()

def _open_overlay_customizer(parent, status_var):
    targets = [Path(r"C:\OpenMW 0.51.0\OpenMW_Plugins\overlay_config.ini"), Path(r"C:\Morrowind Remastered\mods\OpenMW\OpenMW\OpenMW_Plugins\overlay_config.ini")]
    active = next((p for p in targets if p.is_file()), targets[0])
    cur = {}
    if active.is_file():
        for ln in active.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if "=" in ln: k, v = ln.split("=", 1); cur[k.strip()] = v.strip()
    win = tk.Toplevel(parent); win.title("OpenMW_Overlay.dll Config Customizer"); win.geometry("460x420"); win.transient(parent)
    frm = ttk.Frame(win, padding=12); frm.pack(fill="both", expand=True)
    fields = [
        ("visible", cur.get("visible", "1")), ("mini", cur.get("mini", "0")), ("showEventToast", cur.get("showEventToast", "1")),
        ("theme", cur.get("theme", "0")), ("corner", cur.get("corner", "0")),
        ("keyToggle", cur.get("keyToggle", "0x76")), ("keyTheme", cur.get("keyTheme", "0x77")),
        ("keyCorner", cur.get("keyCorner", "0x78")), ("keyMini", cur.get("keyMini", "0x79")), ("keyRecord", cur.get("keyRecord", "0x7A")),
        ("widgetKey", cur.get("widgetKey", "customPluginLastReply")), ("widgetLabel", cur.get("widgetLabel", "Plugin")), ("widgetMax", cur.get("widgetMax", "0")),
        ("bindKey", cur.get("bindKey", "0x0")), ("bindCmd", cur.get("bindCmd", "")),
    ]
    vars_map = {}
    for r, (k, d) in enumerate(fields):
        ttk.Label(frm, text=k, width=16).grid(row=r, column=0, sticky="w", pady=2)
        sv = tk.StringVar(value=d); vars_map[k] = sv
        ttk.Entry(frm, textvariable=sv, width=34).grid(row=r, column=1, sticky="ew", pady=2)
    def _save_ov():
        body = "\r\n".join(f"{k}={sv.get().strip()}" for k, sv in vars_map.items()) + "\r\n"
        wrote = 0
        for p in targets:
            if p.parent.parent.is_dir():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(body.encode("utf-8"))
                wrote += 1
        status_var.set(f"Saved overlay_config.ini to {wrote} OpenMW install(s)")
        win.destroy()
    ttk.Button(frm, text="Save & Hot-Reload Overlay", command=_save_ov).grid(row=len(fields), column=0, columnspan=2, pady=(10, 0))
def _open_live_openmw(parent, editor_widget=None):
    import math
    w = tk.Toplevel(parent); w.title("Live OpenMW Engine Link: 120Hz Physics Radar, x64 PE/RVA Memory Lab & Lua REPL"); w.geometry("960x560"); w.transient(parent)
    hdr = ttk.Label(w, text="Connecting to Local\\OpenMW_PluginState...", font=("Segoe UI", 10, "bold"), padding=10); hdr.pack(anchor="w")
    mid = ttk.Frame(w); mid.pack(fill="both", expand=True, padx=10, pady=(0, 6))
    txt = tk.Text(mid, font=("Consolas", 9), state="disabled", padx=8, pady=6); txt.pack(side="left", fill="both", expand=True)
    rbox = ttk.LabelFrame(mid, text="120Hz C++ Physics & Spatial Radar", padding=6); rbox.pack(side="right", fill="y", padx=(8, 0))
    cvs = tk.Canvas(rbox, width=220, height=220, bg="#0d131a", highlightthickness=1, highlightbackground="#2b4257"); cvs.pack()
    rlbl = ttk.Label(rbox, text="Bodies: 0 | Step: 0 us", font=("Consolas", 9)); rlbl.pack(pady=(6, 0))
    mbar = ttk.Frame(w, padding=(10, 2)); mbar.pack(fill="x")
    ttk.Label(mbar, text="x64 RVA Hex Peek (0x):").pack(side="left")
    rva_var = tk.StringVar(value="1000")
    ttk.Entry(mbar, textvariable=rva_var, width=12, font=("Consolas", 9)).pack(side="left", padx=6)
    def _peek_rva():
        rv = rva_var.get().strip().lstrip("0xX") or "1000"
        send_live_plugin_command("MEM_PEEK", f"{rv}|16")
    ttk.Button(mbar, text="Peek 16B", command=_peek_rva).pack(side="left")
    pe_lbl = ttk.Label(mbar, text="PE Entry: -- | Code: --", font=("Consolas", 9)); pe_lbl.pack(side="left", padx=12)
    sbar = ttk.Frame(w, padding=(10, 2)); sbar.pack(fill="x")
    ttk.Label(sbar, text="AOB Scan (sym|bytes):").pack(side="left")
    aob_var = tk.StringVar(value="PlayerUpdate|48 89 5C 24 ? 57")
    ttk.Entry(sbar, textvariable=aob_var, width=28, font=("Consolas", 9)).pack(side="left", padx=4)
    ttk.Button(sbar, text="Scan AOB", command=lambda: send_live_plugin_command("SCAN_PATTERN", aob_var.get().strip())).pack(side="left")
    ttk.Label(sbar, text="RVA Call (rva|sig|args):").pack(side="left", padx=(10, 0))
    inv_var = tk.StringVar(value="1000|ii|1")
    ttk.Entry(sbar, textvariable=inv_var, width=18, font=("Consolas", 9)).pack(side="left", padx=4)
    ttk.Button(sbar, text="Invoke RVA", command=lambda: send_live_plugin_command("INVOKE_RVA", inv_var.get().strip())).pack(side="left")
    rbar = ttk.Frame(w, padding=(10, 2)); rbar.pack(fill="x")
    ttk.Label(rbar, text="Live Lua REPL:").pack(side="left")
    repl_var = tk.StringVar(value='return api.getCareerStats().kills .. " kills | Best: " .. api.getCareerStats().bestHit .. " DMG"')
    ent = ttk.Entry(rbar, textvariable=repl_var, font=("Consolas", 9)); ent.pack(side="left", fill="x", expand=True, padx=6)
    def _run_repl(*_):
        code = repl_var.get().strip()
        if code: send_live_plugin_command("LUA_EXEC", code)
    def _inject_buf():
        if editor_widget is not None:
            buf = editor_widget.get("1.0", "end-1c").strip()
            if buf: send_live_plugin_command("LUA_EXEC", buf[:3800])
    proj_seq = [0]
    def _spawn_proj():
        proj_seq[0] += 1
        send_live_plugin_command("LUA_EXEC", f'local p=self.position; local y=self.rotation:getYaw(); api.spawnPhysicsBody("orb_{proj_seq[0]}", p.x, p.y, p.z+110, math.sin(y)*650, math.cos(y)*650, 260, -680, p.z)')
    ent.bind("<Return>", _run_repl)
    ttk.Button(rbar, text="Run Lua", command=_run_repl).pack(side="left")
    ttk.Button(rbar, text="Inject Editor Buffer", command=_inject_buf).pack(side="left", padx=(6, 0))
    bar = ttk.Frame(w, padding=8); bar.pack(fill="x")
    ttk.Button(bar, text="Spawn 120Hz Projectile", command=_spawn_proj).pack(side="left")
    ttk.Button(bar, text="Ping C++ Plugin", command=lambda: send_live_plugin_command("custom_ping", "chitscript_live")).pack(side="left", padx=6)
    ttk.Button(bar, text="Call C++ GetUptimeSec", command=lambda: send_live_plugin_command("CALL_NATIVE", "GetUptimeSec|chitscript")).pack(side="left", padx=(0, 6))
    ttk.Button(bar, text="Hot-Reload DLLs", command=lambda: send_live_plugin_command("RELOAD_DLLS", "")).pack(side="left")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right")
    alive = [True]
    w.protocol("WM_DELETE_WINDOW", lambda: (alive.__setitem__(0, False), w.destroy()))
    def _draw_radar(st):
        cvs.delete("all")
        cx, cy = 110, 110
        for r in (35, 70, 102): cvs.create_oval(cx-r, cy-r, cx+r, cy+r, outline="#1e3142")
        cvs.create_line(cx, 6, cx, 214, fill="#192836"); cvs.create_line(6, cy, 214, cy, fill="#192836")
        p_parts = st.get("physPlayer", "0,0,0,0").split(",")
        yaw = float(p_parts[3]) if len(p_parts) >= 4 else 0.0
        cvs.create_line(cx, cy, cx + math.sin(yaw)*26, cy - math.cos(yaw)*26, fill="#40b4ff", width=2, arrow="last")
        cvs.create_oval(cx-4, cy-4, cx+4, cy+4, fill="#40b4ff", outline="")
        raw_r = st.get("physRadar", "")
        if raw_r:
            for item in raw_r.split(","):
                pts = item.split(":")
                if len(pts) >= 6:
                    bid, dx, dy, dz, vx, vy = pts[0], float(pts[1]), float(pts[2]), float(pts[3]), float(pts[4]), float(pts[5])
                    sx = max(10, min(210, cx + dx * 0.08))
                    sy = max(10, min(210, cy - dy * 0.08))
                    cvs.create_line(sx, sy, sx + vx*0.025, sy - vy*0.025, fill="#ffaa40", width=1)
                    cvs.create_oval(sx-4, sy-4, sx+4, sy+4, fill="#50f08c", outline="")
                    cvs.create_text(sx+6, sy-6, text=f"{bid} ({dz:+.0f})", fill="#cde6fa", anchor="w", font=("Consolas", 7))
        rlbl.config(text=f"Bodies: {st.get('physBodies','0')} | Step: {st.get('physStepUs','0')} us")
    def _tick():
        if not alive[0]: return
        st = read_live_openmw_state()
        _draw_radar(st)
        if st.get("_connected"):
            hdr.config(text=f"CONNECTED to openmw.exe | FPS: {st.get('fps', '?')} ({st.get('frameMs', '?')} ms) | RAM: {st.get('ramMB', '?')} MB | Physics: {st.get('physEngineHz', '0')} Hz")
            pe_lbl.config(text=f"PE Entry: {st.get('peEntryRva','--')} | .text: {st.get('peCodeBytes','--')} B | VEH Fault: {st.get('lastFaultMod','none')}")
            lines = [
                f"Loaded C++ Plugins : {st.get('loadedPlugins', '(none)')}",
                f"Top Lua Hotspot    : {st.get('hotspotTop', '(none)')} ({st.get('hotspotUs', '0')} us)",
                f"x64 RVA Hex Probe  : {st.get('probeHex', '(none)')}",
                f"PE Sections        : {st.get('peSections', '(none)')}",
                f"Career Stats       : Sessions={st.get('customPluginSessions','0')} | Hits={st.get('customPluginHits','0')} | Kills={st.get('customPluginKills','0')} | BestHit={st.get('customPluginBestHit','0')} DMG | Cells={st.get('customPluginCells','0')}",
                f"Last Lua REPL Eval : {st.get('lastLuaEval', '(none)')}",
                f"Last Native Call   : {st.get('lastNativeCall', '(none)')}",
                "",
                "--- Raw Shared-Memory Keys ---",
                *(f"{k} = {v}" for k, v in sorted(st.items()) if not k.startswith("_"))
            ]
        else:
            hdr.config(text="WAITING for openmw.exe (launch OpenMW with OpenMW_NativeLoader v2.5.0+)")
            lines = ["Shared memory section Local\\OpenMW_PluginState is not active yet.", "Start OpenMW to stream live FPS, 120Hz physics radar, PE/RVA hex bytes, Lua hotspots, and RPG stats at 4 Hz."]
        txt.config(state="normal"); txt.delete("1.0", "end"); txt.insert("1.0", "\n".join(lines)); txt.config(state="disabled")
        w.after(250, _tick)
    _tick()

def _open_batch_preview(parent, items, cfg_str: str, on_applied):
    entries = [(f, p, tk.BooleanVar(value=True)) for f in items if (p := preview_finding_fix(f, cfg_str)) is not None]
    w = tk.Toplevel(parent); w.title(f"Batch Auto-Fix Preview ({len(entries)} fixable issue(s))"); w.geometry("820x560"); w.transient(parent); w.grab_set()
    ttk.Label(w, text=f"Found {len(entries)} safe auto-fix(es) across {len({str(p['target']) for _, p, _ in entries})} file(s). Toggle individual fixes below (.bak backups created automatically).", padding=10).pack(anchor="w")
    txt = tk.Text(w, font=("Consolas", 9), wrap="none"); txt.pack(fill="both", expand=True, padx=10, pady=(0, 8))
    apply_btn = None
    def _sync_btn():
        if apply_btn is not None:
            cnt = sum(1 for _, _, v in entries if v.get())
            apply_btn.config(text=f"Apply Selected ({cnt}/{len(entries)})", state="normal" if cnt > 0 else "disabled")
    if not entries:
        txt.insert("1.0", "No auto-fixable findings in the current scan.\n")
    else:
        for i, (f, p, var) in enumerate(entries, 1):
            cb = ttk.Checkbutton(txt, text=f"[{i}/{len(entries)}] {f.rule_id} | {p['target'].name}: {p['problem']}", variable=var, command=_sync_btn)
            txt.window_create("end", window=cb)
            txt.insert("end", f"\n{p['diff']}\n")
    txt.config(state="disabled")
    bar = ttk.Frame(w, padding=8); bar.pack(fill="x")
    def _set_all(val: bool):
        for _, _, v in entries: v.set(val)
        _sync_btn()
    def _apply_sel():
        applied = 0
        for f, _, v in entries:
            if not v.get(): continue
            pl = preview_finding_fix(f, cfg_str)
            if pl: apply_previewed_fix(pl); applied += 1
        w.destroy(); on_applied(applied)
    apply_btn = ttk.Button(bar, text=f"Apply Selected ({len(entries)}/{len(entries)})", command=_apply_sel, state="normal" if entries else "disabled")
    apply_btn.pack(side="left")
    ttk.Button(bar, text="Select All", command=lambda: _set_all(True), state="normal" if entries else "disabled").pack(side="left", padx=(8, 4))
    ttk.Button(bar, text="Clear All", command=lambda: _set_all(False), state="normal" if entries else "disabled").pack(side="left")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right")
def _open_profile_diff(parent, cur_cfg_str: str):
    ca = Path(cur_cfg_str) if cur_cfg_str.strip() else None
    if not ca or not ca.is_file(): return
    other = filedialog.askopenfilename(title="Select Second openmw.cfg / Backup to Compare", initialdir=str(ca.parent), filetypes=[("OpenMW Config / Backup", "*.cfg *.bak"), ("All Files", "*.*")])
    if not other: return
    txt = format_profile_diff(compare_profiles(ca, Path(other)))
    w = tk.Toplevel(parent); w.title(f"Profile Diff: {ca.name} vs {Path(other).name}"); w.geometry("700x480"); w.transient(parent); w.grab_set()
    box = tk.Text(w, bg="#1e1e1e", fg="#d4d4d4", font=("Consolas", 9), wrap="none", padx=8, pady=6); box.pack(fill="both", expand=True, padx=10, pady=8)
    box.insert("1.0", txt); box.config(state="disabled")
    bar = ttk.Frame(w, padding=8); bar.pack(fill="x")
    ttk.Button(bar, text="Export Diff...", command=lambda: (sp := filedialog.asksaveasfilename(defaultextension=".txt", initialfile="Profile_Diff.txt")) and Path(sp).write_text(txt, encoding="utf-8")).pack(side="right")
    ttk.Button(bar, text="Close", command=w.destroy).pack(side="right", padx=6)

def launch_app(def_mods: str, def_cfg: str):
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception: pass

    root = tk.Tk(); root.title(f"{APP_NAME} {APP_VERSION}"); root.geometry("1300x800")
    try:
        ico_p = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "chitscript.ico"
        if ico_p.is_file(): root.iconbitmap(str(ico_p))
    except Exception: pass
    style = ttk.Style()
    if "vista" in style.theme_names(): style.theme_use("vista")

    cfg_data = load_config()
    mods_var, cfg_var = tk.StringVar(value=cfg_data.get("mods_dir", def_mods)), tk.StringVar(value=cfg_data.get("cfg_file", def_cfg))
    bins = find_binaries(mods_var.get(), cfg_var.get())
    omw_exe, omw_lnch, nexus_key = [cfg_data.get("openmw_exe") or bins["openmw"]], [cfg_data.get("launcher_exe") or bins["launcher"]], [cfg_data.get("nexus_api_key", "")]
    active_only_var, search_var = tk.BooleanVar(value=cfg_data.get("active_only", True)), tk.StringVar(value="")
    sev_vars = {s: tk.BooleanVar(value=cfg_data.get(f"sev_{s}", True)) for s in ("ERROR", "WARN", "INFO")}
    status, ed_label, pos_var = tk.StringVar(value="Ready"), tk.StringVar(value="No file open"), tk.StringVar(value="Ln 1, Col 1")
    findings, cur_file, scanning = [], [None], [False]

    def _persist_cfg():
        save_config({"mods_dir": mods_var.get(), "cfg_file": cfg_var.get(), "active_only": active_only_var.get(),
                     "sev_ERROR": sev_vars["ERROR"].get(), "sev_WARN": sev_vars["WARN"].get(), "sev_INFO": sev_vars["INFO"].get(),
                     "openmw_exe": omw_exe[0], "launcher_exe": omw_lnch[0], "nexus_api_key": nexus_key[0]})
    root.protocol("WM_DELETE_WINDOW", lambda: (_persist_cfg(), root.destroy()))

    def _launch_bin(slot, exe_name):
        exe = slot[0]
        if not exe or not Path(exe).is_file():
            picked = filedialog.askopenfilename(title=f"Locate {exe_name}", filetypes=[(exe_name, exe_name), ("Executables", "*.exe")])
            if not picked: return
            slot[0] = exe = picked
        _persist_cfg(); os.startfile(exe); status.set(f"Launched {Path(exe).name}")

    top = ttk.Frame(root, padding=(10, 8)); top.pack(fill="x")
    cur_p = Path(cfg_var.get()) if cfg_var.get().strip() else None
    prof_map = {p.parent.name: str(p) for p in sorted(cur_p.parent.parent.glob("*/openmw.cfg"))} if (cur_p and cur_p.parent.parent.is_dir()) else {}
    prof_var = tk.StringVar(value=cur_p.parent.name if cur_p else "")
    if prof_map:
        ttk.Label(top, text="Profile:").pack(side="left", padx=(0, 4))
        cb = ttk.Combobox(top, textvariable=prof_var, values=list(prof_map.keys()), state="readonly", width=16); cb.pack(side="left", padx=(0, 12))
        cb.bind("<<ComboboxSelected>>", lambda _e: (cfg_var.set(prof_map[prof_var.get()]), _persist_cfg(), status.set(f"Profile: {prof_var.get()}")))

    scan_btn = ttk.Button(top, text="Scan (F5)"); scan_btn.pack(side="left")
    ttk.Button(top, text="Play OpenMW", command=lambda: _launch_bin(omw_exe, "openmw.exe")).pack(side="right")
    ttk.Button(top, text="Launcher", command=lambda: _launch_bin(omw_lnch, "openmw-launcher.exe")).pack(side="right", padx=(0, 6))

    nb = ttk.Notebook(root); nb.pack(fill="both", expand=True, padx=10, pady=(0, 4))
    tab_audit, tab_mods, tab_diag = ttk.Frame(nb, padding=6), ttk.Frame(nb, padding=12), ttk.Frame(nb, padding=12)
    nb.add(tab_audit, text="  Audit & Editor  "); nb.add(tab_mods, text="  Mods & Load Order  "); nb.add(tab_diag, text="  Diagnostics & Config  ")
    from chitlang_studio import setup_chitlang_studio_tab; setup_chitlang_studio_tab(nb, lambda: mods_var.get())
    flt = ttk.Frame(tab_audit); flt.pack(fill="x", pady=(0, 6))
    ttk.Checkbutton(flt, text="Active mods only", variable=active_only_var).pack(side="left", padx=(0, 10))
    for s, txt in (("ERROR", "Errors"), ("WARN", "Warnings"), ("INFO", "Info")):
        ttk.Checkbutton(flt, text=txt, variable=sev_vars[s], command=lambda: refresh_tree()).pack(side="left", padx=4)
    ttk.Label(flt, text="Filter:").pack(side="left", padx=(14, 4))
    ttk.Entry(flt, textvariable=search_var, width=28).pack(side="left")

    paned = ttk.PanedWindow(tab_audit, orient="horizontal"); paned.pack(fill="both", expand=True)
    left, right = ttk.Frame(paned), ttk.Frame(paned); paned.add(left, weight=11); paned.add(right, weight=10)
    tw = ttk.Frame(left); tw.pack(fill="both", expand=True); sb = ttk.Scrollbar(tw, orient="vertical")
    tree = ttk.Treeview(tw, columns=("sev", "rule", "mod", "line", "msg"), show="headings", yscrollcommand=sb.set)
    sb.config(command=tree.yview); sb.pack(side="right", fill="y")
    for c, t, w in [("sev","Sev",56), ("rule","Rule",54), ("mod","Mod",165), ("line","Line",46), ("msg","Message",310)]:
        tree.heading(c, text=t); tree.column(c, width=w)
    for tag, col in (("ERROR", "#b91c1c"), ("WARN", "#b45309"), ("INFO", "#1d4ed8")): tree.tag_configure(tag, foreground=col)
    tree.pack(side="left", fill="both", expand=True)
    detail = tk.Text(left, height=5, font=("Consolas", 9), wrap="word", padx=6, pady=4); detail.pack(fill="x", pady=(6, 0))

    ed_top = ttk.Frame(right); ed_top.pack(fill="x", pady=(0, 4))
    ttk.Label(ed_top, textvariable=ed_label, font=("Consolas", 9, "bold")).pack(side="left")
    ttk.Label(ed_top, textvariable=pos_var, font=("Consolas", 9)).pack(side="right")
    pw = ttk.Frame(right); pw.pack(fill="both", expand=True); ey = ttk.Scrollbar(pw, orient="vertical"); ey.pack(side="right", fill="y")
    pad = tk.Text(pw, bg="#1e1e1e", fg="#d4d4d4", insertbackground="#ffffff", font=("Consolas", 10), undo=True, wrap="none", padx=8, pady=6, yscrollcommand=ey.set)
    ey.config(command=pad.yview); pad.pack(side="left", fill="both", expand=True)
    pad.tag_configure("hit", background="#264f78", foreground="#ffffff")
    pad.bind("<KeyRelease>", lambda _e: pos_var.set(f"Ln {pad.index('insert').split('.')[0]}, Col {int(pad.index('insert').split('.')[1])+1}"))
    def open_in_pad(p_str, ln=1):
        p_obj = Path(p_str)
        if not p_obj.is_file(): return
        cur_file[0] = p_obj; nb.select(tab_audit)
        ed_label.set(f"{p_obj.name} ({'UTF-8 BOM' if has_bom(p_obj) else 'UTF-8 No BOM'})")
        pad.delete("1.0", "end"); pad.insert("1.0", p_obj.read_text(encoding="utf-8-sig", errors="replace"))
        pad.tag_remove("hit", "1.0", "end"); pad.tag_add("hit", f"{ln}.0", f"{ln}.end"); pad.see(f"{ln}.0")

    def save_pad():
        t = cur_file[0] or (Path(sp) if (sp := filedialog.asksaveasfilename(defaultextension=".lua")) else None)
        if not t: return
        cur_file[0] = t; t.write_text(pad.get("1.0", "end-1c"), encoding="utf-8", newline="\n")
        ed_label.set(f"{t.name} (UTF-8 No BOM)"); status.set(f"Saved {t.name}")

    def auto_fix_all():
        cnt = batch_auto_fix(findings, auto_fix_line, fix_master_order)
        if cnt: run_scan(); status.set(f"Auto-fixed {cnt} issue(s)")
        else: status.set("No auto-fixable issues found")

    def auto_fix_sel():
        if not tree.selection(): return auto_fix_all()
        f = findings[int(tree.selection()[0])]
        if f.rule_id in ("CS010", "CS011", "CS014"):
            if strip_bom(Path(f.file_path)): return (run_scan(), status.set(f"Stripped UTF-8 BOM from {Path(f.file_path).name}"))
        if f.rule_id in ("CS020", "CS021", "CS022", "CS023", "CS050", "CS060"):
            res = fix_cfg_finding(f, cfg_var.get())
            if res: return (run_scan(), status.set(res))
            return status.set(f"No auto-fix for {f.rule_id}")
        fixed = auto_fix_line(f.rule_id, pad.get(f"{f.line_num}.0", f"{f.line_num}.end"))
        if not fixed: return status.set(f"No auto-fix for {f.rule_id}")
        pad.delete(f"{f.line_num}.0", f"{f.line_num}.end"); pad.insert(f"{f.line_num}.0", fixed); save_pad(); run_scan(); status.set(f"Fixed & saved line {f.line_num}")

    ed_bar = ttk.Frame(right); ed_bar.pack(fill="x", pady=(6, 0))
    ttk.Button(ed_bar, text="Preview & Fix...", command=lambda: _open_diff_modal(root, findings[int(tree.selection()[0])], cfg_var.get(), lambda m: (run_scan(), status.set(m))) if tree.selection() else status.set("Select a finding first")).pack(side="left")
    ttk.Button(ed_bar, text="Auto-Fix Selected", command=auto_fix_sel).pack(side="left", padx=(4, 0))
    ttk.Button(ed_bar, text="Auto-Fix All", command=auto_fix_all).pack(side="left", padx=4)
    ttk.Button(ed_bar, text="Strip BOM", command=lambda: (cur_file[0] and strip_bom(cur_file[0]) and open_in_pad(str(cur_file[0]), 1))).pack(side="left", padx=4)
    ttk.Button(ed_bar, text="Save (Ctrl+S)", command=save_pad).pack(side="right")
    ttk.Button(ed_bar, text="Export...", command=lambda: (vis := [f for f in findings if sev_vars.get(f.severity, sev_vars["INFO"]).get()]) and (sp := filedialog.asksaveasfilename(defaultextension=".md", initialfile="ChitScript_Report.md")) and Path(sp).write_text(format_report(vis, "txt" if sp.endswith(".txt") else "md"), encoding="utf-8")).pack(side="right", padx=4)
    def on_sel(_e):
        if not tree.selection(): return
        f = findings[int(tree.selection()[0])]
        prob, why = get_rule_explanation(f.rule_id); detail.delete("1.0", "end"); detail.insert("1.0", f"[{f.severity}] {f.rule_id}  {Path(f.file_path).name}:{f.line_num} | {f.message}\nProblem: {prob}\nWhy OpenMW cares: {why} | Fix: {f.hint}")
        open_in_pad(f.file_path, f.line_num)
    tree.bind("<<TreeviewSelect>>", on_sel); root.bind("<Control-s>", lambda _e: save_pad())

    ctx = tk.Menu(root, tearoff=0)
    ctx.add_command(label="Open Mod Folder", command=lambda: os.startfile(str(Path(findings[int(tree.selection()[0])].file_path).parent)) if tree.selection() else None)
    ctx.add_command(label="Open Nexus Page", command=lambda: (m := re.search(r"(https://www\.nexusmods\.com/[^\s)]+)", findings[int(tree.selection()[0])].message)) and __import__("webbrowser").open(m.group(1)) if tree.selection() else None)
    ctx.add_command(label="Ignore Mod", command=lambda: (add_ignored_mod(findings[int(tree.selection()[0])].mod_name), refresh_tree()) if tree.selection() else None)
    tree.bind("<Button-3>", lambda e: (tree.selection_set(tree.identify_row(e.y)) if tree.identify_row(e.y) else None, ctx.tk_popup(e.x_root, e.y_root)))

    def refresh_tree(*_a):
        tree.delete(*tree.get_children()); q, ign, shown = search_var.get().strip().lower(), load_ignored_mods(), 0
        for i, f in enumerate(findings):
            if f.mod_name.strip().lower() in ign or not sev_vars.get(f.severity, sev_vars["INFO"]).get(): continue
            if q and q not in f"{f.rule_id} {f.mod_name} {f.file_path} {f.message}".lower(): continue
            tree.insert("", "end", iid=str(i), values=(f.severity, f.rule_id, f.mod_name, f.line_num, f.message), tags=(f.severity,)); shown += 1
        status.set(f"{shown} / {len(findings)} items")
    search_var.trace_add("write", refresh_tree)

    def run_scan():
        if scanning[0]: return
        _persist_cfg(); scanning[0] = True; tree.delete(*tree.get_children()); status.set("Scanning...")
        threading.Thread(target=lambda: (res := scan_all(Path(mods_var.get()), Path(cfg_var.get()) if cfg_var.get().strip() else None, active_only_var.get(), lambda m: root.after(0, status.set, m)), root.after(0, lambda: (findings.__setitem__(slice(None), res), _update_health(res), refresh_tree(), scanning.__setitem__(0, False)))), daemon=True).start()
    scan_btn.config(command=run_scan); root.bind("<F5>", lambda _e: run_scan())

    def _run_tool(mode):
        nb.select(tab_audit); status.set(f"Running {mode}...")
        threading.Thread(target=lambda: (res := run_extra_tool(mode, Path(mods_var.get()), Path(cfg_var.get()) if cfg_var.get().strip() else None, nexus_key[0]), root.after(0, lambda: (findings.__setitem__(slice(None), res), refresh_tree()))), daemon=True).start()

    m_grp = ttk.LabelFrame(tab_mods, text="Mod Updates & Installation", padding=10); m_grp.pack(fill="x", pady=(0, 10))
    ttk.Button(m_grp, text="Check Mod Updates (Nexus)", command=lambda: _run_tool("updates")).pack(side="left")
    ttk.Button(m_grp, text="Install / Update Mod Archive...", command=lambda: (arc := filedialog.askopenfilename(filetypes=[("Archives", "*.zip *.7z *.rar")])) and status.set(install_archive(Path(arc), Path(mods_var.get()), findings[int(tree.selection()[0])].mod_name if tree.selection() else None))).pack(side="left", padx=6)
    ttk.Button(m_grp, text="Set Nexus API Key...", command=lambda: (k := simpledialog.askstring("Nexus API Key", "Personal API Key:", initialvalue=nexus_key[0], parent=root)) is not None and (nexus_key.__setitem__(0, k.strip()), _persist_cfg(), status.set("Saved API Key"))).pack(side="left")

    lo_grp = ttk.LabelFrame(tab_mods, text="Plugins & Folder Tools", padding=10); lo_grp.pack(fill="x")
    ttk.Button(lo_grp, text="Manage Plugin Load Order...", command=lambda: _open_lo_dialog(root, cfg_var.get(), run_scan)).pack(side="left")
    ttk.Button(lo_grp, text="Compare Profiles...", command=lambda: _open_profile_diff(root, cfg_var.get())).pack(side="left", padx=(6, 0))
    def _scaffold_nat():
        nm = simpledialog.askstring("Scaffold OpenMW_NativeBridge Mod", "Mod folder & script name (e.g. CombatBridge):", parent=root)
        if nm and nm.strip(): md = scaffold_native_bridge_mod(Path(mods_var.get()), nm.strip()); run_scan(); status.set(f"Scaffolded SDK v5+ mod -> {md.name}")
    ttk.Button(lo_grp, text="Scaffold NativeBridge Mod...", command=_scaffold_nat).pack(side="left", padx=(6, 0))
    ttk.Button(lo_grp, text="Mod Folder Size & File Stats", command=lambda: _run_tool("stats")).pack(side="left", padx=6)
    ttk.Button(lo_grp, text="Open Mods Folder", command=lambda: os.startfile(mods_var.get()) if os.path.isdir(mods_var.get()) else None).pack(side="left")
    ttk.Button(lo_grp, text="Reset Ignored Mods", command=lambda: (clear_ignored_mods(), refresh_tree(), status.set("Ignored list cleared"))).pack(side="left", padx=6)
    def _cfg_snap():
        cp = Path(cfg_var.get())
        if not cp.is_file(): return
        bk = backup_openmw_cfg(cp)
        status.set(f"Saved load-order snapshot -> {bk.name}")
    def _cfg_rest():
        cp = Path(cfg_var.get())
        if not cp.is_file(): return
        bdir = cp.parent / "chitscript_cfg_backups"
        if sp := filedialog.askopenfilename(initialdir=str(bdir if bdir.is_dir() else cp.parent), title="Restore openmw.cfg Snapshot", filetypes=[("CFG Backup", "*.bak *.cfg")]):
            shutil.copy2(sp, cp); run_scan(); status.set(f"Restored {Path(sp).name} -> {cp.name}")
    def _pkg_mod():
        md = Path(mods_var.get())
        if not md.is_dir(): return
        if sp := filedialog.asksaveasfilename(defaultextension=".zip", initialfile=f"{md.name}-Release.zip", filetypes=[("ZIP Archive", "*.zip")]):
            n = package_mod_release(md, Path(sp)); status.set(f"Packaged {n} clean file(s) -> {Path(sp).name}")
    ttk.Button(lo_grp, text="Backup cfg", command=_cfg_snap).pack(side="left")
    ttk.Button(lo_grp, text="Restore cfg...", command=_cfg_rest).pack(side="left", padx=(6, 0))
    ttk.Button(lo_grp, text="Package Mod .zip...", command=_pkg_mod).pack(side="left", padx=(6, 0))
    def _exp_pack():
        if d := filedialog.askdirectory(title="Select Output Folder for Modpack Bundle & SVG Badge"):
            cp = Path(cfg_var.get()) if cfg_var.get().strip() else None
            files = export_modpack_bundle(Path(d), cp, findings, health_state[0])
            status.set(f"Exported {", ".join(files)} -> {Path(d).name}")
    ttk.Button(lo_grp, text="Export Modpack...", command=_exp_pack).pack(side="left", padx=(6, 0))
    health_state = [compute_health_score([], "default"), None]
    h_grp = ttk.LabelFrame(tab_diag, text="Modlist Health Score & History", padding=10); h_grp.pack(fill="x", pady=(0, 10))
    h_lbl = ttk.Label(h_grp, text="Overall Health: --/100 (Run Scan F5 to compute)", font=("Consolas", 10, "bold")); h_lbl.pack(anchor="w")
    h_cats = ttk.Label(h_grp, text="Lua Scripts: -- | Load Order: -- | File Paths: -- | Dependencies: -- | Encoding/NativeLoader: --", font=("Consolas", 9)); h_cats.pack(anchor="w", pady=(2, 6))
    def _update_health(items):
        prof = Path(cfg_var.get()).parent.name if cfg_var.get().strip() else Path(mods_var.get()).name
        sc = compute_health_score(items, prof); dl = record_and_compare_history(sc); health_state[:] = [sc, dl]
        d_txt = f" ({dl['overall_delta']:+d} vs prev)" if dl else " (first scan)"
        h_lbl.config(text=f"Overall Health: {sc['overall']}/100{d_txt}  |  {sc['counts']['ERROR']} Errors, {sc['counts']['WARN']} Warnings, {sc['counts']['INFO']} Info")
        h_cats.config(text=" | ".join(f"{k}: {v}/100" for k, v in sc["categories"].items()))
    def _export_health():
        sp = filedialog.asksaveasfilename(defaultextension=".md", initialfile="ChitScript_Health_Report.md", filetypes=[("Markdown", "*.md"), ("JSON", "*.json")])
        if sp: Path(sp).write_text(format_health_report(health_state[0], findings, health_state[1], "json" if sp.endswith(".json") else "md"), encoding="utf-8"); status.set(f"Exported {Path(sp).name}")
    ttk.Button(h_grp, text="Export Health Report (.md / .json)...", command=_export_health).pack(side="left")

    p_grp = ttk.LabelFrame(tab_diag, text="Paths & Configuration", padding=10); p_grp.pack(fill="x", pady=(0, 10))
    for lbl, var, is_dir in [("Mods Folder:", mods_var, True), ("openmw.cfg:", cfg_var, False)]:
        row = ttk.Frame(p_grp); row.pack(fill="x", pady=3); ttk.Label(row, text=lbl, width=12).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=4)
        ttk.Button(row, text="Browse...", command=(lambda v=var: v.set(filedialog.askdirectory() or v.get())) if is_dir else (lambda v=var: v.set(filedialog.askopenfilename() or v.get()))).pack(side="left")
    def _auto_detect():
        dm, dc = auto_detect_openmw_paths()
        if dm: mods_var.set(dm)
        if dc: cfg_var.set(dc)
        b = find_binaries(mods_var.get(), cfg_var.get())
        omw_exe[0], omw_lnch[0] = b["openmw"], b["launcher"]
        run_scan()
        status.set(f"Auto-detected: {Path(dc).name if dc else 'no cfg'} | Mods: {Path(dm).name if dm else 'none'}")
    def _check_updates():
        status.set("Checking GitHub releases...")
        def _bg():
            res = check_github_updates, watch_openmw_log_once, auto_check_and_patch()
            def _ui():
                if res["error"] and not res["chitscript"]:
                    status.set(f"Update check offline: {res['error'][:60]}")
                    return
                cs_v = res["chitscript"] or APP_VERSION
                nl_v = res["nativeloader"] or "unknown"
                flag = " (NEW!)" if cs_v != APP_VERSION else " (up to date)"
                status.set(f"ChitScript: v{APP_VERSION} | Latest: v{cs_v}{flag} | NativeLoader: v{nl_v}")
            root.after(0, _ui)
        threading.Thread(target=_bg, daemon=True).start()
    p_bar = ttk.Frame(p_grp); p_bar.pack(fill="x", pady=(4, 0))
    ttk.Button(p_bar, text="Auto-Detect Paths", command=_auto_detect).pack(side="right")
    ttk.Button(p_bar, text="Check Updates", command=_check_updates).pack(side="right", padx=(0, 6))

    d_grp = ttk.LabelFrame(tab_diag, text="Deep Diagnostics & Batch Repairs", padding=10); d_grp.pack(fill="x", pady=(0, 10))
    ttk.Button(d_grp, text="Analyze openmw.log Crashes", command=lambda: _run_tool("log")).pack(side="left")
    def _scan_nat_snap():
        if sp := filedialog.askopenfilename(title="Select OpenMW_Monitor_Snapshot.txt", filetypes=[("Monitor Snapshot", "*.txt")]):
            res = analyze_native_snapshot(Path(sp), Path(mods_var.get())); findings.__setitem__(slice(None), res); nb.select(tab_audit); refresh_tree(); status.set(f"Analyzed snapshot: {Path(sp).name}")
    ttk.Button(d_grp, text="Analyze Native Snapshot...", command=_scan_nat_snap).pack(side="left", padx=(6, 0))
    def _verify_nat():
        res = verify_native_deployment()
        if not res: res = [Finding("INFO", "NAT00", "NativeLoader", ".", 1, "All deployed OpenMW_NativeLoader binaries, Lua bridge scripts, and overlay_config.ini passed 100/100.", "No action needed.")]
        findings.__setitem__(slice(None), res); nb.select(tab_audit); refresh_tree(); status.set(f"Self-check complete ({len(res)} result(s))")
    ttk.Button(d_grp, text="Verify NativeLoader Install", command=_verify_nat).pack(side="left", padx=(6, 0))
    ttk.Button(d_grp, text="Overlay Config...", command=lambda: _open_overlay_customizer(root, status)).pack(side="left", padx=(6, 0))
    def _scan_tel():
        if sp := filedialog.askopenfilename(title="Select overlay_telemetry.csv", filetypes=[("Overlay Telemetry CSV", "*.csv")]):
            res = analyze_overlay_telemetry(Path(sp)); findings.__setitem__(slice(None), res); nb.select(tab_audit); refresh_tree(); status.set(f"Analyzed telemetry: {Path(sp).name}")
    ttk.Button(d_grp, text="Analyze Telemetry (.csv)...", command=_scan_tel).pack(side="left", padx=(6, 0))
    def _self_chk():
        res = verify_native_deployment()
        sc = compute_health_score(res, "NativeLoader")
        findings.__setitem__(slice(None), res); nb.select(tab_audit); refresh_tree()
        status.set(f"NativeLoader Self-Check: {sc['overall']}/100 ({len(res)} finding(s))")
    ttk.Button(d_grp, text="Self-Check NativeLoader", command=_self_chk).pack(side="left", padx=(6, 0))
    ttk.Button(d_grp, text="Live OpenMW", command=lambda: _open_live_openmw(root, ed)).pack(side="left", padx=(6, 0))
    ttk.Button(d_grp, text="Check VFS File Overrides", command=lambda: _run_tool("vfs")).pack(side="left", padx=6)
    def _export_vfs():
        sm = summarize_vfs_conflicts(Path(mods_var.get()), Path(cfg_var.get()) if cfg_var.get().strip() else None)
        sp = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="ChitScript_VFS_Conflicts.csv", filetypes=[("CSV Table", "*.csv"), ("Markdown Report", "*.md")])
        if sp: Path(sp).write_text(format_vfs_matrix(sm, "md" if sp.endswith(".md") else "csv"), encoding="utf-8"); status.set(f"Exported {sm['total_overrides']} VFS overrides -> {Path(sp).name}")
    ttk.Button(d_grp, text="Export VFS Matrix...", command=_export_vfs).pack(side="left", padx=(0, 6))
    ttk.Button(d_grp, text="Inspect Savegames (.omwsave)", command=lambda: _run_tool("saves")).pack(side="left")
    watch_var = tk.BooleanVar(value=False)
    watch_off = [0]
    def _poll_log():
        if watch_var.get():
            cp = Path(cfg_var.get()) if cfg_var.get().strip() else None
            watch_off[0], hit = watch_openmw_log_once(cp, watch_off[0])
            if hit:
                fp_hit, ln_hit, msg_hit = hit
                open_in_pad(fp_hit, ln_hit)
                status.set(f"Live Log Error -> {Path(fp_hit).name}:{ln_hit} | {msg_hit[:65]}")
        root.after(1500, _poll_log)
    ttk.Checkbutton(d_grp, text="Watch openmw.log", variable=watch_var, command=lambda: watch_off.__setitem__(0, 0)).pack(side="left", padx=(6, 0))
    root.after(1500, _poll_log)
    ttk.Button(d_grp, text="Batch Fix Preview...", command=lambda: _open_batch_preview(root, findings, cfg_var.get(), lambda n: (run_scan(), status.set(f"Applied {n} previewed fix(es)")))).pack(side="left", padx=(6, 0))
    def _self_heal_dir():
        if d := filedialog.askdirectory(title="Select Mod Folder to Auto-Check & Patch"):
            res = auto_check_and_patch(Path(d))
            findings.__setitem__(slice(None), res["after"]); nb.select(tab_audit); refresh_tree()
            status.set(f"Self-healed {res['patched']} issue(s) in {Path(d).name}" if not res["rolled_back"] else "Rolled back patch due to post-check error")
    ttk.Button(d_grp, text="Auto-Check & Patch...", command=_self_heal_dir).pack(side="left", padx=(6, 0))
    ttk.Button(d_grp, text="Auto-Fix All Safe Issues", command=lambda: (cnt := batch_auto_fix(findings, auto_fix_line, fix_master_order)) and (run_scan(), status.set(f"Auto-fixed {cnt} issue(s)"))).pack(side="left", padx=6)
    ttk.Button(d_grp, text="Fix All BOMs", command=lambda: (fixed := sum(1 for p in {Path(f.file_path) for f in findings if f.rule_id in ("CS010", "CS011", "CS014")} if strip_bom(p))) and (run_scan(), status.set(f"Fixed {fixed} BOM(s)"))).pack(side="left")

    c_grp = ttk.LabelFrame(tab_diag, text="Quick File Editors & Shortcuts", padding=10); c_grp.pack(fill="x")
    ttk.Button(c_grp, text="Edit openmw.cfg", command=lambda: open_in_pad(cfg_var.get(), 1)).pack(side="left")
    ttk.Button(c_grp, text="Edit settings.cfg", command=lambda: open_in_pad(str(Path.home() / "Documents/My Games/OpenMW/settings.cfg"), 1)).pack(side="left", padx=6)
    ttk.Button(c_grp, text="Edit custom_rules.json", command=lambda: open_in_pad(str(ensure_custom_rules()), 1)).pack(side="left")
    ttk.Button(c_grp, text="Test Custom Rule...", command=lambda: _open_rule_tester(root)).pack(side="left", padx=(6, 0))
    ttk.Button(c_grp, text="Backup openmw.cfg", command=lambda: (cp := Path(cfg_var.get())).is_file() and (shutil.copy2(cp, cp.with_name(f"openmw.cfg.{datetime.now().strftime('%Y%m%d_%H%M%S')}.bak")), status.set("Config backed up"))).pack(side="left", padx=6)
    ttk.Button(c_grp, text="Restore .bak Backup...", command=lambda: _open_backup_manager(root, mods_var.get(), cfg_var.get(), lambda m: (run_scan(), status.set(m)))).pack(side="left", padx=(0, 6))
    ttk.Button(c_grp, text="Open Saves Folder", command=lambda: (sv := Path.home() / "Documents/My Games/OpenMW/saves").is_dir() and os.startfile(str(sv))).pack(side="left")

    foot = ttk.Frame(root, padding=(10, 4)); foot.pack(fill="x"); ttk.Label(foot, textvariable=status).pack(side="left")
    root.mainloop()

def _attach_parent_console():
    if os.name == "nt" and (sys.stdout is None or sys.stderr is None):
        try:
            import ctypes
            if ctypes.windll.kernel32.AttachConsole(-1):
                sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1)
                sys.stderr = open("CONOUT$", "w", encoding="utf-8", buffering=1)
        except Exception:
            pass

if __name__ == "__main__":
    if any(a in ("--cli", "-h", "--help") for a in sys.argv[1:]):
        _attach_parent_console()
        sys.exit(run_cli_audit(sys.argv[1:]))
    det_m, det_c = auto_detect_openmw_paths()
    dm = det_m or (r"C:\Morrowind Remastered\mods" if os.path.isdir(r"C:\Morrowind Remastered\mods") else os.getcwd())
    dc = det_c or (r"C:\Morrowind Remastered\profiles\OpenMW\openmw.cfg" if os.path.isfile(r"C:\Morrowind Remastered\profiles\OpenMW\openmw.cfg") else "")
    launch_app(dm, dc)
