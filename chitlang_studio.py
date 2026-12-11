import os, subprocess, threading, tkinter as tk
from tkinter import ttk, filedialog, messagebox

def setup_chitlang_studio_tab(nb, get_mods_dir):
    tab = ttk.Frame(nb, padding=8)
    nb.add(tab, text="  ChitLang Studio  ")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    default_chit = os.path.join(base_dir, "examples_kinetic_feel.chit")
    cur_file = tk.StringVar(value=default_chit if os.path.exists(default_chit) else "")

    def find_chit_exe():
        for cand in (os.path.join(base_dir, "dist", "chitlang.exe"), os.path.join(base_dir, "chitlang.exe"), "chitlang.exe", "chit"):
            if os.path.exists(cand) or cand in ("chitlang.exe", "chit"):
                return cand
        return "chitlang.exe"

    bar = ttk.Frame(tab)
    bar.pack(fill="x", pady=(0, 6))
    ttk.Label(bar, text=".chit File:").pack(side="left", padx=(0, 4))
    ttk.Entry(bar, textvariable=cur_file, width=54).pack(side="left", fill="x", expand=True, padx=(0, 6))

    paned = ttk.PanedWindow(tab, orient="vertical")
    paned.pack(fill="both", expand=True)

    ed_wrap = ttk.Frame(paned)
    log_wrap = ttk.Frame(paned)
    paned.add(ed_wrap, weight=14)
    paned.add(log_wrap, weight=5)

    ed_sb = ttk.Scrollbar(ed_wrap, orient="vertical")
    editor = tk.Text(ed_wrap, wrap="none", font=("Consolas", 10), bg="#141820", fg="#e6edf3",
                     insertbackground="#58a6ff", selectbackground="#264f78", undo=True, yscrollcommand=ed_sb.set)
    ed_sb.config(command=editor.yview)
    ed_sb.pack(side="right", fill="y")
    editor.pack(fill="both", expand=True)

    editor.tag_configure("kw", foreground="#ff7b72")
    editor.tag_configure("native", foreground="#d2a8ff")
    editor.tag_configure("evt", foreground="#79c0ff")
    editor.tag_configure("cmt", foreground="#8b949e")
    editor.tag_configure("str", foreground="#a5d6ff")

    log_sb = ttk.Scrollbar(log_wrap, orient="vertical")
    console = tk.Text(log_wrap, height=7, wrap="word", font=("Consolas", 9), bg="#0d1117", fg="#7ee787",
                      state="disabled", yscrollcommand=log_sb.set)
    log_sb.config(command=console.yview)
    log_sb.pack(side="right", fill="y")
    console.pack(fill="both", expand=True)

    def log_out(msg):
        console.config(state="normal")
        console.insert("end", msg.rstrip() + "\n")
        console.see("end")
        console.config(state="disabled")

    def highlight_syntax(_evt=None):
        for tag in ("kw", "native", "evt", "cmt", "str"):
            editor.tag_remove(tag, "1.0", "end")
        lines = editor.get("1.0", "end-1c").splitlines()
        for idx, line in enumerate(lines, 1):
            stripped = line.lstrip()
            if stripped.startswith("#") or stripped.startswith("//"):
                editor.tag_add("cmt", f"{idx}.0", f"{idx}.end")
                continue
            for kw in ("mod ", "version ", "import ", "from ", "class ", "def ", "if ", "elif ", "else:", "for ", "while ", "guard ", "state ", "say "):
                pos = line.find(kw)
                if pos >= 0:
                    editor.tag_add("kw", f"{idx}.{pos}", f"{idx}.{pos + len(kw.strip())}")
            for nat in ("cpp_native", "raw_lua"):
                pos = line.find(nat)
                if pos >= 0:
                    editor.tag_add("native", f"{idx}.{pos}", f"{idx}.{pos + len(nat)}")
            for ev in ("on hit", "on key", "every "):
                pos = line.find(ev)
                if pos >= 0:
                    editor.tag_add("evt", f"{idx}.{pos}", f"{idx}.{pos + len(ev.strip())}")

    editor.bind("<KeyRelease>", highlight_syntax)

    def load_file(path=None):
        p = path or cur_file.get().strip()
        if p and os.path.exists(p):
            cur_file.set(p)
            with open(p, "r", encoding="utf-8-sig") as f:
                editor.delete("1.0", "end")
                editor.insert("1.0", f.read())
            highlight_syntax()
            log_out(f"[LOADED] {p}")

    def save_file():
        p = cur_file.get().strip()
        if not p:
            p = filedialog.asksaveasfilename(defaultextension=".chit", filetypes=[("ChitLang Script", "*.chit")])
            if not p:
                return False
            cur_file.set(p)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(editor.get("1.0", "end-1c") + "\n")
        log_out(f"[SAVED] {p}")
        return True

    def open_dialog():
        p = filedialog.askopenfilename(initialdir=base_dir, filetypes=[("ChitLang Script", "*.chit"), ("All Files", "*.*")])
        if p:
            load_file(p)

    def new_scaffold():
        p = filedialog.asksaveasfilename(initialdir=base_dir, defaultextension=".chit", filetypes=[("ChitLang Script", "*.chit")])
        if not p:
            return
        name = os.path.splitext(os.path.basename(p))[0]
        tpl = f'mod "{name}" version "1.0.0"\nimport math, entity, combat, world, native, ui\n\non key("G"):\n    say "{name} active @ {{native.fps()}} FPS!"\n'
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(tpl)
        load_file(p)

    def run_chit_cmd(args, reload_after=False):
        if not save_file():
            return
        exe = find_chit_exe()
        cmd = [exe] + args
        log_out(f"> {' '.join(cmd)}")
        def worker():
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, cwd=base_dir)
                out = (proc.stdout or "") + (proc.stderr or "")
                tab.after(0, lambda: log_out(out.strip() or f"[EXIT {proc.returncode}]"))
                if reload_after and proc.returncode == 0:
                    tab.after(0, load_file)
            except Exception as ex:
                tab.after(0, lambda: log_out(f"[ERR] {ex}"))
        threading.Thread(target=worker, daemon=True).start()

    ttk.Button(bar, text="New...", command=new_scaffold).pack(side="left", padx=2)
    ttk.Button(bar, text="Open...", command=open_dialog).pack(side="left", padx=2)
    ttk.Button(bar, text="Save", command=save_file).pack(side="left", padx=2)

    actions = ttk.Frame(tab)
    actions.pack(fill="x", pady=(6, 0))
    ttk.Button(actions, text="Format (chit fmt)", command=lambda: run_chit_cmd(["fmt", cur_file.get()], reload_after=True)).pack(side="left", padx=(0, 4))
    ttk.Button(actions, text="Lint (chit lint)", command=lambda: run_chit_cmd(["lint", cur_file.get()])).pack(side="left", padx=4)
    ttk.Button(actions, text="Audit 100/100 (chit audit)", command=lambda: run_chit_cmd(["audit", cur_file.get()])).pack(side="left", padx=4); ttk.Button(actions, text="Emit Lua (chit emit)", command=lambda: run_chit_cmd(["emit", cur_file.get()])).pack(side="left", padx=4)
    ttk.Button(actions, text="Compile Mod (chit build)", command=lambda: run_chit_cmd(["build", cur_file.get(), get_mods_dir()])).pack(side="left", padx=4)
    ttk.Button(actions, text="Build & Launch Game (chit dev)", command=lambda: run_chit_cmd(["dev", cur_file.get(), get_mods_dir()])).pack(side="right")

    if os.path.exists(default_chit):
        load_file(default_chit)