// A pending click belongs either to the app or to Look Up, never both.
enum route { IDLE, WAITING, APP, LOOKUP };
enum action { NONE, CLICK, DOWN, UP };

static inline enum action route_button(enum route *route, bool down, bool hard, bool drag) {
    if (!down) {
        enum route old = *route;
        *route = IDLE;
        return old == APP ? UP : old == WAITING ? CLICK : NONE;
    }
    if (*route == IDLE) *route = WAITING;
    if (*route == WAITING) {
        if (hard) *route = LOOKUP;
        else if (drag) {
            *route = APP;
            return DOWN;
        }
    }
    return NONE;
}

enum { SLOTS = 32 };
struct contacts {
    int slot;
    bool down;
    struct contact {
        bool present;
        int tool;
        struct touch touch;
    } at[SLOTS];
};

static inline void observe(struct contacts *c, struct input_event e) {
    if (e.type == EV_KEY && e.code == BTN_LEFT) c->down = e.value;
    if (e.type != EV_ABS) return;
    if (e.code == ABS_MT_SLOT) c->slot = e.value;
    if ((unsigned)c->slot >= SLOTS) return;
    struct contact *f = &c->at[c->slot];
    switch (e.code) {
    case ABS_MT_TRACKING_ID:
        f->present = e.value >= 0;
        f->touch.finger = e.value;
        break;
    case ABS_MT_TOOL_TYPE: f->tool = e.value; break;
    case ABS_MT_POSITION_X: f->touch.x = e.value; break;
    case ABS_MT_POSITION_Y: f->touch.y = e.value; break;
    case ABS_MT_PRESSURE: f->touch.pressure = e.value; break;
    }
}

static inline struct touch strongest(const struct contacts *c) {
    struct touch t = {.finger = -1};
    for (int i = 0; i < SLOTS; i++) {
        const struct contact *f = &c->at[i];
        if (f->present && f->tool != MT_TOOL_PALM && f->touch.pressure > t.pressure)
            t = f->touch;
    }
    t.down = c->down;
    return t;
}

// Follow each finger from button down, including a resting finger that
// starts moving while another one presses. Ignore palms throughout.
struct motion {
    struct contacts origin;
};

static inline bool gesture(struct motion *m, const struct contacts *c, int x_mm, int y_mm) {
    if (!c->down) {
        m->origin = (struct contacts){0};
        return false;
    }
    int count = 0;
    bool moved = false;
    for (int i = 0; i < SLOTS; i++) {
        const struct contact *f = &c->at[i];
        struct contact *base = &m->origin.at[i];
        if (!f->present || f->tool == MT_TOOL_PALM) {
            base->present = false;
            continue;
        }
        count++;
        if (!base->present || base->touch.finger != f->touch.finger) *base = *f;
        long dx = (long)f->touch.x - base->touch.x;
        long dy = (long)f->touch.y - base->touch.y;
        if (labs(dx) > 2L * x_mm || labs(dy) > 2L * y_mm) moved = true;
    }
    return count >= 3 || (count == 2 && moved);
}
