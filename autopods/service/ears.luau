--!nonstrict
-- Pauses playback when an AirPod comes out of an ear, and goes on when it is back.

local media = require("./media.luau")

local M = {}

local before = nil -- how many were in, or nil until known
local paused = nil -- the player we paused
local wornThen = 0 -- how many were in before that
local stopped = false -- whether it has stopped since

-- How many AirPods are in an ear, or nil when that isn't known.
function M.count(state)
	if type(state.ear) ~= "table" then
		return nil
	end
	local n = 0
	for _, where in pairs(state.ear) do
		if where == "in" then
			n += 1
		end
	end
	return n
end

function M.changed(state)
	local worn = M.count(state)
	if worn == nil or not state.connected then
		before, paused = nil, nil
		return
	end
	if before ~= nil and noctalia.getConfig("pause_on_removal") ~= false then
		if worn < before then
			local player = media.pause()
			if player ~= nil then
				paused, wornThen, stopped = player, before, false
			end
		elseif worn > before and paused ~= nil and worn >= wornThen then
			-- Only the player we paused, only if it is still paused, and not over what the
			-- other device plays by now.
			local player = noctalia.mediaPlayer()
			local away = type(state.source) == "table" and state.source.here == false
			if not away and player ~= nil and player.busName == paused and player.status == "Paused" then
				media.play(paused)
			end
			paused = nil
		end
	end
	before = worn
end

-- Every second. Once someone plays again by hand, a later pause is theirs.
function M.tick()
	if paused == nil then
		return
	end
	if media.playing() == nil then
		stopped = true
	elseif stopped then
		paused = nil
	end
end

return M
