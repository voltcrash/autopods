struct pressure {
    int hard, eased;
};

static struct pressure sensitivity = {500, 350};

static inline bool pressure_for(const char *name, struct pressure *result) {
    if (!strcmp(name, "light")) *result = (struct pressure){420, 300};
    else if (!strcmp(name, "medium")) *result = (struct pressure){500, 350};
    else if (!strcmp(name, "firm")) *result = (struct pressure){700, 450};
    else return false;
    return true;
}
