#include <sys/file.h>

struct settings {
    int strength, gap;
    bool longer;
    struct pressure pressure;
};

static inline bool parse_settings(char *line, struct settings *result) {
    char preset[10], shape[10], extra;
    int strength, gap;
    struct pressure pressure;
    if (sscanf(line, "%9s %3d %2d %9s %c", preset, &strength, &gap, shape, &extra) != 4 ||
        !pressure_for(preset, &pressure) || strength < 1 || strength > 255 ||
        gap < 0 || gap > 60 || (strcmp(shape, "short") && strcmp(shape, "long"))) return false;
    char expected[64];
    snprintf(expected, sizeof expected, "%s %d %d %s\n", preset, strength, gap, shape);
    if (strcmp(expected, line)) return false;
    *result = (struct settings){strength, gap, !strcmp(shape, "long"), pressure};
    return true;
}

// Snapshot only between presses. Never wait for the settings editor.
static inline void refresh(const char *path, struct settings *settings) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW);
    if (fd < 0) return;
    if (!flock(fd, LOCK_SH | LOCK_NB)) {
        char line[64] = {0};
        ssize_t n = read(fd, line, sizeof line);
        if (n > 0 && n < (ssize_t)sizeof line && !memchr(line, 0, n))
            parse_settings(line, settings);
    }
    close(fd);
}
