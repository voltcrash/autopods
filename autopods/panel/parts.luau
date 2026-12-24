--!nonstrict
-- What the panel's sections are built from.

local M = {}

-- The panel's width in plugin.toml, less Noctalia's margins inside a panel (14 on
-- each side) and inside a scroll area (4).
M.WIDTH = 440 - 2 * (14 + 4)

M.CARD = "surface_container_high"
M.QUIET = "on_surface_variant"
-- Fills and tracks that sit on a card. Tints of the text color, so they work in
-- light and dark palettes.
M.TRACK = "on_surface/0.12"
M.WELL = "on_surface/0.07"
M.TINT = "primary/0.16"
M.ALARM = "error/0.15"
M.CLEAR = "on_surface/0.0"

function M.title(key)
	return ui.row({ paddingH = 4 }, {
		ui.label({ text = noctalia.tr(key), fontSize = 13, fontWeight = "semibold", color = "on_surface" }),
	})
end

function M.section(titleKey, content)
	return ui.column({ gap = 8 }, { M.title(titleKey), content })
end

function M.card(children, props)
	local p = { gap = 10, padding = 14, radius = 18, fill = M.CARD }
	for k, v in pairs(props or {}) do
		p[k] = v
	end
	return ui.column(p, children)
end

-- One card of rows, a hairline between each two. The line starts where the titles
-- do.
function M.group(rows)
	local out = {}
	for i, row in ipairs(rows) do
		if i > 1 then
			table.insert(out, ui.row({ key = "line-" .. i }, {
				ui.box({ width = 40, height = 1, fill = M.CLEAR }),
				ui.box({ height = 1, flexGrow = 1, fill = "on_surface/0.08" }),
			}))
		end
		table.insert(out, row)
	end
	return M.card(out, { gap = 9, paddingV = 12 })
end

-- Whether the icon shows one AirPod.
function M.isHalf(name)
	return string.find(name, "^airpod%-") ~= nil
end

-- Noctalia's icons have a pair of AirPods but no single one. The two don't touch, so
-- "airpod-left" and "airpod-right" show one half of the pair.
function M.icon(name, size, color)
	if not M.isHalf(name) then
		return ui.glyph({ name = name, size = size, color = color })
	end
	return ui.column({ width = size / 2, height = size, clip = true, align = "start" }, {
		ui.glyph({ name = "device-airpods", size = size, color = color, translateX = name == "airpod-right" and -size / 2 or 0 }),
	})
end

-- A row's icon, lit while what the row is about is on.
function M.badge(glyph, on)
	return ui.column({ width = 28, height = 28, radius = 9, fill = on and M.TINT or M.WELL, align = "center", justify = "center" }, {
		M.icon(glyph, M.isHalf(glyph) and 20 or 16, on and "primary" or M.QUIET),
	})
end

function M.rowTitle(key)
	return ui.label({ text = noctalia.tr(key), fontSize = 13, color = "on_surface", flexGrow = 1, maxLines = 1 })
end

-- A menu of `values`. `label` is what their texts start with, `onPick` gets the one
-- picked.
function M.menu(key, width, values, label, current, onPick)
	local options, index = {}, 0
	for i, v in ipairs(values) do
		table.insert(options, noctalia.tr(label .. v))
		if v == current then
			index = i - 1
		end
	end
	return ui.select({
		key = key,
		width = width,
		controlSize = "sm",
		options = options,
		selectedIndex = index,
		onChange = function(i)
			local v = values[(tonumber(i) or 0) + 1]
			if v ~= nil then
				onPick(v)
			end
		end,
	})
end

return M
