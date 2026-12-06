# AirPods Control for Noctalia

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](#license)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux%20(x86__64%20%7C%20aarch64)-lightgrey.svg)](#requirements)
[![Noctalia Plugin](https://img.shields.io/badge/Noctalia-Plugin-purple.svg)](#installation)

Native AirPods management for the [Noctalia](https://noctalia.dev) desktop shell on Linux. View battery levels, switch listening modes, customize stem controls, and keep high-quality stereo audio while apps use your microphone—all from your status bar and Control Center.

**Zero setup friction:** no compiling, no root access, and no BlueZ configuration edits required.

## Features

- **Battery & Status** — Live battery levels for left bud, right bud, and charging case, ear detection, low-battery notifications, and system-wide battery reporting (Bluetooth menus & UPower).
- **Listening Modes & Audio** — Switch between Off, Transparency, Adaptive, and Noise Cancellation, adjust Adaptive strength, and toggle Conversation Awareness, Personalized Volume, and One-Bud ANC.
- **High-Quality Audio with Mic** — Keep AirPods in high-quality stereo while apps use your computer's microphone, with a live red mic indicator in the bar showing which app is recording.
- **Controls & Accessibility** — Customize press-and-hold actions and cycle modes, stem volume swipe, press speed, hold duration, tone volume, case sounds, microphone selection, sleep detection, heart rate sensing, and optimized charge limit.
- **Desktop Integration** — Auto-pause media when you remove an AirPod, rename your AirPods directly from the panel, Control Center shortcut tile, and full keybind/CLI support.

> The panel automatically adapts to your connected AirPods model and only displays settings your hardware supports.

## Requirements

- **OS & Architecture:** Linux on `x86_64` or `aarch64` (glibc 2.34+)
- **Desktop Shell:** Noctalia
- **Bluetooth:** BlueZ
- **Audio:** PipeWire (with WirePlumber for the audio quality toggle)

Prebuilt binaries for the lightweight background helper (`~2 MB` RAM) are included in the repository—no Rust toolchain or build step is needed.

## Installation

1. **Clone this repository:**

   ```sh
   git clone https://github.com/voltcrash/linuxpods.git
   ```

2. **Add the local plugin source and enable the plugin in Noctalia:**

   ```sh
   noctalia msg plugins source add local path /path/to/linuxpods
   noctalia msg plugins enable oltt/airpods-control
   ```

   *(Replace `/path/to/linuxpods` with the path where you cloned the repository.)*

3. **Add the widget to your status bar:**

   ```sh
   noctalia msg config-set widget.airpods.type '"oltt/airpods-control:airpods"'
   ```

   Then add `airpods` to your bar layout (or configure it directly in **Settings → Bar**).

4. *(Optional)* **Add the Control Center tile:**

   Open **Settings → Control Center shortcuts** and enable the **AirPods** tile for quick mode switching.

5. **Connect your AirPods** through your normal Bluetooth menu—the icon and settings appear automatically as soon as they connect.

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
noctalia msg plugin oltt/airpods-control:service all cycle

# Set a specific mode (off | transparency | adaptive | anc)
noctalia msg plugin oltt/airpods-control:service all mode anc

# Toggle a setting
noctalia msg plugin oltt/airpods-control:service all set conversation_awareness on

# Open or close the AirPods panel
noctalia msg plugin oltt/airpods-control:service all toggle-panel

# Toggle high-quality audio with mic, or switch audio profile (a2dp | headset)
noctalia msg plugin oltt/airpods-control:service all audio keep_quality on
noctalia msg plugin oltt/airpods-control:service all audio profile headset

# Rename your AirPods (up to 32 bytes)
noctalia msg plugin oltt/airpods-control:service all rename Desk Pods
```

<details>
<summary><strong>Direct CLI usage &amp; full list of scriptable settings</strong></summary>

While the plugin is running, you can also talk to the helper directly:

```sh
airpods-control/bin/airpodsd status
airpods-control/bin/airpodsd mode transparency
airpods-control/bin/airpodsd set adaptive_strength 70
airpods-control/bin/airpodsd set listening_cycle transparency,adaptive,anc
airpods-control/bin/airpodsd audio                 # show profile, codec, and mic
airpods-control/bin/airpodsd audio keep_quality on
airpods-control/bin/airpodsd audio profile a2dp
```

**Supported setting names:**

| Category | Setting Keys |
| --- | --- |
| **Noise Control** | `listening_mode`, `adaptive_strength` (`0`–`100`), `one_bud_anc`, `allow_off`, `listening_cycle` |
| **Audio** | `conversation_awareness`, `personalized_volume`, `tone_volume` (`0`–`100`), `in_case_tone`, `mic_mode` |
| **Controls** | `hold_left`, `hold_right` (`noise_control` \| `siri`), `volume_swipe`, `volume_swipe_interval`, `press_speed`, `press_hold_duration` |
| **Sensors & Battery** | `ear_detection`, `sleep_detection`, `heart_rate`, `charge_limit` |

</details>

## Audio quality and the mic

Bluetooth headsets on Linux have two modes. A2DP plays high-quality stereo
but has no mic. Headset mode (HFP) has the mic, but playback drops to mono
voice quality. By default WirePlumber switches to headset mode as soon as any
app records, so music and calls sound muffled.

The panel's **Audio quality** card shows the current mode and codec, e.g.
`High quality · AAC` or `Headset mode · LC3 · 24 kHz`, plus the default mic.

While any app records, the bar shows a red mic next to the AirPods icon, and
the card names the app and mic, e.g. "Helium is using MacBook Air J313
Microphone". With high quality kept on, the music doesn't change when an app
starts recording, so this is how you can tell the mic is live. It updates
as soon as an app starts or stops recording.

The card has one switch, **Keep high quality with the mic on**:

- **On:** the AirPods stay in high quality while an app records, and apps
  record from your default mic, such as the laptop's built-in one. This
  turns off WirePlumber's `bluetooth.autoswitch-to-headset-profile` (saved
  with `wpctl settings --save`), so it applies to every Bluetooth headset,
  not only the AirPods.
- **Off:** WirePlumber's default. Recording switches the AirPods to headset
  mode so apps can use the AirPods mic, and playback drops to voice
  quality until the recording stops. PipeWire picks the best codec both
  sides support; PipeWire 1.6+ includes Apple's 24 kHz LC3 headset codec
  and uses it when the AirPods offer it, instead of 16 kHz mSBC. The two
  modes keep separate volumes, so the volume can change with the switch.

macOS 26 can keep AirPods in 48 kHz stereo *with* the AirPods mic. It does
that with an Apple-only extension of headset mode, which BlueZ and PipeWire
don't implement. On Linux you choose between high-quality playback with
another mic, and the AirPods mic at voice quality.

## Plugin settings

| Setting | Default | |
| --- | --- | --- |
| Device address | empty | Pick one pair when several are connected |
| Pause when removed | on | Pauses media when an AirPod comes out, resumes when it goes back in |
| Low battery notification | on | Notifies once at 15% |
| Show mode changes on screen | on | OSD when cycling from the bar, tile or a keybind |
| Bar: show battery / show mode / hide when disconnected | on / off / off | |

## Notes

- Some settings are not reported back by every model: the press-and-hold
  cycle, "Allow Off", automatic ear detection, the microphone choice, the
  case sounds and each AirPod's press-and-hold action. When they aren't, the panel still offers them on the models
  Apple's settings show them for, with the last value set here (stored in
  `~/.local/state/noctalia-airpods/`) or Apple's default, and says so.
- The case battery isn't in the AirPods' accessory-protocol battery report on
  every model, so the helper also reads it from their Bluetooth LE
  broadcasts, as Apple's devices do. The broadcasts are encrypted: the helper
  asks the AirPods for the keys and keeps them in
  `~/.local/state/noctalia-airpods/<address>.keys`, readable only by you. It
  scans only while a bud is in the case. After 30 s without a broadcast (the
  lid closed), the panel keeps the last known level.
- Hearing-aid and Loud Sound Reduction features need BlueZ vendor-ID spoofing
  (`DeviceID = bluetooth:004C:0000:0000`), so they are not exposed.
- Tested with AirPods Pro 3 (A3063) on Fedora Asahi, Noctalia 5.6.0.

## Developing the helper

The helper's source is in [`airpodsd/`](airpodsd/README.md). CI builds both
binaries on every push. After changing the source, push, wait for the
`helper` workflow, then commit the new binaries:

```sh
airpodsd/update-binaries.sh
git add airpods-control/bin && git commit -m "Update the prebuilt helpers"
```

CI fails while the committed binaries were built from older source.
