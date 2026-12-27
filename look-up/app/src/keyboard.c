// Decode printable key presses using the compositor's layout and modifier state.
#include <stdint.h>
#include <xkbcommon/xkbcommon.h>

uintptr_t look_up_keyboard_open(const char *bytes, size_t len) {
    if (!len) return 0;
    struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
    if (!ctx) return 0;
    if (!bytes[len - 1]) --len;
    struct xkb_keymap *map = xkb_keymap_new_from_buffer(ctx, bytes, len,
        XKB_KEYMAP_FORMAT_TEXT_V1, XKB_KEYMAP_COMPILE_NO_FLAGS);
    xkb_context_unref(ctx);
    if (!map) return 0;
    struct xkb_state *state = xkb_state_new(map);
    xkb_keymap_unref(map);
    return (uintptr_t)state;
}

void look_up_keyboard_close(uintptr_t id) {
    if (id) xkb_state_unref((struct xkb_state *)id);
}

void look_up_keyboard_modifiers(uintptr_t id, uint32_t down, uint32_t latched,
                                uint32_t locked, uint32_t group) {
    if (id) xkb_state_update_mask((struct xkb_state *)id, down, latched, locked, 0, 0, group);
}

uint32_t look_up_keyboard_scalar(uintptr_t id, uint32_t key) {
    struct xkb_state *state = (struct xkb_state *)id;
    if (!state || xkb_state_mod_name_is_active(state, XKB_MOD_NAME_CTRL, XKB_STATE_MODS_EFFECTIVE) > 0
        || xkb_state_mod_name_is_active(state, XKB_MOD_NAME_LOGO, XKB_STATE_MODS_EFFECTIVE) > 0) return 0;
    return xkb_state_key_get_utf32(state, key + 8);
}

uint32_t look_up_keyboard_symbol(uintptr_t id, uint32_t key) {
    return xkb_state_key_get_one_sym((struct xkb_state *)id, key + 8);
}
