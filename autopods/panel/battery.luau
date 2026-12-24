--!nonstrict
-- The batteries: a ring for each AirPod and the case.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")

local RING = 64

local function statusKey(p, where)
	if p ~= nil and p.charging == true then
		return "battery.charging"
	elseif p ~= nil and p.last_known == true then
		return "battery.last_known"
	elseif where == "in" then
		return "battery.in_ear"
	elseif where == "case" then
		return "battery.in_case"
	elseif where == "out" then
		return "battery.out"
	end
	return nil
end

local function ring(labelKey, glyph, p, where)
	local level = p and p.level or nil
	local known = level ~= nil
	local charging = p ~= nil and p.charging == true
	-- The case's level from the AirPods' broadcasts, when they've stopped.
	local stale = p ~= nil and p.last_known == true
	local low = known and level <= 20 and not charging

	local fill = low and "error" or (stale and parts.QUIET or "primary")
	local iconColor = low and "error" or (charging and "primary" or (known and "on_surface" or parts.QUIET))
	local textColor = low and "error" or ((stale or not known) and parts.QUIET or "on_surface")

	local shown = charging and "bolt" or glyph
	-- Half a pair looks small next to a whole icon.
	local size = parts.isHalf(shown) and 34 or 26
	local texts = {
		ui.label({ text = known and (tostring(level) .. "%") or "–", fontSize = 18, fontWeight = "bold", color = textColor }),
		ui.label({ text = noctalia.tr(labelKey), fontSize = 12, color = "on_surface" }),
	}
	local status = statusKey(p, where)
	if status ~= nil then
		table.insert(texts, ui.label({ text = noctalia.tr(status), fontSize = 11, color = parts.QUIET }))
	end
	return ui.column({ flexGrow = 1, gap = 8, align = "center" }, {
		-- The glyph follows the ring in the column and is drawn up into its middle.
		ui.column({ width = RING, height = RING, align = "center", gap = 0 }, {
			ui.ring({ progress = known and level / 100 or 0, fill = fill, track = parts.TRACK, thickness = 5, width = RING, height = RING }),
			ui.column({ translateY = -(RING + size) / 2 }, { parts.icon(shown, size, iconColor) }),
		}),
		ui.column({ gap = 1, align = "center" }, texts),
	})
end

return function(state)
	local ear = state.ear or {}
	local single = common.pod(state, "single")
	local rings
	if single then
		rings = { ring("battery.headphones", "headphones", single, nil) }
	else
		rings = {
			ring("battery.left", "airpod-left", common.pod(state, "left"), ear.left),
			ring("battery.right", "airpod-right", common.pod(state, "right"), ear.right),
			ring("battery.case", "device-airpods-case", common.pod(state, "case"), nil),
		}
	end
	return ui.row({ gap = 8, paddingV = 16, paddingH = 8, radius = 18, fill = parts.CARD }, rings)
end
