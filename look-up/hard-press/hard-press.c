// Presses the key of a trackpad's "Force Click" device when the trackpad is pressed hard, on Macs
// whose driver has that device but can't tell when to use it. See ../README.md, "Pressing hard".
//
// hard-press TRACKPAD KEY, both input devices.
//
// It only listens for the pressure while the button is down, so moving and scrolling don't wake it.

#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

// The driver's own numbers. An ordinary click is 130 to 350.
enum { HARD = 500, EASED = 350 };

// The finger that presses the hardest. Others may rest on the trackpad.
struct touch {
    bool down;
    int pressure;
};

struct press {
    bool hard;
};

// Whether the press is a hard one now
static bool step(struct press *p, struct touch t) {
    return p->hard = t.down && t.pressure >= (p->hard ? EASED : HARD);
}

#ifndef TEST

static void fail(const char *what) {
    fprintf(stderr, "hard-press: %s: %s\n", what, strerror(errno));
    exit(1);
}

// More than the driver has.
enum { FINGERS = 32 };
struct fingers {
    __u32 axis;
    int of[FINGERS];
};

static struct fingers fingers(int pad, int axis) {
    struct fingers f = {.axis = axis};
    // Those it doesn't have aren't there.
    for (int i = 0; i < FINGERS; i++) f.of[i] = -1;
    if (ioctl(pad, EVIOCGMTSLOTS(sizeof f), &f) < 0) fail("can't ask for the fingers");
    return f;
}

static struct touch now(int pad) {
    unsigned char keys[KEY_CNT / 8] = {0};
    if (ioctl(pad, EVIOCGKEY(sizeof keys), keys) < 0) fail("can't ask for the button");
    struct touch t = {.down = keys[BTN_LEFT / 8] >> BTN_LEFT % 8 & 1};
    if (!t.down) return t;

    struct fingers id = fingers(pad, ABS_MT_TRACKING_ID), tool = fingers(pad, ABS_MT_TOOL_TYPE);
    struct fingers pressure = fingers(pad, ABS_MT_PRESSURE);
    for (int i = 0; i < FINGERS; i++) {
        if (id.of[i] < 0 || tool.of[i] == MT_TOOL_PALM || pressure.of[i] <= t.pressure) continue;
        t.pressure = pressure.of[i];
    }
    return t;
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

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "hard-press TRACKPAD KEY\n");
        return 2;
    }
    int pad = open(argv[1], O_RDONLY | O_CLOEXEC);
    if (pad < 0) fail(argv[1]);
    int key = open(argv[2], O_WRONLY | O_CLOEXEC);
    if (key < 0) fail(argv[2]);

    for (int type = EV_KEY; type <= EV_SW; type++)
        listen_for(pad, type, type == EV_KEY ? BTN_LEFT : -1);
    // In case the last one ended in the middle of a press
    send(key, false);

    struct press press = {0};
    bool listening = false, hard = false;
    for (;;) {
        // The events only say when to look, so that none can be missed.
        struct touch t = now(pad);
        if (t.down != listening) {
            listen_for(pad, EV_ABS, t.down ? ABS_MT_PRESSURE : -1);
            listening = t.down;
            continue;
        }
        if (step(&press, t) != hard) {
            hard = !hard;
            send(key, hard);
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
