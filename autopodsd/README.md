# autopodsd

The helper behind the autopods plugin, in [Blood](https://blood-lang.org/).
It keeps Apple's accessory protocol (AAP) channel to the AirPods open, prints
the state as JSON lines for the plugin's service, and takes commands on a
Unix socket. Run `autopodsd help` for the commands.

Everything runs on one thread, in one `poll` loop: the AirPods, BlueZ and
PipeWire each have a socket, and the helper sleeps until one of them has
something to say. It speaks D-Bus and PipeWire's own protocol itself, so the
binary needs nothing but glibc. It takes about 2 MB of memory, less than half
a megabyte of it its own.

It used to be written in Rust. [`bench/`](bench/) has the two compared.

## Building

Needs Clang 16+ and Blood 0.0.19. Blood is young and its releases still break
things, so use that version:

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.19
./build.sh autopodsd
blood check && blood lint && blood test
```

The tests need no AirPods and no PipeWire. One more compares the mirrored
graph with `pw-dump` on the PipeWire you are running:

```sh
AUTOPODSD_LIVE=1 blood test src/live_tests.blood
```

CI builds the release binaries for x86_64 and aarch64 on Ubuntu 22.04. They
need glibc 2.34 or newer.

## Layout

Each file has its tests next to it in `<name>_tests.blood`.

| File | |
| --- | --- |
| `main.blood` | Starts the daemon or the client |
| `daemon.blood` | The poll loop, the state lines and every command |
| `requests.blood` | Calls to BlueZ that the loop doesn't wait for |
| `control.blood` | The control socket |
| `client.blood` | `autopodsd <command>` |
| `proto.blood` | AAP packets and the session state |
| `settings.blood` | The settings, listening modes and models AAP knows |
| `heart.blood` | Heart rate: the sensor packets, when to measure, and the last two hours |
| `mic.blood` | The AirPods' own microphone: when it is on, its packets, and the way to PipeWire |
| `dictation.blood` | The better way to get its sound: the AirPods' dictation service |
| `opus.blood`, `opus_tables.blood` | The Opus decoder for dictation |
| `eld.blood`, `eld_tables.blood` | The AAC-ELD decoder for the other way |
| `dct.blood` | The transform that both decoders use |
| `store.blood` | What is remembered between runs |
| `l2cap.blood` | The Bluetooth L2CAP socket |
| `dbus.blood`, `bus.blood` | D-Bus messages, and the connection to the system bus |
| `bluez.blood` | Finding, connecting, disconnecting and renaming the AirPods through BlueZ |
| `alias.blood` | The name you gave the AirPods |
| `provider.blood` | The BlueZ battery provider that shows the AirPods' battery to the rest of the system |
| `ble.blood`, `aes.blood` | The case battery, and what the AirPods do elsewhere, from their Bluetooth LE broadcasts |
| `scan.blood` | Scanning for those broadcasts through BlueZ |
| `pod.blood`, `pw.blood` | PipeWire's data format, and the client that mirrors its graph |
| `audio.blood` | Profile, codec, mic and recording apps from that graph; `wpctl` calls |
| `sys.blood`, `util.blood` | libc calls; paths, logging and error text |
