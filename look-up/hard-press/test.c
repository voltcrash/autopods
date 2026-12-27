#define TEST
#include "hard-press.c"

#include <assert.h>

// Synthetic input reports exercise the same contact, gesture and routing
// decisions as the relay without grabbing a device or driving the motor.
struct replay {
    struct contacts contacts;
    struct motion motion;
    struct press press;
    enum route route;
};

#define AXIS(axis, v) {.type = EV_ABS, .code = ABS_MT_##axis, .value = (v)}
#define LEFT(v) {.type = EV_KEY, .code = BTN_LEFT, .value = (v)}
#define REPORT {.type = EV_SYN, .code = SYN_REPORT}

static void frame(struct replay *r, const struct input_event *events, size_t count,
                  enum action expected, bool hard) {
    for (size_t i = 0; i < count; i++) {
        struct input_event e = events[i];
        observe(&r->contacts, e);
        if (e.type != EV_SYN || e.code != SYN_REPORT) continue;
        assert(i + 1 == count);
        bool force = decide(&r->press, &r->motion, &r->contacts, 10, 20);
        assert(route_button(&r->route, r->contacts.down, force, r->press.drag) == expected);
        assert((force && r->route == LOOKUP) == hard);
        return;
    }
    assert(0 && "missing report");
}

#define FRAME(action, hard, ...) do { \
    const struct input_event events[] = {__VA_ARGS__, REPORT}; \
    frame(&r, events, sizeof events / sizeof *events, action, hard); \
} while (0)

static void replay_clicks(void) {
    struct replay r = {0};
    FRAME(NONE, false, AXIS(TRACKING_ID, 7), AXIS(PRESSURE, 230), LEFT(1));
    FRAME(CLICK, false, LEFT(0));
    // Pressure briefly spikes within one frame. Only the final sample counts.
    FRAME(NONE, false, LEFT(1), AXIS(PRESSURE, 800), AXIS(PRESSURE, 490));
    FRAME(NONE, true, AXIS(PRESSURE, 500));
    FRAME(NONE, true, AXIS(PRESSURE, 350));
    FRAME(NONE, false, AXIS(PRESSURE, 349));
    FRAME(NONE, false, AXIS(PRESSURE, 700));
    FRAME(NONE, false, LEFT(0));
    FRAME(NONE, true, LEFT(1));
    FRAME(NONE, false, LEFT(0), AXIS(TRACKING_ID, -1));
}

static void replay_gestures(void) {
    struct replay r = {0};
    // A heavy palm must neither fire nor count as a second moving finger.
    FRAME(NONE, false, AXIS(TRACKING_ID, 10), AXIS(PRESSURE, 200), LEFT(1),
          AXIS(SLOT, 1), AXIS(TRACKING_ID, 11), AXIS(TOOL_TYPE, MT_TOOL_PALM), AXIS(PRESSURE, 900));
    FRAME(NONE, true, AXIS(POSITION_X, 100), AXIS(SLOT, 0), AXIS(PRESSURE, 600));
    FRAME(NONE, false, LEFT(0), AXIS(PRESSURE, 200), AXIS(SLOT, 1), AXIS(TRACKING_ID, -1));

    // Reuse the palm slot for a finger. At 20 units/mm on Y, crossing
    // 40 units transfers the drag to the app even if the other finger presses.
    FRAME(NONE, false, AXIS(TRACKING_ID, 12), AXIS(TOOL_TYPE, MT_TOOL_FINGER),
          AXIS(PRESSURE, 100), LEFT(1));
    FRAME(NONE, false, AXIS(POSITION_Y, 40));
    FRAME(DOWN, false, AXIS(POSITION_Y, 41), AXIS(SLOT, 0), AXIS(PRESSURE, 800));
    FRAME(NONE, false, AXIS(SLOT, 1), AXIS(TRACKING_ID, -1));
    FRAME(UP, false, LEFT(0));
    FRAME(NONE, true, LEFT(1));
    FRAME(NONE, false, LEFT(0));
}

int main(void) {
    replay_gestures();
    replay_clicks();
    struct press p = {0};
    // 10 units a mm
#define PRESS(down, pressure, x) step(&p, (struct touch){down, 1, pressure, x, 0}, 10, 10)
    // Only while the button is down, and until it eases
    assert(!PRESS(false, 900, 0));
    assert(!PRESS(true, 330, 0));
    assert(PRESS(true, 500, 20));
    assert(PRESS(true, 350, 20));
    assert(!PRESS(true, 349, 20));
    assert(!PRESS(true, 600, 20));
    assert(!PRESS(false, 600, 20));
    // Not in a drag, even once it is back, but in the next press
    assert(!PRESS(true, 200, 100));
    assert(!PRESS(true, 200, 151));
    assert(!PRESS(true, 900, 100));
    assert(!PRESS(false, 0, 100));
    assert(PRESS(true, 900, 151));
    // Moving once it is hard doesn't end it
    assert(PRESS(true, 900, 300));
    // Another finger that presses harder from then on isn't a drag.
    assert(!PRESS(false, 0, 0));
    assert(!PRESS(true, 200, 0));
    assert(step(&p, (struct touch){true, 2, 900, 800, 0}, 10, 10));
    enum route r = IDLE;
    assert(route_button(&r, true, false, false) == NONE);
    assert(route_button(&r, false, false, false) == CLICK);
    assert(route_button(&r, true, true, false) == NONE);
    assert(route_button(&r, true, false, true) == NONE);
    assert(route_button(&r, false, false, false) == NONE);
    assert(route_button(&r, true, false, true) == DOWN);
    assert(route_button(&r, false, false, false) == UP);
    struct contacts c = {0};
#define ABS(code_, v) observe(&c, (struct input_event){.type = EV_ABS, .code = code_, .value = v})
    ABS(ABS_MT_TRACKING_ID, 3);
    ABS(ABS_MT_PRESSURE, 600);
    ABS(ABS_MT_SLOT, 1);
    ABS(ABS_MT_TRACKING_ID, 4);
    ABS(ABS_MT_PRESSURE, 800);
    assert(strongest(&c).finger == 4);
    ABS(ABS_MT_TOOL_TYPE, MT_TOOL_PALM);
    assert(strongest(&c).finger == 3);
    assert(remaining_ms(100, 108, 24) == 16);
    assert(remaining_ms(100, 135, 24) == 0);
    assert(pulse(144, false).size == 14);
    assert(pulse(144, true).size == 19);
    assert(pulse(144, true).data[2] == 144);
    assert(pressure_for("firm", &sensitivity));
    assert(!PRESS(false, 0, 0));
    assert(!PRESS(true, 600, 0));
    assert(PRESS(true, 700, 0));
    assert(!PRESS(false, 0, 0));
    assert(pressure_for("light", &sensitivity));
    assert(PRESS(true, 420, 0));
    assert(!pressure_for("unknown", &sensitivity));
    struct motion motion = {0};
    c.down = true;
    ABS(ABS_MT_TOOL_TYPE, MT_TOOL_FINGER);
    ABS(ABS_MT_PRESSURE, 100);
    c.at[0].touch.pressure = 150;
    p = (struct press){0};
    assert(!decide(&p, &motion, &c, 10, 10));
    ABS(ABS_MT_POSITION_X, 25);
    c.at[0].touch.pressure = 900;
    assert(!decide(&p, &motion, &c, 10, 10));
    c.down = false;
    assert(!decide(&p, &motion, &c, 10, 10));
    c.down = true;
    assert(decide(&p, &motion, &c, 10, 10));
    struct settings cfg = {0};
    assert(parse_settings("firm 144 24 long\n", &cfg));
    assert(cfg.longer && cfg.pressure.hard == 700);
    assert(!parse_settings("light 256 24 short\n", &cfg));
    assert(!parse_settings("light 150 61 short\n", &cfg));
    assert(cfg.strength == 144 && cfg.pressure.hard == 700);
    puts("hard-press: ok");
}
