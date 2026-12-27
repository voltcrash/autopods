# autopods

Control your AirPods from the Noctalia bar on Linux. See the battery of each bud and the case, switch between Off,
Transparency, Adaptive and Noise Cancellation, change the AirPods' own settings, and keep stereo audio while an app
uses your computer's microphone. There is nothing to build and no root access or BlueZ configuration is needed.

## Plugin

| Field | Value |
| --- | --- |
| ID | `voltcrash/autopods` |
| Entries | Bar widget: `autopods`; panel: `panel`; service: `service`; shortcut: `mode` |

## Requirements

- Linux on `x86_64` or `aarch64` with glibc 2.34 or newer. The plugin ships a prebuilt helper, `bin/autopodsd`, for
  both; its [Blood](https://blood-lang.org/) source is in
  [`autopodsd/`](https://github.com/voltcrash/autopods/tree/main/autopodsd).
- BlueZ, with your AirPods paired through your usual Bluetooth menu.
- PipeWire with WirePlumber. `wpctl` switches the AirPods between high quality and headset mode and saves the
  audio quality setting.
- `busctl` from systemd. It pauses and resumes media when you take an AirPod out or the AirPods change devices.
- `readlink`, `dirname` and `uname`, which the `bin/autopodsd` launcher uses to pick the helper for your CPU.

## Usage

Add the `autopods` widget to a bar section in **Settings → Bar**, or from a terminal:

```sh
noctalia msg config-set widget.autopods.type '"voltcrash/autopods:autopods"'
```

and then add `autopods` to your bar layout. Connect your AirPods through your usual Bluetooth menu; the icon and the
battery level appear as soon as they connect. Once they are paired, the panel's **Reconnect** button connects them for
you.

| Control | Left click | Right click |
| --- | --- | --- |
| Bar widget | Open or close the AirPods panel | Cycle the listening mode |
| Control Center tile | Cycle the listening mode | Open or close the AirPods panel |

To add the tile, open **Settings → Control Center shortcuts** and enable the **autopods** tile.

The panel shows the battery of each bud and the case, the listening mode and Adaptive strength, Conversation Awareness,
Personalized Volume, press-and-hold actions, stem and accessibility controls, the audio quality card, and lets you
rename the AirPods. It only shows the settings your AirPods model supports. Open it from a keybind with:

```sh
noctalia msg panel-toggle voltcrash/autopods:panel
```

### Switching between devices

- **To your computer.** Pause the other device first, then start playback here. Playback waits a few seconds
  for the AirPods to connect. A notification offers to
  **Move back**. During a call they stay where they are.
- **To your iPhone.** Just play something there. It can't take the AirPods while your computer holds them, so the plugin
  lets go once your computer has been silent for 30 seconds (`release_after`). To not wait, press **Disconnect** in the
  panel.

**Sharing.** AirPods can also stay connected to your computer and an iPhone at once and switch when idle.
That needs one line in BlueZ's settings and pairing them again; see
[Share them with an iPhone](https://github.com/voltcrash/autopods#share-them-with-an-iphone). The plugin then joins them
by itself and keeps the connection after silence.

Pause or stop the current player before starting the next one. While the iPhone is playing, autopods pauses a
new computer player through MPRIS. Apps that Noctalia cannot see or pause can still interrupt the phone.
If the iPhone interrupts active computer playback,
autopods asks PipeWire to restore the running stream. You may hear a brief gap while the AirPods switch back.
A paused player stays paused. Calls still take priority.

**With a third device,** such as an Apple Watch, there is no room for your computer: AirPods take two. When you play
something here, the plugin takes them and has them drop the others, so that those can't push your computer out. It lets
go 5 seconds after playback ends, and the others pick them up again by themselves.

While they are elsewhere, the panel shows what they are doing there and has a **Move here** button.

### Audio quality and the microphone

Bluetooth headsets on Linux play either in high quality stereo (A2DP) or in headset mode (HFP), which turns on the
AirPods' microphone at lower, mono quality. The panel's **Audio quality** card shows the active profile, codec and
default microphone. **Mic for apps** picks what apps record from:

- **AirPods** (AirPods 4, AirPods Pro 2 and AirPods Pro 3): the AirPods' own microphone, while they stay in stereo. On
  most connections the music keeps its full quality. On others it sounds a little duller while an app records, and the
  panel says so.
- **Computer**: the AirPods stay in stereo while apps use another microphone, such as your laptop's built-in one (pick
  it in your sound settings or the app if needed).
- **Headset mode**: recording switches the AirPods to headset mode so apps can use their microphone, and back when it
  stops.

The choice between headset mode and the other two is a WirePlumber setting that applies to every Bluetooth headset.

While an app records, a red mic indicator appears next to the AirPods icon in the bar, and the panel shows which app
uses which microphone.

## Settings

Plugin settings, in **Settings → Plugins**:

| Setting | Type | Default | Description |
| --- | --- | --- | --- |
| `device_address` | `string` | empty | Bluetooth address (`AA:BB:CC:DD:EE:FF`) of the AirPods to control. When set, the plugin only finds, connects and controls that pair. Empty uses the first connected pair. |
| `pause_on_removal` | `bool` | `true` | Pause media when you take an AirPod out, and resume the same player when you put it back. |
| `low_battery_alert` | `bool` | `true` | Send a notification when the lowest AirPod that is not charging is at 15% or lower. It alerts again once that lowest level is back at 25% or higher. |
| `osd_on_mode_change` | `bool` | `true` | Show an on-screen popup when the listening mode is cycled from the bar, the tile or a keybind. |
| `connect_on_open` | `bool` | `true` | Connect the AirPods as soon as they turn up, for example when their case is opened, unless another device has them. While they are shared, one other device may. Never during a call. |
| `take_on_play` | `bool` | `true` | Connect worn AirPods when playback starts here and the other device is idle. |
| `release_after` | `int` | `30` | Disconnect the AirPods after this many seconds without sound from this computer while you wear them, so an iPhone can take them. `0` never does. Not used while they are shared, unless a third device is around: then it is 5 seconds after playback. |

Bar widget settings, in **Settings → Bar**:

| Setting | Type | Default | Description |
| --- | --- | --- | --- |
| `show_battery` | `bool` | `true` | Show the lowest AirPod battery level next to the icon. |
| `show_mode` | `bool` | `false` | Show the listening-mode icon next to the AirPods icon. |
| `hide_when_disconnected` | `bool` | `false` | Remove the icon from the bar while no AirPods are connected. |

## IPC

The service takes these events, for keybinds and scripts:

```sh
# Cycle the listening mode, or set one (off | transparency | adaptive | anc)
noctalia msg plugin voltcrash/autopods:service all cycle
noctalia msg plugin voltcrash/autopods:service all mode anc

# Change one of the AirPods' settings
noctalia msg plugin voltcrash/autopods:service all set conversation_awareness on

# Pick the mic for apps (airpods | computer | headset), or switch the audio profile (a2dp | headset)
noctalia msg plugin voltcrash/autopods:service all audio mic airpods
noctalia msg plugin voltcrash/autopods:service all audio profile headset

# Connect the paired AirPods and reopen the control channel
noctalia msg plugin voltcrash/autopods:service all reconnect

# Disconnect the AirPods, so another device can take them
noctalia msg plugin voltcrash/autopods:service all release

# Rename the AirPods (up to 32 bytes)
noctalia msg plugin voltcrash/autopods:service all rename Desk Pods

# Open or close the panel
noctalia msg plugin voltcrash/autopods:service all toggle-panel
```

`set` takes these setting names:

| Category | Settings |
| --- | --- |
| Noise control | `listening_mode`, `adaptive_strength` (`0`–`100`), `one_bud_anc`, `allow_off`, `listening_cycle` |
| Audio | `conversation_awareness`, `personalized_volume`, `tone_volume` (`0`–`100`), `in_case_tone`, `mic_mode` |
| Controls | `hold_left`, `hold_right` (`noise_control` or `siri`), `volume_swipe`, `volume_swipe_interval`, `press_speed`, `press_hold_duration` |
| Sensors and battery | `ear_detection`, `sleep_detection`, `heart_rate`, `charge_limit` |

## Notes

- **What runs.** The service starts `bin/autopodsd daemon` and restarts it if it ends or goes quiet. The helper opens Apple's
  accessory protocol channel (L2CAP PSM `0x1001`) to the connected AirPods, reads the case battery and what the
  AirPods do on another device from their Bluetooth LE broadcasts through BlueZ, registers a BlueZ battery provider so Bluetooth menus and UPower show the
  battery, and reads the PipeWire graph for the audio card. Each change you make runs `bin/autopodsd <command>`, which
  passes it to the running helper. The helper finds, connects, disconnects and renames the AirPods through BlueZ, and runs `wpctl`
  for the audio profile and setting. The plugin makes no network requests.
- **The AirPods' mic.** With **Mic for apps** set to **AirPods**, the AirPods send their mic over the Bluetooth
  attribute channel (L2CAP PSM `0x001F`), as they do for dictation, while an app records. On connections where they
  refuse that, they send it over the accessory channel instead, play a little quieter and duller meanwhile, and stop 20
  seconds after the app. The helper decodes it and hands it to PipeWire through a pipe,
  for which it runs a second `pipewire` process. While the mic is on, a third one plays silence to the AirPods, because
  part of the mic's sound gets lost when nothing plays. The sound is never stored, and goes nowhere but to the apps that
  record.
- **Heart rate.** On AirPods with a heart rate sensor, the panel shows your live heart rate and the last two hours
  while **Heart rate sensing** is on. The AirPods measure all the time while the panel is open, and for a few seconds
  every 5 minutes otherwise, because measuring uses their battery. The readings stay in the helper's memory. They are
  never written to disk, and are gone when you turn sensing off or restart the shell.
- **Listening for the AirPods elsewhere.** While they aren't connected, the helper only listens for their broadcasts
  for one second out of every three, to connect them when their case opens, and all the time while the panel is open and
  for 30 seconds after playback starts. With `connect_on_open` off, it only does the latter two, and when the AirPods
  are shared, listens for 4 seconds every 10 to 30. It tells your AirPods from others with the keys
  they handed over when they were last connected with the plugin running.
- **Files written.** Remembered settings (`<address>.json`), the name you gave the AirPods (`<address>.alias`) and
  their Bluetooth LE broadcast keys (`<address>.keys`, readable only by you) go in `$XDG_STATE_HOME/autopods/`
  (`~/.local/state/autopods/` by default). Deleting that folder clears what the plugin remembers; the AirPods keep
  their own name and settings. The control socket (`control.sock`, `control.lock`, `control.owner`) lives in
  `$XDG_RUNTIME_DIR/autopods/`, next to `mic.conf` and `mic.pipe` while the AirPods' mic is on offer, and `silence.conf`
  and `silence.pipe` while it is on. **Mic for apps** saves WirePlumber's `bluetooth.autoswitch-to-headset-profile`
  setting with `wpctl settings --save`, and **AirPods** also makes their mic the default one with `wpctl set-default`.
- **Settings marked "Not reported by the AirPods".** Some settings, such as press-and-hold actions, Allow Off, ear
  detection, the microphone choice and case sounds, are not always reported when the AirPods connect. The panel
  still lets you change them, and shows the last value you set or Apple's default.
- **Case battery.** It updates while at least one AirPod is in the open case; after the lid closes the panel keeps
  the last level.
- **Not included.** Hearing Aid and Loud Sound Reduction need BlueZ to present an Apple vendor ID, which this plugin
  does not change.
- **Tested with** AirPods Pro 3 (`A3063`) on Fedora Asahi with Noctalia 5.6.0.
- Protocol notes come from the [LibrePods](https://github.com/librepods-org/librepods) project. No LibrePods code is
  used. The decoders for the AirPods' mic are based on [Superwhisper Pods](https://github.com/superultrainc/pods) (MIT)
  and the reference decoder for Opus (BSD), see [NOTICE.md](NOTICE.md).
