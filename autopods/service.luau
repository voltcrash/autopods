--!nonstrict
-- AirPods service. Owns the bin/autopodsd helper: starts it with runStream,
-- republishes every state line it prints, restarts it if it goes quiet, and
-- runs the client side of every command so the UI entries never shell out.
-- Also does the host-side niceties: pause media when an AirPod comes out, a
-- low-battery notification, an OSD when the listening mode is cycled, and
-- moving the AirPods between this computer and another device.

local common = require("./lib/common.luau")

local HEARTBEAT_TIMEOUT_MS = 35000
local ERROR_SHOW_MS = 5000
local LOW_BATTERY = 15
local LOW_BATTERY_RESET = 25

local helper = (noctalia.pluginDir() or ".") .. "/bin/autopodsd"

local state = { status = "starting", connected = false, helper = "starting" }
local lastLineMs = 0
local commandError = ""
local commandErrorUntil = 0

-- Ear auto-pause bookkeeping.
local prevInEar = nil
local pausedPlayer = nil -- busName of the player we paused
local inEarAtPause = 0

local lowAlerted = false
local alertAddress = nil -- pair the alert latch belongs to

local function shellQuote(s)
	return "'" .. string.gsub(s, "'", "'\\''") .. "'"
end

local function publish()
	local out = table.clone(state)
	if commandError ~= "" and noctalia.nowMs() < commandErrorUntil then
		out.commandError = commandError
	end
	noctalia.state.set(common.STATE_KEY, out)
end

-- Address the MPRIS player directly, so a switch of the active player
-- between the check and the command cannot redirect it.
local function media(busName, method)
	noctalia.runAsync({
		"busctl", "--user", "call", busName,
		"/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", method,
	})
end

local function countInEar(s)
	if type(s.ear) ~= "table" then
		return nil
	end
	local n = 0
	for _, where in pairs(s.ear) do
		if where == "in" then
			n += 1
		end
	end
	return n
end

local function handleEar(s)
	local inEar = countInEar(s)
	if inEar == nil or not s.connected then
		prevInEar = nil
		pausedPlayer = nil
		return
	end
	if prevInEar ~= nil and noctalia.getConfig("pause_on_removal") ~= false then
		if inEar < prevInEar then
			local player = noctalia.mediaPlayer()
			if player ~= nil and player.status == "Playing" then
				media(player.busName, "Pause")
				pausedPlayer = player.busName
				inEarAtPause = prevInEar
			end
		elseif inEar > prevInEar and pausedPlayer ~= nil and inEar >= inEarAtPause then
			-- Resume only the player we paused, and only if it is still paused.
			local player = noctalia.mediaPlayer()
			if player ~= nil and player.busName == pausedPlayer and player.status == "Paused" then
				media(pausedPlayer, "Play")
			end
			pausedPlayer = nil
		end
	end
	prevInEar = inEar
end

local function handleBattery(s)
	if noctalia.getConfig("low_battery_alert") == false or not s.connected then
		return
	end
	if s.address ~= alertAddress then
		alertAddress = s.address
		lowAlerted = false
	end
	-- Lowest discharging bud (or headset): a charging bud must not hide a draining one.
	local level = nil
	for _, name in ipairs({ "left", "right", "single" }) do
		local p = common.pod(s, name)
		if p ~= nil and p.charging ~= true and (level == nil or p.level < level) then
			level = p.level
		end
	end
	if level == nil then
		return -- no reading (or all charging): keep the alert latch as it is
	end
	if level >= LOW_BATTERY_RESET then
		lowAlerted = false
	elseif level <= LOW_BATTERY and not lowAlerted then
		lowAlerted = true
		noctalia.notify(
			noctalia.tr("notify.low_battery_title"),
			noctalia.tr("notify.low_battery_body", { name = s.name or "AirPods", level = level })
		)
	end
end

-- ── Moving between devices ─────────────────────────────────────────────────

local run -- defined below

-- How long after playback starts here the AirPods may still be taken.
local TAKE_MS = 15000
-- How long moving them may take before playback goes on without them.
local MOVE_MS = 15000
-- How long to leave them alone after they left or were asked to join.
local JOIN_MS = 10000
-- How often to ask the helper to watch. It stops after 150 seconds.
local WATCH_MS = 60000
local wasPlaying = nil -- nil until the first look
local takeSince = nil -- when playback started, while looking for the AirPods
local move = nil -- the move in progress: player, from, deadline, connecting
local silentSince = nil
local wasAway = nil -- whether they last played for another device, nil until known
local sentAway = false -- disconnected on request: don't join them again
local joinAt = 0
local locateAt = 0
local heardAt = 0
local watchAt = 0 -- when the helper was last asked to watch for the AirPods

-- Connects the AirPods here. What plays waits for them, so it doesn't start on
-- the speakers.
local function moveHere(use)
	move = { from = use, deadline = noctalia.nowMs() + MOVE_MS }
	local player = noctalia.mediaPlayer()
	if player ~= nil and player.status == "Playing" then
		move.player = player.busName
		media(player.busName, "Pause")
	end
	run({ "reconnect" })
end

-- Playback started here while the AirPods are elsewhere: take them, even if that
-- stops music there. Never during a call.
local function considerTaking(s)
	local near = s.nearby
	-- Only news from after the start counts: a call may have begun since.
	if takeSince == nil or s.connected or s.status ~= "no_device" or type(near) ~= "table" or near.at * 1000 < takeSince then
		return
	end
	if near.worn ~= true then
		return -- still time to put one in
	end
	takeSince = nil
	if near.use == "idle" or near.use == "none" or near.use == "music" then
		moveHere(near.use)
	end
end

-- Goes on playing once the AirPods can play, or won't come, and offers the way
-- back.
local function finishMove(s, now)
	if move == nil then
		return
	end
	if s.status == "connecting" then
		move.connecting = true
	end
	local ready = s.connected and type(s.audio) == "table" and s.audio.codec ~= nil
	local failed = move.connecting and s.status == "no_device"
	if not ready and not failed and now < move.deadline then
		return
	end
	local done = move
	move = nil
	if done.player ~= nil then
		local player = noctalia.mediaPlayer()
		if player == nil or player.busName ~= done.player or player.status ~= "Playing" then
			media(done.player, "Play")
		end
		wasPlaying = true -- our own start is no reason to look for them again
	end
	-- Shared AirPods go back by themselves when the other device plays.
	if s.connected and not s.shared and done.from ~= "none" then
		noctalia.notify(noctalia.tr("notify.moved_title"), noctalia.tr(done.from == "music" and "notify.moved_body_playing" or "notify.moved_body"), {
			actions = { { id = "back", label = noctalia.tr("notify.move_back") } },
			onAction = "onMoveBack",
		})
	end
end

local function watchPlayback(now)
	if move ~= nil then
		return
	end
	local player = noctalia.mediaPlayer()
	local playing = player ~= nil and player.status == "Playing"
	local started = playing and wasPlaying == false
	wasPlaying = playing
	if not playing or common.isConnected(state) or (takeSince ~= nil and now - takeSince > TAKE_MS) then
		takeSince = nil
	end
	-- The other device's turn can leave a player's sound stuck.
	if started and common.isConnected(state) and state.shared then
		run({ "audio", "revive" })
	end
	if started and not common.isConnected(state) and noctalia.getConfig("take_on_play") ~= false then
		-- Whole seconds, like the helper's times.
		takeSince = now - now % 1000
		sentAway = false
		run({ "locate" })
	end
end

-- Lets another device have the AirPods. What plays here would go on from the
-- speakers, so it is paused first.
local function letGo()
	local audio = state.audio
	local player = noctalia.mediaPlayer()
	if type(audio) == "table" and audio.playing == true and player ~= nil and player.status == "Playing" then
		media(player.busName, "Pause")
	end
	sentAway = true
	run({ "release" })
end

function onMoveBack(_id)
	if common.isConnected(state) then
		letGo()
	end
end

-- An iPhone only gets the AirPods once this computer lets go of them, so do that
-- when it has nothing to play. One in an ear is enough: taking the other out
-- pauses playback here, and may be how someone listens to the iPhone. Not while
-- both are out, so playback can go on when they are put back in.
local function watchSilence(now)
	local seconds = tonumber(noctalia.getConfig("release_after")) or 0
	local audio = state.audio
	local quiet = common.isConnected(state) and type(audio) == "table" and audio.playing == false and #common.recording(state) == 0
	-- Shared AirPods don't have to be let go.
	if seconds <= 0 or state.shared or not quiet or wasPlaying or move ~= nil or countInEar(state) == 0 then
		silentSince = nil
		return
	end
	silentSince = silentSince or now
	if now - silentSince >= seconds * 1000 then
		silentSince = nil
		run({ "release" })
	end
end

-- AirPods shared with another device play for whichever started last. Pause here
-- when that is the other one, or this computer plays on unheard.
local function handleSource(s)
	if not s.connected then
		wasAway = nil
		return
	end
	local away = type(s.source) == "table" and s.source.here == false
	if away and wasAway == false and move == nil then
		local player = noctalia.mediaPlayer()
		if player ~= nil and player.status == "Playing" then
			media(player.busName, "Pause")
			wasPlaying = false
		end
	end
	wasAway = away
end

-- They can only be shared while this computer is connected to them too, so join
-- them once someone wears them on another device. Joining doesn't stop anything
-- there.
local function mayJoin(s)
	return s.shared == true and not s.connected and s.status == "no_device" and not sentAway
		and move == nil and takeSince == nil and noctalia.getConfig("take_on_play") ~= false
end

local function considerJoining(s)
	local near = s.nearby
	if type(near) ~= "table" then
		return
	end
	heardAt = noctalia.nowMs()
	-- They take two devices: a third would push one out.
	if heardAt - joinAt >= JOIN_MS and mayJoin(s) and near.worn == true and near.hosts < 2 and near.use ~= "other" and not common.inCall(s) then
		joinAt = heardAt
		run({ "reconnect" })
	end
end

-- The helper connects them as soon as they turn up, for example when their case
-- is opened, for as long as it is asked to. Without that, listen for a moment
-- every now and then, more often while they are around.
local function watchShared(now)
	if noctalia.getConfig("connect_on_open") ~= false then
		if state.helper == "ok" and now - watchAt >= WATCH_MS then
			watchAt = now
			run({ "watch" })
		end
	elseif mayJoin(state) and now - locateAt >= (now - heardAt < 120000 and 10000 or 30000) then
		locateAt = now
		run({ "locate", "4" })
	end
end

local function onLine(line)
	local event = noctalia.json.decode(line)
	if type(event) ~= "table" or event.type ~= "state" then
		return
	end
	lastLineMs = noctalia.nowMs()
	-- The bin/autopodsd wrapper reports "missing" when there's no helper for this CPU.
	if event.helper ~= "missing" then
		event.helper = "ok"
	end
	handleEar(event)
	handleBattery(event)
	finishMove(event, lastLineMs)
	considerTaking(event)
	handleSource(event)
	considerJoining(event)
	if event.connected and not state.connected then
		sentAway = false
	elseif state.connected and not event.connected then
		joinAt = lastLineMs
	end
	state = event
	publish()
end

local function configuredAddress()
	local address = noctalia.getConfig("device_address")
	return type(address) == "string" and noctalia.string.trim(address) or ""
end
local runningAddress = configuredAddress()

local function startHelper()
	local cmd = "exec " .. shellQuote(helper) .. " daemon"
	runningAddress = configuredAddress()
	if runningAddress ~= "" then
		cmd ..= " --address " .. shellQuote(runningAddress)
	end
	lastLineMs = noctalia.nowMs()
	watchAt = 0
	if not noctalia.runStream(cmd, onLine) then
		state = { status = "error", connected = false, helper = "failed" }
		publish()
	end
end

local function showModeOsd(mode)
	if noctalia.getConfig("osd_on_mode_change") == false or mode == nil or mode == "" then
		return
	end
	noctalia.osd.show(common.modeGlyph(mode), common.modeLabel(mode), { inactive = mode == "off" })
end

-- args: the autopodsd client argv, e.g. { "set", "conversation_awareness", "on" }.
function run(args, osd)
	local argv = { helper }
	for _, a in ipairs(args) do
		table.insert(argv, tostring(a))
	end
	noctalia.runAsync(argv, function(result)
		if result.exitCode ~= 0 then
			local msg = noctalia.string.trim(result.stderr or "")
			if msg == "" then
				msg = noctalia.tr("errors.command_failed")
			end
			commandError = msg
			commandErrorUntil = noctalia.nowMs() + ERROR_SHOW_MS
			publish()
			return
		end
		if osd then
			showModeOsd(noctalia.string.trim(result.stdout or ""))
		end
	end, 10000)
end

noctalia.state.watch(common.COMMAND_KEY, function(cmd)
	if type(cmd) ~= "table" or type(cmd.args) ~= "table" or #cmd.args == 0 then
		return
	end
	local verb = cmd.args[1]
	if verb == "release" then
		letGo()
		return
	end
	run(cmd.args, verb == "cycle" or verb == "mode")
end)

-- IPC, for keybinds:
--   noctalia msg plugin voltcrash/autopods:service all cycle
--   noctalia msg plugin voltcrash/autopods:service all mode anc
--   noctalia msg plugin voltcrash/autopods:service all set conversation_awareness on
--   noctalia msg plugin voltcrash/autopods:service all audio mic airpods
--   noctalia msg plugin voltcrash/autopods:service all audio profile headset
--   noctalia msg plugin voltcrash/autopods:service all rename Desk Pods
--   noctalia msg plugin voltcrash/autopods:service all reconnect
--   noctalia msg plugin voltcrash/autopods:service all release
function onIpc(event, payload)
	local args = { event }
	if type(payload) == "string" and payload ~= "" then
		for word in string.gmatch(payload, "%S+") do
			table.insert(args, word)
		end
	end
	if event == "rename" then
		-- One argument, so the helper keeps the spacing.
		run({ "rename", noctalia.string.trim(type(payload) == "string" and payload or "") }, false)
	elseif event == "cycle" or event == "mode" or event == "set" or event == "reconnect" or event == "audio" then
		run(args, event == "cycle" or event == "mode")
	elseif event == "release" then
		letGo()
	elseif event == "toggle-panel" then
		noctalia.togglePanel(common.PANEL_ID)
	end
end

function onConfigChanged()
	-- A new helper takes over the control socket from the old one.
	if configuredAddress() ~= runningAddress then
		startHelper()
	end
end

noctalia.setUpdateInterval(1000)

function update()
	local now = noctalia.nowMs()
	if state.helper ~= "missing" and now - lastLineMs > HEARTBEAT_TIMEOUT_MS then
		state = { status = "starting", connected = false, helper = "restarting" }
		publish()
		startHelper()
	end
	finishMove(state, now)
	watchPlayback(now)
	watchSilence(now)
	watchShared(now)
	if commandError ~= "" and now >= commandErrorUntil then
		commandError = ""
		publish()
	end
end

publish()
startHelper()
