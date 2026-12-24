# osk

An on-screen keyboard for Wayland, in [Blood](https://blood-lang.org/). It's
pronounced "ox".

It is being rewritten from a Noctalia plugin as an app of its own, so that it
works on any desktop that can float a panel and offers a virtual keyboard. So
far there is the part that types.

## Building

Needs Clang 16+ and Blood 0.0.22:

```sh
blood check && blood lint && blood test app/src
```

## Layout

| File | |
| --- | --- |
| `app/src/typist.blood` | Types keys through a Wayland virtual keyboard |
| `app/src/sys.blood` | libc calls |
