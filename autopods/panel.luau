--!nonstrict
-- AirPods panel: battery, listening mode, adaptive strength and every setting
-- the connected AirPods report. Reads the service's state and sends commands
-- through the shared command key, so it never shells out itself.

local common = require("./lib/common.luau")

local state = noctalia.state.get(common.STATE_KEY) or {}
local strengthDraft = nil -- adaptive strength while the slider is dragged
local toneDraft = nil -- tone volume while the slider is dragged
local showMore = false

-- The panel's width in plugin.toml, less Noctalia's margins inside a panel (14 on
-- each side) and inside a scroll area (4).
local CONTENT_WIDTH = 440 - 2 * (14 + 4)

local CARD = "surface_container_high"
local QUIET = "on_surface_variant"
-- Fills and tracks that sit on a card. Tints of the text color, so they work in
-- light and dark palettes.
local TRACK = "on_surface/0.12"
local WELL = "on_surface/0.07"
local TINT = "primary/0.16"

-- ── small builders ─────────────────────────────────────────────────────────

local function sectionTitle(key)
	return ui.row({ paddingH = 4 }, {
		ui.label({ text = noctalia.tr(key), fontSize = 13, fontWeight = "semibold", color = "on_surface" }),
	})
end

local function card(children, props)
	local p = { gap = 10, padding = 14, radius = 18, fill = CARD }
	for k, v in pairs(props or {}) do
		p[k] = v
	end
	return ui.column(p, children)
end

-- One card of settings, a hairline between each two. The line starts where the
-- titles do.
local function group(rows)
	local out = {}
	for i, row in ipairs(rows) do
		if i > 1 then
			table.insert(out, ui.row({ key = "line-" .. i }, {
				ui.box({ width = 40, height = 1, fill = "on_surface/0.0" }),
				ui.box({ height = 1, flexGrow = 1, fill = "on_surface/0.08" }),
			}))
		end
		table.insert(out, row)
	end
	return card(out, { gap = 9, paddingV = 12 })
end

-- Noctalia's icons have a pair of AirPods but no single one. The two don't touch, so
-- "airpod-left" and "airpod-right" show one half of the pair.
local function icon(name, size, color)
	local side = string.match(name, "^airpod%-(%a+)$")
	if side == nil then
		return ui.glyph({ name = name, size = size, color = color })
	end
	return ui.column({ width = size / 2, height = size, clip = true, align = "start" }, {
		ui.glyph({ name = "device-airpods", size = size, color = color, translateX = side == "right" and -size / 2 or 0 }),
	})
end

-- A setting's icon, lit while the setting is on.
local function badge(glyph, on)
	return ui.column({ width = 28, height = 28, radius = 9, fill = on and TINT or WELL, align = "center", justify = "center" }, {
		icon(glyph, string.find(glyph, "^airpod%-") and 20 or 16, on and "primary" or QUIET),
	})
end

local function rowTitle(titleKey)
	return ui.label({ text = noctalia.tr(titleKey), fontSize = 13, color = "on_surface", flexGrow = 1, maxLines = 1 })
end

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

local function caption(name, captionKey)
	local text = noctalia.tr(captionKey)
	if common.isAssumed(state, name) then
		text ..= " " .. noctalia.tr("panel.assumed")
	end
	return text
end

local function toggleRow(name, titleKey, captionKey)
	local value = common.setting(state, name)
	return ui.row({ key = "row-" .. name, align = "center", gap = 12, tooltip = caption(name, captionKey) }, {
		badge(GLYPH[name], value == true),
		rowTitle(titleKey),
		ui.toggle({
			key = "toggle-" .. name,
			checked = value == true,
			onChange = function(v)
				common.send("set", name, v == "true" and "on" or "off")
			end,
		}),
	})
end

local function selectRow(name, titleKey, values)
	local current = common.setting(state, name)
	local labels, index = {}, 0
	for i, v in ipairs(values) do
		table.insert(labels, noctalia.tr("choice." .. v))
		if v == current then
			index = i - 1
		end
	end
	local tooltip = common.isAssumed(state, name) and noctalia.tr("panel.assumed") or nil
	return ui.row({ key = "row-" .. name, align = "center", gap = 12, tooltip = tooltip }, {
		badge(GLYPH[name], false),
		rowTitle(titleKey),
		ui.select({
			key = "select-" .. name,
			width = 134,
			controlSize = "sm",
			options = labels,
			selectedIndex = index,
			onChange = function(i)
				local v = values[(tonumber(i) or 0) + 1]
				if v ~= nil then
					common.send("set", name, v)
				end
			end,
		}),
	})
end

-- ── sections ───────────────────────────────────────────────────────────────

local RING = 64

local function batteryRing(labelKey, glyph, p, where)
	local level = p and p.level or nil
	local charging = p ~= nil and p.charging == true
	-- The case's level from the AirPods' broadcasts, when they've stopped.
	local stale = p ~= nil and p.last_known == true
	local low = level ~= nil and level <= 20 and not charging
	local status = nil
	if charging then
		status = noctalia.tr("battery.charging")
	elseif stale then
		status = noctalia.tr("battery.last_known")
	elseif where == "in" then
		status = noctalia.tr("battery.in_ear")
	elseif where == "case" then
		status = noctalia.tr("battery.in_case")
	elseif where == "out" then
		status = noctalia.tr("battery.out")
	end
	local color = low and "error" or (stale and QUIET or "primary")
	local known = level ~= nil
	local shown = charging and "bolt" or glyph
	-- Half a pair looks small next to a whole icon.
	local size = string.find(shown, "^airpod%-") and 34 or 26
	local texts = {
		ui.label({
			text = known and (tostring(level) .. "%") or "–",
			fontSize = 18,
			fontWeight = "bold",
			color = low and "error" or ((stale or not known) and QUIET or "on_surface"),
		}),
		ui.label({ text = noctalia.tr(labelKey), fontSize = 12, color = "on_surface" }),
	}
	if status ~= nil then
		table.insert(texts, ui.label({ text = status, fontSize = 11, color = QUIET }))
	end
	return ui.column({ flexGrow = 1, gap = 8, align = "center" }, {
		-- The glyph follows the ring in the column and is drawn up into its middle.
		ui.column({ width = RING, height = RING, align = "center", gap = 0 }, {
			ui.ring({ progress = known and level / 100 or 0, fill = color, track = TRACK, thickness = 5, width = RING, height = RING }),
			ui.column({ translateY = -(RING + size) / 2 }, {
				icon(shown, size, low and "error" or (charging and "primary" or (known and "on_surface" or QUIET))),
			}),
		}),
		ui.column({ gap = 1, align = "center" }, texts),
	})
end

local function batterySection()
	local ear = state.ear or {}
	local single = common.pod(state, "single")
	local rings
	if single then
		rings = { batteryRing("battery.headphones", "headphones", single, nil) }
	else
		rings = {
			batteryRing("battery.left", "airpod-left", common.pod(state, "left"), ear.left),
			batteryRing("battery.right", "airpod-right", common.pod(state, "right"), ear.right),
			batteryRing("battery.case", "device-airpods-case", common.pod(state, "case"), nil),
		}
	end
	return ui.row({ gap = 8, paddingV = 16, paddingH = 8, radius = 18, fill = CARD }, rings)
end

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
			color = selected and "on_primary" or QUIET,
			maxLines = 1,
		}),
	})
end

local function strengthSlider()
	local value = strengthDraft or common.setting(state, "adaptive_strength") or 50
	return ui.column({ gap = 2, paddingH = 10, paddingV = 6 }, {
		ui.row({ align = "center" }, {
			rowTitle("settings_ui.adaptive_strength"),
			ui.label({ text = tostring(math.floor(value + 0.5)), fontSize = 13, fontWeight = "semibold", color = QUIET }),
		}),
		ui.slider({
			key = "adaptive-strength",
			min = 0,
			max = 100,
			step = 1,
			controlSize = "sm",
			value = value,
			onChange = function(v)
				strengthDraft = tonumber(v)
				render()
			end,
			onDragEnd = function()
				if strengthDraft ~= nil then
					common.send("set", "adaptive_strength", tostring(math.floor(strengthDraft + 0.5)))
				end
			end,
		}),
		ui.row({}, {
			ui.label({ text = noctalia.tr("settings_ui.adaptive_less"), fontSize = 11, color = QUIET, flexGrow = 1 }),
			ui.label({ text = noctalia.tr("settings_ui.adaptive_more"), fontSize = 11, color = QUIET }),
		}),
	})
end

local function listeningSection()
	local current = common.setting(state, "listening_mode")
	local tiles = {}
	for _, m in ipairs(common.availableModes(state)) do
		table.insert(tiles, modeTile(m, current))
	end
	-- One card for the whole picker, so the modes read as one choice.
	local picker = { ui.row({ gap = 4 }, tiles) }
	if current == "adaptive" and common.supports(state, "adaptive_strength") then
		table.insert(picker, strengthSlider())
	end
	return ui.column({ gap = 8 }, {
		sectionTitle("panel.listening_mode"),
		card(picker, { padding = 5, gap = 8 }),
	})
end

local function cycleTile(mode, cycle)
	local included = false
	for _, m in ipairs(cycle) do
		if m == mode then
			included = true
		end
	end
	return ui.column({
		key = "cycle-" .. mode,
		flexGrow = 1,
		minWidth = 74,
		gap = 4,
		paddingV = 8,
		paddingH = 2,
		radius = 12,
		align = "center",
		fill = included and TINT or WELL,
		tooltip = noctalia.tr(included and "panel.cycle_remove" or "panel.cycle_add"),
		onClick = function()
			local nextCycle = {}
			for _, m in ipairs(common.MODES) do
				local isIn = false
				for _, c in ipairs(cycle) do
					if c == m then
						isIn = true
					end
				end
				if m == mode then
					isIn = not isIn
				end
				if isIn then
					table.insert(nextCycle, m)
				end
			end
			if #nextCycle >= 2 then
				common.send("set", "listening_cycle", table.concat(nextCycle, ","))
			end
		end,
	}, {
		ui.glyph({ name = common.modeGlyph(mode), size = 16, color = included and "primary" or QUIET }),
		ui.label({
			text = noctalia.tr("mode_short." .. mode),
			fontSize = 11,
			fontWeight = included and "semibold" or "normal",
			color = included and "primary" or QUIET,
			maxLines = 1,
		}),
	})
end

local function controlsSection()
	local rows = {}
	-- What press-and-hold does on each AirPod, as Apple's settings list them.
	for _, side in ipairs({ "left", "right" }) do
		if common.supports(state, "hold_" .. side) then
			table.insert(rows, selectRow("hold_" .. side, "settings_ui.hold_" .. side, { "noise_control", "siri" }))
		end
	end
	if common.supports(state, "listening_cycle") then
		local cycle = common.setting(state, "listening_cycle") or {}
		local tiles = {}
		for _, m in ipairs(common.availableModes(state)) do
			table.insert(tiles, cycleTile(m, cycle))
		end
		table.insert(rows, ui.column({ gap = 10, tooltip = caption("listening_cycle", "settings_ui.listening_cycle_caption") }, {
			ui.row({ align = "center", gap = 12 }, { badge(GLYPH.listening_cycle, false), rowTitle("settings_ui.listening_cycle") }),
			ui.row({ gap = 6 }, tiles),
		}))
	end
	if common.supports(state, "volume_swipe") then
		table.insert(rows, toggleRow("volume_swipe", "settings_ui.volume_swipe", "settings_ui.volume_swipe_caption"))
	end
	if common.supports(state, "allow_off") then
		table.insert(rows, toggleRow("allow_off", "settings_ui.allow_off", "settings_ui.allow_off_caption"))
	end
	if common.supports(state, "one_bud_anc") then
		table.insert(rows, toggleRow("one_bud_anc", "settings_ui.one_bud_anc", "settings_ui.one_bud_anc_caption"))
	end
	if #rows == 0 then
		return nil
	end
	return ui.column({ gap = 8 }, { sectionTitle("panel.controls"), group(rows) })
end

local function audioSection()
	local rows = {}
	if common.supports(state, "conversation_awareness") then
		local row = toggleRow("conversation_awareness", "settings_ui.conversation_awareness", "settings_ui.conversation_awareness_caption")
		table.insert(rows, row)
		if state.speaking == true then
			-- Right under its setting, so it reads as part of that row.
			rows[#rows] = ui.column({ gap = 6 }, {
				row,
				ui.row({ gap = 6, align = "center", paddingV = 6, paddingH = 10, radius = 10, fill = TINT }, {
					ui.glyph({ name = "messages", size = 14, color = "primary" }),
					ui.label({ text = noctalia.tr("panel.speaking"), fontSize = 12, color = "primary" }),
				}),
			})
		end
	end
	if common.supports(state, "personalized_volume") then
		table.insert(rows, toggleRow("personalized_volume", "settings_ui.personalized_volume", "settings_ui.personalized_volume_caption"))
	end
	if common.supports(state, "sleep_detection") then
		table.insert(rows, toggleRow("sleep_detection", "settings_ui.sleep_detection", "settings_ui.sleep_detection_caption"))
	end
	if common.supports(state, "ear_detection") then
		table.insert(rows, toggleRow("ear_detection", "settings_ui.ear_detection", "settings_ui.ear_detection_caption"))
	end
	if common.supports(state, "in_case_tone") then
		table.insert(rows, toggleRow("in_case_tone", "settings_ui.in_case_tone", "settings_ui.in_case_tone_caption"))
	end
	if #rows == 0 then
		return nil
	end
	return ui.column({ gap = 8 }, { sectionTitle("panel.audio"), group(rows) })
end

-- Two hours of heart rate, a bar per five minutes from its lowest to its highest
-- reading. Dots are times without one.
local CHART = 48

local function heartChart(history, live)
	local low, high = common.heartRange(history)
	if low == nil then
		return nil
	end
	-- At least 30 BPM from bottom to top, so a steady pulse doesn't look wild.
	local pad = math.max((30 - (high - low)) / 2, 4)
	local bottom, scale = low - pad, CHART / (high - low + 2 * pad)
	local bars = {}
	for i = 1, #history do
		local range = history[i]
		local isRange = type(range) == "table"
		local height = isRange and math.max((range[2] - range[1]) * scale, 7) or 3
		local below = isRange and ((range[1] + range[2]) / 2 - bottom) * scale - height / 2 or 0
		local newest = live and i == #history
		table.insert(bars, ui.column({ key = "beat-" .. i, flexGrow = 1, height = CHART, align = "center", gap = 0 }, {
			ui.box({ width = 1, height = math.max(CHART - below - height, 0), fill = "on_surface/0.0" }),
			ui.box({ width = isRange and 7 or 3, height = height, radius = isRange and 3.5 or 1.5, fill = isRange and (newest and "primary" or "primary/0.5") or TRACK }),
		}))
	end
	return ui.column({ gap = 6 }, {
		ui.row({ gap = 0 }, bars),
		ui.row({}, {
			ui.label({ text = noctalia.tr("heart.history"), fontSize = 11, color = QUIET, flexGrow = 1 }),
			ui.label({ text = low == high and noctalia.tr("heart.bpm", { bpm = low }) or noctalia.tr("heart.range", { low = low, high = high }), fontSize = 11, color = QUIET }),
		}),
	})
end

-- The last reading, whether the AirPods are measuring now, and the record.
local function heartReading(h)
	local live = h.status == "live"
	local lost = h.status == "no_reading"
	local known = type(h.bpm) == "number"
	local children = {
		ui.row({ align = "center", gap = 12 }, {
			ui.row({ align = "end", gap = 5, flexGrow = 1 }, {
				ui.label({ text = known and tostring(h.bpm) or "–", fontSize = 30, fontWeight = "bold", color = (live or not known) and "on_surface" or QUIET }),
				ui.column({ paddingV = 5 }, { ui.label({ text = noctalia.tr("heart.unit"), fontSize = 12, color = QUIET }) }),
			}),
			ui.row({ align = "center", gap = 6, paddingV = 4, paddingH = 10, radius = 11, fill = live and TINT or (lost and "error/0.15" or WELL) }, {
				ui.box({ width = 6, height = 6, radius = 3, fill = live and "primary" or (lost and "error" or QUIET) }),
				ui.label({ text = common.heartStatus(h), fontSize = 12, color = live and "primary" or (lost and "error" or QUIET) }),
			}),
		}),
	}
	if lost then
		table.insert(children, ui.label({ text = noctalia.tr("heart.no_reading_hint"), fontSize = 12, color = QUIET, maxLines = 2 }))
	end
	local chart = heartChart(h.history or {}, live)
	if chart ~= nil then
		table.insert(children, chart)
	end
	return ui.column({ key = "heart-reading", gap = 8 }, children)
end

local function heartSection()
	if not common.supports(state, "heart_rate") then
		return nil
	end
	local rows = { toggleRow("heart_rate", "settings_ui.heart_rate", "settings_ui.heart_rate_caption") }
	if type(state.heart_rate) == "table" then
		table.insert(rows, heartReading(state.heart_rate))
	end
	return ui.column({ gap = 8 }, { sectionTitle("panel.heart_rate"), group(rows) })
end

-- Which microphone apps get, and what that does to the sound.
local function microphoneRow(mic)
	local uses = mic.offered == true and { "airpods", "computer", "headset" } or { "computer", "headset" }
	local labels, index = {}, 0
	for i, use in ipairs(uses) do
		table.insert(labels, noctalia.tr("link.use." .. use))
		if use == mic.use then
			index = i - 1
		end
	end
	local failed = mic.failed == true
	-- While an app records from the AirPods, `music` says how they play meanwhile.
	local effect = "link.effect." .. tostring(mic.use)
	if failed then
		effect = "link.microphone_failed"
	elseif mic.music == "full" or mic.music == "dull" then
		effect = "link.recording_" .. mic.music
	end
	return ui.column({ key = "row-microphone", gap = 6, tooltip = noctalia.tr("link.microphone_caption") }, {
		ui.row({ align = "center", gap = 12 }, {
			badge("microphone", mic.use == "airpods" and not failed),
			rowTitle("link.microphone"),
			ui.select({
				key = "select-microphone",
				width = 164,
				controlSize = "sm",
				options = labels,
				selectedIndex = index,
				onChange = function(i)
					local use = uses[(tonumber(i) or 0) + 1]
					if use ~= nil then
						common.send("audio", "mic", use)
					end
				end,
			}),
		}),
		ui.label({
			text = noctalia.tr(effect),
			fontSize = 12,
			color = failed and "error" or QUIET,
			maxLines = 2,
		}),
	})
end

-- Bluetooth audio link (from PipeWire): high-quality A2DP or headset mode, and
-- the microphone that apps get.
local function audioLinkSection()
	local a = state.audio
	if type(a) ~= "table" then
		return nil
	end
	local titleKey, glyph = "link.off", "volume-off"
	if a.profile == "a2dp" then
		titleKey, glyph = "link.a2dp", "music"
	elseif a.profile == "headset" then
		titleKey, glyph = "link.headset", "headset"
	end
	local title = noctalia.tr(titleKey)
	local codec = common.codecLabel(a.codec)
	if codec ~= nil and (a.profile == "a2dp" or a.profile == "headset") then
		title ..= " · " .. codec
	end
	local status = {
		ui.label({ text = title, fontSize = 14, fontWeight = "semibold", color = "on_surface", maxLines = 1 }),
	}
	if type(a.mic) == "string" and a.mic ~= "" then
		table.insert(status, ui.label({ text = noctalia.tr("link.mic", { name = a.mic }), fontSize = 12, color = QUIET, maxLines = 1 }))
	end
	local summary = {
		ui.row({ align = "center", gap = 12 }, {
			badge(glyph, a.profile == "a2dp"),
			ui.column({ flexGrow = 1, gap = 1 }, status),
		}),
	}
	for _, entry in ipairs(common.recording(state)) do
		table.insert(summary, ui.row({ gap = 8, align = "center", paddingV = 7, paddingH = 10, radius = 10, fill = "error/0.15" }, {
			ui.glyph({ name = "microphone", size = 14, color = "error" }),
			ui.label({ text = common.recordingText(entry), fontSize = 12, color = "error", flexGrow = 1, maxLines = 1 }),
		}))
	end
	local rows = { ui.column({ gap = 10 }, summary) }
	if a.wireplumber == true and type(a.microphone) == "table" then
		table.insert(rows, microphoneRow(a.microphone))
	end
	return ui.column({ gap = 8 }, { sectionTitle("panel.audio_link"), group(rows) })
end

local function toneVolumeRow()
	local value = toneDraft or common.setting(state, "tone_volume") or 100
	return ui.column({ key = "row-tone_volume", gap = 4, tooltip = noctalia.tr("settings_ui.tone_volume_caption") }, {
		ui.row({ align = "center", gap = 12 }, {
			badge(GLYPH.tone_volume, false),
			rowTitle("settings_ui.tone_volume"),
			ui.label({ text = tostring(math.floor(value + 0.5)) .. "%", fontSize = 13, fontWeight = "semibold", color = QUIET }),
		}),
		ui.slider({
			key = "tone-volume",
			min = 0,
			max = 100,
			step = 1,
			controlSize = "sm",
			value = value,
			onChange = function(v)
				toneDraft = tonumber(v)
				render()
			end,
			onDragEnd = function()
				if toneDraft ~= nil then
					common.send("set", "tone_volume", tostring(math.floor(toneDraft + 0.5)))
				end
			end,
		}),
	})
end

local function accessibilitySection()
	local rows = {}
	if common.supports(state, "tone_volume") then
		table.insert(rows, toneVolumeRow())
	end
	if common.supports(state, "press_speed") then
		table.insert(rows, selectRow("press_speed", "settings_ui.press_speed", { "default", "slower", "slowest" }))
	end
	if common.supports(state, "press_hold_duration") then
		table.insert(rows, selectRow("press_hold_duration", "settings_ui.press_hold_duration", { "default", "shorter", "shortest" }))
	end
	if common.supports(state, "volume_swipe_interval") then
		table.insert(rows, selectRow("volume_swipe_interval", "settings_ui.volume_swipe_interval", { "default", "longer", "longest" }))
	end
	if common.supports(state, "mic_mode") then
		table.insert(rows, selectRow("mic_mode", "settings_ui.mic_mode", { "automatic", "right", "left" }))
	end
	if #rows == 0 then
		return nil
	end
	return ui.column({ gap = 8 }, { sectionTitle("panel.accessibility"), group(rows) })
end

local function aboutSection()
	local rows = {}
	local function info(key, value)
		if value ~= nil and value ~= "" then
			table.insert(rows, ui.row({ gap = 12, align = "center" }, {
				ui.label({ text = noctalia.tr(key), fontSize = 13, color = "on_surface", flexGrow = 1 }),
				ui.label({ text = tostring(value), fontSize = 13, color = QUIET, maxLines = 1, textAlign = "end" }),
			}))
		end
	end
	-- The name, editable as in Apple's settings. Keyed by the name, so a
	-- rename from elsewhere refills the field.
	local name = state.name or ""
	table.insert(rows, ui.row({ gap = 12, align = "center" }, {
		ui.label({ text = noctalia.tr("about.name"), fontSize = 13, color = "on_surface", flexGrow = 1 }),
		ui.input({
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
		}),
	}))
	info("about.product", state.product)
	info("about.model", state.model)
	info("about.firmware", state.firmware)
	info("about.serial", state.serial)
	info("about.address", state.address)
	return ui.column({ gap = 8 }, { sectionTitle("panel.about"), card(rows, { gap = 10 }) })
end

local function moreSection()
	local children = {
		ui.row({
			key = "more",
			align = "center",
			paddingV = 11,
			paddingH = 14,
			radius = 18,
			fill = CARD,
			onClick = function()
				showMore = not showMore
				render()
			end,
		}, {
			ui.label({ text = noctalia.tr("panel.more"), fontSize = 13, fontWeight = "semibold", color = "on_surface", flexGrow = 1 }),
			ui.glyph({ name = showMore and "chevron-up" or "chevron-down", size = 16, color = QUIET }),
		}),
	}
	if showMore then
		if common.supports(state, "charge_limit") then
			table.insert(children, ui.column({ gap = 8 }, {
				sectionTitle("panel.battery"),
				group({ toggleRow("charge_limit", "settings_ui.charge_limit", "settings_ui.charge_limit_caption") }),
			}))
		end
		local access = accessibilitySection()
		if access ~= nil then
			table.insert(children, access)
		end
		table.insert(children, aboutSection())
	end
	return ui.column({ gap = 16 }, children)
end

local function disconnectedBody()
	local s = state.status
	local use = common.elsewhere(state)
	local inCall = common.inCall(state)
	local hintKey = "hint.no_device"
	if state.helper == "missing" then
		hintKey = "hint.no_helper"
	elseif s == "bluetooth_off" then
		hintKey = "hint.bluetooth_off"
	elseif s == "error" then
		hintKey = "hint.error"
	elseif s == "starting" or s == "connecting" then
		hintKey = "hint.connecting"
	elseif inCall then
		hintKey = "hint.elsewhere_call"
	elseif use == "music" then
		hintKey = "hint.elsewhere_music"
	elseif use == "idle" or use == "other" then
		hintKey = "hint.elsewhere"
	end
	local children = {
		ui.column({ width = 72, height = 72, radius = 36, fill = WELL, align = "center", justify = "center" }, {
			ui.glyph({ name = s == "bluetooth_off" and "bluetooth-off" or "device-airpods", size = 34, color = QUIET }),
		}),
		ui.label({ text = common.statusText(state), fontSize = 16, fontWeight = "semibold", color = "on_surface" }),
		ui.label({ text = noctalia.tr(hintKey), fontSize = 13, color = QUIET, textAlign = "center", maxLines = 4, maxWidth = 320 }),
	}
	if type(state.error) == "string" and state.error ~= "" then
		table.insert(children, ui.label({ text = state.error, fontSize = 11, color = "error", textAlign = "center", maxLines = 3, maxWidth = 320 }))
	end
	-- Moving them would cut the call off.
	if s == "error" or (s == "no_device" and not inCall) then
		local move = s == "no_device" and use ~= nil and use ~= "none"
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
	return card(children, { align = "center", padding = 28, gap = 12 })
end

-- ── render ─────────────────────────────────────────────────────────────────

function render()
	local connected = common.isConnected(state)
	local body = {}

	if type(state.commandError) == "string" and state.commandError ~= "" then
		table.insert(body, ui.row({ gap = 6, align = "center", padding = 10, radius = 12, fill = "error/0.15" }, {
			ui.glyph({ name = "alert-circle", size = 16, color = "error" }),
			ui.label({ text = state.commandError, fontSize = 12, color = "error", flexGrow = 1, maxLines = 3 }),
		}))
	end

	if connected then
		table.insert(body, batterySection())
		if common.supports(state, "listening_mode") then
			table.insert(body, listeningSection())
		end
		local pulse = heartSection()
		if pulse ~= nil then
			table.insert(body, pulse)
		end
		-- Not ipairs over a literal: a nil section would hide the ones after it.
		local link, audio, controls = audioLinkSection(), audioSection(), controlsSection()
		if link ~= nil then
			table.insert(body, link)
		end
		if audio ~= nil then
			table.insert(body, audio)
		end
		if controls ~= nil then
			table.insert(body, controls)
		end
		table.insert(body, moreSection())
	else
		table.insert(body, disconnectedBody())
	end

	local subtitle = connected and (state.product or "AirPods") or common.statusText(state)
	if connected and type(state.source) == "table" and state.source.here == false then
		subtitle ..= " · " .. noctalia.tr(state.source.use == "call" and "status.elsewhere_call" or "status.elsewhere_music")
	end
	local header = {
		ui.column({ flexGrow = 1, gap = 1 }, {
			ui.label({ text = connected and (state.name or "AirPods") or noctalia.tr("panel.title"), fontSize = 19, fontWeight = "bold", color = "on_surface", maxLines = 1 }),
			ui.label({ text = subtitle, fontSize = 13, color = QUIET, maxLines = 1 }),
		}),
	}
	-- A nil among the children would be an error in the shell's log.
	if connected then
		table.insert(header, ui.button({
			text = noctalia.tr("panel.release"),
			tooltip = noctalia.tr("panel.release_caption"),
			glyph = "bluetooth-off",
			controlSize = "sm",
			onClick = function()
				common.send("release")
			end,
		}))
	end
	table.insert(header, ui.button({ glyph = "x", variant = "ghost", controlSize = "sm", onClick = function() panel.close() end }))
	local content = ui.column({ width = CONTENT_WIDTH, gap = 16, padding = 12 }, {
		ui.row({ align = "center", gap = 12, paddingH = 4 }, header),
		ui.column({ gap = 18 }, body),
	})
	-- ui.scroll can't hide its scroll bar, so it is wider than the panel and the
	-- bar falls in the part that is clipped off.
	panel.render(ui.column({ flexGrow = 1, clip = true, align = "start" }, {
		ui.column({ width = CONTENT_WIDTH + 48, flexGrow = 1 }, {
			ui.scroll({ flexGrow = 1 }, { content }),
		}),
	}))
end

noctalia.state.watch(common.STATE_KEY, function(value)
	if type(value) == "table" then
		state = value
		-- Drop the drag draft once the device reports the value we sent.
		if strengthDraft ~= nil and common.setting(state, "adaptive_strength") == math.floor(strengthDraft + 0.5) then
			strengthDraft = nil
		end
		-- Or once the AirPods disconnect: the write may never have arrived.
		if toneDraft ~= nil and (not common.isConnected(state) or common.setting(state, "tone_volume") == math.floor(toneDraft + 0.5)) then
			toneDraft = nil
		end
		render()
	end
end)

-- While someone looks, the helper measures without a break. A request lasts 20
-- seconds, and ticks stop when the panel closes.
panel.setWantsSecondTicks(true)
local watchedAt = 0
-- And it listens for AirPods that are elsewhere, for 30 seconds at a time.
local locatedAt = 0

function update()
	local now = noctalia.nowMs()
	if common.isConnected(state) and type(state.heart_rate) == "table" and now - watchedAt >= 10000 then
		watchedAt = now
		common.send("heart_rate")
	end
	if state.connected == false and state.status == "no_device" and now - locatedAt >= 20000 then
		locatedAt = now
		common.send("locate")
	end
end

function onOpen(_context)
	watchedAt = 0
	state = noctalia.state.get(common.STATE_KEY) or state
	strengthDraft = nil
	toneDraft = nil
	render()
end

render()
