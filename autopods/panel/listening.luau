--!nonstrict
-- The listening mode, and which modes press-and-hold goes through.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")
local settings = require("./settings.luau")

local M = {}

local function modeTile(mode, current)
	local selected = mode == current
	return ui.column({
		key = "mode-" .. mode,
		flexGrow = 1,
		minWidth = 82,
		gap = 5,
		paddingV = 10,
		paddingH = 2,
		radius = 14,
		align = "center",
		fill = selected and "primary" or "primary/0.0",
		tooltip = noctalia.tr("mode_hint." .. mode),
		onClick = function()
			if not selected then
				common.send("mode", mode)
			end
		end,
	}, {
		ui.glyph({ name = common.modeGlyph(mode), size = 20, color = selected and "on_primary" or "on_surface" }),
		ui.label({
			text = noctalia.tr("mode_short." .. mode),
			fontSize = 11,
			fontWeight = selected and "semibold" or "normal",
			color = selected and "on_primary" or parts.QUIET,
			maxLines = 1,
		}),
	})
end

local function strength(state, redraw)
	local name = "adaptive_strength"
	return ui.column({ gap = 2, paddingH = 10, paddingV = 6 }, {
		ui.row({ align = "center" }, {
			settings.title(name),
			ui.label({ text = tostring(settings.level(state, name, 50)), fontSize = 13, fontWeight = "semibold", color = parts.QUIET }),
		}),
		settings.slider(state, name, 50, redraw),
		ui.row({}, {
			ui.label({ text = noctalia.tr("settings_ui.adaptive_less"), fontSize = 11, color = parts.QUIET, flexGrow = 1 }),
			ui.label({ text = noctalia.tr("settings_ui.adaptive_more"), fontSize = 11, color = parts.QUIET }),
		}),
	})
end

function M.section(state, redraw)
	if not common.supports(state, "listening_mode") then
		return nil
	end
	local current = common.setting(state, "listening_mode")
	local tiles = {}
	for _, mode in ipairs(common.availableModes(state)) do
		table.insert(tiles, modeTile(mode, current))
	end
	-- One card for the whole picker, so the modes read as one choice.
	local picker = { ui.row({ gap = 4 }, tiles) }
	if current == "adaptive" and common.supports(state, "adaptive_strength") then
		table.insert(picker, strength(state, redraw))
	end
	return parts.section("panel.listening_mode", parts.card(picker, { padding = 5, gap = 8 }))
end

-- The cycle with `mode` put in or taken out, in the order the modes are shown.
local function toggled(cycle, mode)
	local out = {}
	for _, m in ipairs(common.MODES) do
		if (table.find(cycle, m) ~= nil) ~= (m == mode) then
			table.insert(out, m)
		end
	end
	return out
end

local function cycleTile(mode, cycle)
	local included = table.find(cycle, mode) ~= nil
	return ui.column({
		key = "cycle-" .. mode,
		flexGrow = 1,
		minWidth = 74,
		gap = 4,
		paddingV = 8,
		paddingH = 2,
		radius = 12,
		align = "center",
		fill = included and parts.TINT or parts.WELL,
		tooltip = noctalia.tr(included and "panel.cycle_remove" or "panel.cycle_add"),
		onClick = function()
			local new = toggled(cycle, mode)
			if #new >= 2 then
				common.send("set", "listening_cycle", table.concat(new, ","))
			end
		end,
	}, {
		ui.glyph({ name = common.modeGlyph(mode), size = 16, color = included and "primary" or parts.QUIET }),
		ui.label({
			text = noctalia.tr("mode_short." .. mode),
			fontSize = 11,
			fontWeight = included and "semibold" or "normal",
			color = included and "primary" or parts.QUIET,
			maxLines = 1,
		}),
	})
end

function M.cycleRow(state, name)
	local cycle = common.setting(state, name) or {}
	local tiles = {}
	for _, mode in ipairs(common.availableModes(state)) do
		table.insert(tiles, cycleTile(mode, cycle))
	end
	return ui.column({ gap = 10, tooltip = settings.caption(state, name) }, {
		ui.row({ align = "center", gap = 12 }, { settings.badge(name, false), settings.title(name) }),
		ui.row({ gap = 6 }, tiles),
	})
end

return M
