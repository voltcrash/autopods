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
