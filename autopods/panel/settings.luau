--!nonstrict
-- The rows that change a setting of the AirPods. Their texts are
-- "settings_ui.<setting>" and "settings_ui.<setting>_caption".

local common = require("../lib/common.luau")
local parts = require("./parts.luau")

local M = {}

local GLYPH = {
	conversation_awareness = "messages",
	personalized_volume = "adjustments-horizontal",
	sleep_detection = "zzz",
	ear_detection = "ear",
	in_case_tone = "bell",
	heart_rate = "heartbeat",
	charge_limit = "battery-eco",
	hold_left = "hand-finger",
	hold_right = "hand-finger",
	listening_cycle = "repeat",
	volume_swipe = "arrows-vertical",
	allow_off = "circle-off",
	one_bud_anc = "airpod-right",
	tone_volume = "volume",
	press_speed = "hand-click",
	press_hold_duration = "clock",
	volume_swipe_interval = "arrows-vertical",
	mic_mode = "microphone",
}

-- What the settings that aren't just on or off can be.
local VALUES = {
	hold_left = { "noise_control", "siri" },
	hold_right = { "noise_control", "siri" },
	press_speed = { "default", "slower", "slowest" },
	press_hold_duration = { "default", "shorter", "shortest" },
	volume_swipe_interval = { "default", "longer", "longest" },
	mic_mode = { "automatic", "right", "left" },
}

function M.badge(name, on)
	return parts.badge(GLYPH[name], on)
end

function M.title(name)
	return parts.rowTitle("settings_ui." .. name)
end

function M.caption(state, name)
	local text = noctalia.tr("settings_ui." .. name .. "_caption")
	if common.isAssumed(state, name) then
		text ..= " " .. noctalia.tr("panel.assumed")
	end
	return text
end

local function menuRow(state, name)
	local tooltip = common.isAssumed(state, name) and noctalia.tr("panel.assumed") or nil
	return ui.row({ key = "row-" .. name, align = "center", gap = 12, tooltip = tooltip }, {
		M.badge(name, false),
		M.title(name),
		parts.menu("select-" .. name, 134, VALUES[name], "choice.", common.setting(state, name), function(v)
			common.send("set", name, v)
		end),
	})
end

function M.row(state, name)
	if VALUES[name] ~= nil then
		return menuRow(state, name)
	end
	local on = common.setting(state, name) == true
	return ui.row({ key = "row-" .. name, align = "center", gap = 12, tooltip = M.caption(state, name) }, {
		M.badge(name, on),
		M.title(name),
		ui.toggle({
			key = "toggle-" .. name,
			checked = on,
			onChange = function(v)
				common.send("set", name, v == "true" and "on" or "off")
			end,
		}),
	})
end

-- A section with the settings of `names` that the AirPods have, or nil if they have
-- none of them. `special` builds the rows that look different, by name.
function M.section(state, titleKey, names, special)
	local rows = {}
	for _, name in ipairs(names) do
		if common.supports(state, name) then
			local build = special ~= nil and special[name] or M.row
			table.insert(rows, build(state, name))
		end
	end
	if #rows == 0 then
		return nil
	end
	return parts.section(titleKey, parts.group(rows))
end

-- ── Sliders, from 0 to 100 ─────────────────────────────────────────────────

-- Where they were dragged to, until the AirPods report that value.
local drafts = {}

function M.level(state, name, fallback)
	return math.floor((drafts[name] or common.setting(state, name) or fallback) + 0.5)
end

function M.slider(state, name, fallback, redraw)
	return ui.slider({
		key = string.gsub(name, "_", "-"),
		min = 0,
		max = 100,
		step = 1,
		controlSize = "sm",
		value = drafts[name] or common.setting(state, name) or fallback,
		onChange = function(v)
			drafts[name] = tonumber(v)
			redraw()
		end,
		onDragEnd = function()
			if drafts[name] ~= nil then
				common.send("set", name, tostring(math.floor(drafts[name] + 0.5)))
			end
		end,
	})
end

-- Lets go of the values that the AirPods have taken over, or won't: a write can get
-- lost when they disconnect.
function M.settle(state)
	for name, value in pairs(drafts) do
		if not common.isConnected(state) or common.setting(state, name) == math.floor(value + 0.5) then
			drafts[name] = nil
		end
	end
end

function M.forgetDrafts()
	table.clear(drafts)
end

return M
