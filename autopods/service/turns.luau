--!nonstrict
-- The AirPods can stop the local output and report no source just before
-- reporting the phone. Remember the playing app across that short gap.
local GAP_MS = 2000

return function()
	local owner, gap, away, lastPlayer
	return function(state, player, now)
		if not state.connected then
			owner, gap, away, lastPlayer = nil, nil, nil, nil
			return
		end
		local source = state.source
		local playing = player and player.status == "Playing" and player.busName
		local started = playing and playing ~= lastPlayer
		-- During a gap, defer a new start until we know which device
		-- is playing. A stop still clears the previous player immediately.
		if source or not gap or not playing then lastPlayer = playing end
		-- Without MPRIS, audio revive itself checks for a running PipeWire stream.
		local current = if player == nil then true else playing
		if not state.shared or (source and source.use == "call") or owner ~= current then
			owner = nil
		end
		-- A new local player may appear before, with, or just after the
		-- report that the phone lost the output. An idle report without
		-- a competing start releases the phone's turn immediately.
		if state.shared and away and not gap and not owner and started
			and not (source and source.here and source.use == "call") then
			if not source then gap = now end
			return "pause"
		end
		if not source then
			gap = gap or now
			-- Ignore a brief source flicker during recovery, too.
			if away == nil then away = false end
			return
		end
		if gap and now - gap > GAP_MS then
			owner, away = nil, false
		end
		gap = nil
		local wasAway = away
		away = if source.here == false then source.use else false
		if not away then
			if state.shared and source.use == "music" then owner = current end
		elseif owner and wasAway == false then
			return "revive"
		elseif playing and (wasAway == false or (state.shared and not owner and started)
			or (wasAway == "music" and source.use == "call")) then
			return "pause"
		end
	end
end
