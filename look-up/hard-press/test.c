#define TEST
#include "hard-press.c"

#include <assert.h>

int main(void) {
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

    // State resets cleanly on button-up after suspend/reconnect and activates again on the next press.
    struct press rp = {0};
    struct motion rm = {0};
    struct contacts active_c = {.down = true, .at = {{true, MT_TOOL_FINGER, {true, 7, 600, 100, 100}}}};
    struct contacts released_c = {.down = false};
    assert(decide(&rp, &rm, &active_c, 20, 20));
    assert(!decide(&rp, &rm, &released_c, 20, 20));
    assert(!rp.down && !rp.hard);
    assert(decide(&rp, &rm, &active_c, 20, 20));

    puts("hard-press: ok");
}
