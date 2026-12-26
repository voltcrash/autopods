--!nonstrict
-- Moves the AirPods between this computer and another device: here when something
-- plays here, back when this computer has nothing to play. Next to an iPhone that
-- shares them with this computer, joins them, lets each device have its turn, and
-- comes back when a third device pushed this computer out.

local common = require("../lib/common.luau")
local ears = require("./ears.luau")
local media = require("./media.luau")

local M = {}

-- How long after playback starts here the AirPods may still be taken.
local TAKE_MS = 15000
-- How long moving them may take before playback goes on without them.
local MOVE_MS = 15000
-- How long to keep them after playback here when they dropped the other devices for
-- it. Those only come back once this computer lets go.
local ALONE_S = 5
-- How long to leave them alone after they left or were asked to join.
local JOIN_MS = 10000
-- The same when they dropped out as one bud was taken out: the AirPods hand over to the
-- other bud then, and often let go of this computer.
local REJOIN_MS = 1000
-- Not again and again, though: only after they were here for this long.
local HERE_MS = 10000
-- How often to ask the helper to watch. It stops after 150 seconds.
local WATCH_MS = 60000
-- How long a player may take to go on after we told it to.
local RESUME_MS = 3000

-- Runs a helper command, given as its arguments. Set by the service.
M.run = nil

local wasPlaying = nil -- nil until the first look
local resumedAt = nil -- when we told a player to go on, until it does
local takeSince = nil -- when playback started, while looking for the AirPods
local move = nil -- the move in progress: player, from, deadline, connecting, pushed, waiting
local silentSince = nil
local played = false -- something played on them since they connected
local wasAway = nil -- whether they play for another device, nil while not connected
local sentAway = false -- disconnected on request: don't join them again
local joinAt = 0
local hereAt = 0 -- when they were connected last
local locateAt = 0
local heardAt = 0
local watchAt = 0 -- when the helper was last asked to watch for the AirPods

local function mayTake()
	return noctalia.getConfig("take_on_play") ~= false
end

-- A player takes a moment to do what we told it. Seen as stopped before it has
-- stopped, or while it is about to go on, it would look like someone started it.
local function lookAgain()
	wasPlaying = media.playing() ~= nil or resumedAt ~= nil
end

-- ── Here ───────────────────────────────────────────────────────────────────

-- Connects the AirPods here. What plays waits for them, so it doesn't start on
-- the speakers.
local function moveHere(use)
	move = { from = use, deadline = noctalia.nowMs() + MOVE_MS, player = media.pause() }
	M.run({ "reconnect" })
end

-- Playback started here while the AirPods are elsewhere: take them, even if that
-- stops music there. Never during a call. What was heard shortly before the start
-- counts too: waiting for more would take seconds, with the sound on the speakers.
local function considerTaking(state)
	local near = state.nearby
	if takeSince == nil or state.connected or state.status ~= "no_device" or type(near) ~= "table" then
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
-- back. What played on them when they left stays paused if they don't come back.
local function finishMove(state, now)
	if move == nil then
		return
	end
	if state.status == "connecting" then
		move.connecting = true
	end
	local ready = state.connected and type(state.audio) == "table" and state.audio.codec ~= nil
	local failed = state.status == "bluetooth_off" or (move.connecting and state.status == "no_device")
	if not ready and not failed and now < move.deadline then
		return
	end
	local done = move
	move = nil
	if not ready then
		joinAt = now -- not again at once
	end
	local source = type(state.source) == "table" and state.source.here == false and state.source.use or nil
	if done.pushed and not ready then
		lookAgain() -- they are gone: don't go on from the speakers
	elseif source == "call" or (done.pushed and source ~= nil) then
		lookAgain() -- in use there by now
	elseif done.player ~= nil then
		if media.playing() ~= done.player then
			media.play(done.player)
			resumedAt = now
		end
		wasPlaying = true -- our own start is no reason to look for them again
	end
	-- Shared AirPods go back by themselves when the other device plays.
	if state.connected and not state.shared and done.from ~= "none" then
		noctalia.notify(noctalia.tr("notify.moved_title"), noctalia.tr(done.from == "music" and "notify.moved_body_playing" or "notify.moved_body"), {
			actions = { { id = "back", label = noctalia.tr("notify.move_back") } },
			onAction = "onMoveBack",
		})
	end
end

-- They take two devices. When a third one comes back, such as a watch, they drop
-- this computer, whatever it plays. If it plays, come back at once: the helper then
-- has them drop the others. What plays waits, so it doesn't go on from the speakers.
local function watchPlace(old, new, now)
	local left = old.connected and not new.connected and new.status ~= "connecting" and not sentAway
	local inUse = media.playing() ~= nil and type(old.audio) == "table" and old.audio.playing == true
	if left and inUse and (ears.count(old) or 0) > 0 and new.shared == true and move == nil and mayTake() then
		move = { from = "idle", deadline = now + MOVE_MS, player = media.pause(), pushed = true, waiting = true }
		M.run({ "locate" })
	end
end

-- Goes back as soon as they are heard again, unless they play for someone else by
-- now.
local function considerReturning(state, now)
	local near = state.nearby
	if move ~= nil and move.waiting and state.status == "no_device" and type(near) == "table"
		and near.worn == true and (near.use == "idle" or near.use == "none") then
		move.waiting = false
		move.deadline = now + MOVE_MS
		M.run({ "reconnect" })
	end
end

local function watchPlayback(state, now)
	if move ~= nil then
		return
	end
	local connected = common.isConnected(state)
	local playing = media.playing() ~= nil
	if resumedAt ~= nil then
		if not playing and now - resumedAt < RESUME_MS then
			return
		end
		resumedAt = nil
	end
	local started = playing and wasPlaying == false
	wasPlaying = playing
	if not playing or connected or (takeSince ~= nil and now - takeSince > TAKE_MS) then
		takeSince = nil
	end
	if not started then
		return
	end
	if connected and state.shared then
		-- The other device's turn can leave a player's sound stuck.
		M.run({ "audio", "revive" })
	elseif not connected and mayTake() then
		takeSince = now
		sentAway = false
		M.run({ "locate" })
	end
end

-- ── Elsewhere ──────────────────────────────────────────────────────────────

-- Lets another device have the AirPods. What plays here would go on from the
-- speakers, so it is paused first.
function M.letGo(state)
	if type(state.audio) == "table" and state.audio.playing == true then
		media.pause()
	end
	sentAway = true
	ears.forget()
	-- Nor may a move under way bring them back, or go on playing.
	move, takeSince = nil, nil
	lookAgain()
	M.run({ "release" })
end

-- An iPhone only gets the AirPods once this computer lets go of them, so do that
-- when it has nothing to play. One in an ear is enough: taking the other out
-- pauses playback here, and may be how someone listens to the iPhone. Not while
-- both are out, so playback can go on when they are put back in.
local function watchSilence(state, now)
	local seconds = tonumber(noctalia.getConfig("release_after")) or 0
	local audio = state.audio
	local quiet = common.isConnected(state) and type(audio) == "table" and audio.playing == false and #common.recording(state) == 0
	played = common.isConnected(state) and (played or (type(audio) == "table" and audio.playing == true))
	if state.alone and played then
		seconds = math.min(seconds, ALONE_S)
	end
	-- Shared AirPods don't have to be let go.
	if seconds <= 0 or (state.shared and not state.alone) or not quiet or wasPlaying or move ~= nil or ears.count(state) == 0 then
		silentSince = nil
		return
	end
	silentSince = silentSince or now
	if now - silentSince >= seconds * 1000 then
		silentSince = nil
		sentAway = true
		M.run({ "release" })
	end
end

-- ── Shared ─────────────────────────────────────────────────────────────────

-- AirPods shared with another device play for whichever started last. Pause here
-- when that is the other one, or this computer plays on unheard.
local function takeTurns(state)
	if not state.connected then
		wasAway = nil
		return
	end
	local away = type(state.source) == "table" and state.source.here == false
	if away and wasAway == false and move == nil and media.pause() ~= nil then
		lookAgain()
	end
	wasAway = away
end

-- They can only be shared while this computer is connected to them too, so join
-- them once someone wears them on another device. Joining doesn't stop anything
-- there.
local function mayJoin(state)
	return state.shared == true and not state.connected and state.status == "no_device" and not sentAway
		and move == nil and takeSince == nil and mayTake()
end

local function considerJoining(state, now)
	local near = state.nearby
	if type(near) ~= "table" then
		return
	end
	heardAt = now
	-- They take two devices: a third would push one out.
	if now - joinAt >= JOIN_MS and mayJoin(state) and near.worn == true and near.hosts < 2 and near.use ~= "other" and not common.inCall(state) then
		joinAt = now
		M.run({ "reconnect" })
	end
end

-- The helper connects them as soon as they turn up, for example when their case
-- is opened, for as long as it is asked to. Without that, listen for a moment
-- every now and then, more often while they are around.
local function watchShared(state, now)
	if noctalia.getConfig("connect_on_open") ~= false then
		if state.helper == "ok" and now - watchAt >= WATCH_MS then
			watchAt = now
			M.run({ "watch" })
		end
	elseif mayJoin(state) and now - locateAt >= (now - heardAt < 120000 and 10000 or 30000) then
		locateAt = now
		M.run({ "locate", "4" })
	end
end

-- ── Called by the service ──────────────────────────────────────────────────

-- The helper started, so it isn't watching.
function M.helperStarted()
	watchAt = 0
end

-- The state changed from `old` to `new`.
function M.changed(old, new, now)
	finishMove(new, now)
	watchPlace(old, new, now)
	considerReturning(new, now)
	considerTaking(new)
	takeTurns(new)
	if new.connected and not old.connected then
		sentAway = false
		hereAt = now
	elseif old.connected and not new.connected then
		joinAt = now
		if ears.count(old) == 1 and now - hereAt >= HERE_MS then
			joinAt = now - JOIN_MS + REJOIN_MS
		end
	end
	considerJoining(new, now)
end

-- Every second. What an old state didn't allow may be allowed by now.
function M.tick(state, now)
	finishMove(state, now)
	watchPlayback(state, now)
	considerTaking(state)
	considerJoining(state, now)
	watchSilence(state, now)
	watchShared(state, now)
end

return M
