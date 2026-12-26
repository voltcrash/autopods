// Let the firmware's first click finish before the motor plays the second.
// Delay only an already confirmed Force Click, never an ordinary button.
enum { GAP_MS = 24 };
static inline int remaining_ms(long long started, long long now, int gap) {
    long long elapsed = now - started;
    return elapsed < 0 || elapsed >= gap ? 0 : gap - (int)elapsed;
}

struct pulse {
    unsigned char data[19];
    size_t size;
};

// Both shapes come from apple_taptic_send in hid-apple-mtp-haptic.c.
static inline struct pulse pulse(int strength, bool longer) {
    if (longer)
        return (struct pulse){{0x53, 1, strength, 0xd0, 3, 2, 0x22, 0x48, 0x49,
                              1, 4, 0x60, 0x17, 0x2d, 3, 2, 0x18, 0x32, 0x1e}, 19};
    return (struct pulse){{0x53, 1, strength, 0xd0, 1, 7, 0x18, 0x18, 0x4f,
                          2, 2, 0x60, 0x0c, 0x25}, 14};
}
