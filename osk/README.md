# osk

An on-screen keyboard for Wayland, in [Blood](https://blood-lang.org/). It's
pronounced "ox".

It is being rewritten from a Noctalia plugin as an app of its own, so that it
works on any desktop that can float a panel and offers a virtual keyboard. So
far there is the part that types, and what the keys do.

## Building

Needs Clang 16+ and Blood 0.0.22:

```sh
blood check && blood lint && blood test app/src
```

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
| `app/src/icons.blood` | The icons on the keys, as strokes |
| `app/src/typist.blood` | Types keys through a Wayland virtual keyboard |
| `app/src/sys.blood` | libc calls |
