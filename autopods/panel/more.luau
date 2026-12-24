--!nonstrict
-- What is rarely needed, behind "More": battery care, accessibility and what the
-- AirPods say about themselves.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")
local settings = require("./settings.luau")

local open = false

local function toneRow(redraw)
	return function(state, name)
		return ui.column({ key = "row-" .. name, gap = 4, tooltip = noctalia.tr("settings_ui.tone_volume_caption") }, {
			ui.row({ align = "center", gap = 12 }, {
				settings.badge(name, false),
				settings.title(name),
				ui.label({ text = settings.level(state, name, 100) .. "%", fontSize = 13, fontWeight = "semibold", color = parts.QUIET }),
			}),
			settings.slider(state, name, 100, redraw),
		})
	end
end

local function aboutRow(key, value)
	return ui.row({ gap = 12, align = "center" }, {
		ui.label({ text = noctalia.tr(key), fontSize = 13, color = "on_surface", flexGrow = 1 }),
		value,
	})
end

local function about(state)
	-- Editable as in Apple's settings. Keyed by the name, so a rename from elsewhere
	-- refills the field.
	local name = state.name or ""
	local rows = {
		aboutRow("about.name", ui.input({
			key = "name-" .. name,
			value = name,
			placeholder = noctalia.tr("about.name_placeholder"),
			fontSize = 13,
			controlSize = "sm",
			width = 220,
			submitOnEnter = true,
			onSubmit = function(v)
				v = noctalia.string.trim(v or "")
				if v ~= "" and v ~= name then
					common.send("rename", v)
				end
			end,
		})),
	}
	for _, field in ipairs({ "product", "model", "firmware", "serial", "address" }) do
		local value = state[field]
		if value ~= nil and value ~= "" then
			table.insert(rows, aboutRow("about." .. field, ui.label({ text = tostring(value), fontSize = 13, color = parts.QUIET, maxLines = 1, textAlign = "end" })))
		end
	end
	return parts.section("panel.about", parts.card(rows, { gap = 10 }))
end

return function(state, redraw)
	local children = {
		ui.row({
			key = "more",
			align = "center",
			paddingV = 11,
			paddingH = 14,
			radius = 18,
			fill = parts.CARD,
			onClick = function()
				open = not open
				redraw()
			end,
		}, {
			ui.label({ text = noctalia.tr("panel.more"), fontSize = 13, fontWeight = "semibold", color = "on_surface", flexGrow = 1 }),
			ui.glyph({ name = open and "chevron-up" or "chevron-down", size = 16, color = parts.QUIET }),
		}),
	}
	if open then
		-- table.insert skips a nil section.
		table.insert(children, settings.section(state, "panel.battery", { "charge_limit" }))
		table.insert(children, settings.section(state, "panel.accessibility",
			{ "tone_volume", "press_speed", "press_hold_duration", "volume_swipe_interval", "mic_mode" },
			{ tone_volume = toneRow(redraw) }))
		table.insert(children, about(state))
	end
	return ui.column({ gap = 16 }, children)
end
