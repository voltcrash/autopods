# nocpods

Control your AirPods from the Noctalia bar on Linux. See the battery of each bud and the case, switch between Off,
Transparency, Adaptive and Noise Cancellation, change the AirPods' own settings, and keep stereo audio while an app
uses your computer's microphone. There is nothing to build and no root access or BlueZ configuration is needed.

## Plugin

| Field | Value |
| --- | --- |
| ID | `voltcrash/nocpods` |
| Entries | Bar widget: `nocpods`; panel: `panel`; service: `service`; shortcut: `mode` |

## Requirements

- Linux on `x86_64` or `aarch64` with glibc 2.34 or newer. The plugin ships a prebuilt helper, `bin/nocpodsd`, for
  both; its Rust source is in [`nocpodsd/`](https://github.com/voltcrash/nocpods/tree/main/nocpodsd).
- BlueZ, with your AirPods paired through your usual Bluetooth menu.
- PipeWire with WirePlumber. `wpctl` switches the AirPods between high quality and headset mode and saves the
  audio quality setting.
- `busctl` from systemd. It pauses and resumes media when you take an AirPod out, and the helper uses it to connect
  and rename the AirPods through BlueZ.
- `readlink`, `dirname` and `uname`, which the `bin/nocpodsd` launcher uses to pick the helper for your CPU.
