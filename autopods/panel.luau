--!nonstrict
-- AirPods panel: battery, listening mode, adaptive strength and every setting the
-- connected AirPods report. Its sections are in panel/. Reads the service's state and
-- sends commands through the shared command key, so it never shells out itself.

local common = require("./lib/common.luau")
local audioLink = require("./panel/link.luau")
local battery = require("./panel/battery.luau")
local disconnected = require("./panel/disconnected.luau")
local heart = require("./panel/heart.luau")
local listening = require("./panel/listening.luau")
local more = require("./panel/more.luau")
local parts = require("./panel/parts.luau")
local settings = require("./panel/settings.luau")

local state
-- How old the heart rate shown is, in words. That changes by itself.
local heartStatus = nil

local function currentHeartStatus()
	return type(state.heart_rate) == "table" and common.heartStatus(state.heart_rate) or nil
end

-- "They hear you talking", right under its setting, so it reads as part of that row.
local function conversationRow(s, name)
	local row = settings.row(s, name)
	if s.speaking ~= true then
		return row
	end
	return ui.column({ gap = 6 }, {
		row,
		ui.row({ gap = 6, align = "center", paddingV = 6, paddingH = 10, radius = 10, fill = parts.TINT }, {
			ui.glyph({ name = "messages", size = 14, color = "primary" }),
			ui.label({ text = noctalia.tr("panel.speaking"), fontSize = 12, color = "primary" }),
		}),
	})
end

local function header(connected)
	local subtitle = connected and (state.product or "AirPods") or common.statusText(state)
	if connected and type(state.source) == "table" and state.source.here == false then
		subtitle ..= " · " .. noctalia.tr(state.source.use == "call" and "status.elsewhere_call" or "status.elsewhere_music")
	end
	local children = {
		ui.column({ flexGrow = 1, gap = 1 }, {
			ui.label({ text = connected and (state.name or "AirPods") or noctalia.tr("panel.title"), fontSize = 19, fontWeight = "bold", color = "on_surface", maxLines = 1 }),
			ui.label({ text = subtitle, fontSize = 13, color = parts.QUIET, maxLines = 1 }),
		}),
	}
	if connected then
		table.insert(children, ui.button({
			text = noctalia.tr("panel.release"),
			tooltip = noctalia.tr("panel.release_caption"),
			glyph = "bluetooth-off",
			controlSize = "sm",
			onClick = function()
				common.send("release")
			end,
		}))
	end
	table.insert(children, ui.button({ glyph = "x", variant = "ghost", controlSize = "sm", onClick = function() panel.close() end }))
	return ui.row({ align = "center", gap = 12, paddingH = 4 }, children)
end

local function render()
	heartStatus = currentHeartStatus()
	local connected = common.isConnected(state)
	-- A section the AirPods don't have is nil, which table.insert skips. In a list
	-- written out, it would leave a hole.
	local body = {}
	if type(state.commandError) == "string" and state.commandError ~= "" then
		table.insert(body, ui.row({ gap = 6, align = "center", padding = 10, radius = 12, fill = parts.ALARM }, {
			ui.glyph({ name = "alert-circle", size = 16, color = "error" }),
			ui.label({ text = state.commandError, fontSize = 12, color = "error", flexGrow = 1, maxLines = 3 }),
		}))
	end
	if connected then
		table.insert(body, battery(state))
		table.insert(body, listening.section(state, render))
		table.insert(body, heart(state))
		table.insert(body, audioLink(state))
		table.insert(body, settings.section(state, "panel.audio",
			{ "conversation_awareness", "personalized_volume", "sleep_detection", "ear_detection", "in_case_tone" },
			{ conversation_awareness = conversationRow }))
		-- What press-and-hold does on each AirPod first, as Apple's settings list them.
		table.insert(body, settings.section(state, "panel.controls",
			{ "hold_left", "hold_right", "listening_cycle", "volume_swipe", "allow_off", "one_bud_anc" },
			{ listening_cycle = listening.cycleRow }))
		table.insert(body, more(state, render))
	else
		table.insert(body, disconnected(state))
	end

	local content = ui.column({ width = parts.WIDTH, gap = 16, padding = 12 }, {
		header(connected),
		ui.column({ gap = 18 }, body),
	})
	-- ui.scroll can't hide its scroll bar, so it is wider than the panel and the
	-- bar falls in the part that is clipped off.
	panel.render(ui.column({ flexGrow = 1, clip = true, align = "start" }, {
		ui.column({ width = parts.WIDTH + 48, flexGrow = 1 }, {
			ui.scroll({ flexGrow = 1 }, { content }),
		}),
	}))
end

state = common.follow(function(new)
	state = new
	settings.settle(state)
	render()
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
	if currentHeartStatus() ~= heartStatus then
		render()
	end
end

function onOpen(_context)
	watchedAt = 0
	state = noctalia.state.get(common.STATE_KEY) or state
	settings.forgetDrafts()
	render()
end

render()
