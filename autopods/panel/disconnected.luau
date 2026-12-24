--!nonstrict
-- What the panel shows while no AirPods are connected: why, and the way to connect
-- them.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")

local function hintKey(state)
	local status, use = state.status, common.elsewhere(state)
	if state.helper == "missing" then
		return "hint.no_helper"
	elseif status == "bluetooth_off" then
		return "hint.bluetooth_off"
	elseif status == "error" then
		return "hint.error"
	elseif status == "starting" or status == "connecting" then
		return "hint.connecting"
	elseif common.inCall(state) then
		return "hint.elsewhere_call"
	elseif use == "music" then
		return "hint.elsewhere_music"
	elseif use == "idle" or use == "other" then
		return "hint.elsewhere"
	end
	return "hint.no_device"
end

return function(state)
	local status, use = state.status, common.elsewhere(state)
	local children = {
		ui.column({ width = 72, height = 72, radius = 36, fill = parts.WELL, align = "center", justify = "center" }, {
			ui.glyph({ name = status == "bluetooth_off" and "bluetooth-off" or "device-airpods", size = 34, color = parts.QUIET }),
		}),
		ui.label({ text = common.statusText(state), fontSize = 16, fontWeight = "semibold", color = "on_surface" }),
		ui.label({ text = noctalia.tr(hintKey(state)), fontSize = 13, color = parts.QUIET, textAlign = "center", maxLines = 4, maxWidth = 320 }),
	}
	if type(state.error) == "string" and state.error ~= "" then
		table.insert(children, ui.label({ text = state.error, fontSize = 11, color = "error", textAlign = "center", maxLines = 3, maxWidth = 320 }))
	end
	-- Moving them would cut a call off.
	if status == "error" or (status == "no_device" and not common.inCall(state)) then
		local move = status == "no_device" and use ~= nil and use ~= "none"
		table.insert(children, ui.button({
			text = noctalia.tr(move and "panel.move_here" or "panel.retry"),
			glyph = move and "device-laptop" or "refresh",
			variant = "primary",
			controlSize = "sm",
			onClick = function()
				common.send("reconnect")
			end,
		}))
	end
	return parts.card(children, { align = "center", padding = 28, gap = 12 })
end
