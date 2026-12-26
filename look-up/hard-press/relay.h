// Optional relay for the Apple SPI pad. systemd passes an already-open uinput fd.
#include <linux/uinput.h>

static void require_ok(int result) {
    if (result < 0) fail("can't set up the filtered trackpad");
}

static void mirror(int pad, int out, unsigned long query, unsigned long set, int count) {
    unsigned char bits[KEY_CNT / 8] = {0};
    require_ok(ioctl(pad, query, bits));
    for (int i = 0; i < count; i++) {
        if (!(bits[i / 8] & (1 << (i % 8)))) continue;
        require_ok(ioctl(out, set, i));
        if (set == UI_SET_ABSBIT) {
            struct uinput_abs_setup axis = {.code = i};
            require_ok(ioctl(pad, EVIOCGABS(i), &axis.absinfo));
            if (i == ABS_MT_TRACKING_ID) axis.absinfo.value = -1;
            require_ok(ioctl(out, UI_ABS_SETUP, &axis));
        }
    }
}

static void start_relay(int pad, int out) {
    struct uinput_setup setup = {.name = "Filtered Apple SPI Trackpad"};
    require_ok(ioctl(pad, EVIOCGID, &setup.id));
    require_ok(ioctl(out, UI_SET_EVBIT, EV_KEY));
    require_ok(ioctl(out, UI_SET_EVBIT, EV_ABS));
    require_ok(ioctl(out, UI_SET_EVBIT, EV_MSC));
    mirror(pad, out, EVIOCGPROP(4), UI_SET_PROPBIT, INPUT_PROP_CNT);
    mirror(pad, out, EVIOCGBIT(EV_KEY, KEY_CNT / 8), UI_SET_KEYBIT, KEY_CNT);
    mirror(pad, out, EVIOCGBIT(EV_ABS, ABS_CNT / 8), UI_SET_ABSBIT, ABS_CNT);
    mirror(pad, out, EVIOCGBIT(EV_MSC, 1), UI_SET_MSCBIT, MSC_CNT);
    require_ok(ioctl(out, UI_DEV_SETUP, &setup));
    require_ok(ioctl(out, UI_DEV_CREATE));
    // Closing either device on exit tears down the corresponding grab or copy.
    require_ok(ioctl(pad, EVIOCGRAB, 1));
}

static void emit(int out, const struct input_event *event) {
    if (write(out, event, sizeof *event) != sizeof *event) fail("filtered trackpad write");
}

static void button(int out, bool down) {
    emit(out, &(struct input_event){.type = EV_KEY, .code = BTN_LEFT, .value = down});
    emit(out, &(struct input_event){.type = EV_SYN});
}

static void relay_error(int key, bool hard, int error, const char *message) {
    if (hard) send(key, false);
    errno = error;
    fail(message);
}

// Forward movement even while deciding. Insert a normal click before the release
// frame so libinput can still see the fingers that chose the mouse button.
static void relay(int pad, int out, int key, int motor, int strength, int x_mm, int y_mm) {
    struct contacts c = {0};
    struct motion motion = {0};
    struct press press = {0};
    enum route route = IDLE;
    struct input_event frame[512], events[64];
    size_t n = 0;
    bool hard = false;
    long long started = 0;
    start_relay(pad, out);
    for (;;) {
        ssize_t bytes = read(pad, events, sizeof events);
        if (bytes < 0 && errno == EINTR) continue;
        if (bytes <= 0) relay_error(key, hard, bytes ? errno : ENODEV, "trackpad read");
        for (size_t i = 0; i < (size_t)bytes / sizeof *events; i++) {
            struct input_event e = events[i];
            if (e.type == EV_SYN && e.code == SYN_DROPPED) {
                relay_error(key, hard, EOVERFLOW, "lost trackpad frames");
            }
            observe(&c, e);
            if (e.type == EV_KEY && e.code == BTN_LEFT) continue;
            if (n == sizeof frame / sizeof *frame) {
                relay_error(key, hard, EOVERFLOW, "trackpad frame too large");
            }
            frame[n++] = e;
            if (e.type != EV_SYN || e.code != SYN_REPORT) continue;
            if (c.down && route == IDLE) started = milliseconds();
            bool force = decide(&press, &motion, &c, x_mm, y_mm);
            enum action action = route_button(&route, c.down, force, press.drag);
            if (action == DOWN || action == CLICK) button(out, true);
            if (action == UP || action == CLICK) button(out, false);
            for (size_t j = 0; j < n; j++) emit(out, &frame[j]);
            n = 0;
            force = force && route == LOOKUP;
            if (force != hard) {
                hard = force;
                feedback(key, motor, strength, hard, started);
            }
        }
    }
}
