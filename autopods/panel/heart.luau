--!nonstrict
-- The heart rate: the last reading and a record of the last two hours.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")
local settings = require("./settings.luau")

local CHART = 48

-- A bar per five minutes from its lowest to its highest reading. Dots are times
-- without one.
local function chart(history, live)
	local low, high = common.heartRange(history)
	if low == nil then
		return nil
	end
	-- At least 30 BPM from bottom to top, so a steady pulse doesn't look wild.
	local pad = math.max((30 - (high - low)) / 2, 4)
	local bottom, scale = low - pad, CHART / (high - low + 2 * pad)
	local bars = {}
	for i = 1, #history do -- not ipairs, which stops at the first gap
		local range = history[i]
		local width, height, below, fill = 3, 3, 0, parts.TRACK
		if type(range) == "table" then
			width = 7
			height = math.max((range[2] - range[1]) * scale, width)
			below = ((range[1] + range[2]) / 2 - bottom) * scale - height / 2
			fill = live and i == #history and "primary" or "primary/0.5"
		end
		table.insert(bars, ui.column({ key = "beat-" .. i, flexGrow = 1, height = CHART, align = "center", gap = 0 }, {
			ui.box({ width = 1, height = math.max(CHART - below - height, 0), fill = parts.CLEAR }),
			ui.box({ width = width, height = height, radius = width / 2, fill = fill }),
		}))
	end
	local span = low == high and noctalia.tr("heart.bpm", { bpm = low }) or noctalia.tr("heart.range", { low = low, high = high })
	return ui.column({ gap = 6 }, {
		ui.row({ gap = 0 }, bars),
		ui.row({}, {
			ui.label({ text = noctalia.tr("heart.history"), fontSize = 11, color = parts.QUIET, flexGrow = 1 }),
			ui.label({ text = span, fontSize = 11, color = parts.QUIET }),
		}),
	})
end

-- The last reading, whether the AirPods are measuring now, and the record.
local function reading(h)
	local live = h.status == "live"
	local lost = h.status == "no_reading"
	local known = type(h.bpm) == "number"
	local color = live and "primary" or (lost and "error" or parts.QUIET)
	local children = {
		ui.row({ align = "center", gap = 12 }, {
			ui.row({ align = "end", gap = 5, flexGrow = 1 }, {
				ui.label({ text = known and tostring(h.bpm) or "–", fontSize = 30, fontWeight = "bold", color = (live or not known) and "on_surface" or parts.QUIET }),
				ui.column({ paddingV = 5 }, { ui.label({ text = noctalia.tr("heart.unit"), fontSize = 12, color = parts.QUIET }) }),
			}),
			ui.row({ align = "center", gap = 6, paddingV = 4, paddingH = 10, radius = 11, fill = live and parts.TINT or (lost and parts.ALARM or parts.WELL) }, {
				ui.box({ width = 6, height = 6, radius = 3, fill = color }),
				ui.label({ text = common.heartStatus(h), fontSize = 12, color = color }),
			}),
		}),
	}
	if lost then
		table.insert(children, ui.label({ text = noctalia.tr("heart.no_reading_hint"), fontSize = 12, color = parts.QUIET, maxLines = 2 }))
	end
	local record = chart(h.history or {}, live)
	if record ~= nil then
		table.insert(children, record)
	end
	return ui.column({ key = "heart-reading", gap = 8 }, children)
end

return function(state)
	if not common.supports(state, "heart_rate") then
		return nil
	end
	local rows = { settings.row(state, "heart_rate") }
	if type(state.heart_rate) == "table" then
		table.insert(rows, reading(state.heart_rate))
	end
	return parts.section("panel.heart_rate", parts.group(rows))
end
