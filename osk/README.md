# osk

An on-screen keyboard for Wayland, in [Blood](https://blood-lang.org/). It's
pronounced "ox".

It looks and works like the macOS Accessibility Keyboard. It floats over your
windows without taking focus from the app you are typing into, so a pointer is
all it takes to type. It works on compositors with layer-shell and virtual
keyboard support: Hyprland, niri, Sway, umbriel, river, labwc and most others
based on wlroots. GNOME has neither.

## Using it

```sh
osk          # show the keyboard
osk hide     # hide it
osk toggle   # either; bind this one to a key
```

- **Modifiers are sticky.** One click holds a modifier for the next key, a
  second click keeps it down (blue), a third lets go.
- **fn** turns the function row into F1-F12, the arrows into Home, End, Page Up
  and Page Down, and delete into forward delete.
- **Suggestions** above the keys finish the word you are typing. They come from
  a fixed list of English words; nothing you type is learned or stored.
- **Dwell clicking** (the clock) clicks whatever the pointer rests on.
- **The function row** controls brightness, media, volume and more. It asks
  Noctalia when that is running, and otherwise uses `brightnessctl`,
  `playerctl`, `wpctl` and the like, whichever are installed.
- **The power key** opens Lock, Sleep, Restart and Shut Down.
- **The hot corner** shows and hides the keyboard when you push the pointer into
  a corner of the screen. Pick the corner in the settings. Only a tiny helper
  runs for it while the keyboard is hidden. To have it after you log in, start
  `osk corner` with your compositor.
- **The ⋯ button** opens the settings, right on the keyboard. They save as you
  change them.

The keys follow the US Mac layout, whatever layout your system uses. There is
no touchscreen support yet.

## Settings

Everything is in the ⋯ menu. It is kept in `~/.config/osk/config.toml`, which
you can also edit; osk reads it when it opens.

| Setting | Default | |
| --- | --- | --- |
| `size` | `"medium"` | `small`, `medium`, `large` or `extra_large`. It shrinks to fit a small screen. |
| `position` | `"top_right"` | `top_left`, `top_center`, `top_right`, `middle_left`, `center`, `middle_right`, `bottom_left`, `bottom_center` or `bottom_right` |
| `hot_corner` | `"off"` | `off`, `top_left`, `top_right`, `bottom_left` or `bottom_right`. After editing the file, run `osk corner`. |
| `suggestions` | `true` | |
| `dwell` | `false` | Dwell clicking |
| `dwell_ms` | `1000` | How long the pointer rests before it clicks, 200 to 5000 |
| `fade_seconds` | `10` | How long without use before the keyboard fades; `0` never fades |
| `faded_percent` | `35` | How opaque the faded keyboard is, 10 to 100 |

## Building

Needs Blood 0.0.22, Clang 19+, [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases)
v29 in `~/.local/wgpu-native` (or `$WGPU_NATIVE`), and the development packages
for Wayland, XCB, xkbcommon, FreeType, HarfBuzz and Fontconfig. On Fedora those
are `wayland-devel libxcb-devel libxkbcommon-devel freetype-devel harfbuzz-devel
fontconfig-devel`.

```sh
./setup.sh   # once, and after changing the Blood version
./build.sh   # makes ./osk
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
| `app/src/main.blood` | The commands, and opening the window |
| `app/src/view.blood` | What the keyboard shows, and what clicks, hovering and time do |
| `app/src/settings.blood` | The settings page |
| `app/src/corner.blood` | The hot corner, a process of its own |
| `app/src/instance.blood` | Keeps to one keyboard and one hot corner, and finds them |
| `app/src/layout.blood` | The keys, row by row |
| `app/src/model.blood` | What pressing a key does: sticky modifiers, caps lock and fn |
| `app/src/suggest.blood`, `words.blood` | Typing suggestions, and the words they come from |
| `app/src/metrics.blood` | Sizes, from one key unit |
| `app/src/config.blood` | The settings file |
| `app/src/system.blood` | Volume, brightness, media and power commands |
| `app/src/icons.blood`, `paint.blood` | The icons on the keys, as strokes, and drawing them |
| `app/src/typist.blood` | Types keys through a Wayland virtual keyboard |
| `app/src/wire.blood` | A small Wayland connection, for that and the hot corner |
| `app/src/sys.blood` | libc calls |
