--!nonstrict
-- The Bluetooth audio link, from PipeWire: high-quality sound or headset mode, and
-- the microphone that apps get.

local common = require("../lib/common.luau")
local parts = require("./parts.luau")

local PROFILE = {
	a2dp = { title = "link.a2dp", glyph = "music" },
	headset = { title = "link.headset", glyph = "headset" },
}
local OFF = { title = "link.off", glyph = "volume-off" }

local function summary(state, audio)
	local profile = PROFILE[audio.profile] or OFF
	local title = noctalia.tr(profile.title)
	local codec = common.codecLabel(audio.codec)
	if codec ~= nil and profile ~= OFF then
		title ..= " · " .. codec
	end
	local texts = {
		ui.label({ text = title, fontSize = 14, fontWeight = "semibold", color = "on_surface", maxLines = 1 }),
	}
	if type(audio.mic) == "string" and audio.mic ~= "" then
		table.insert(texts, ui.label({ text = noctalia.tr("link.mic", { name = audio.mic }), fontSize = 12, color = parts.QUIET, maxLines = 1 }))
	end
	local rows = {
		ui.row({ align = "center", gap = 12 }, {
			parts.badge(profile.glyph, audio.profile == "a2dp"),
			ui.column({ flexGrow = 1, gap = 1 }, texts),
		}),
	}
	for _, entry in ipairs(common.recording(state)) do
		table.insert(rows, ui.row({ gap = 8, align = "center", paddingV = 7, paddingH = 10, radius = 10, fill = parts.ALARM }, {
			ui.glyph({ name = "microphone", size = 14, color = "error" }),
			ui.label({ text = common.recordingText(entry), fontSize = 12, color = "error", flexGrow = 1, maxLines = 1 }),
		}))
	end
	return ui.column({ gap = 10 }, rows)
end

-- Which microphone apps get, and what that does to the sound.
local function microphoneRow(mic)
	local uses = mic.offered == true and { "airpods", "computer", "headset" } or { "computer", "headset" }
	local failed = mic.failed == true
	-- While an app records from the AirPods, `music` says how they play meanwhile.
	local effect = "link.effect." .. tostring(mic.use)
	if failed then
		effect = "link.microphone_failed"
	elseif mic.music == "full" or mic.music == "dull" then
		effect = "link.recording_" .. mic.music
	end
	return ui.column({ key = "row-microphone", gap = 6, tooltip = noctalia.tr("link.microphone_caption") }, {
		ui.row({ align = "center", gap = 12 }, {
			parts.badge("microphone", mic.use == "airpods" and not failed),
			parts.rowTitle("link.microphone"),
			parts.menu("select-microphone", 164, uses, "link.use.", mic.use, function(use)
				common.send("audio", "mic", use)
			end),
		}),
		ui.label({ text = noctalia.tr(effect), fontSize = 12, color = failed and "error" or parts.QUIET, maxLines = 2 }),
	})
end

return function(state)
	local audio = state.audio
	if type(audio) ~= "table" then
		return nil
	end
	local rows = { summary(state, audio) }
	if audio.wireplumber == true and type(audio.microphone) == "table" then
		table.insert(rows, microphoneRow(audio.microphone))
	end
	return parts.section("panel.audio_link", parts.group(rows))
end
