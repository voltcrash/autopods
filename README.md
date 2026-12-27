# autopods

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](#license)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux%20x86__64%20%7C%20aarch64-lightgrey.svg)](#requirements)
[![Noctalia Plugin](https://img.shields.io/badge/Noctalia-Plugin-purple.svg)](#installation)

Native AirPods management for the Noctalia desktop shell on Linux. View battery levels, switch listening modes, customize stem controls, and keep high-quality stereo audio while apps use your microphone—all from your status bar and Control Center.

**Zero setup friction:** no compiling, no root access, and no BlueZ configuration edits required. Only [sharing the AirPods with an iPhone](#share-them-with-an-iphone) needs one, if you want it.

---

[Features](#features) · [Requirements](#requirements) · [Installation](#installation) · [Usage](#usage) · [Audio Quality & Mic](#audio-quality--microphone) · [Configuration](#configuration) · [Good to Know](#good-to-know) · [Repository](#repository-structure) · [Development](#development)

---

## Features

- **Battery & Status** — Live battery levels for left bud, right bud, and charging case, ear detection, low-battery notifications, and system-wide battery reporting (Bluetooth menus & UPower).
- **Listening Modes & Audio** — Switch between Off, Transparency, Adaptive, and Noise Cancellation, adjust Adaptive strength, and toggle Conversation Awareness, Personalized Volume, and One-Bud ANC.
- **High-Quality Audio with Mic** — Use your AirPods' own microphone while they keep playing in stereo, or your computer's microphone with no change in sound at all. A live red mic indicator in the bar shows which app is recording.
- **Controls & Accessibility** — Customize press-and-hold actions and cycle modes, stem volume swipe, press speed, hold duration, tone volume, case sounds, microphone selection, sleep detection, and optimized charge limit.
- **Switching Between Devices** — Pause playback on one device before starting on the other. With a one-time setup the AirPods stay connected to both.
- **Heart Rate** — On AirPods with a heart rate sensor, see your live heart rate and the last two hours in the panel.
- **Desktop Integration** — Auto-pause media when you remove an AirPod, rename your AirPods directly from the panel, Control Center shortcut tile, and full keybind/CLI support.

> The panel automatically adapts to your connected AirPods model and only displays settings your hardware supports.

## Requirements

- **OS & Architecture:** Linux on `x86_64` or `aarch64` (glibc 2.34+)
- **Desktop Shell:** Noctalia
- **Bluetooth:** BlueZ
- **Audio:** PipeWire, with WirePlumber's `wpctl` for the audio quality toggle and profile switching
- **Media control:** `busctl` (part of systemd), used to pause and resume media when you remove an AirPod or they change devices

Prebuilt binaries for the lightweight background helper (`~2 MB` RAM) are included in the repository—no toolchain or build step is needed.

## Installing the QoL tools together

The checkout also contains [Look Up](look-up/README.md) and [OSK](osk/README.md).
From the repository root, select the components you want.

```sh
./qol doctor all
./qol install look-up osk
./qol update look-up
```

Use `all` by itself to include the AirPods plugin. `doctor` checks common commands,
development packages and install locations without installing anything. See each
component's build instructions for toolchain versions and compositor requirements.

For Look Up and OSK, install and update rebuild from the current checkout. Update
your checkout first to get newer sources. The scripts refresh generated dependencies,
may download build inputs, and restart or stop existing instances. Set `PREFIX` to
change the default `~/.local` destination. The optional system-wide Force Click
helper has its own [installation instructions](look-up/README.md#pressing-hard).

For `autopods`, install adds the Git source and enables the plugin in the running
Noctalia session. Update asks Noctalia to refresh that source. Neither uses
`PREFIX`. Configure your bar as described below.

## Installation

1. **Add this repository as a plugin source and enable the plugin:**

   ```sh
   noctalia msg plugins source add autopods git https://github.com/voltcrash/autopods
   noctalia msg plugins enable voltcrash/autopods
   ```

   Noctalia downloads the plugin in the background; it is ready a few seconds later.

2. **Add the widget to your status bar:**

   ```sh
   noctalia msg config-set widget.autopods.type '"voltcrash/autopods:autopods"'
   ```

   Then add `autopods` to your bar layout (or configure it directly in **Settings → Bar**).

3. *(Optional)* **Add the Control Center tile:**

   Open **Settings → Control Center shortcuts** and enable the **autopods** tile for quick mode switching.

4. **Connect your AirPods** through your normal Bluetooth menu—the icon and settings appear automatically as soon as they connect. Once they are paired, the panel's **Reconnect** button connects them for you.

### Updating & Uninstalling

Pull the latest version:

```sh
noctalia msg plugins update autopods
```

To uninstall, remove the source. This disables the plugin and deletes the downloaded copy:

```sh
noctalia msg plugins source remove autopods
```

## Usage

### Status Bar & Control Center

| Control | Left Click | Right Click |
| --- | --- | --- |
| **Bar Widget** | Open / close the AirPods panel | Cycle listening mode |
| **Control Center Tile** | Cycle listening mode | Open / close the AirPods panel |

From the **AirPods panel**, you can check individual bud and case batteries, switch listening modes, adjust Adaptive strength and tone volume, configure stem press-and-hold actions, manage audio quality, and rename your AirPods.

### Keybinds & Scripting

Bind any action to a compositor shortcut or shell script using `noctalia msg`:

```sh
# Cycle through listening modes
noctalia msg plugin voltcrash/autopods:service all cycle

# Set a specific mode (off | transparency | adaptive | anc)
noctalia msg plugin voltcrash/autopods:service all mode anc

# Toggle a setting
noctalia msg plugin voltcrash/autopods:service all set conversation_awareness on

# Open or close the AirPods panel
noctalia msg plugin voltcrash/autopods:service all toggle-panel

# Connect the paired AirPods over Bluetooth and re-open the control channel
noctalia msg plugin voltcrash/autopods:service all reconnect

# Disconnect the AirPods, so your iPhone or another device can take them
noctalia msg plugin voltcrash/autopods:service all release

# Pick the mic for apps (airpods | computer | headset), or switch audio profile (a2dp | headset)
noctalia msg plugin voltcrash/autopods:service all audio mic airpods
noctalia msg plugin voltcrash/autopods:service all audio profile headset

# Rename your AirPods (up to 32 bytes)
noctalia msg plugin voltcrash/autopods:service all rename Desk Pods
```

<details>
<summary><strong>Direct CLI usage &amp; full list of scriptable settings</strong></summary>

While the plugin is running, you can also talk to the helper directly. The paths below are relative to the repository root; with the git-source install, Noctalia keeps the plugin in `~/.local/state/noctalia/plugins/materialized/autopods/autopods/`.

```sh
autopods/bin/autopodsd status
autopods/bin/autopodsd mode transparency
autopods/bin/autopodsd set adaptive_strength 70
autopods/bin/autopodsd set listening_cycle transparency,adaptive,anc
autopods/bin/autopodsd heart_rate            # measure for 20 seconds, show the last two hours
autopods/bin/autopodsd locate                # listen for AirPods that are elsewhere; "nearby" in the status
autopods/bin/autopodsd audio                 # show profile, codec, and mic
autopods/bin/autopodsd audio mic airpods
autopods/bin/autopodsd audio profile a2dp
```

**Supported setting names:**

| Category | Setting Keys |
| --- | --- |
| **Noise Control** | `listening_mode`, `adaptive_strength` (`0`–`100`), `one_bud_anc`, `allow_off`, `listening_cycle` |
| **Audio** | `conversation_awareness`, `personalized_volume`, `tone_volume` (`0`–`100`), `in_case_tone`, `mic_mode` |
| **Controls** | `hold_left`, `hold_right` (`noise_control` \| `siri`), `volume_swipe`, `volume_swipe_interval`, `press_speed`, `press_hold_duration` |
| **Sensors & Battery** | `ear_detection`, `sleep_detection`, `heart_rate`, `charge_limit` |

</details>

## Audio Quality & Microphone

Bluetooth headsets normally make you choose: stereo in high quality, or a working microphone with everything sounding like a phone call. Linux switches to the second the moment any app opens the mic. Newer AirPods can send their mic and play stereo at once, and autopods makes that available to every app.

Pick the **Mic for apps** in the panel's **Audio quality** card:

| Mic for apps | Apps record from | Your AirPods play in |
| --- | --- | --- |
| **AirPods** | Your AirPods | High-quality stereo, on some connections a little duller while an app records |
| **Computer** | Your computer's default mic | High-quality stereo |
| **Headset mode** | Your AirPods | Call quality while an app records, then high quality again |

- **AirPods** needs AirPods 4, AirPods Pro 2 or AirPods Pro 3, and PipeWire's own `pipewire` program. Their mic shows up under the AirPods' name like any other, and becomes the default. The AirPods only turn it on while an app records. It is tested on AirPods Pro 3.
- They can send it in two ways. autopods first asks for the one made for dictation, which leaves your music as it is. AirPods stop that one after 90 seconds. So during a longer recording, autopods starts it again in a pause between words, and about half a second of the pause goes missing.
- On some connections, AirPods refuse dictation. autopods then uses their other mic, and your music sounds a little quieter and duller while an app records and for 20 seconds after. The sound then starts over, which may be heard as a gap of a second or two in one ear: without that, the AirPods would go on playing in one ear only. The panel says which one is in use. Reconnecting the AirPods gives you another chance at the first one.
- **Headset mode** is what Linux does by default. The two modes keep separate volumes, so the volume may shift when they switch. PipeWire 1.6 and newer pick the clearer 24 kHz LC3 codec when they can.
- The choice between headset mode and the other two is a WirePlumber setting that applies to all Bluetooth headsets.

The card also shows the current mode and codec (for example, `High quality · AAC`) and the default microphone.

Whenever an app is actively recording, a **red mic indicator** appears next to the AirPods icon in your bar, and the panel shows which app is using which microphone.

## Switching Between Devices

autopods moves the AirPods between your computer and another device, such as your iPhone. There are two ways:

| | Out of the box | [Shared](#share-them-with-an-iphone) (one-time setup) |
| --- | --- | --- |
| **Connected to** | One device at a time | Both at once |
| **Play on the computer** | They move here in about 5 seconds if the other device is idle | Pause the iPhone first |
| **Play on the iPhone** | They move there once your computer has been silent for 30 seconds, or after **Disconnect** in the panel | Pause the computer first |

With sharing enabled, the device already playing keeps its turn. If the iPhone is playing, autopods pauses a new computer player that Noctalia can control through MPRIS. If the iPhone interrupts a playing computer, autopods tries to restore the running stream. You may hear a brief gap. Paused players stay paused and calls take priority.

Out of the box, a notification offers to **Move back** after they moved here. In both cases autopods never connects them during a call on the other device. While they are elsewhere, the panel shows what they are doing there and has a **Move here** button.

To recognize your AirPods while they are elsewhere, autopods needs the keys they hand over the first time they connect with the plugin running.

### Share them with an iPhone

AirPods stay connected to a second device only next to a computer that says it is made by Apple. That takes one line in BlueZ's settings, and pairing again, because AirPods remember what your computer said the first time:

1. Tell other devices your computer is an Apple one, and restart Bluetooth:

   ```sh
   sudo cp /etc/bluetooth/main.conf /etc/bluetooth/main.conf.before-autopods
   sudo sed -i '/^\[General\]/a DeviceID = bluetooth:004C:0000:0000' /etc/bluetooth/main.conf
   sudo systemctl restart bluetooth
   ```

2. Remove the AirPods in your computer's Bluetooth menu. Your iPhone keeps them.
3. Put them in the case with the lid open, start pairing (on AirPods Pro 3, double-tap the front of the case once; on older ones, hold the button on the back) and pair them with your computer again.

From then on autopods joins them by itself, as soon as you open the case or wear them with the iPhone. When music starts on your computer, autopods asks the AirPods to send volume swipes there too.

**If your iPhone plays through its speaker after you turn Bluetooth back on**, select the AirPods in the iPhone’s audio output menu or in **Settings → Bluetooth**. Turning Bluetooth back on alone may leave only the computer connected. The computer may briefly disconnect when you select the AirPods. Leave it alone and autopods will rejoin.

**Disconnect** in the panel keeps them away until you play something here, press **Move here**, or put them back in the case and open it again.

This makes your computer look like an Apple device to every Bluetooth device, not just to AirPods. To undo it, put the copy of `main.conf` back, restart Bluetooth and pair the AirPods again.

#### With an Apple Watch or another third device

AirPods stay connected to two devices, not three. When your iPhone and Apple Watch both have them, whichever device plays gets them:

- **Play on the computer:** they move here in about 5 seconds and drop the other two. Otherwise the watch would come back half a minute later and push your computer out.
- **Pause on the computer:** autopods lets them go 5 seconds later, and the iPhone and the watch pick them up again by themselves. While your computer plays, the iPhone can't take them, unless you pick them there.

If the watch pushes your computer out while it plays, autopods pauses, takes the AirPods back and goes on playing.

## Configuration

All plugin and bar widget options can be changed in Noctalia's settings UI:

| Setting | Default | Description |
| --- | --- | --- |
| **Device address** | *(empty)* | Bluetooth MAC address (`AA:BB:CC:DD:EE:FF`) to target a specific pair when multiple AirPods are connected |
| **Pause when removed** | `On` | Automatically pause media when an AirPod is removed and resume when put back in |
| **Low battery notification** | `On` | Send a desktop notification when an AirPod drops to 15% |
| **Show mode changes on screen** | `On` | Display an on-screen popup (OSD) when cycling listening modes |
| **Connect when you open the case** | `On` | Connect the AirPods as soon as they turn up near your computer, unless another device already has them; next to an iPhone they are [shared](#share-them-with-an-iphone) with, also then. Never during a call |
| **Move the AirPods here when you play something** | `On` | Connect worn AirPods when playback starts here and the other device is idle |
| **Let the AirPods go after silence (seconds)** | `30` | Disconnect the AirPods after this long without sound from your computer, so an iPhone can take them (`0` = never). Not used while they are [shared](#share-them-with-an-iphone), unless [a third device](#with-an-apple-watch-or-another-third-device) is around: then it is 5 seconds after playback |
| **Bar: Show battery** | `On` | Show the lowest AirPod battery percentage next to the bar icon |
| **Bar: Show listening mode** | `Off` | Show the active listening-mode icon next to the bar icon |
| **Bar: Hide when disconnected** | `Off` | Hide the widget from the bar when no AirPods are connected |

## Good to Know

- **Why do some settings say "Not reported by the AirPods"?**
  Certain settings (such as press-and-hold actions, Allow Off mode, automatic ear detection, microphone choice, and case sounds) are not always reported back by AirPods when connecting. For supported models, the panel still lets you change them and remembers the last value you set (falling back to Apple's default).
- **How does case battery reporting work?**
  The charging case battery updates automatically whenever at least one AirPod is inside the open case. Once the lid closes, the panel keeps displaying the last known battery level.
- **How do the AirPods connect when I open the case?**
  AirPods hardly ever connect to a computer by themselves. While they aren't connected, autopods listens for them for one second out of every three, and connects them when the case opens. If you would rather have your phone take them first, turn off **Connect when you open the case**.
- **How often is my heart rate measured, and who sees it?**
  With **Heart rate sensing** on and an AirPod in your ear, the AirPods measure all the time while the panel is open, and for a few seconds every 5 minutes otherwise, because measuring uses their battery. A new measurement needs about 5 seconds to settle. The readings stay in the helper's memory: they are never written to disk or sent anywhere, and are gone when you turn sensing off or restart the shell.
- **Where does the plugin store local state?**
  Remembered settings and per-device Bluetooth LE broadcast keys (`<address>.keys`, readable only by your user) are stored in `~/.local/state/autopods/`. Delete this directory to reset saved state.
- **Why aren't Hearing Aid or Loud Sound Reduction included?**
  Those features require modifying BlueZ to spoof an Apple Bluetooth vendor ID, which conflicts with this plugin's zero-configuration design.
- **Tested environment:**
  Actively tested with AirPods Pro 3 (`A3063`) on Fedora Asahi with Noctalia 5.6.0.

## Repository Structure

| Path | Purpose |
| --- | --- |
| [`autopods/`](autopods/) | Noctalia plugin (bar widget, panel UI, Control Center tile, service, translations, store thumbnail, and prebuilt helper binaries) |
| [`autopods/README.md`](autopods/README.md) | The plugin's page in the Noctalia plugin store |
| [`autopodsd/`](autopodsd/) | [Blood](https://blood-lang.org/) source code for the background helper daemon and CLI |
| [`catalog.toml`](catalog.toml) | Plugin catalog Noctalia reads when this repository is a plugin source |

## Development

To work on the plugin, add your clone as a `path` source instead of the git source, so edits to `.luau` files hot-reload:

```sh
noctalia msg plugins source add local path /path/to/autopods
noctalia msg plugins enable voltcrash/autopods
```

| In `autopods/` | |
| --- | --- |
| `service.luau` | Runs the helper, shares its state with the rest, and runs every command |
| `service/` | What happens by itself: moving the AirPods between devices, pausing, the low battery warning |
| `panel.luau`, `panel/` | The panel, and a file per section |
| `widget.luau`, `shortcut.luau` | The bar widget and the Control Center tile |
| `lib/common.luau` | What they share: reading the state, labels, sending commands |

A list of `ui` children must not have a `nil` in the middle: use `table.insert`, which skips one.

For architecture details, local build dependencies, and test instructions for the helper, see [`autopodsd/README.md`](autopodsd/README.md).

### Updating Prebuilt Binaries

CI builds release binaries for both `x86_64` and `aarch64` on every push. After modifying source files in `autopodsd/`:

1. Push your changes and wait for the `helper` GitHub Actions workflow to finish.
2. Pull the updated artifacts and commit them:

   ```sh
   autopodsd/update-binaries.sh
   git add autopods/bin
   git commit -m "Update the prebuilt helpers"
   ```

*(CI will flag a mismatch until the committed binaries match the current `autopodsd/` source.)*

## Acknowledgments

- Protocol documentation and Bluetooth LE broadcast format reference from the [LibrePods](https://github.com/librepods-org/librepods) project. No LibrePods code is used.

## License

MIT License. See [`autopods/plugin.toml`](autopods/plugin.toml) for plugin metadata.
