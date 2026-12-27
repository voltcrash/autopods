-- Run with: luau autopods/tests/turns.luau
local newTurns = require("../service/turns")
local turns = newTurns()
local player = { busName = "mpv", status = "Playing" }
local here = { connected = true, shared = true, source = { here = true, use = "music" } }
local gap = { connected = true, shared = true }
local phone = { connected = true, shared = true, source = { here = false, use = "music" } }
local call = { connected = true, shared = true, source = { here = false, use = "call" } }

-- A real handoff reports silence first and can briefly repeat the phone source.
assert(turns(here, player, 0) == nil)
assert(turns(gap, player, 100) == nil)
assert(turns(phone, player, 500) == "revive")
assert(turns(gap, player, 800) == nil)
assert(turns(phone, player, 1100) == nil)
assert(turns(here, player, 1500) == nil)
assert(turns(phone, player, 6000) == "revive")
assert(turns(call, player, 6300) == "pause")

turns(here, player, 7000)
player.status = "Paused"
assert(turns(phone, player, 7100) == nil)
player.status = "Playing"
turns(here, player, 8000)
assert(turns(call, player, 8100) == "pause")

-- Without player metadata the helper can still recover a running stream.
turns(here, nil, 9000)
assert(turns(phone, nil, 9200) == "revive")
turns(here, nil, 9500)
turns(gap, nil, 9600)
assert(turns(phone, nil, 15000) == nil)
turns(here, player, 16000)
turns({ connected = false }, player, 16100)
assert(turns(phone, player, 16200) == "pause")

-- A paused browser may keep its output open even after the user pauses.
turns(here, player, 17000)
player.status = "Paused"
assert(turns(gap, player, 17100) == nil)
assert(turns(phone, player, 17200) == nil)
assert(turns(phone, player, 17300) == nil)

-- A different player can't claim the interrupted stream.
player.status = "Playing"
turns(here, player, 18000)
assert(turns(phone, { busName = "browser", status = "Playing" }, 18100) == "pause")

-- The phone was playing first. Catch the laptop before the next source report.
turns = newTurns()
assert(turns(phone, nil, 0) == nil)
assert(turns(phone, player, 100) == "pause")
assert(turns(phone, player, 200) == nil) -- waiting for the pause to land
player.status = "Paused"
assert(turns(phone, player, 300) == nil)
player.status = "Playing"
assert(turns(phone, player, 400) == "pause")

-- The source change can beat the player check. Don't reverse a recovery
-- of our own stream, or pause a laptop start after the phone went idle.
turns = newTurns()
turns(phone, nil, 0)
assert(turns(here, player, 100) == "pause")
turns = newTurns()
turns(phone, nil, 0)
assert(turns(gap, player, 100) == "pause")
turns = newTurns()
turns(phone, nil, 0)
turns(gap, nil, 100)
assert(turns(here, player, 200) == nil)
assert(turns(phone, player, 300) == "revive")
assert(turns(phone, player, 400) == nil)
assert(turns(here, player, 500) == nil)

-- The phone comes back between tracks before the competing player was seen.
turns = newTurns()
turns(phone, nil, 0)
turns(gap, nil, 100)
assert(turns(phone, player, 300) == "pause")
assert(turns(phone, player, 400) == nil)

-- An audio update can reveal the new player before the source is known.
turns = newTurns()
turns(phone, nil, 0)
turns(gap, nil, 100)
assert(turns(gap, player, 200) == nil)
assert(turns(phone, player, 300) == "pause")
assert(turns(phone, player, 400) == nil)
