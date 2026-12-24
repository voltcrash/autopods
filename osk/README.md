# osk

An on-screen keyboard for Wayland, in [Blood](https://blood-lang.org/). It's
pronounced "ox".

It is being rewritten from a Noctalia plugin as an app of its own, so that it
works on any desktop that can float a panel and offers a virtual keyboard. So
far there is the part that types, and what the keys do.

## Building

Needs Blood 0.0.22, Clang 19+, [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases)
v29 in `~/.local/wgpu-native` (or `$WGPU_NATIVE`), and the development packages
for Wayland, XCB, xkbcommon, FreeType, HarfBuzz and Fontconfig. On Fedora those
are `wayland-devel libxcb-devel libxkbcommon-devel freetype-devel harfbuzz-devel
fontconfig-devel`.

```sh
./setup.sh   # once, and after changing the Blood version
blood check app/src && blood lint app/src
BLOOD_CC=$PWD/cc.sh blood test app/src
```

`setup.sh` fetches Blood's `ui` library into `pkg/`, pinned by
`ui/package.lock`. It exists because Blood can't build `ui` on Linux as an
ordinary dependency yet ([anomalyco/blood#229](https://github.com/anomalyco/blood/issues/229)).

Each file has its tests next to it in `<name>_tests.blood`.

## Layout

| File | |
| --- | --- |
| `app/src/layout.blood` | The keys, row by row |
| `app/src/model.blood` | What pressing a key does: sticky modifiers, caps lock and fn |
| `app/src/suggest.blood`, `words.blood` | Typing suggestions, and the words they come from |
| `app/src/metrics.blood` | Sizes, from one key unit |
| `app/src/config.blood` | The settings file |
| `app/src/system.blood` | Volume, brightness, media and power commands |
| `app/src/icons.blood`, `paint.blood` | The icons on the keys, as strokes, and drawing them |
| `app/src/typist.blood` | Types keys through a Wayland virtual keyboard |
| `app/src/sys.blood` | libc calls |
