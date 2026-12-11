STDLIB_MODULES = {
    "math": {
        "player_requires": ["local util = require('openmw.util')"],
        "player_lua": """
local math_lib = {
    lerp = function(a, b, t) return a + (b - a) * t end,
    clamp = function(v, lo, hi) return math.min(hi, math.max(lo, v)) end,
    smoothstep = function(e0, e1, x)
        local t = math.min(1.0, math.max(0.0, (x - e0) / math.max(0.0001, e1 - e0)))
        return t * t * (3.0 - 2.0 * t)
    end,
    angle_diff = function(a, b)
        local d = (b - a + math.pi) % (2 * math.pi) - math.pi
        return d  0
    end,
    get_hp = function(a)
        if not a or not a:isValid() then return 0 end
        return types.Actor.stats.dynamic.health(a).current
    end,
    get_stamina = function(a)
        if not a or not a:isValid() then return 0 end
        return types.Actor.stats.dynamic.fatigue(a).current
    end,
    has_item = function(a, recordId)
        if not a or not a:isValid() then return false end
        return types.Actor.inventory(a):countOf(tostring(recordId)) > 0
    end,
    teleport = function(a, cellName, pos)
        if not a or not a:isValid() then return end
        core.sendGlobalEvent("_ChitStdTeleport", { target = a, cell = tostring(cellName or ""), pos = pos })
    end,
    set_scale = function(a, scale)
        if not a or not a:isValid() then return end
        core.sendGlobalEvent("_ChitStdScale", { target = a, scale = tonumber(scale) or 1.0 })
    end,
}""",
        "global_handlers": {
            "_ChitStdTeleport": [
                "            if data and data.target and data.target:isValid() then data.target:teleport(data.cell or '', data.pos) end"
            ],
            "_ChitStdScale": [
                "            if data and data.target and data.target:isValid() then data.target:setScale(data.scale or 1.0) end"
            ],
        },
    },
    "entity": {
        "player_requires": [],
        "player_lua": """
local entity = {
    is_alive = function(a)
        if not a or not a:isValid() or not types.Actor.objectIsInstance(a) then return false end
        return types.Actor.stats.dynamic.health(a).current > 0
    end,
    get_hp = function(a)
        if not a or not a:isValid() then return 0 end
        return types.Actor.stats.dynamic.health(a).current
    end,
    get_stamina = function(a)
        if not a or not a:isValid() then return 0 end
        return types.Actor.stats.dynamic.fatigue(a).current
    end,
    has_item = function(a, recordId)
        if not a or not a:isValid() then return false end
        return types.Actor.inventory(a):countOf(tostring(recordId)) > 0
    end,
    teleport = function(a, cellName, pos)
        if not a or not a:isValid() then return end
        core.sendGlobalEvent("_ChitStdTeleport", { target = a, cell = tostring(cellName or ""), pos = pos })
    end,
    set_scale = function(a, scale)
        if not a or not a:isValid() then return end
        core.sendGlobalEvent("_ChitStdScale", { target = a, scale = tonumber(scale) or 1.0 })
    end,
}""",
        "global_handlers": {
            "_ChitStdTeleport": [
                "            if data and data.target and data.target:isValid() then data.target:teleport(data.cell or '', data.pos) end"
            ],
            "_ChitStdScale": [
                "            if data and data.target and data.target:isValid() then data.target:setScale(data.scale or 1.0) end"
            ],
        },
    },
    "combat": {
        "player_requires": ["local util = require('openmw.util')"],
        "player_lua": """
local combat = {
    apply_damage = function(target, amt)
        if not target or not target:isValid() then return end
        core.sendGlobalEvent("_ChitStdDamage", { target = target, amount = tonumber(amt) or 0 })
    end,
    get_weapon = function(a)
        if not a or not a:isValid() then return nil end
        return types.Actor.getEquipment(a, types.Actor.EQUIPMENT_SLOT.CarriedRight)
    end,
    in_front = function(target, maxDeg)
        if not target or not target:isValid() then return false end
        local toTgt = (target.position - self.position)
        local dist = toTgt:length()
        if dist < 0.001 then return true end
        local yaw = self.rotation:getYaw()
        local fwd = util.vector3(math.sin(yaw), math.cos(yaw), 0)
        local dir = util.vector3(toTgt.x / dist, toTgt.y / dist, 0)
        local dot = math.min(1.0, math.max(-1.0, fwd:dot(dir)))
        return math.deg(math.acos(dot)) <= (maxDeg or 65.0)
    end,
}""",
        "global_handlers": {
            "_ChitStdDamage": [
                "            if not data or not data.target or not data.target:isValid() then return end",
                "            local hs = types.Actor.stats.dynamic.health(data.target)",
                "            hs.current = math.max(0, hs.current - (tonumber(data.amount) or 0))",
            ],
        },
    },
    "world": {
        "player_requires": ["local nearby = require('openmw.nearby')"],
        "player_lua": """
local world = {
    cell_name = function() return (self.cell and self.cell.name) or "" end,
    is_exterior = function() return (self.cell and self.cell.isExterior) == true end,
    game_hour = function() return (core.getGameTime() / 3600.0) % 24.0 end,
    find_near = function(pos, radius)
        local origin = pos or self.position
        local r = tonumber(radius) or 500.0
        local out = {}
        for _, a in ipairs(nearby.actors) do
            if a:isValid() and a.id ~= self.id and (a.position - origin):length() <= r then
                out[#out + 1] = a
            end
        end
        return out
    end,
    spawn_at = function(recordId, pos)
        core.sendGlobalEvent("_ChitStdSpawn", { recordId = tostring(recordId), pos = pos or self.position, cell = (self.cell and self.cell.name) or "" })
    end,
}""",
        "global_handlers": {
            "_ChitStdSpawn": [
                "            if not data or not data.recordId then return end",
                "            local obj = world.createObject(data.recordId, 1)",
                "            if obj and obj:isValid() then obj:teleport(data.cell or '', data.pos) end",
            ],
        },
    },
    "native": {
        "player_requires": [],
        "player_lua": """
local native = {
    fps = function()
        if type(_OpenMWNative_GetFps) == "function" then return _OpenMWNative_GetFps() end
        return (I.OpenMWNative and I.OpenMWNative.getRealFps) and I.OpenMWNative.getRealFps() or 0
    end,
    ping = function(msg)
        if type(_OpenMWNative_Ping) == "function" then return _OpenMWNative_Ping(tostring(msg or "ping")) end
        return ""
    end,
    rumble = function(intensity, sec)
        if I.OpenMWNative and I.OpenMWNative.rumble then I.OpenMWNative.rumble(intensity, sec) end
    end,
    hitstop = function(ms)
        if I.OpenMWNative and I.OpenMWNative.hitstop then I.OpenMWNative.hitstop(ms) end
    end,
    banner = function(text, sec)
        if I.OpenMWNative and I.OpenMWNative.showOverlayBanner then I.OpenMWNative.showOverlayBanner(tostring(text), sec or 2.5) end
    end,
}""",
    },
    "events": {
        "player_requires": ["local nearby = require('openmw.nearby')"],
        "player_lua": """
local events = {
    emit_global = function(ev, payload) core.sendGlobalEvent(tostring(ev), payload or {}) end,
    emit_local = function(target, ev, payload)
        if target and target:isValid() then target:sendEvent(tostring(ev), payload or {}) end
    end,
    broadcast_near = function(radius, ev, payload)
        local r = tonumber(radius) or 800.0
        for _, a in ipairs(nearby.actors) do
            if a:isValid() and a.id ~= self.id and (a.position - self.position):length() <= r then
                a:sendEvent(tostring(ev), payload or {})
            end
        end
    end,
}""",
    },

    "ui": {
        "player_requires": ["local util = require('openmw.util')"],
        "player_lua": """
local _chitWidgets = {}
local ui_lib = {
    text = function(id, x, y, msg, size)
        local k = tostring(id)
        if _chitWidgets[k] then pcall(function() _chitWidgets[k]:destroy() end) end
        _chitWidgets[k] = ui.create({
            layer = 'HUD',
            props = { position = util.vector2(x or 20, y or 20), anchor = util.vector2(0, 0) },
            content = ui.content({
                { type = ui.TYPE.Text, props = { text = tostring(msg or ""), textSize = size or 16, textColor = util.color.rgb(0.95, 0.95, 0.95) } }
            })
        })
    end,
    bar = function(id, x, y, w, h, pct)
        local k = tostring(id)
        local fillW = math.floor((w or 160) * math.min(1.0, math.max(0.0, tonumber(pct) or 0)))
        if _chitWidgets[k] then pcall(function() _chitWidgets[k]:destroy() end) end
        _chitWidgets[k] = ui.create({
            layer = 'HUD',
            props = { position = util.vector2(x or 20, y or 44), size = util.vector2(w or 160, h or 10) },
            content = ui.content({
                { type = ui.TYPE.Image, props = { resource = ui.texture({ path = 'white' }), size = util.vector2(w or 160, h or 10), color = util.color.rgba(0.08, 0.10, 0.14, 0.85) } },
                { type = ui.TYPE.Image, props = { resource = ui.texture({ path = 'white' }), size = util.vector2(fillW, h or 10), color = util.color.rgba(0.25, 0.78, 1.0, 0.95) } }
            })
        })
    end,
    clear = function(id)
        local k = tostring(id)
        if _chitWidgets[k] then pcall(function() _chitWidgets[k]:destroy() end); _chitWidgets[k] = nil end
    end,
}""",
    },
    "inventory": {
        "player_requires": [],
        "player_lua": """
local inventory = {
    count = function(recordId)
        return types.Actor.inventory(self):countOf(tostring(recordId))
    end,
    gold = function()
        return types.Actor.inventory(self):countOf("gold_001")
    end,
    has = function(recordId)
        return types.Actor.inventory(self):countOf(tostring(recordId)) > 0
    end,
    remove = function(recordId, count)
        core.sendGlobalEvent("_ChitInvRemove", { target = self.object, recordId = tostring(recordId), count = tonumber(count) or 1 })
    end,
}""",
        "global_handlers": {
            "_ChitInvRemove": [
                "            if not data or not data.target or not data.target:isValid() or not data.recordId then return end",
                "            local item = types.Actor.inventory(data.target):find(data.recordId)",
                "            if item and item:isValid() then item:remove(tonumber(data.count) or 1) end",
            ],
        },
    },
}
