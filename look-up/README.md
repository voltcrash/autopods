# look-up

Look up what the pointer is on, as on macOS, for Wayland. In [Blood](https://blood-lang.org/).

Press the trackpad hard on a word, and a popover on it says what it means. If it isn't a word but a
link, a date or an address, the popover shows that instead, with what you can do with it. It works in
every app, as look-up can read the screen when the app cannot supply text.

It is for compositors with layer-shell and screen copying, which are most of those based on wlroots,
Hyprland and niri. So far it has only been tried on umbriel. GNOME has neither, and KDE keeps screen
copying to itself.

## Installing

There are no packages yet, so it takes a build; see [Building](#building) for what that needs. Then:

```sh
sh install.sh
```

The same command works in a build downloaded from this repository's look-up workflow. It puts look-up
and its dictionary in `~/.local/lib/look-up`, and the command in `~/.local/bin`.

look-up reads the screen with [Tesseract](https://github.com/tesseract-ocr/tesseract), and goes online
with `curl`. It finds the system's fonts with Fontconfig, which desktops come with:

```sh
sudo dnf install tesseract tesseract-langpack-eng curl     # Fedora
sudo apt install tesseract-ocr tesseract-ocr-eng curl      # Debian, Ubuntu
sudo pacman -S tesseract tesseract-data-eng curl           # Arch
```

To uninstall, delete `~/.local/lib/look-up` and `~/.local/bin/look-up`.

## Pressing hard

Where the kernel reports a hard press on a Force Touch trackpad, it is the key `XF86Info`. Bind it to
`look-up` in your compositor. In umbriel:

```toml
[keybinds]
"XF86Info" = { action = "spawn look-up", repeat = false }
```

In Hyprland it is `bind = , XF86Info, exec, look-up`, in Sway `bindsym XF86Info exec look-up`, and in
niri `XF86Info { spawn "look-up"; }`.

### On an M1 MacBook Air

The driver has that key, but never presses it: it only looks for hard presses while it makes the
trackpad's clicks itself, which this trackpad doesn't let it. `hard-press` presses it instead:

```sh
sudo sh hard-press/install.sh           # a C compiler is all it needs
sudo sh hard-press/install.sh 200       # with a stronger second click, up to 255; it is 144
sudo sh hard-press/install.sh remove
```

It also makes the trackpad click a second time when you have pressed hard enough, as on macOS. It is a
system service of 1 MB, which sleeps until you click, and gets nothing but the trackpad's devices.
It is for the trackpads that Linux calls "Apple SPI Trackpad", and has only been tried on that Mac.

### Elsewhere

Kernels that don't report it, and other trackpads, need something else to bind: a tap with three
fingers if your compositor has that, which is the other way to look up on macOS, or a key such as
Super+D. `wev` shows whether a hard press arrives as a key.

## Using it

```sh
look-up              # show what is under the pointer
look-up word TEXT    # look up TEXT
look-up --no-history # look under the pointer without saving to local history
look-up --no-history word TEXT  # skip local history for this text
look-up settings     # open settings inside the Look Up popover
look-up doctor       # check local lookup requirements without reading the screen
look-up quit         # close the popover, and forget what was copied from it
```

When saved entries exist, open *Settings → Recent Lookups* to see them by
date, newest first. Opening the list unpins the popover for keyboard input.
Type part of a term or a date (YYYY-MM-DD) to filter the list
locally. Escape clears the filter. Backspace edits it, then returns to Settings
when the field is empty. Select a term to look it up again using current online
permissions without recording a duplicate. Delete removes that occurrence
from the local log. Turning history off stops
new recording and leaves existing entries available until you clear them.

Bind `look-up --no-history` to a second keyboard shortcut to skip the local
history file for one lookup. The next ordinary lookup uses your saved settings.
Back and forward navigation still work in the open popover. Online permissions
are unchanged, so enable Offline Mode separately to prevent provider requests.
Text passed on the command line may also appear in shell history.

Run `look-up doctor` inside the desktop session to check advertised Wayland
interfaces, a readable nonempty dictionary and the configured Tesseract
languages. It prints diagnostics to stderr and exits with 1 if any required
check fails. Trackpad detection and live settings access are informational.
It does not capture pixels, test a physical click or contact online providers.

Press F2 on a result or choose Edit Lookup on a dictionary card to correct the
text in place. Use Left, Right, Home, End, Backspace and Delete to edit. Press
Enter to run the corrected lookup or Escape to return without submitting it.
Only submitted corrections use your normal history and online settings. Typing
uses the active keyboard layout and accepts up to 1024 bytes of UTF-8. Opening
the editor unpins the popover so it can receive keystrokes. Held keys do
not repeat in the editor.

Use Tab or Down to focus the next action, Up for the previous one, and Enter to
activate it. Page Up and Page Down scroll. F6 requests a spoken reading of up to
8 KiB of the current card through the pronunciation helper. Pinned popovers
release the keyboard to the desktop, so unpin with the pointer first.

Drag the dotted corner to resize the current popover. The grip sits on the side
with more room and away from the word. When you release the grip, Look Up remembers
the width and maximum height you changed. Short cards still fit their content,
and the popover fits the current display. Use the expand button to clear both
saved dimensions and return to a preset.

| On | It shows |
| --- | --- |
| a word | Its meanings, how it is said, its synonyms, and what Wikipedia says about it. Terms count as one, such as "New York" or "kicked the bucket". When OCR captures both lines, you can look up a word split at a line-ending hyphen from either half if the bundled dictionary recognises it. |
| selected text | The same for all of it |
| a link | The page's title, description and picture. Open or copy it. Copy Without Tracking Parameters removes utm_* fields and common click IDs from a separate copy. Use Copy Link for the original, especially for signed URLs. |
| a date or time | The month, with the day marked. Make an event of it, which goes to your calendar app. |
| an address | A map. Open it in OpenStreetMap or copy it. |
| an email address | Write to it, or copy it. |
| a phone number | Call it, send it a message, or copy it. |
| a flight | Track it. |
| a parcel's number | Track it, for UPS, USPS, FedEx and DHL. |
| a lakh or crore quantity | Indian and international grouping with plain digits for Copy (`1.5 crore`, `1.5 lakh crore`). Use an ungrouped decimal amount that expands to a whole number of up to 15 digits. A currency prefix such as ₹ uses the offline conversion card for amounts below 10 lakh crore. |
| a currency amount | Offline conversion to INR, USD, EUR and GBP (`$149.99`, `₹1,25,000`, `100 EUR`). |
| a unit or height | Offline conversion for temperature (`72°F`), height (`6'2"`), length, weight, volume, speed and data. |
| a time with zone | Offline conversion to IST, UTC, EST and PST (`8 PM PST`, `14:00 UTC`). |
| a calculation | Offline evaluation of percentages and arithmetic (`15% of 2400`, `128 * 45`, `2^10`). |
| a colour | Live swatch with Hex, RGB and HSL (`#FF5733`, `rgb(255, 87, 51)`). |
| a display resolution | Aspect ratio, pixels and megapixels for dimensions from 100 to 99999 per side (`1920×1080`, `1080 x 1920`). Copy as `widthxheight`. |
| a Unix timestamp | UTC date and time, seconds, milliseconds and an ISO 8601 copy. Recognises standalone 10 or 13 digit numbers beginning with 1, such as `1700000000`. |
| a hexadecimal integer | Decimal, binary and octal for up to 16 hex digits (`0xFF`). |
| a chmod mode | Read, write and execute permissions for owner, group and others (`chmod 755`). |
| an HTTP status | Explanation of common response codes (`HTTP 429`). |
| a Linux signal | Meaning of common signal names (`SIGSEGV`). |
| an IPv4 address | Network scope, class, hex and CIDR host count (`192.168.1.1`, `10.0.0.0/24`). |
| a common emoji | Name, meaning and Unicode codepoint (`🎉`, `🔥`). |

Click elsewhere, scroll elsewhere or press Escape to close the popover. Left and Right go from the
dictionary to Wikipedia. Press hard on a word in the popover to look that up.

The dictionary is an English one, with automatic British/American spelling fallback, context-sensitive
sense ranking from the surrounding line, and a compact offline phrasebook for common foreign words.
For more coverage, run `look-up-packs origins eng-hin fra-eng spa-eng` after installation.
Choose any subset. Each invocation replaces the active set, leaving your own dictionary alone.
This explicit command downloads missing sources even when the popover is offline. It verifies
the downloads and keeps the originals and their notices under `$XDG_DATA_HOME/look-up`
(default `~/.local/share/look-up`). `look-up-packs clear` removes the generated index and
leaves these cached downloads available for offline reinstalls.

- `origins` adds historical, sometimes abbreviated etymologies from
  [Webster’s Unabridged Dictionary](https://www.gutenberg.org/ebooks/29765).
- The [FreeDict](https://freedict.org/downloads/) packs translate English to Hindi,
  French to English and Spanish to English respectively. They match whole words and
  dictionary phrases, including selected text. They do not translate arbitrary sentences.
  For Hindi, install a font covering Devanagari such as Noto Sans Devanagari.

You can also add your own custom dictionary at `~/.local/share/look-up/custom.txt` (or set
`LOOK_UP_EXTRA_DICTIONARY`) with lowercase `word<TAB>definition` or `word<TAB>part<TAB>definition`
lines sorted in byte order (`LC_ALL=C sort`, e.g. `mkdir -p ~/.local/share/look-up && printf 'foo\tnoun\ta made up thing\n' | LC_ALL=C sort > ~/.local/share/look-up/custom.txt`, which replaces the file).
Dates, addresses and phone numbers are found in English and Indian formats.

The popover and address maps share the same theme. You can
choose System, Dark or Light in *Settings*. System follows an explicit light preference
from GNOME interface settings and otherwise uses dark. Look Up also reads the desktop accent
when opening and adapts action text and icons to the theme. Without GSettings it uses blue.
Install a colour emoji font such as Noto Color Emoji for full-colour glyphs.

## What leaves your computer

The picture of the screen stays in memory and goes to nobody but Tesseract, on your computer. The
dictionary is on your computer too. These go online, only for what you look up:

- the word or term, to Wikipedia,
- a link, to its own site, for the preview. Not to addresses in your own network.
- an address, to OpenStreetMap, for the map.

*Settings* in the popover can switch on *Offline Mode* (blocking all three), set
Wikipedia to *On demand* or *Off*, and toggle *Link Previews* and *Address Maps* independently.

## Good to know

- **By default the app gets the click too.** A hard press starts as an ordinary click, so on a link it opens the
  link as well. macOS apps wait for the harder press; on Linux nothing tells them to. look-up lets go
  of the button for the app, so that you don't drag or select anything.
- **Reading the screen has limits.** Very small, very decorated or faint text can be misread, and
  what is covered can't be read at all. A small ring shows where look-up is reading. The word
  turns yellow once recognised. Dense paragraphs can take longer than isolated lines.
- **Selections** need to arrive within 40 ms of requesting the text. If the app takes longer,
  look-up uses the word or phrase under the pointer instead.
- **Nothing stays running**, except `hard-press` if you installed that. look-up starts with a press and
  ends when the popover closes. While that is open, look-up takes 5 to 7 MB of memory. It only stays
  longer when you copied something from it, as it is what hands that out, until something else is
  copied.

## Settings

Most settings live inside the Look Up popover itself (click *Settings* at the bottom of any word
card, or run `look-up settings`) — no separate settings window is opened. Look Up stores its own
preferences in `~/.config/look-up/config.toml` and reads them on each lookup.

Under *Privacy & Online*, choose *Excluded Apps* to edit `exclude_apps`.
Enter comma-separated app IDs or window title fragments, such as
`keepassxc,bitwarden`. Press Enter to save or Escape to cancel. Empty the
field and save to clear the list. Double quotes and # are unsupported.
Matching requires Umbriel and checks visible windows under the pointer.
If another process changes the list while you edit, reopen it before saving.

When live Force Click settings are enabled
(`sudo sh hard-press/install.sh 144 direct live`), the same popover also lets you adjust Force
Click sensitivity, haptic strength, pulse shape and minimum gap immediately without sudo or
restarting.

| Setting | Default | |
| --- | --- | --- |
| `thesaurus` | `true` | Show synonyms |
| `pronunciation` | `"us"` | `us` or `uk` |
| `wikipedia` | `true` | Look words up on Wikipedia too |
| `wikipedia_on_demand` | `false` | Only fetch Wikipedia when you open the Wikipedia tab |
| `wikipedia_language` | `"en"` | Cycle through English, Hindi, German, French and Spanish for the next lookup. Other codes set in the file appear as Custom and are preserved. |
| `previews` | `true` | Previews of links |
| `maps` | `true` | OpenStreetMap maps of addresses |
| `offline` | `false` | Block all network requests (Wikipedia, link previews and maps) |
| `exclude_apps` | `""` | Comma-separated Umbriel app IDs or window titles to skip (e.g. `"keepassxc,bitwarden"`) |
| `history` | `false` | Save a local lookup log at `~/.local/share/look-up/history.txt` (off by default) |
| `reads` | `"eng"` | The languages Tesseract reads, such as `eng+deu`. Each needs its Tesseract package and takes longer. |
| `atspi` | `false` | Ask the focused application for text first on Umbriel |
| `popover_width` | `0` | Saved width in logical points (at least 340). Zero uses the default. |
| `popover_max_height` | `0` | Saved height limit in logical points (at least 140). Zero uses the default. |
| `theme` | `"system"` | `"system"`, `"dark"` or `"light"` popover and map appearance |

When the word under the pointer is uncertain, Look Up can read the same
image once more at a larger size with stronger local contrast. A matched
selection takes priority over a retry. Clear words still use one pass.

### Application text on Umbriel

Set `atspi = true` in the configuration file to try the application’s own
text and word boundaries. This needs Python 3 with PyGObject, the Atspi 2.0
typelib and an already enabled accessibility bus. Look Up leaves desktop
accessibility settings alone. The optional Python process exits after the
query. It adds startup time and may wait up to 150 ms before falling back.

This path uses the display’s global logical position, including on offset and
fractionally scaled displays. It needs one unambiguous output at the pointer
and a focused window on that output whose process, title and size match. It skips ambiguous windows and
password widgets. The screen is still captured for highlighting and OCR
fallback. The same online lookup settings apply to application text.

## Building

Needs Blood 0.0.24, Clang 19+, the development packages of FreeType, HarfBuzz, Cairo, Fontconfig and libxkbcommon (on Fedora
`freetype-devel harfbuzz-devel cairo-devel fontconfig-devel libxkbcommon-devel`), and Python 3 for setup and the dictionary.

```sh
./setup.sh                    # once, and again after updating look-up or Blood
./build.sh                    # makes ./look-up
python3 dictionary/build.py   # makes ./dictionary.txt from 15 MB of downloads
blood check app/src && blood lint app/src
BLOOD_CC=$PWD/cc.sh blood test app/src
python3 bench.py --check      # size, cold-start latency, peak RSS, and helper syntax checks
python3 -B tests/sway.py     # private Sway, grim, swaybg, DejaVu Sans, Pillow and English Tesseract
```

Each file has its tests next to it in `<name>_tests.blood`.

## Layout

| File | |
| --- | --- |
| `app/src/main.blood` | The commands |
| `app/src/instance.blood` | Keeps to one look-up, and gives it orders |
| `app/src/look.blood` | Looks at the screen: puts together what the files up to `highlight.blood` do |
| `app/src/screen.blood` | The picture of the screen, and where the pointer is |
| `app/src/wire.blood` | A small Wayland connection, for that, the selection and the window |
| `app/src/selection.blood` | The selected text |
| `app/src/ocr.blood` | Readies the picture for Tesseract, and reads its answer |
| `app/src/line.blood` | The line of text under the pointer |
| `app/src/target.blood` | What the pointer means on that line |
| `app/src/detect.blood`, `dates.blood`, `addresses.blood` | Links, numbers, dates and addresses |
| `app/src/scan.blood`, `letters.blood` | Text in parts, and characters |
| `app/src/dictionary.blood` | Searching the dictionary |
| `app/src/highlight.blood` | The yellow mark on the word |
| `app/src/view.blood` | The popover's state: what orders, clicks, answers and time do to it |
| `app/src/cards.blood`, `cards_words.blood`, `cards_things.blood` | What the popover says, by what it is about |
| `app/src/flow.blood`, `place.blood` | Laying out its text, and where it goes |
| `app/src/popover.blood`, `paper.blood` | What it looks like, and what the pointer is on |
| `app/src/canvas.blood`, `icons.blood` | Drawing shapes, pictures and icons, a few rows at a time |
| `app/src/font.blood`, `font.c` | Finding fonts and setting text in them, with FreeType, HarfBuzz, Cairo and Fontconfig |
| `app/src/window.blood`, `keys.blood` | The window, the pointer, the keyboard and the clipboard |
| `app/src/online.blood` | Asks for what comes from the internet, and takes it in |
| `app/src/wiki.blood`, `web.blood`, `maps.blood` | Wikipedia, link previews and maps |
| `app/src/visit.blood` | Keeps previews from asking anything on your computer or home network |
| `app/src/curl.blood`, `url.blood` | How curl is asked, and the parts of a web address |
| `app/src/calendar.blood` | Events for your calendar app |
| `app/src/config.blood`, `locale.blood` | The settings, and how your country writes dates |
| `app/src/job.blood`, `sys.blood` | Running other programs, and libc calls |
| `hard-press/` | Hard presses on an M1 MacBook Air, as a service of its own |
| `dictionary/build.py`, `small.txt` | Makes the dictionary, and the small words it needs besides |

## Thanks

The dictionary is made from [Open English WordNet](https://en-word.net) (CC BY 4.0), the
[CMU Pronouncing Dictionary](https://github.com/cmusphinx/cmudict) and Moby Hyphenator II; see
[dictionary/NOTICE.txt](dictionary/NOTICE.txt). Maps are © [OpenStreetMap](https://www.openstreetmap.org/copyright)
contributors, and the icons are after [Tabler Icons](https://tabler.io/icons) (MIT).

### Keeping a hard press from opening a link

The optional SPI trackpad filter holds the physical button until release (ordinary
click), movement beyond the drag threshold (drag), or a hard press (Look Up).
Stationary press-and-hold actions therefore wait until release. Tap-to-click is
separate and must be disabled in the compositor to prevent a short touch from
generating a tap. Device-specific settings may need the new device name
`Filtered Apple SPI Trackpad`.

With systemd 253 or newer and uinput available at boot, run
`sudo sh hard-press/install.sh 144 filter`. This gives the service a uinput
descriptor capable of creating an input device. The relay reads every frame
and grabs only the physical SPI pad. Stopping it releases the grab. Keep a
keyboard handy and run `sudo sh hard-press/install.sh 144 direct` to restore
passive handling. Omitting the mode keeps the previous choice.

The helper waits only for the remainder of a 24 ms gap from button down to
the second pulse. The short deep click at 144 is still the default. For the
driver's longer press shape set `Environment=HARD_PRESS_LONG=1` in a systemd
service override and restart hard-press. Both shapes use the same strength.

### Calibrating pressure

Run `sudo python3 -I hard-press/calibrate.py` with the pointer over a blank
area and the filter off. The tool observes ordinary and hard clicks for up to
one minute per group. They still reach the desktop. It saves nothing.
Set `Environment=HARD_PRESS_SENSITIVITY=firm` in the service override and
restart the service to use the recommendation. Light activates at 420 and
releases at 300, medium (default) at 500/350, firm at 700/450.

Each physical press activates at most once. Three or more fingers, or
movement over 2 mm along either axis with two fingers down during a click,
reserve the click for the desktop. A stationary second finger is fine.

### Live settings

From the look-up directory, run `sudo sh hard-press/install.sh 144 direct live`
once (or substitute `filter` for `direct`). Requires Python 3 and `setfacl`
from acl. The installing account can change the system-wide settings in
`/etc/hard-press.conf` without access to the input devices. The file takes
precedence over service overrides. Changes persist and apply on the next click.

```sh
hard-press-settings                              # current settings
hard-press-settings --strength 144 --shape long --test
hard-press-settings --sensitivity medium --gap 24 --shape short
hard-press-settings --reset                      # medium, 144, 24 ms, short
```

Strength ranges from 1 to 255 and the minimum gap from 0 to 60 ms.
The test prints a word to press in the terminal. It uses your real Look Up
binding. Removing the service also removes its settings and editor.

## Measuring lookup latency

Run `python3 tests/sway.py --runs 5` from the built Look Up directory with
the dictionary and the Sway test dependencies from CI installed. Each run
launches a fresh process against the same offline English word. The test
reports elapsed seconds from launch to the first observed yellow feedback,
word highlight and readable dictionary card, plus peak app RSS in KiB.
Repeated runs report the median and maximum per theme. Frame capture and
polling add delay. These timings exclude the physical press and RSS excludes
child processes such as Tesseract. Compare runs on the same machine.

Run `python3 tests/sway.py --mixed-dpi` to test two virtual displays
side by side at 100% and 150%. Only the second display contains the word.
The test checks its highlight and reads the definition back from that display.
