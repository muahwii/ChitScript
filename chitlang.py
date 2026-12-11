import pathlib, re

class ChitLangError(Exception):
    pass

def _transpile_expr(expr: str) -> str:
    expr = expr.strip()
    expr = re.sub(r'\bnative\s+fps\(\)', '((I.OpenMWNative and I.OpenMWNative.getDirectFps) and I.OpenMWNative.getDirectFps() or 0)', expr)
    expr = re.sub(r'\bnative\s+ping\(([^)]*)\)', r'((I.OpenMWNative and I.OpenMWNative.pingDirectC) and I.OpenMWNative.pingDirectC(\1) or "")', expr)
    expr = re.sub(r'\bnative\s+rva\(([^)]+)\)', r'((I.OpenMWNative and I.OpenMWNative.invokeRva) and I.OpenMWNative.invokeRva(\1) or "")', expr)
    expr = re.sub(r'\b([A-Za-z_]\w*)\.valid\b', r'(\1 ~= nil and \1:isValid())', expr)
    expr = re.sub(r'\bplayer\.hp_pct\b', '(types.Actor.stats.dynamic.health(self).current / math.max(1, types.Actor.stats.dynamic.health(self).base))', expr)
    expr = re.sub(r'\bplayer\.hp\b', 'types.Actor.stats.dynamic.health(self).current', expr)
    expr = re.sub(r'\bplayer\.stamina\b', 'types.Actor.stats.dynamic.fatigue(self).current', expr)
    expr = re.sub(r'\bplayer\.pos\b', 'self.position', expr)
    expr = re.sub(r'\b([A-Za-z_]\w*)\.hp\b', r'((\1 and \1:isValid()) and types.Actor.stats.dynamic.health(\1).current or 0)', expr)
    expr = re.sub(r'\bray\.hit\b', '(_ray ~= nil and _ray.hit == true)', expr)
    expr = re.sub(r'\bray\.pos\b', '(_ray and _ray.hitPos or self.position)', expr)
    expr = re.sub(r'\bray\.target\b', '(_ray and _ray.hitObject or nil)', expr)
    return expr.replace("&&", " and ").replace("||", " or ").replace("!=", "~=")

def _transpile_say(tmpl: str) -> str:
    parts, pos = [], 0
    for m in re.finditer(r'\{([^}]+)\}', tmpl):
        if m.start() > pos:
            parts.append('"' + tmpl[pos:m.start()].replace('"', '\\"') + '"')
        parts.append(f'tostring({_transpile_expr(m.group(1))})')
        pos = m.end()
    if pos < len(tmpl):
        parts.append('"' + tmpl[pos:].replace('"', '\\"') + '"')
    return " .. ".join(parts) if parts else '""'

def _transpile_body(lines: list[str], indent: str = "        ", state: dict | None = None) -> list[str]:
    state = state if state is not None else {}
    out = []
    for raw in lines:
        s = raw.strip()
        if not s or s.startswith("//") or s.startswith("#"):
            continue
        if s == "}":
            indent = indent[:-4] if len(indent) >= 4 else ""
            out.append(f"{indent}end")
        elif s.startswith("guard "):
            out.append(f"{indent}if not ({_transpile_expr(s[6:])}) then return end")
        elif s.startswith("if ") and s.endswith("{"):
            out.append(f"{indent}if {_transpile_expr(s[3:-1])} then")
            indent += "    "
        elif s.startswith("} else {"):
            out.append(f"{indent[:-4]}else")
        elif s.startswith("say "):
            out.append(f"{indent}ui.showMessage({_transpile_say(s[4:].strip().strip('\"'))})")
        elif s.startswith("log "):
            out.append(f"{indent}print({_transpile_say(s[4:].strip().strip('\"'))})")
        elif s.startswith("raycast(") and s.endswith(")"):
            state["uses_raycast"] = True
            dist = _transpile_expr(s[8:-1])
            out.append(f"{indent}local _camPos = camera.getPosition()")
            out.append(f"{indent}local _camDir = camera.viewportToWorldVector(util.vector2(0.5, 0.5))")
            out.append(f"{indent}local _ray = nearby.castRenderingRay(_camPos, _camPos + _camDir * ({dist}), {{ ignore = self.object }})")
        elif s.startswith("spawn(") and s.endswith(")"):
            state["uses_spawn"] = True
            args = [a.strip() for a in s[6:-1].split(",", 1)]
            rec = _transpile_expr(args[0])
            pos_expr = _transpile_expr(args[1]) if len(args) > 1 else "self.position"
            out.append(f'{indent}core.sendGlobalEvent("_ChitSpawn", {{ recordId = {rec}, pos = {pos_expr}, cellName = self.cell and self.cell.name or "" }})')
        elif s.startswith("give(") and s.endswith(")"):
            state["uses_give"] = True
            args = [a.strip() for a in s[5:-1].split(",", 1)]
            rec = _transpile_expr(args[0])
            cnt = _transpile_expr(args[1]) if len(args) > 1 else "1"
            out.append(f'{indent}core.sendGlobalEvent("_ChitGive", {{ target = self.object, recordId = {rec}, count = {cnt} }})')
        elif s.startswith("native rumble(") and s.endswith(")"):
            out.append(f"{indent}if I.OpenMWNative and I.OpenMWNative.rumble then I.OpenMWNative.rumble({s[14:-1]}) end")
        elif s.startswith("native hitstop(") and s.endswith(")"):
            out.append(f"{indent}if I.OpenMWNative and I.OpenMWNative.hitstop then I.OpenMWNative.hitstop({s[15:-1]}) end")
        elif s.startswith("native cmd(") and s.endswith(")"):
            out.append(f"{indent}if I.OpenMWNative and I.OpenMWNative.sendPluginCommand then I.OpenMWNative.sendPluginCommand({s[11:-1]}) end")
        elif s.startswith("global "):
            m = re.match(r'^global\s+([A-Za-z_]\w*)\(([^)]*)\)$', s)
            if not m: raise ChitLangError(f"Invalid global call: {s}")
            tbl = f"{{ {m.group(2).strip()} }}" if m.group(2).strip() else "{}"
            out.append(f'{indent}core.sendGlobalEvent("{m.group(1)}", {tbl})')
        elif s.startswith("let "):
            lhs, rhs = s[4:].split("=", 1)
            out.append(f"{indent}local {lhs.strip()} = {_transpile_expr(rhs)}")
        else:
            out.append(f"{indent}{_transpile_expr(s)}")
    return out
def compile_chit(source: str, default_mod: str = "ChitLangMod") -> dict:
    mod_name, version = default_mod, "1.0.0"
    player_handlers, global_handlers, timers, key_handlers = [], [], [], []
    state = {"uses_raycast": False, "uses_spawn": False, "uses_give": False}
    lines, i = source.splitlines(), 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("//") or line.startswith("#"):
            i += 1; continue
        m_mod = re.match(r'^mod\s+"([^"]+)"(?:\s+version\s+"([^"]+)")?$', line)
        if m_mod:
            mod_name = re.sub(r'[^A-Za-z0-9_]', '', m_mod.group(1)) or default_mod
            version = m_mod.group(2) or "1.0.0"
            i += 1; continue
        m_block = re.match(r'^(on|every|global_on)\s+([^{]+)\{$', line)
        if not m_block: raise ChitLangError(f"Line {i+1}: Unexpected syntax '{line}'")
        kind, sig = m_block.group(1), m_block.group(2).strip()
        depth, body, i = 1, [], i + 1
        while i < len(lines) and depth > 0:
            depth += lines[i].count("{") - lines[i].count("}")
            if depth > 0: body.append(lines[i])
            i += 1
        if depth != 0: raise ChitLangError(f"Unclosed block for '{kind} {sig}'")
        if kind == "every":
            m_t = re.match(r'^([0-9.]+)s$', sig)
            if not m_t: raise ChitLangError(f"Invalid timer: '{sig}'")
            timers.append((float(m_t.group(1)), _transpile_body(body, "            ", state)))
        elif kind == "global_on":
            m_ev = re.match(r'^([A-Za-z_]\w*)(?:\(([^)]*)\))?$', sig)
            params = [p.strip() for p in (m_ev.group(2) or "").split(",") if p.strip()]
            unpack = [f"            local {p} = data and data.{p}" for p in params]
            global_handlers.append((m_ev.group(1), unpack + _transpile_body(body, "            ", state)))
        else:
            m_key = re.match(r'^key\(\s*"([A-Za-z0-9_]+)"\s*\)$', sig)
            if m_key:
                key_handlers.append((m_key.group(1), _transpile_body(body, "                ", state)))
            else:
                m_ev = re.match(r'^([A-Za-z_]\w*)(?:\(([^)]*)\))?$', sig)
                params = [p.strip() for p in (m_ev.group(2) or "").split(",") if p.strip()]
                player_handlers.append((m_ev.group(1), params, _transpile_body(body, "            ", state)))

    p_lua = [f"-- Generated by ChitLang ({mod_name} v{version})", "local core = require('openmw.core')", "local self = require('openmw.self')", "local types = require('openmw.types')", "local ui = require('openmw.ui')", "local I = require('openmw.interfaces')"]
    if key_handlers: p_lua.append("local input = require('openmw.input')")
    if state["uses_raycast"]: p_lua += ["local nearby = require('openmw.nearby')", "local camera = require('openmw.camera')", "local util = require('openmw.util')"]
    p_lua.append("")
    for idx, _ in enumerate(timers): p_lua.append(f"local _timer_{idx} = 0.0")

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
    p_lua += ["    },", "    eventHandlers = {"]
    for ev_k, ev_b in ev_map.items(): p_lua += [f"        {ev_k} = function(data)"] + ev_b + ["        end,"]
    p_lua += ["    }", "}"]

    if state["uses_spawn"]:
        global_handlers.append(("_ChitSpawn", [
            "            if not data or not data.recordId then return end",
            "            local obj = world.createObject(tostring(data.recordId), 1)",
            "            if obj and obj:isValid() then obj:teleport(tostring(data.cellName or ''), data.pos) end"
        ]))
    if state["uses_give"]:
        global_handlers.append(("_ChitGive", [
            "            if not data or not data.target or not data.target:isValid() or not data.recordId then return end",
            "            local item = world.createObject(tostring(data.recordId), tonumber(data.count) or 1)",
            "            if item and item:isValid() then item:moveInto(types.Actor.inventory(data.target)) end"
        ]))

    g_lua = [f"-- Generated by ChitLang ({mod_name} v{version} - Global)", "local world = require('openmw.world')", "local types = require('openmw.types')", "return {", "    eventHandlers = {"]
    for ev_k, ev_b in global_handlers: g_lua += [f"        {ev_k} = function(data)"] + ev_b + ["        end,"]
    g_lua += ["    }", "}"]

    omwscripts = f"PLAYER: scripts/{mod_name}/player.lua\n" + (f"GLOBAL: scripts/{mod_name}/global.lua\n" if global_handlers else "")
    return {"mod_name": mod_name, "version": version, "player_lua": "\n".join(p_lua) + "\n", "global_lua": "\n".join(g_lua) + "\n" if global_handlers else "", "omwscripts": omwscripts, "l10n_yaml": f'ModName: "{mod_name}"\n'}

def build_chit_mod(chit_path: pathlib.Path, out_mods_dir: pathlib.Path) -> pathlib.Path:
    res = compile_chit(chit_path.read_text(encoding="utf-8"), default_mod=chit_path.stem)
    mod_root = out_mods_dir / res["mod_name"]
    scr_dir, l10n_dir = mod_root / "scripts" / res["mod_name"], mod_root / "l10n" / res["mod_name"]
    scr_dir.mkdir(parents=True, exist_ok=True); l10n_dir.mkdir(parents=True, exist_ok=True)
    (mod_root / f"{res['mod_name']}.omwscripts").write_text(res["omwscripts"], encoding="utf-8", newline="\n")
    (scr_dir / "player.lua").write_text(res["player_lua"], encoding="utf-8", newline="\n")
    if res["global_lua"]: (scr_dir / "global.lua").write_text(res["global_lua"], encoding="utf-8", newline="\n")
    (l10n_dir / "en.yaml").write_text(res["l10n_yaml"], encoding="utf-8", newline="\n")
    return mod_root
