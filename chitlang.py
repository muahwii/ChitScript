from chitlang_stdlib import STDLIB_MODULES
import pathlib, re

class ChitLangError(Exception):
    pass

def _transpile_expr(expr: str) -> str:
    expr = expr.strip()
    # Python list comprehension: [map_expr for var in iter_expr if cond_expr]
    m_comp = re.match(r'^\[(.+?)\s+for\s+([A-Za-z_]\w*)\s+in\s+(.+?)(?:\s+if\s+(.+))?\]$', expr)
    if m_comp:
        map_e, var, it_e, cond_e = m_comp.groups()
        it_lua = _transpile_expr(it_e)
        map_lua = _transpile_expr(map_e)
        if cond_e:
            cond_lua = _transpile_expr(cond_e)
            return f"(function() local _r = {{}}; for _, {var} in ipairs({it_lua}) do if {cond_lua} then _r[#_r+1] = {map_lua} end end; return _r end)()"
        return f"(function() local _r = {{}}; for _, {var} in ipairs({it_lua}) do _r[#_r+1] = {map_lua} end; return _r end)()"

    # Python ternary: a if cond else b
    m_tern = re.match(r'^(.+?)\s+if\s+(.+?)\s+else\s+(.+)$', expr)
    if m_tern and not expr.startswith("if "):
        a_e, c_e, b_e = m_tern.groups()
        return f"(({_transpile_expr(c_e)}) and ({_transpile_expr(a_e)}) or ({_transpile_expr(b_e)}))"

    expr = re.sub(r'\bTrue\b', 'true', expr)
    expr = re.sub(r'\bFalse\b', 'false', expr)
    expr = re.sub(r'\bNone\b', 'nil', expr)
    expr = re.sub(r'\blen\(([^)]+)\)', r'(#(\1))', expr)
    expr = re.sub(r'\bstr\(([^)]+)\)', r'tostring(\1)', expr)
    expr = re.sub(r'\bint\(([^)]+)\)', r'math.floor(tonumber(\1) or 0)', expr)
    expr = re.sub(r'\bfloat\(([^)]+)\)', r'(tonumber(\1) or 0.0)', expr)
    expr = re.sub(r'\bclamp\(([^,]+),\s*([^,]+),\s*([^)]+)\)', r'math.min(\3, math.max(\2, \1))', expr)
    expr = re.sub(r'\bdistance\(([^,]+),\s*([^)]+)\)', r'((\1.position - \2.position):length())', expr)
    expr = re.sub(r'\bnearby_actors\(([^)]+)\)', r'(function() local _o = {}; for _, _a in ipairs(nearby.actors) do if _a:isValid() and _a.id ~= self.id and (_a.position - self.position):length() <= (\1) then _o[#_o+1] = _a end end; return _o end)()', expr)
    expr = re.sub(r'\bnative\s+fps\(\)', '((I.OpenMWNative and I.OpenMWNative.getDirectFps) and I.OpenMWNative.getDirectFps() or 0)', expr)
    expr = re.sub(r'\bnative\s+ping\(([^)]*)\)', r'((I.OpenMWNative and I.OpenMWNative.pingDirectC) and I.OpenMWNative.pingDirectC(\1) or "")', expr)
    expr = re.sub(r'\bnative\s+rva\(([^)]+)\)', r'((I.OpenMWNative and I.OpenMWNative.invokeRva) and I.OpenMWNative.invokeRva(\1) or "")', expr)
    expr = re.sub(r'\b([A-Za-z_]\w*)\.valid\b', r'(\1 ~= nil and \1:isValid())', expr)
    expr = re.sub(r'\bplayer\.hp_pct\b', '(types.Actor.stats.dynamic.health(self).current / math.max(1, types.Actor.stats.dynamic.health(self).base))', expr)
    expr = re.sub(r'\bplayer\.hp\b', 'types.Actor.stats.dynamic.health(self).current', expr)
    expr = re.sub(r'\bplayer\.stamina\b', 'types.Actor.stats.dynamic.fatigue(self).current', expr)
    expr = re.sub(r'\bplayer\.magicka\b', 'types.Actor.stats.dynamic.magicka(self).current', expr)
    expr = re.sub(r'\bplayer\.pos\b', 'self.position', expr)
    expr = re.sub(r'\b([A-Za-z_]\w*)\.hp\b', r'((\1 and \1:isValid()) and types.Actor.stats.dynamic.health(\1).current or 0)', expr)
    expr = re.sub(r'\bray\.hit\b', '(_ray ~= nil and _ray.hit == true)', expr)
    expr = re.sub(r'\bray\.pos\b', '(_ray and _ray.hitPos or self.position)', expr)
    expr = re.sub(r'\bray\.target\b', '(_ray and _ray.hitObject or nil)', expr)
    return expr.replace("&&", " and ").replace("||", " or ").replace("!=", "~=")

def _transpile_fstring(tmpl: str) -> str:
    parts, pos = [], 0
    for m in re.finditer(r'\{([^}]+)\}', tmpl):
        if m.start() > pos:
            parts.append('"' + tmpl[pos:m.start()].replace('"', '\\"') + '"')
        parts.append(f'tostring({_transpile_expr(m.group(1))})')
        pos = m.end()
    if pos < len(tmpl):
        parts.append('"' + tmpl[pos:].replace('"', '\\"') + '"')
    return " .. ".join(parts) if parts else '""'
def _parse_indented_blocks(lines: list[str]) -> list[tuple[int, str]]:
    out = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("//"):
            continue
        indent = len(raw) - len(raw.lstrip(" \t"))
        out.append((indent, stripped))
    return out

def _compile_stmt_list(items: list[tuple[int, str]], base_indent: int, lua_indent: str, state: dict, state_vars: set[str]) -> list[str]:
    out = []
    i = 0
    match_var = None
    first_case = True
    while i < len(items):
        ind, s = items[i]
        if ind < base_indent:
            break
        # Collect child block if line ends with ':'
        children = []
        if s.endswith(":"):
            j = i + 1
            while j < len(items) and items[j][0] > ind:
                children.append(items[j])
                j += 1
            next_i = j
        else:
            next_i = i + 1

        if s == "pass":
            out.append(f"{lua_indent}-- pass")
        elif s.startswith("guard "):
            out.append(f"{lua_indent}if not ({_transpile_expr(s[6:])}) then return end")
        elif s.startswith("return "):
            out.append(f"{lua_indent}return {_transpile_expr(s[7:])}")
        elif s == "return":
            out.append(f"{lua_indent}return")
        elif s.startswith("if ") and s.endswith(":"):
            out.append(f"{lua_indent}if {_transpile_expr(s[3:-1])} then")
            out.extend(_compile_stmt_list(children, ind + 1, lua_indent + "    ", state, state_vars))
            # Check for chained elif / else at same indent
            while next_i < len(items) and items[next_i][0] == ind and (items[next_i][1].startswith("elif ") or items[next_i][1] == "else:"):
                br = items[next_i][1]
                br_children = []
                k = next_i + 1
                while k < len(items) and items[k][0] > ind:
                    br_children.append(items[k])
                    k += 1
                next_i = k
                if br.startswith("elif "):
                    out.append(f"{lua_indent}elseif {_transpile_expr(br[5:-1])} then")
                else:
                    out.append(f"{lua_indent}else")
                out.extend(_compile_stmt_list(br_children, ind + 1, lua_indent + "    ", state, state_vars))
            out.append(f"{lua_indent}end")
        elif s.startswith("for ") and s.endswith(":"):
            m_for = re.match(r'^for\s+([A-Za-z_]\w*)\s+in\s+range\(([^,)]+)(?:,\s*([^)]+))?\):$', s)
            if m_for:
                v, a, b = m_for.groups()
                start_e = _transpile_expr(a) if b else "0"
                end_e = f"({_transpile_expr(b)}) - 1" if b else f"({_transpile_expr(a)}) - 1"
                out.append(f"{lua_indent}for {v} = {start_e}, {end_e} do")
            else:
                m_it = re.match(r'^for\s+([A-Za-z_]\w*)\s+in\s+(.+):$', s)
                if not m_it: raise ChitLangError(f"Invalid for loop: {s}")
                out.append(f"{lua_indent}for _, {m_it.group(1)} in ipairs({_transpile_expr(m_it.group(2))}) do")
            out.extend(_compile_stmt_list(children, ind + 1, lua_indent + "    ", state, state_vars))
            out.append(f"{lua_indent}end")
        elif s.startswith("while ") and s.endswith(":"):
            out.append(f"{lua_indent}while {_transpile_expr(s[6:-1])} do")
            out.extend(_compile_stmt_list(children, ind + 1, lua_indent + "    ", state, state_vars))
            out.append(f"{lua_indent}end")
        elif s.startswith("match ") and s.endswith(":"):
            match_var = f"_match_{i}"
            out.append(f"{lua_indent}local {match_var} = {_transpile_expr(s[6:-1])}")
            first_case = True
            for c_ind, c_str in children:
                if c_str.startswith("case ") and c_str.endswith(":"):
                    pat = c_str[5:-1].strip()
                    c_body = [x for x in children if x[0] > c_ind]
                    if pat == "_":
                        out.append(f"{lua_indent}else")
                    else:
                        kw = "if" if first_case else "elseif"
                        first_case = False
                        out.append(f"{lua_indent}{kw} {match_var} == {_transpile_expr(pat)} then")
                    out.extend(_compile_stmt_list(c_body, c_ind + 1, lua_indent + "    ", state, state_vars))
            out.append(f"{lua_indent}end")
        elif s.startswith("say "):
            out.append(f"{lua_indent}ui.showMessage({_transpile_fstring(s[4:].strip().strip('\"'))})")
        elif s.startswith("print(") and s.endswith(")"):
            inner = s[6:-1].strip()
            if (inner.startswith('f"') and inner.endswith('"')) or (inner.startswith('"') and inner.endswith('"')):
                out.append(f"{lua_indent}print({_transpile_fstring(inner.lstrip('f').strip('\"'))})")
            else:
                out.append(f"{lua_indent}print({_transpile_expr(inner)})")
        elif s.startswith("banner(") and s.endswith(")"):
            out.append(f"{lua_indent}if I.OpenMWNative and I.OpenMWNative.showOverlayBanner then I.OpenMWNative.showOverlayBanner({_transpile_expr(s[7:-1])}) end")
        elif s.startswith("sound(") and s.endswith(")"):
            state["uses_ambient"] = True
            out.append(f"{lua_indent}ambient.playSound({_transpile_expr(s[6:-1])})")
        elif s.startswith("heal(") and s.endswith(")"):
            amt = _transpile_expr(s[5:-1])
            out.append(f"{lua_indent}local _hs = types.Actor.stats.dynamic.health(self); _hs.current = math.min(_hs.base, _hs.current + ({amt}))")
        elif s.startswith("damage(") and s.endswith(")"):
            state["uses_damage"] = True
            t_arg, d_arg = [a.strip() for a in s[7:-1].split(",", 1)]
            out.append(f'{lua_indent}core.sendGlobalEvent("_ChitDamage", {{ target = {_transpile_expr(t_arg)}, amount = {_transpile_expr(d_arg)} }})')
        elif s.startswith("raycast(") and s.endswith(")"):
            state["uses_raycast"] = True
            dist = _transpile_expr(s[8:-1])
            out += [f"{lua_indent}local _camPos = camera.getPosition()", f"{lua_indent}local _camDir = camera.viewportToWorldVector(util.vector2(0.5, 0.5))", f"{lua_indent}local _ray = nearby.castRenderingRay(_camPos, _camPos + _camDir * ({dist}), {{ ignore = self.object }})"]
        elif s.startswith("spawn(") and s.endswith(")"):
            state["uses_spawn"] = True
            args = [a.strip() for a in s[6:-1].split(",", 1)]
            pos_expr = _transpile_expr(args[1]) if len(args) > 1 else "self.position"
            out.append(f'{lua_indent}core.sendGlobalEvent("_ChitSpawn", {{ recordId = {_transpile_expr(args[0])}, pos = {pos_expr}, cellName = self.cell and self.cell.name or "" }})')
        elif s.startswith("give(") and s.endswith(")"):
            state["uses_give"] = True
            args = [a.strip() for a in s[5:-1].split(",", 1)]
            cnt = _transpile_expr(args[1]) if len(args) > 1 else "1"
            out.append(f'{lua_indent}core.sendGlobalEvent("_ChitGive", {{ target = self.object, recordId = {_transpile_expr(args[0])}, count = {cnt} }})')
        elif s.startswith("native rumble(") and s.endswith(")"):
            out.append(f"{lua_indent}if I.OpenMWNative and I.OpenMWNative.rumble then I.OpenMWNative.rumble({s[14:-1]}) end")
        elif s.startswith("native hitstop(") and s.endswith(")"):
            out.append(f"{lua_indent}if I.OpenMWNative and I.OpenMWNative.hitstop then I.OpenMWNative.hitstop({s[15:-1]}) end")
        elif s.startswith("native cmd(") and s.endswith(")"):
            out.append(f"{lua_indent}if I.OpenMWNative and I.OpenMWNative.sendPluginCommand then I.OpenMWNative.sendPluginCommand({s[11:-1]}) end")
        elif re.match(r'^([A-Za-z_]\w*)\s*(\+=|-=|\*=|/=)\s*(.+)$', s):
            m_aug = re.match(r'^([A-Za-z_]\w*)\s*(\+=|-=|\*=|/=)\s*(.+)$', s)
            v, op, rhs = m_aug.groups()
            target_v = f"_state.{v}" if v in state_vars else v
            out.append(f"{lua_indent}{target_v} = {target_v} {op[0]} ({_transpile_expr(rhs)})")
        elif re.match(r'^([A-Za-z_]\w*)\s*=\s*(.+)$', s):
            m_asg = re.match(r'^([A-Za-z_]\w*)\s*=\s*(.+)$', s)
            v, rhs = m_asg.groups()
            if v in state_vars:
                out.append(f"{lua_indent}_state.{v} = {_transpile_expr(rhs)}")
            else:
                out.append(f"{lua_indent}local {v} = {_transpile_expr(rhs)}")
        else:
            out.append(f"{lua_indent}{_transpile_expr(s)}")
        i = next_i
    return out
def _expand_includes(source: str, base_dir: pathlib.Path | None = None, seen: set | None = None) -> str:
    seen = seen if seen is not None else set()
    out = []
    for line in source.splitlines():
        m_inc = re.match(r'^include\s+"([^"]+)"$', line.strip())
        if m_inc and base_dir:
            inc_path = (base_dir / m_inc.group(1)).resolve()
            if inc_path.exists() and str(inc_path) not in seen:
                seen.add(str(inc_path))
                out.append(_expand_includes(inc_path.read_text(encoding="utf-8"), inc_path.parent, seen))
                continue
        out.append(line)
    return "\n".join(out)

def compile_chit(source: str, default_mod: str = "ChitLangMod", base_dir: pathlib.Path | None = None) -> dict:
    source = _expand_includes(source, base_dir)
    mod_name, version = default_mod, "1.0.0"
    state_defaults, state_vars = {}, set()
    imported_mods, from_imports = [], []
    top_locals, helper_funcs, class_defs, cpp_funcs, player_handlers, global_handlers, timers, key_handlers = [], [], [], [], [], [], [], []
    state = {"uses_raycast": False, "uses_spawn": False, "uses_give": False, "uses_ambient": False, "uses_damage": False}

    items = _parse_indented_blocks(source.splitlines())
    i = 0
    while i < len(items):
        ind, s = items[i]
        m_mod = re.match(r'^mod\s+"([^"]+)"(?:\s+version\s+"([^"]+)")?$', s)
        if m_mod:
            mod_name = re.sub(r'[^A-Za-z0-9_]', '', m_mod.group(1)) or default_mod
            version = m_mod.group(2) or "1.0.0"
            i += 1; continue
        m_imp = re.match(r'^import\s+([A-Za-z0-9_,\s]+)$', s)
        if m_imp:
            for mod_tok in [x.strip() for x in m_imp.group(1).split(",") if x.strip()]:
                if mod_tok not in STDLIB_MODULES:
                    raise ChitLangError(f"Unknown stdlib module: '{mod_tok}'")
                if mod_tok not in imported_mods:
                    imported_mods.append(mod_tok)
            i += 1
            continue
        m_fimp = re.match(r'^from\s+([A-Za-z_]\w*)\s+import\s+([A-Za-z0-9_,\s]+)$', s)
        if m_fimp:
            mod_tok = m_fimp.group(1)
            if mod_tok not in STDLIB_MODULES:
                raise ChitLangError(f"Unknown stdlib module: '{mod_tok}'")
            if mod_tok not in imported_mods:
                imported_mods.append(mod_tok)
            for sym in [x.strip() for x in m_fimp.group(2).split(",") if x.strip()]:
                from_imports.append((mod_tok, sym))
            i += 1
            continue
        m_st = re.match(r'^state\s+([A-Za-z_]\w*)\s*=\s*(.+)$', s)
        if m_st:
            state_vars.add(m_st.group(1))
            state_defaults[m_st.group(1)] = _transpile_expr(m_st.group(2))
            i += 1; continue

        m_top_asg = re.match(r'^([A-Za-z_]\w*)\s*=\s*(.+)$', s)
        if m_top_asg and not s.endswith(":"):
            top_locals.append(f"local {m_top_asg.group(1)} = {_transpile_expr(m_top_asg.group(2))}")
            i += 1
            continue

        if not s.endswith(":"):
            raise ChitLangError(f"Unexpected top-level statement: '{s}'")
        children = []
        j = i + 1
        while j < len(items) and items[j][0] > ind:
            children.append(items[j])
            j += 1
        i = j

        m_cls = re.match(r'^class\s+([A-Za-z_]\w*):$', s)
        if m_cls:
            cname = m_cls.group(1)
            methods = []
            k = 0
            while k < len(children):
                m_ind, m_sig = children[k]
                m_fn = re.match(r'^def\s+([A-Za-z_]\w*)\(([^)]*)\):$', m_sig)
                if m_fn:
                    mbody_items = []
                    m_next = k + 1
                    while m_next < len(children) and children[m_next][0] > m_ind:
                        mbody_items.append(children[m_next])
                        m_next += 1
                    mbody = _compile_stmt_list(mbody_items, m_ind + 1, "    ", state, state_vars)
                    methods.append((m_fn.group(1), m_fn.group(2), mbody))
                    k = m_next
                else:
                    k += 1
            class_defs.append((cname, methods))
            continue

        m_cpp = re.match(r'^cpp_native\s+([A-Za-z_]\w*)\(([^)]*)\):$', s)
        if m_cpp:
            cpp_name, cpp_args = m_cpp.group(1), m_cpp.group(2)
            cpp_lines = [c_str for _, c_str in children]
            cpp_funcs.append((cpp_name, cpp_args, cpp_lines))
            continue

        m_def = re.match(r'^def\s+([A-Za-z_]\w*)\(([^)]*)\):$', s)
        if m_def:
            fn_name, fn_args = m_def.group(1), m_def.group(2)
            fn_body = _compile_stmt_list(children, ind + 1, "    ", state, state_vars)
            helper_funcs.append((fn_name, fn_args, fn_body))
            continue

        m_blk = re.match(r'^(on|every|global_on)\s+(.+):$', s)
        if not m_blk:
            raise ChitLangError(f"Unknown block header: '{s}'")
        kind, sig = m_blk.group(1), m_blk.group(2).strip()
        if kind == "every":
            m_t = re.match(r'^([0-9.]+)s$', sig)
            if not m_t: raise ChitLangError(f"Invalid timer: '{sig}'")
            timers.append((float(m_t.group(1)), _compile_stmt_list(children, ind + 1, "            ", state, state_vars)))
        elif kind == "global_on":
            m_ev = re.match(r'^([A-Za-z_]\w*)(?:\(([^)]*)\))?$', sig)
            params = [p.strip() for p in (m_ev.group(2) or "").split(",") if p.strip()]
            unpack = [f"            local {p} = data and data.{p}" for p in params]
            global_handlers.append((m_ev.group(1), unpack + _compile_stmt_list(children, ind + 1, "            ", state, state_vars)))
        else:
            m_key = re.match(r'^key\(\s*"([A-Za-z0-9_]+)"\s*\)$', sig)
            if m_key:
                key_handlers.append((m_key.group(1), _compile_stmt_list(children, ind + 1, "                ", state, state_vars)))
            else:
                m_ev = re.match(r'^([A-Za-z_]\w*)(?:\(([^)]*)\))?$', sig)
                params = [p.strip() for p in (m_ev.group(2) or "").split(",") if p.strip()]
                player_handlers.append((m_ev.group(1), params, _compile_stmt_list(children, ind + 1, "            ", state, state_vars)))

    p_lua = [f"-- Generated by ChitLang v2.0 ({mod_name} v{version})", "local core = require('openmw.core')", "local self = require('openmw.self')", "local types = require('openmw.types')", "local ui = require('openmw.ui')", "local I = require('openmw.interfaces')"]
    if key_handlers: p_lua.append("local input = require('openmw.input')")
    if state["uses_ambient"]: p_lua.append("local ambient = require('openmw.ambient')")
    if state["uses_raycast"]: p_lua += ["local nearby = require('openmw.nearby')", "local camera = require('openmw.camera')", "local util = require('openmw.util')"]
    p_lua.append("")
    for im in imported_mods:
        spec = STDLIB_MODULES[im]
        for req in spec.get("player_requires", []):
            if req not in p_lua:
                p_lua.insert(6, req)
        p_lua.append(spec["player_lua"].strip())
        for gh_k, gh_b in spec.get("global_handlers", {}).items():
            global_handlers.append((gh_k, gh_b))
    for mod_tok, sym in from_imports:
        alias = "math_lib" if mod_tok == "math" else ("ui_lib" if mod_tok == "ui" else mod_tok)
        p_lua.append(f"local {sym} = {alias}.{sym}")
    if "math" in imported_mods:
        p_lua.append("for _k, _v in pairs(math_lib) do math[_k] = _v end")
    if "ui" in imported_mods:
        p_lua.append("for _k, _v in pairs(ui_lib) do ui[_k] = _v end")
    if state_defaults:
        init_fields = ", ".join(f"{k} = {v}" for k, v in state_defaults.items())
        p_lua.append(f"local _state = {{ {init_fields} }}")
    for idx, _ in enumerate(timers): p_lua.append(f"local _timer_{idx} = 0.0")
    for cname, methods in class_defs:
        p_lua += [f"local {cname} = {{}}", f"{cname}.__index = {cname}"]
        for mname, margs, mbody in methods:
            if mname == "__init__":
                init_args = ", ".join([a.strip() for a in margs.split(",") if a.strip() and a.strip() != "self"])
                p_lua += [f"function {cname}.new({init_args})", f"    local self = setmetatable({{}}, {cname})"] + mbody + ["    return self", "end"]
            else:
                p_lua += [f"function {cname}:{mname}({', '.join([a.strip() for a in margs.split(',') if a.strip() and a.strip() != 'self'])})"] + mbody + ["end"]
        p_lua.append("")
    p_lua.extend(top_locals)
    for fn_name, fn_args, fn_body in helper_funcs:
        p_lua += [f"local function {fn_name}({fn_args})"] + fn_body + ["end", ""]

    frame_body, ev_map = [], {}
    for idx, (sec, tbody) in enumerate(timers):
        frame_body += [f"            _timer_{idx} = _timer_{idx} + dt", f"            if _timer_{idx} >= {sec} then", f"                _timer_{idx} = 0.0"] + ["    " + l for l in tbody] + ["            end"]
    for ev_name, params, hbody in player_handlers:
        if ev_name == "frame":
            if params and params[0] != "dt": frame_body.append(f"            local {params[0]} = dt")
            frame_body.extend(hbody)
        elif ev_name == "hit":
            p_att = params[0] if len(params) > 0 else "attacker"
            p_tgt = params[1] if len(params) > 1 else "target"
            p_dmg = params[2] if len(params) > 2 else "dmg"
            ev_map["Hit"] = [f"            local {p_att} = data and data.attacker", f"            local {p_tgt} = data and data.target or self.object", f"            local {p_dmg} = data and data.damage or 0"] + hbody
        else:
            ev_map[ev_name] = [f"            local {p} = data and data.{p}" for p in params] + hbody

    p_lua += ["return {", "    engineHandlers = {"]
    if frame_body: p_lua += ["        onUpdate = function(dt)"] + frame_body + ["        end,"]
    if key_handlers:
        p_lua.append("        onKeyPress = function(key)")
        for kname, kbody in key_handlers:
            p_lua += [f"            if key.code == input.KEY.{kname} then"] + kbody + ["            end"]
        p_lua.append("        end,")
    if state_defaults:
        p_lua += ["        onSave = function() return _state end,", "        onLoad = function(saved) if saved then for k, v in pairs(saved) do _state[k] = v end end end,"]
    p_lua += ["    },", "    eventHandlers = {"]
    for ev_k, ev_b in ev_map.items(): p_lua += [f"        {ev_k} = function(data)"] + ev_b + ["        end,"]
    p_lua += ["    }", "}"]

    if state["uses_spawn"]:
        global_handlers.append(("_ChitSpawn", ["            if not data or not data.recordId then return end", "            local obj = world.createObject(tostring(data.recordId), 1)", "            if obj and obj:isValid() then obj:teleport(tostring(data.cellName or ''), data.pos) end"]))
    if state["uses_give"]:
        global_handlers.append(("_ChitGive", ["            if not data or not data.target or not data.target:isValid() or not data.recordId then return end", "            local item = world.createObject(tostring(data.recordId), tonumber(data.count) or 1)", "            if item and item:isValid() then item:moveInto(types.Actor.inventory(data.target)) end"]))
    if state["uses_damage"]:
        global_handlers.append(("_ChitDamage", ["            if not data or not data.target or not data.target:isValid() then return end", "            local hs = types.Actor.stats.dynamic.health(data.target)", "            hs.current = math.max(0, hs.current - (tonumber(data.amount) or 0))"]))

    g_lua = [f"-- Generated by ChitLang v2.0 ({mod_name} v{version} - Global)", "local world = require('openmw.world')", "local types = require('openmw.types')", "return {", "    eventHandlers = {"]
    seen_gh = set()
    for ev_k, ev_b in global_handlers:
        if ev_k in seen_gh: continue
        seen_gh.add(ev_k)
        g_lua += [f"        {ev_k} = function(data)"] + ev_b + ["        end,"]
    g_lua += ["    }", "}"]

    omwscripts = f"PLAYER: scripts/{mod_name}/player.lua\n" + (f"GLOBAL: scripts/{mod_name}/global.lua\n" if global_handlers else "")
    return {"mod_name": mod_name, "version": version, "player_lua": "\n".join(p_lua) + "\n", "global_lua": "\n".join(g_lua) + "\n" if global_handlers else "", "omwscripts": omwscripts, "l10n_yaml": f'ModName: "{mod_name}"\n'}

def build_chit_mod(chit_path: pathlib.Path, out_mods_dir: pathlib.Path) -> pathlib.Path:
    res = compile_chit(chit_path.read_text(encoding="utf-8"), default_mod=chit_path.stem, base_dir=chit_path.parent)
    mod_root = out_mods_dir / res["mod_name"]
    scr_dir, l10n_dir = mod_root / "scripts" / res["mod_name"], mod_root / "l10n" / res["mod_name"]
    scr_dir.mkdir(parents=True, exist_ok=True); l10n_dir.mkdir(parents=True, exist_ok=True)
    (mod_root / f"{res['mod_name']}.omwscripts").write_text(res["omwscripts"], encoding="utf-8", newline="\n")
    (scr_dir / "player.lua").write_text(res["player_lua"], encoding="utf-8", newline="\n")
    if res["global_lua"]: (scr_dir / "global.lua").write_text(res["global_lua"], encoding="utf-8", newline="\n")
    (l10n_dir / "en.yaml").write_text(res["l10n_yaml"], encoding="utf-8", newline="\n")
    return mod_root
if __name__ == "__main__":
    import sys, time
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("ChitLang Standalone Compiler v2.2\nUsage:\n  chit build <file.chit> [mods_dir]\n  chit new <ModName> [out_dir]\n  chit check <file.chit>\n  chit watch <file.chit> [mods_dir]")
        sys.exit(0)
    cmd = args[0].lower()
    default_mods = pathlib.Path(r"C:\Morrowind Remastered\mods")
    if cmd == "new":
        name = re.sub(r'[^A-Za-z0-9_]', '', args[1]) if len(args) > 1 else "NewChitMod"
        out_dir = pathlib.Path(args[2]) if len(args) > 2 else pathlib.Path.cwd()
        target = out_dir / f"{name}.chit"
        target.write_text(f'mod "{name}" version "1.0.0"\nimport math, entity, combat, world, native, ui\n\non key("G"):\n    say "{name} active @ {{native.fps()}} FPS!"\n', encoding="utf-8", newline="\n")
        print(f"[OK] Scaffolded {target}")
    elif cmd == "check":
        src_p = pathlib.Path(args[1])
        res = compile_chit(src_p.read_text(encoding="utf-8"), default_mod=src_p.stem, base_dir=src_p.parent)
        print(f"[OK] {src_p.name} valid -> {res['mod_name']} v{res['version']} (PLAYER={'yes'}, GLOBAL={'yes' if res['global_lua'] else 'no'})")
    elif cmd == "build":
        src_p = pathlib.Path(args[1])
        mods_dir = pathlib.Path(args[2]) if len(args) > 2 else default_mods
        out_mod = build_chit_mod(src_p, mods_dir)
        print(f"[OK] Compiled {src_p.name} -> {out_mod}")
    elif cmd == "watch":
        src_p = pathlib.Path(args[1]).resolve()
        mods_dir = pathlib.Path(args[2]) if len(args) > 2 else default_mods
        last_m = 0.0
        print(f"[WATCH] Watching {src_p} -> {mods_dir} (Ctrl+C to stop)")
        while True:
            if src_p.exists():
                m = src_p.stat().st_mtime
                if m != last_m:
                    last_m = m
                    try:
                        out_mod = build_chit_mod(src_p, mods_dir)
                        print(f"[OK] Recompiled {src_p.name} -> {out_mod}")
                    except Exception as ex:
                        print(f"[ERR] {ex}")
            time.sleep(0.4)
    else:
        src_p = pathlib.Path(args[0])
        out_mod = build_chit_mod(src_p, default_mods)
        print(f"[OK] Compiled {src_p.name} -> {out_mod}")
