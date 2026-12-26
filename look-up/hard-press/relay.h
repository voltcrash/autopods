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
