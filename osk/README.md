# osk

An on-screen keyboard for Wayland, in [Blood](https://blood-lang.org/). It's
pronounced "ox".

It looks and works like the macOS Accessibility Keyboard. It floats over your
windows without taking focus from the app you are typing into, so a pointer or a
touchscreen is all it takes to type. It works on compositors with layer-shell and virtual
keyboard support: Hyprland, niri, Sway, umbriel, river, labwc and most others
based on wlroots. GNOME has neither.

## Installing

There are no packages yet, so it takes a build; see [Building](#building) for
what that needs. Then:

```sh
sh install.sh
```

The same command works in a build downloaded from this repository's osk workflow.

This puts osk and its graphics library in `~/.local/lib/osk`, the command in
`~/.local/bin`, and osk in your app launcher. Bind `osk toggle` to a key in your
compositor. To uninstall, run `osk quit`, then delete `~/.local/lib/osk`, `~/.local/bin/osk` and
`~/.local/share/applications/osk.desktop`.

## Using it

```sh
osk          # show the keyboard
osk hide     # hide it
osk toggle   # either; bind this one to a key
osk quit     # end it, instead of only hiding it
osk speak    # read the selected text aloud, or stop
osk switch   # type with one button: bind this to a key, see below
```

- **Quick reopening.** For a minute after hiding, the keyboard keeps its window ready
  so it can show within a frame or two. Then the keyboard process exits to free memory.
  The helper (`osk watch`) can still open it from a hot corner or a text field. Starting
  a fresh keyboard takes a few frames longer. When no keyboard is running, `osk` and
  `osk toggle` become the keyboard and stay in the foreground until it exits.
  With multiple screens, reopening can take longer to switch to the active screen.
- **Drag the bar at the top** with the pointer or a finger to put the keyboard anywhere, also while
  the settings are open. It stays clear of bars and the edges of the screen, and comes back to the
  same place.
- **Drag an edge or a corner** to resize the keyboard. It keeps its proportions, and the edge
  across from the one you drag stays where it is.
- **Each screen** has its own size and position. A screen you haven't moved or resized the
  keyboard on uses the ones at the top of the settings file. The keyboard follows a screen
  that you turn or scale.
- **Hold a key** for accents and other characters like the one on it. Slide to one and let go,
  or let go first and click one. Other keys than letters also offer what they type with Shift. This
  works in every layout: osk types these characters with a keymap of its own. Set how long to hold
  in the settings, or turn it off there. While Control, Option or Command is on, keys offer nothing.
- **The face** in the title bar opens emoji in the place of the keys, and other characters such as
  arrows, fractions and Greek letters under Ω. Turn the pages with the arrows, the wheel or a
  touchpad. It stays open to pick more than one; **ABC** leads back to the keys. The clock shows the
  ones you picked last. They are kept in `~/.local/state/osk/emoji`, but never from a password
  field that osk knows of. You can turn that off in the settings, which deletes the list. The skin
  tone is in the settings too. Emoji show in colour if there is a font for them, like Noto Color
  Emoji, and Cairo, which most desktops have.
- **Hold an arrow** for half a second by default to move repeatedly at a steady pace. Release it or slide
  off to stop. Shift selects as you move. This also works with Left on the number pad.
- **Hold backspace** to delete faster and faster, also on the number pad. Let go or slide off
  the key to stop. With Control on, most apps delete a word at a time.
- **Repeat delay** under *Typing* sets how long to hold arrows or Backspace before they
  repeat. Choose *Off* to move or delete once when you release, even after a long press.
  This also applies to forward delete and the number pad. Accent timing stays separate.
- **Swipe over the letters** of a word to type it: press the first one, slide to the others and
  let go on the last. osk adds the space between two words. If it took the wrong one, click
  another above the keys and it takes its place. It knows about 28,000 English words. This works
  while suggestions are on, but not in password fields; you can turn it off in the settings.
- **Slide along the space bar** to move the cursor. With Shift on, that selects text, and with
  Control on, most apps go a word at a time.
- **Modifiers are sticky.** One click holds a modifier for the next key, a
  second click keeps it down (blue), a third lets go.
- **Real modifier keys count too.** Hold Shift, Control, Option or Command on a real
  keyboard, or turn on its Caps Lock, and the keys on the screen show it and type
  accordingly. The compositor only tells osk while the pointer is over the keyboard;
  umbriel does, others may not.
- **fn** turns the function row into F1-F12, the arrows into Home, End, Page Up
  and Page Down, and delete into forward delete.
- **Suggestions** above the keys finish the word you are typing and offer the
  next one, going by the sentence. They come from fixed lists of English words;
  no words you type are learned or stored. There are none in password fields. If you mistype a
  word, they offer what it may have been, and a click puts that in its place.
- **Correct words** in the settings goes further: a misspelt word is corrected when you type a space
  or a punctuation mark after it. The first suggestion is then what you typed. Click it to have
  that back, and osk leaves the word alone until you hide the keyboard. Names, paths and
  words with digits stay as they are. It is off at first, as it can get in the way in a terminal.
- **Text fields** can open the keyboard: turn on *Open in text fields* in the
  settings, and it comes when you enter one and goes when you leave. If the keyboard opens
  under the pointer, it tries the opposite vertical edge for that opening only. Wayland does
  not give osk the field’s screen position, so this works best when you click into a field.
  Touch or keyboard focus can leave the pointer elsewhere. Manual opens keep your position. See
  [Text fields](#text-fields).
- **Typing on a real keyboard** can hide osk: turn on *Hide when typing on a real keyboard* in the
  settings. The compositor only tells osk that another keyboard was used, never with which key.
  So shortcuts and volume keys hide it too. A modifier you hold for a click on osk doesn't, where the
  compositor tells about real modifiers. This was tried on Sway and umbriel. Other compositors may
  not tell, and with Fcitx or IBus running osk may stay.
- **Field layouts** show a keypad for numbers, digits and PINs. Email and URL fields get
  shortcuts such as `@`, `https://` and `.com`. Use **ABC** to return to the full keyboard
  and the same button to switch back. These layouts use the field type reported by the app
  when *Open in text fields* or both *Suggestions* and *Follow the text in the field* are enabled.
  They do not offer predictions or send field contents to the keyboard.
- **Wider gaps** between keys make it harder to hit the wrong one, and **larger labels** easier to
  read them. Both are in the settings, under *Look*. The keyboard keeps its size: with wider gaps the keys get
  smaller, and labels only grow as far as they fit.
- **Magnify keys** under *Look* shows a larger copy of the key under the pointer. The keys stay
  in place. The preview hides during swipes, accent selection and recognized password fields.
- **Reduce motion** under *Look* makes the keyboard appear in place and switches change
  immediately. Dwell progress and scan highlights stay visible. The keyboard still dims
  after the chosen idle time. Set *Fade after* to *Never* to keep it at full brightness.
- **High contrast** draws the keyboard and the speech controls in white on black with thick outlines.
  What is on is black on white or yellow. Turn it on in the settings, under *Look*. If the faded
  keyboard is hard to read, raise its opacity there too, or let it never fade.
- **Key sounds** tell you that a click counted: a short tick, lower for the space bar and
  keys like delete and shift. Set how loud they are in the settings, under *Sound*. They are off at
  first. They need ALSA's library, `libasound`, which PipeWire and PulseAudio can play through.
- **Spoken keys** say what each click typed: letters, signs, words, and keys like delete and shift. Turn
  on *Say what is typed* in the settings, under *Sound*. When you toggle a setting or use its
  minus or plus button, osk also says the new state or value, such as “reduce motion on” or
  “scan rounds 3”. It also names the keyboard size, layout, hot corner, emoji skin tone and
  voice you choose. As you move around, it announces settings tabs, power prompts and the
  current emoji group and page. Returning to the keys announces “keyboard”. Turning spoken
  keys off stops speech feedback immediately.
  Spoken keys need `espeak-ng`. Piper voices are
  too slow to start for this. In password and PIN fields, osk doesn't say the characters. It only knows
  them where the app tells the compositor what a field is for, which terminals, for one, don't.
- **Dwell clicking** (the clock) clicks whatever the pointer rests on. Set how long in the settings. Keys that type
  nothing, like return, delete and the buttons in the title bar, can take longer than letters.
  You can jump straight onto a key and hold still. If the keyboard opens under the pointer,
  move it to start dwelling.
- **Steady pointer** under *General* lets a dwell continue if you briefly drift off a key
  and return. Stay away longer than that to type the same letter twice.
- **Release tolerance** under *General* lets you release a pressed key slightly past its edge.
  For example, at 20% you can slip by one fifth of a standard key unit in either direction.
  Choose 0% for a strict edge. *Auto* uses 30% when *Steady pointer* is on and 0% otherwise.
- **One-handed typing.** In settings under *Look*, choose *Left* or *Right* under *Layout*.
  The keys move closer together on that side, keeping their height and order. Drag the title bar
  to place the keyboard within reach. The number pad and address shortcuts follow the same side.
  The window, suggestions and menus keep their width. Choose *Full* to switch back.
- **Split keyboard.** Choose *Split* under *Look → Layout* to bring the two halves toward your
  thumbs. Swipe across the gap or slide along the continuous space bar to move the cursor. The
  address shortcuts split too. The number pad stays together.
- **Speak scan targets** under *Sound* names each highlight before selection. Groups use the
  first and last targets. Suggestions and picker items use numbers to avoid reading their contents.
  This needs `espeak-ng` and works independently of *Say what is typed*. A new highlight interrupts
  the previous announcement. Slow down the scan or use manual steps if speech gets cut short.
  Scan speech stops in password and PIN fields when the app reports them. If an app does not
  identify sensitive fields, turn this off before entering secrets.
- **One switch** lets you type without pointing. Bind `osk switch` to what your switch
  sends, for example `bindsym --no-repeat F13 exec osk switch` in Sway. Press it to show the keyboard. Then
  rows light up in turn: press to choose one, then a part of a long row, and then a key. By default, after two
  rounds without a press it stops, until the next one. Delete, arrows and the like can be chosen
  again at once. Under *General*, set *Row scan time*. Leave *Group scan time* and *Key scan time*
  at *Row* to follow it. The first plus press copies the row time. Subsequent presses add
  0.2 s. Press minus below 0.4 s to follow the row again. Try 0.8 s for rows, 1.2 s for
  groups and 1.6 s for keys if you need more time to confirm a letter. After a press the first
  highlight lasts half as long again. Manual stepping still waits for you. Set *Rounds*
  for how many times to cycle through each level (1 to 10). A new scan uses the new count. A switch that
  bounces is ignored for as long as repeated clicks are. With **two switches**, bind `osk switch next` to the
  other one to advance manually.
  Bind `osk switch pause` to a spare button to hold the current highlight without choosing it.
  Press it again to resume timed scanning from the same spot. While paused, you can still
  choose or move manually. If you already use manual scanning, the first press starts the
  timer. With *Say what is typed* on, osk announces “scan paused” or “scan resumed”.
  The command does nothing without an active scan.

  If you overshoot, `osk switch previous` moves back one row, block or key at the same level.
  For example, in the [shortcut group](#keys-to-scan-first), moving back from J highlights M.
  From the first item it wraps to the last. It starts a fresh set of rounds and keeps timed
  or manual scanning. It does nothing without an active scan.

  To undo a selection instead, bind a spare button to `osk switch back`.
  It backs out of a group to its row, or from a single key to its group. On a short row
  it goes straight back to the row. Press it while rows are lit to stop scanning. It works
  with timed and manual scanning and leaves a hidden keyboard alone.
  Accents that require holding a key are unavailable while scanning.
- **The function row** controls brightness, media, volume and more. It asks
  Noctalia when that is running, and otherwise uses `brightnessctl`,
  `playerctl`, `wpctl` and the like, whichever are installed.
- **The power key** opens Lock, Sleep, Restart and Shut Down.
- **The speaker** reads the text you selected in any app aloud, one sentence at a
  time, and stops when you click it again. Controls next to the keyboard pause,
  go to another sentence and change the speed. `osk speak` does the same without the
  keyboard. `osk speak pause`, `back`, `forward` and `speed` control it. It needs
  `wl-paste` (wl-clipboard) and `espeak-ng`, or `piper` and `aplay` for a Piper
  voice. The text only passes through memory, never a file or a command line.
- **The hot corner** shows and hides the keyboard when you push the pointer into
  a corner of the screen. Pick the corner in the settings. A tiny helper waits for it,
  and gets the keyboard ready to show. To have it after you log in, start
  `osk watch` with your compositor.
- **The ⋯ button** opens the settings, right on the keyboard. They save as you
  change them.

The key labels and typing follow the XKB map and active group reported by the
compositor. Until it reports a map, osk uses US English. Some compositors only
report group changes while the pointer is over osk. The physical shape stays
US ANSI, with the base and Shift levels on the printable keys. There is no
extra ISO key or dedicated AltGr layer. The number pad, address shortcuts and
English completions use a separate US map so they type exactly their labels.

On a
touchscreen a key types when you lift the finger, or when the next finger lands;
slide off the key to change your mind.

## Text fields

osk asks the compositor which text field you are in and what is in it, as an input
method would. This is for the suggestions and for *Open in text fields*; the text
only stays in memory. Not every app takes part:

- GTK 4 apps and Chromium-based browsers report their fields. Chromium only
  says what is in a field when you enter it, so osk follows your clicks from there.
- GTK 3 apps and Firefox need GTK's Wayland input module, which some
  distributions package separately (`gtk3-immodules` on Fedora).
- Apps under XWayland report nothing.

Everywhere else osk works by hand: open it with a key, the hot corner or the
launcher, and the suggestions go by the keys you click.

Only one input method can run at a time. With Fcitx or IBus running, osk works by hand
too. It only takes the place of one while the keyboard shows, or all the time with
*Open in text fields* on.

## Accessibility profiles

Save separate settings for different ways of typing. For example, to set up switch scanning
without changing your usual keyboard, run these commands once.

```sh
osk profile create switches
osk profile use switches
```

Now adjust the keyboard in the ⋯ menu. Bind `osk profile use switches` and
`osk profile use default` to two shortcuts to move between them. A visible keyboard
reopens with the new settings. Switching closes menus and clears latched modifiers.
Run `osk profile` to print the active name.

Creation copies the current settings, including per-screen positions and file-only options.
It leaves the original active and refuses an existing name. Names accept 1 to 64 ASCII
letters, digits, hyphens and underscores. The default uses `config.toml`. Named profiles
use `profile-NAME.toml` alongside it, with the selection in `active-profile`. The choice
persists across launches. Recent emoji history is shared across profiles. Turning off
*Remember recent emoji* explicitly clears that shared history.

## Settings

Use the ⋯ menu or edit the active profile (normally `~/.config/osk/config.toml`). Set Piper voices and individual dwell times
in the file. osk reads it each time it shows.

| Setting | Default | |
| --- | --- | --- |
| `size` | `"medium"` | `small`, `medium`, `large`, `extra_large`, or what you resized it to: `"120%"` of the medium size, from 50% to 500%. It shrinks to fit a small screen. |
| `position` | `"98.0% 3.2%"` | How much of the free space is on the left of the keyboard, and how much above it. Dragging the keyboard sets it. |
| `hot_corner` | `"off"` | `off`, `top_left`, `top_right`, `bottom_left` or `bottom_right`. After editing the file, run `osk watch`. |
| `suggestions` | `true` | |
| `read_fields` | `true` | Whether suggestions go by the text in the field. Otherwise they only go by the keys you click. |
| `swipe` | `true` | Whether sliding from letter to letter types a word. This needs `suggestions`. |
| `autocorrect` | `false` | Whether a misspelt word is corrected when it ends. This needs `suggestions`. |
| `skin_tone` | `"none"` | The skin tone of emoji: `none`, `light`, `medium_light`, `medium`, `medium_dark` or `dark` |
| `recent_emoji` | `true` | Whether the picker remembers what you picked last |
| `open_in_fields` | `false` | Whether the keyboard comes and goes with text fields. To have it after you log in, start `osk watch` with your compositor. |
| `hide_on_typing` | `false` | Whether typing on a real keyboard hides osk |
| `repeat_ms` | `100` | Trackpads and touchscreens can report one press as two, which would type a letter twice. A second press in the same place within this time is ignored; `0` ignores none. Raise it if letters still double. |
| `repeat_delay_ms` | `500` | Delay before a held arrow or Backspace repeats, up to 3000 ms. Set to `0` to disable automatic repeat. |
| `hold_ms` | `500` | How long to hold a key for accents, up to 2000; `0` turns it off. Raise it if you click slowly. |
| `dwell` | `false` | Dwell clicking |
| `dwell_ms` | `1000` | How long the pointer rests before it clicks, 200 to 5000 |
| `dwell_extra_ms` | `0` | How much longer that is for keys and buttons that type nothing, up to 3000 |
| `tolerance_percent` | `-1` | Extra release distance on the main keyboard, 0 to 50 percent of a key unit. `-1` selects Auto |
| `steady_ms` | `0` | For how long a shaky pointer may slip off a key, up to 500; `0` is not at all |
| `swap_keys` | `""` | [Custom layouts](#custom-layouts) using pairs of character keys |
| `wide_keys` | `""` | [Wider keys](#wider-keys) for frequently used or broken keys |
| `scan_first` | `""` | [Keys to scan first](#keys-to-scan-first), separated by spaces |
| `scan_first_direct` | `false` | Start inside the shortcut group to save a switch press |
| `scan_ms` | `1000` | Row highlight time in milliseconds, 400 to 5000 |
| `scan_group_ms` | `0` | Time for each block of a long row, 400 to 5000 ms. Zero follows the row time |
| `scan_key_ms` | `0` | Time for individual keys, 400 to 5000 ms. Zero follows the row time |
| `scan_passes` | `2` | Rounds per scan level before returning to rows or stopping, 1 to 10 |
| `fade_seconds` | `10` | How long without use before the keyboard fades; `0` never fades |
| `faded_percent` | `35` | How opaque the faded keyboard is, 10 to 100 |
| `hand` | `"full"` | `"left"` or `"right"` shortens reach by 20%. `"split"` puts the gap in the middle. Horizontal gaps are capped to keep labels readable. |
| `key_spacing` | `100` | How wide the gaps between keys are, in percent of the usual, 100 to 300 |
| `label_size` | `100` | How large what is printed on the keys is, in percent of the usual, 100 to 160 |
| `high_contrast` | `false` | White on black, with thicker outlines |
| `magnify_keys` | `false` | Preview the hovered key on the main keyboard |
| `reduce_motion` | `false` | Skip the opening wave and transitions on the keyboard and speech controls |
| `sound_volume` | `0` | How loud the keys sound, 1 to 100; 0 is off |
| `speak_keys` | `false` | Read typed keys, toggle states and numeric adjustments aloud |
| `speak_scan` | `false` | Announce switch highlights before selection |
| `speech_voice` | `""` | A voice of eSpeak NG (the File column of `espeak-ng --voices`), or the full path of a Piper `.onnx` voice |
| `speech_rate` | `0` | -100 is half the normal speed, 100 double |
| `speech_controls` | `true` | Show the controls while something is read aloud |

A screen on which you moved or resized the keyboard has its own `position` and `size`, in a
section after these:

```toml
[screen.DP-1]
size = "120.0%"
position = "50.0% 100.0%"
```

### Custom layouts

To bring hard-to-reach keys together, add pairs to the active profile before
the first section header. This moves M, J and U onto the usual F, D and S keys
and puts F, D and S in their old places. The physical keyboard stays unchanged.

```toml
swap_keys = "m:f j:d u:s"
wide_keys = "m j u"
```

Hide and show the keyboard after editing. Remove `swap_keys` to restore the
standard order. Swaps run left to right, so `m:f f:j` moves M to F, F to J
and J to M. Use lowercase US key names, including names like `comma` and
`equal`, even when the system layout shows different characters. Shifted
symbols, dwell times, scan shortcuts and optional wider keys follow each key.
Only letters, digits and punctuation can move. OSK skips malformed pairs,
unknown names and pairs containing controls such as Shift or Return.

### Wider keys

Put the keys you need most in the active profile, before the first section header.
For example, to make M, J, U, 7, Left and the =/+ key easier to hit, use

```toml
wide_keys = "m j u 7 left equal"
```

Hide and show the keyboard to apply changes. Remove the line to restore normal widths.
The clickable area grows with the key. OSK does not record typing frequency.
Use the same names as for dwell times. Letters, digits and punctuation can grow
by up to half their width. They share space with other character keys on the same
side of the row. Those cells keep at least three quarters of their original width.
Large key gaps reduce the clickable area further. If too many
keys are selected there may be no room to grow. Arrows borrow from Space, with
Up and Down widening together. Other controls and unknown names are ignored.

### Keys to scan first

If you use switch scanning to replace a few broken keys, put their names near the top of
the active settings file, before any section headers. Hide and show osk to reload it.

```toml
scan_first = "m j u 7 left equal"
```

Start with `osk switch` or `osk switch next`. Those six keys light up together, in their
usual places. Choose the group to start on M, or let the scan continue to the normal rows.
After you type a letter, the group lights up again. To type + on a US layout, choose Shift
and then `equal`.

To save a press, add `scan_first_direct = true` beside `scan_first`. With the six keys above,
the scan starts on M. Use `osk switch` to type M or `osk switch next` to highlight J. After typing a letter,
scanning starts on M again. Use `osk switch back` or let the configured rounds finish to
reach the whole group and the ordinary rows. Longer lists start on the first block. A
single shortcut still waits for a press, and an empty list leaves scanning unchanged.

Use the [same names as for dwell times](#individual-dwell-times). Unknown names, duplicates
and hidden keys are skipped. A single key can be chosen directly. More than six keys
divide into smaller groups like a long row. The number pad, picker and menus keep their
own scans. Remove the line to restore the usual order.

### Individual dwell times

For a faster M and a slower Backspace, append this section after the other settings.
Hide and show osk, then turn on dwell clicking with the clock button.

```toml
[dwell_keys]
m = 350
backspace = 1500
return = 1200
```

Each value is the **total** wait in milliseconds, including for editing keys on the number pad.
Use 200 to 5000. Other keys keep the usual delay and any extra time for non-typing keys.
Remove a line to restore that default. Unknown names and invalid times have no effect.

Names follow US key positions even with Shift, Fn or another system layout active. Swapped keys keep their names.

- Use lowercase letters, digits, `F1` through `F12`, `power`, `escape`, `tab`, `caps_lock`,
  `backspace`, `return`, `space`, `fn`, `left`, `right`, `up` and `down`.
- Use `left_shift`, `left_control`, `left_option`, `left_command` and the corresponding
  `right_` names where those keys exist.
- For punctuation use `grave`, `minus`, `equal`, `left_bracket`, `right_bracket`, `backslash`,
  `semicolon`, `apostrophe`, `comma`, `period` and `slash`. Number pad digits, minus and period
  share the main keyboard's times.

## Building

Run the commands below from `osk/` so the compiler wrapper finds `.wgpu/`.

Needs Blood 0.0.24, Python 3, Clang 19+, Git, libclang, stable Rust with Cargo,
and the development packages for Wayland, XCB, xkbcommon, FreeType, HarfBuzz
and Fontconfig. On Fedora those
are `wayland-devel libxcb-devel libxkbcommon-devel freetype-devel harfbuzz-devel
fontconfig-devel`.

```sh
./setup.sh   # once, and again after updating osk or Blood
./build.sh   # makes ./osk
blood check app/src && blood lint app/src
BLOOD_CC=$PWD/cc.sh blood test app/src
```

`setup.sh` builds a pinned revision of wgpu-native under `.wgpu/` with Vulkan and WGSL.
The first build compiles Rust dependencies. Subsequent builds reuse them. The published
v29.0.1.1 headers lack the memory hints osk uses. To supply your own build, set
`WGPU_NATIVE` to a matching prefix with `include/webgpu/` and `lib/` during setup, build
and installation. CI downloads already include the shared library.

`setup.sh` copies Blood’s verified UI packages from the cache into `pkg/`, pinned by
`ui/package.lock`. It exists because Blood can't build `ui` on Linux as an
ordinary dependency yet ([anomalyco/blood#229](https://github.com/anomalyco/blood/issues/229)).
It also applies these patches to that library:

| Patch | |
| --- | --- |
| `ui/touch.patch` | Adds touchscreens |
| `ui/repeats.patch` | Ignores a press that arrives twice |
| `ui/modifiers.patch` | Tells which modifiers are held on a real keyboard |
| `ui/layout.patch` | Reads the compositor keymap and active group, ignoring osk’s own virtual keyboards |
| `ui/unmap.patch` | Ignores a size the compositor sends while the window hides. Answering it is a protocol error, and the compositor disconnects osk |
| `ui/drag.patch` | Moves the panel with the pointer or a finger, and puts it back there later |
| `ui/resize.patch` | Resizes the panel with the pointer or a finger while the opposite edge stays still |
| `ui/screen.patch` | Finds out which screen the panel goes to before it shows |
| `ui/output.patch` | Knows how large a screen is when it is turned or at a scale like 1.75, and tells when that changes |
| `ui/typing.patch` | Tells when another keyboard was used after osk’s own |
| `ui/hold.patch` | Tells where a finger goes while it is down, for swiping and for sliding to an accent or along the space bar, and lets go of a key when the pointer leaves during a click, as when the screen gets locked |
| `ui/emoji.patch` | Draws emoji in colour, with Cairo if it is installed |
| `ui/sound.patch` | Plays the sound of a key, with ALSA if it is installed |
| `ui/entry.patch` | Starts hover when a pointer lands directly on a key after the keyboard appears |
| `ui/avoid.patch` | Checks the pointer on the first frame of a field-triggered opening and moves the panel if needed |
| `ui/idle.patch` | Sleeps until something happens or a timer is due, instead of waking up for every frame until then |
| `ui/gpu.patch` | Loads fonts alongside Vulkan setup, allows nonconformant hardware drivers and falls back to software rendering |
| `ui/memory.patch` | Requests smaller Vulkan allocation blocks for the keyboard and speech controls |
| `ui/atlas.patch` | Doesn't write zeros over the blank image of all letters, which keeps about 4 MiB from being resident |

Each file has its tests next to it in `<name>_tests.blood`.

### Desktop regression checks

After a release build, run `python3 tests/desktop.py` from `osk/` as a regular user.
It starts its own headless Sway session with a temporary home and runtime directory.
It needs Sway, grim, Mesa Lavapipe, Python with Pillow and DejaVu Sans. Set
`OSK_FONT_DIR` if the font is outside `/usr/share/fonts`.

The test checks the default panel's bounds and compares its first show and warm
reopen with `tests/keyboard.png`. More than 1% of pixels changing by over 32 gray
levels fails the comparison. For intentional visual changes, inspect the new
681×344 crop at (587, 12) before replacing the reference. The test also checks
that hiding restores the desktop and that the same keyboard process handles a quick reopen.
Run `OSK_TEST_RETIRE=1 python3 tests/desktop.py` to also check that it exits after
a minute hidden and that `osk toggle` starts a fresh keyboard with the same appearance.
Each two-second idle sample allows 3% of one CPU and 15 voluntary main-thread
context switches per second, enough headroom to catch a return to frame polling.

The test also freezes its Sway session during a show and hides the keyboard before Sway
resumes. The same keyboard process has to survive that and show again.

The same idle limits apply to speech with and without the controls visible.
The test substitutes a clipboard and a silent speech engine. It skips a long
sentence by command, then checks that two short sentences finish on their own.

## Layout

| File | |
| --- | --- |
| `app/src/main.blood` | The commands |
| `app/src/keyboard.blood` | The keyboard as a process: its window, idle timeout and screen recovery |
| `app/src/state.blood` | What the keyboard shows, and what clicks, hovering, time and messages do |
| `app/src/view.blood`, `settings.blood` | Drawing the keyboard, and the settings page |
| `app/src/scanning.blood`, `switching.blood` | The steps of switch scanning, and what there is to choose on each page |
| `app/src/theme.blood` | Colours, and how controls look |
| `app/src/watch.blood` | The helper that waits for the hot corner and text fields, a process of its own |
| `app/src/corner.blood` | The hot corner |
| `app/src/field.blood` | The text field you are in, as its app describes it |
| `app/src/speaking.blood` | Speak Selection, a process of its own |
| `app/src/player.blood` | Reading sentences one after another, and the orders for that |
| `app/src/controls.blood` | The controls that show while it speaks |
| `app/src/saying.blood`, `naming.blood` | Saying what is typed, and what keys are called |
| `app/src/speech.blood` | Splitting text into sentences, and the engines' commands |
| `app/src/panel.blood`, `place.blood` | Opening the windows, and where they go on the screen |
| `app/src/instance.blood` | Keeps to one of each process, finds them, and delivers messages |
| `app/src/message.blood` | What the other processes tell the keyboard |
| `app/src/layout.blood` | The keys, row by row |
| `app/src/alternates.blood` | What a key offers when it is held |
| `app/src/contextual.blood` | Number pad and address shortcuts for the focused field |
| `app/src/picking.blood`, `picker.blood` | Drawing the picker for emoji, and its groups and pages |
| `app/src/emoji.blood`, `characters.blood` | What is in the picker |
| `app/src/recent.blood` | The emoji picked last |
| `emojilist.py` | Makes `emoji.blood` from [Unicode's list](https://unicode.org/Public/emoji/latest/emoji-test.txt) ([Unicode License](https://www.unicode.org/license.txt)) |
| `app/src/model.blood` | What pressing a key does: sticky modifiers, caps lock and fn |
| `app/src/suggest.blood`, `words.blood`, `next.blood` | Typing suggestions, the words osk knows, and which follow which |
| `app/src/swipe.blood` | Finds the words that a swipe may mean |
| `app/src/spelling.blood` | Finds the words that a misspelt one may mean |
| `wordlists.py` | Makes `words.blood` and `next.blood` from the sentences of [Tatoeba](https://tatoeba.org) (CC BY 2.0 France) |
| `app/src/metrics.blood` | Sizes, from one key unit |
| `app/src/config.blood` | The settings file |
| `app/src/system.blood` | Volume, brightness, media and power commands |
| `app/src/icons.blood`, `paint.blood` | The icons on the keys, as strokes, and drawing them |
| `app/src/typist.blood` | Types keys through a Wayland virtual keyboard |
| `app/src/wire.blood` | A small Wayland connection, for that, the hot corner and text fields |
| `app/src/sys.blood`, `log.blood` | libc calls, and error messages |
