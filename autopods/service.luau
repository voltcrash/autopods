--!nonstrict
-- AirPods service. Owns the bin/autopodsd helper: starts it with runStream,
-- republishes every state line it prints, restarts it if it goes quiet, and
-- runs the client side of every command so the UI entries never shell out.
-- What it does by itself with the state is in service/: pause media when an AirPod
-- comes out, warn about a low battery, and move the AirPods between this computer
-- and another device.

local common = require("./lib/common.luau")
local ears = require("./service/ears.luau")
local lowBattery = require("./service/low_battery.luau")
local moving = require("./service/moving.luau")

local HEARTBEAT_TIMEOUT_MS = 35000
local ERROR_SHOW_MS = 5000

local helper = (noctalia.pluginDir() or ".") .. "/bin/autopodsd"

local state = { status = "starting", connected = false, helper = "starting" }
local lastLine = nil
local lastLineMs = 0
local commandError = ""
local commandErrorUntil = 0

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

local function onLine(line)
	-- The helper repeats itself every 10 seconds, to show that it is there. Nothing
	-- has to be drawn again for that.
	if line == lastLine then
		lastLineMs = noctalia.nowMs()
		return
	end
	local event = noctalia.json.decode(line)
	if type(event) ~= "table" or event.type ~= "state" then
		return
	end
	lastLine = line
	lastLineMs = noctalia.nowMs()
	-- The bin/autopodsd wrapper reports "missing" when there's no helper for this CPU.
	if event.helper ~= "missing" then
		event.helper = "ok"
	end
	ears.changed(event)
	lowBattery(event)
	moving.changed(state, event, lastLineMs)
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
	lastLine = nil
	lastLineMs = noctalia.nowMs()
	moving.helperStarted()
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
local function run(args, osd)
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
moving.run = run

-- The button of the notification after a move.
function onMoveBack(_id)
	if common.isConnected(state) then
		moving.letGo(state)
	end
end

noctalia.state.watch(common.COMMAND_KEY, function(cmd)
	if type(cmd) ~= "table" or type(cmd.args) ~= "table" or #cmd.args == 0 then
		return
	end
	local verb = cmd.args[1]
	if verb == "release" then
		moving.letGo(state)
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
		moving.letGo(state)
	elseif event == "toggle-panel" then
		noctalia.togglePanel(common.PANEL_ID)
	end
end

function onConfigChanged()
	-- A new helper takes over the control socket from the old one.
	if configuredAddress() ~= runningAddress then
		startHelper()
	end
	-- The warning may just have been turned on.
	lowBattery(state)
end

noctalia.setUpdateInterval(1000)

function update()
	local now = noctalia.nowMs()
	if state.helper ~= "missing" and now - lastLineMs > HEARTBEAT_TIMEOUT_MS then
		state = { status = "starting", connected = false, helper = "restarting" }
		publish()
		startHelper()
	end
	moving.tick(state, now)
	if commandError ~= "" and now >= commandErrorUntil then
		commandError = ""
		publish()
	end
end

publish()
startHelper()
