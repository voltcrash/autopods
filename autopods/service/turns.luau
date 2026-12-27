--!nonstrict
-- The AirPods can stop the local output and report no source just before
-- reporting the phone. Remember which player had the output across that gap.
local GAP_MS = 2000

return function()
	local owner, gap, away
	return function(state, player, now)
		if not state.connected then
			owner, gap, away = nil, nil, nil
			return
		end
		local source = state.source
		local playing = player and player.status == "Playing" and player.busName
		if not state.shared or (source and source.use == "call") then
			owner = nil
		elseif source and source.here then
			-- Without a media player, revive checks for a running PipeWire stream.
			owner = playing or (player == nil and true or nil)
			gap = nil
		elseif not source then
			gap = gap or now
		end
		if (gap and now - gap > GAP_MS) or (owner ~= true and owner ~= playing) or (owner == true and player) then
			owner = nil
		end
		local wasAway = away
		away = source ~= nil and source.here == false
		if away and wasAway == false then
			if owner then
				owner = nil
				return "revive"
			elseif playing then
				return "pause"
			end
		end
	end
end
