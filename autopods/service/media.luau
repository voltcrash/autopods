--!nonstrict
-- The media players. Commands go to a player by its MPRIS name, so a switch of the
-- active player between the check and the command can't redirect them.

local M = {}

local function call(busName, method)
	noctalia.runAsync({
		"busctl", "--user", "call", busName,
		"/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", method,
	})
end

-- The MPRIS name of the player that plays, or nil.
function M.playing()
	local player = noctalia.mediaPlayer()
	if player ~= nil and player.status == "Playing" then
		return player.busName
	end
	return nil
end

-- Pauses what plays and returns its name, or nil when nothing does.
function M.pause()
	local busName = M.playing()
	if busName ~= nil then
		call(busName, "Pause")
	end
	return busName
end

function M.play(busName)
	call(busName, "Play")
end

return M
