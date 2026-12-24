--!nonstrict
-- Says once when an AirPod runs low, and again only after it was charged.

local common = require("../lib/common.luau")

local LOW = 15
local CHARGED = 25

local alerted = false
local address = nil -- the pair that was about

-- The lowest level of those that aren't charging: a charging AirPod must not hide a
-- draining one. Nil when there is none.
local function lowest(state)
	local level = nil
	for _, name in ipairs({ "left", "right", "single" }) do
		local p = common.pod(state, name)
		if p ~= nil and p.charging ~= true and (level == nil or p.level < level) then
			level = p.level
		end
	end
	return level
end

return function(state)
	if noctalia.getConfig("low_battery_alert") == false or not state.connected then
		return
	end
	if state.address ~= address then
		address = state.address
		alerted = false
	end
	local level = lowest(state)
	if level == nil then
		return
	end
	if level >= CHARGED then
		alerted = false
	elseif level <= LOW and not alerted then
		alerted = true
		noctalia.notify(
			noctalia.tr("notify.low_battery_title"),
			noctalia.tr("notify.low_battery_body", { name = state.name or "AirPods", level = level })
		)
	end
end
