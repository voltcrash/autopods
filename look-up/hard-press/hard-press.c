// Presses the key of a trackpad's "Force Click" device when the trackpad is pressed hard, on Macs
// whose driver has that device but can't tell when to use it. See ../README.md, "Pressing hard".
//
// hard-press TRACKPAD KEY MOTOR [STRENGTH]: two input devices, and the hidraw one of the motor that
// makes the trackpad click, for a second click that says the press was hard. STRENGTH is 1 to 255.
//
// It only listens for the pressure while the button is down, so moving and scrolling don't wake it.

#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <time.h>
#include "feel.h"

#include "pressure.h"
#include "settings.h"
// How far a finger can go before the press is a drag, in mm. Pressing hard moves it a little.
enum { DRAG = 5 };
// Of the second click. The driver would use 0x37, which is hard to feel after the first one.
enum { STRENGTH = 0x90 };

// The finger that presses the hardest. Others may rest on the trackpad.
struct touch {
    bool down;
    int finger, pressure, x, y;
};

#include "filter.h"

struct press {
    bool down, hard, drag, fired;
    int finger, x, y;
};

// Whether the press is a hard one now. `x_mm` and `y_mm` are how many units a mm has.
static bool step(struct press *p, struct touch t, int x_mm, int y_mm) {
    if (!t.down) return p->down = p->hard = false;
    if (!p->down) *p = (struct press){.down = true, .finger = -1};
    if (t.finger != p->finger) p->finger = t.finger, p->x = t.x, p->y = t.y;

    long dx = t.x - p->x, dy = t.y - p->y;
    if (labs(dx) > (long)DRAG * x_mm || labs(dy) > (long)DRAG * y_mm) p->drag = true;
    // A hard press that starts to move stays one until it eases.
    if ((p->drag || p->fired) && !p->hard) return false;
    p->hard = t.pressure >= (p->hard ? sensitivity.eased : sensitivity.hard);
    if (p->hard) p->fired = true;
    return p->hard;
}

static bool decide(struct press *p, struct motion *m, const struct contacts *c, int x, int y) {
    bool reject = gesture(m, c, x, y);
    if (reject && !p->down) *p = (struct press){.down = true, .finger = -1};
    if (reject) p->drag = true;
    return step(p, strongest(c), x, y);
}

#ifndef TEST

static void fail(const char *what) {
    fprintf(stderr, "hard-press: %s: %s\n", what, strerror(errno));
    exit(1);
}

// How many units a mm has.
static int resolution(int pad, int axis) {
    struct input_absinfo a;
    if (ioctl(pad, EVIOCGABS(axis), &a) < 0) fail("the trackpad doesn't say how big it is");
    return a.resolution;
}

// More than the driver has.
enum { FINGERS = SLOTS };
struct fingers {
    __u32 axis;
    int of[FINGERS];
};

static bool fingers(int pad, int axis, struct fingers *out) {
    out->axis = axis;
    // Those it doesn't have aren't there.
    for (int i = 0; i < FINGERS; i++) out->of[i] = -1;
    return ioctl(pad, EVIOCGMTSLOTS(sizeof *out), out) >= 0;
}

static bool now(int pad, struct contacts *out) {
    unsigned char keys[KEY_CNT / 8] = {0};
    if (ioctl(pad, EVIOCGKEY(sizeof keys), keys) < 0) return false;
    *out = (struct contacts){.down = keys[BTN_LEFT / 8] >> BTN_LEFT % 8 & 1};
    if (!out->down) return true;

    struct fingers id, tool, pressure, x, y;
    if (!fingers(pad, ABS_MT_TRACKING_ID, &id) || !fingers(pad, ABS_MT_TOOL_TYPE, &tool) ||
        !fingers(pad, ABS_MT_PRESSURE, &pressure) || !fingers(pad, ABS_MT_POSITION_X, &x) ||
        !fingers(pad, ABS_MT_POSITION_Y, &y)) return false;
    for (int i = 0; i < FINGERS; i++) {
        out->at[i] = (struct contact){id.of[i] >= 0, tool.of[i],
                                      {true, id.of[i], pressure.of[i], x.of[i], y.of[i]}};
    }
    return true;
}

// Of events of `type`, only listen for `code`, or for none if that is -1.
static void listen_for(int pad, int type, int code) {
    unsigned char codes[KEY_CNT / 8] = {0};
    if (code >= 0) codes[code / 8] = 1 << code % 8;
    struct input_mask mask = {type, sizeof codes, (unsigned long)codes};
    if (ioctl(pad, EVIOCSMASK, &mask) < 0) fail("can't choose what to listen for");
}

static void send(int key, bool down) {
    struct input_event e[2] = {{.type = EV_KEY, .code = KEY_INFO, .value = down}, {.type = EV_SYN}};
    if (write(key, e, sizeof e) != sizeof e) fail("can't press the key");
}

static long long milliseconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) fail("clock");
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

static struct settings active;

static long long begin_press(void) {
    long long started = milliseconds();
    refresh("/etc/hard-press.conf", &active);
    sensitivity = active.pressure;
    return started;
}

static void feedback(int key, int motor, bool hard, long long started) {
    if (hard) {
        int wait = remaining_ms(started, milliseconds(), active.gap);
        if (wait) {
            struct timespec delay = {.tv_nsec = wait * 1000000L};
            while (nanosleep(&delay, &delay) && errno == EINTR) {}
        }
        struct pulse p = pulse(active.strength, active.longer);
        if (ioctl(motor, HIDIOCSOUTPUT(p.size), p.data) < 0) perror("hard-press: can't click");
    }
    send(key, hard);
}

#include "relay.h"

int main(int argc, char **argv) {
    const char *preset = getenv("HARD_PRESS_SENSITIVITY");
    if (preset && !pressure_for(preset, &sensitivity)) {
        fprintf(stderr, "Use light, medium or firm.\n");
        return 2;
    }
    int strength = argc == 5 ? atoi(argv[4]) : STRENGTH;
    if (argc < 4 || argc > 5 || strength < 1 || strength > 255) {
        fprintf(stderr, "hard-press TRACKPAD KEY MOTOR [STRENGTH]\n");
        return 2;
    }
    active = (struct settings){strength, GAP_MS, getenv("HARD_PRESS_LONG") != NULL, sensitivity};
    int pad = open(argv[1], O_RDONLY | O_CLOEXEC);
    if (pad < 0) fail(argv[1]);
    int key = open(argv[2], O_WRONLY | O_CLOEXEC);
    if (key < 0) fail(argv[2]);
    int motor = open(argv[3], O_RDWR | O_CLOEXEC);
    if (motor < 0) fail(argv[3]);

    int x_mm = resolution(pad, ABS_X), y_mm = resolution(pad, ABS_Y);
    send(key, false);
    if (getenv("HARD_PRESS_FILTER")) relay(pad, 3, key, motor, x_mm, y_mm);
    for (int type = EV_KEY; type <= EV_SW; type++)
        listen_for(pad, type, type == EV_KEY ? BTN_LEFT : -1);


    struct motion motion = {0};
    struct press press = {0};
    long long started = 0;
    bool listening = false, hard = false;
    for (;;) {
        // The events only say when to look, so that none can be missed.
        struct contacts t;
        if (!now(pad, &t)) {
            int why = errno;
            if (hard) send(key, false);
            errno = why;
            fail("can't read trackpad state");
        }
        if (t.down != listening) {
            listen_for(pad, EV_ABS, t.down ? ABS_MT_PRESSURE : -1);
            if (t.down) started = begin_press();
            listening = t.down;
            continue;
        }
        if (decide(&press, &motion, &t, x_mm, y_mm) != hard) {
            hard = !hard;
            feedback(key, motor, hard, started);
        }
        struct input_event events[64];
        if (read(pad, events, sizeof events) < 0 && errno != EINTR) {
            int why = errno;
            if (hard) send(key, false);
            errno = why;
            fail("the trackpad is gone");
        }
    }
}

#endif
