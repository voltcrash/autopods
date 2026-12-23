# Rust and Blood, side by side

The helper was written in Rust before it was written in Blood. These scripts
run two builds of it against fake AirPods, a fake BlueZ and a fake PipeWire
(`world.py`), so they need no hardware and don't touch the real ones.

- `compare.py` checks that both do the same: every state line, AAP packet,
  BlueZ and `wpctl` call, command reply, log line and saved file, over a
  scripted day and 3000 random packets.
- `bench.py` measures both.

## Results

The Rust release build as it shipped (Rust 1.100, `opt-level = "s"`, LTO), the
same at `opt-level = 3`, and Blood 0.0.19 as `build.sh` builds it. On an Apple
M1's fast cores, Fedora 45:

| | Rust | Rust, `opt-level = 3` | Blood | Blood ÷ Rust |
|---|---|---|---|---|
| Binary size | 963 KB | 1116 KB | 707 KB | 0.73 |
| Start and exit (`autopodsd help`) | 0.47 ms | 0.48 ms | 0.17 ms | 0.35 |
| One client command (`autopodsd status`) | 0.56 ms | 0.55 ms | 0.21 ms | 0.37 |
| Memory while connected (RSS) | 6.8 MB | 6.8 MB | 2.3 MB | 0.34 |
| Memory of its own while connected (dirty) | 1.5 MB | 1.5 MB | 0.4 MB | 0.25 |
| Memory after the load below (RSS) | 6.8 MB | 6.9 MB | 2.3 MB | 0.34 |
| Threads | 6 | 6 | 1 | 0.17 |
| CPU per idle minute, no AirPods | 25.6 ms | 22.8 ms | 0.7 ms | 0.03 |
| CPU per idle minute, connected | 8.6 ms | 6.7 ms | 0.8 ms | 0.09 |
| Wake-ups per idle minute, connected | 290 | 288 | 20 | 0.07 |
| AirPods packet to printed state line | 16 µs | 14 µs | 10 µs | 0.66 |
| CPU per packet that changes the state | 8.7 µs | 7.3 µs | 4.2 µs | 0.49 |
| CPU per `status` request | 14.4 µs | 12.8 µs | 6.5 µs | 0.45 |
| `status` request, round trip | 21 µs | 18 µs | 12 µs | 0.59 |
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
