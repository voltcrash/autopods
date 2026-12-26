# Rust and Blood, side by side

The helper was written in Rust before it was written in Blood. These scripts
run two builds of it against fake AirPods, a fake BlueZ and a fake PipeWire
(`world.py`), so they need no hardware and don't touch the real ones.

- `compare.py` checks that both do the same: every state line, AAP packet,
  BlueZ and `wpctl` call, command reply, log line and saved file, over a
  scripted day and 3000 random packets.
- `bench.py` measures both.

CI also uses `compare.py` to check the release build against one without
optimization, and `storm.py` puts a single build through random trouble (see
[Building](../README.md#building)).

## Results

The aarch64 binaries the plugin ships: the last Rust one (`opt-level = "s"`,
LTO) and the first Blood one (0.0.19, as `build.sh` builds it). In between,
the Rust one rebuilt at `opt-level = 3`. On an Apple M1's fast cores, Fedora
45. Build times are for the same machine.

| | Rust | Rust, `opt-level = 3` | Blood | Blood ÷ Rust |
|---|---|---|---|---|
| Binary size | 965 KB | 1116 KB | 716 KB | 0.74 |
| Start and exit (`autopodsd help`) | 0.48 ms | 0.48 ms | 0.17 ms | 0.35 |
| One client command (`autopodsd status`) | 0.55 ms | 0.56 ms | 0.24 ms | 0.42 |
| Memory while connected (RSS) | 6.7 MB | 6.8 MB | 2.3 MB | 0.35 |
| Memory of its own while connected (dirty) | 1.5 MB | 1.5 MB | 0.4 MB | 0.27 |
| Memory after the load below (RSS) | 6.7 MB | 6.9 MB | 2.3 MB | 0.35 |
| Threads | 6 | 6 | 1 | 0.17 |
| CPU per idle minute, no AirPods | 31.9 ms | 29.5 ms | 1.0 ms | 0.03 |
| CPU per idle minute, connected | 8.4 ms | 8.6 ms | 1.0 ms | 0.12 |
| Wake-ups per idle minute, connected | 290 | 290 | 20 | 0.07 |
| AirPods packet to printed state line | 15 µs | 15 µs | 11 µs | 0.75 |
| CPU per packet that changes the state | 8.8 µs | 8.3 µs | 4.5 µs | 0.52 |
| CPU per `status` request | 14.1 µs | 12.8 µs | 6.5 µs | 0.46 |
| `status` request, round trip | 19 µs | 18 µs | 13 µs | 0.65 |
| Release build, nothing cached | 19.5 s | 25.9 s | 9.1 s | 0.47 |

**This is not a pure language benchmark.** The rewrite also changed the
design. The Rust helper ran six threads, loaded libpipewire and libdbus, and
started `busctl` every few seconds to look for the AirPods. The Blood one is
a single thread that speaks both protocols itself and waits for signals. The
startup, memory and idle rows mostly show that, and a Rust helper built the
same way would close much of the gap. The CPU per packet and per request rows
are the closest to like for like.

In use neither is noticeable: both idle at well under 0.1% of one core.

## Running them

They need Python with `dbus-python` and PyGObject, a C compiler, `dbus-daemon`
and `openssl`; `bench.py` also needs `hyperfine` and a systemd user session.

```sh
# The last Rust version
git worktree add /tmp/rust-helper 96efcda
cargo build --release --locked --manifest-path /tmp/rust-helper/autopodsd/Cargo.toml
./build.sh /tmp/autopodsd-blood

bench/compare.py /tmp/rust-helper/autopodsd/target/release/autopodsd /tmp/autopodsd-blood
bench/bench.py rust=/tmp/rust-helper/autopodsd/target/release/autopodsd blood=/tmp/autopodsd-blood
```

On a machine with slow and fast cores, put `taskset -c <fast cores>` in front
of `bench.py`.
