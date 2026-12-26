// The little that look-up needs of FreeType and HarfBuzz, for font.blood. Both only read the parts
// of a font file that they use, as they map it instead of loading it.
#include <cairo/cairo-ft.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <hb.h>
#include <hb-ot.h>

typedef struct {
    FT_Face face;
    hb_font_t *shaper;
    cairo_font_face_t *colour;
} Font;

// A letter in its place: its number in the font, where the text it stands for starts, how far the
// next one is, and how far it is itself from where it would be.
typedef struct {
    uint32_t glyph, from;
    float advance, x, y;
} Letter;

static FT_Library library;
static hb_buffer_t *text;

// Opens a font: `index` is Fontconfig's, whose upper half is the weight picked in a variable font.
void *look_up_font_open(const char *path, int32_t index) {
    if (!library && FT_Init_FreeType(&library)) return NULL;
    if (!text) text = hb_buffer_create();
    Font *f = calloc(1, sizeof *f);
    if (!f) return NULL;
    if (FT_New_Face(library, path, index, &f->face)) {
        free(f);
        return NULL;
    }
    if (FT_HAS_COLOR(f->face)) {
        FcPattern *pattern = FcPatternBuild(NULL, FC_FILE, FcTypeString, path,
                                            FC_INDEX, FcTypeInteger, index, NULL);
        if (pattern) {
            f->colour = cairo_ft_font_face_create_for_pattern(pattern);
            FcPatternDestroy(pattern);
        }
    }
    hb_blob_t *file = hb_blob_create_from_file(path);
    hb_face_t *face = hb_face_create(file, (unsigned)index & 0xffff);
    f->shaper = hb_font_create(face);
    if (index >> 16) hb_font_set_var_named_instance(f->shaper, (unsigned)(index >> 16) - 1);
    hb_face_destroy(face);
    hb_blob_destroy(file);
    return f;
}

void look_up_font_close(void *font) {
    Font *f = font;
    if (f->colour) cairo_font_face_destroy(f->colour);
    hb_font_destroy(f->shaper);
    FT_Done_Face(f->face);
    free(f);
}

int32_t look_up_font_has(void *font, uint32_t character) { return FT_Get_Char_Index(((Font *)font)->face, character) != 0; }

static int set_size(Font *f, float size) { return FT_Set_Char_Size(f->face, 0, (FT_F26Dot6)lroundf(size * 64), 72, 72); }

// How far the font goes above and below its baseline, in pixels. All sizes here are in pixels too.
void look_up_font_height(void *font, float size, float *above, float *below) {
    Font *f = font;
    *above = size;
    *below = size / 4;
    if (set_size(f, size)) return;
    *above = (float)f->face->size->metrics.ascender / 64;
    *below = -(float)f->face->size->metrics.descender / 64;
}

// Sets a text. Returns how many letters there are, of which at most `most` are written.
uint32_t look_up_font_shape(void *font, float size, const char *string, uint64_t length, Letter *out, uint64_t most) {
    Font *f = font;
    int scale = (int)lroundf(size * 64);
    hb_font_set_scale(f->shaper, scale, scale);
    hb_buffer_clear_contents(text);
    hb_buffer_add_utf8(text, string, (int)length, 0, (int)length);
    hb_buffer_guess_segment_properties(text);
    hb_shape(f->shaper, text, NULL, 0);
    unsigned count;
    const hb_glyph_info_t *info = hb_buffer_get_glyph_infos(text, &count);
    const hb_glyph_position_t *at = hb_buffer_get_glyph_positions(text, &count);
    for (unsigned i = 0; i < count && i < most; i++)
        out[i] = (Letter){ info[i].codepoint, info[i].cluster, at[i].x_advance / 64.0f, at[i].x_offset / 64.0f, at[i].y_offset / 64.0f };
    return count;
}

// Cairo can paint both COLRv1 outlines and fixed-size colour strikes. Use a
// separate face so its cache never retains our FT_Face after a lookup ends.
static uint64_t colour(Font *f, float size, uint32_t glyph, uint8_t *out, uint64_t space, int32_t *box) {
    int side = (int)ceilf(size * 2);
    if (side < 1 || side > 1024) return 0;
    uint64_t bytes = (uint64_t)side * side * 4;
    if (space < bytes) return bytes;
    cairo_surface_t *surface = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, side, side);
    cairo_t *cr = cairo_create(surface);
    cairo_set_font_face(cr, f->colour);
    cairo_set_font_size(cr, size);
    int left = side / 8, top = side * 5 / 8;
    cairo_glyph_t g = { glyph, left, top };
    cairo_show_glyphs(cr, &g, 1);
    cairo_surface_flush(surface);
    if (cairo_status(cr) == CAIRO_STATUS_SUCCESS && cairo_surface_status(surface) == CAIRO_STATUS_SUCCESS) {
        memcpy(out, cairo_image_surface_get_data(surface), bytes);
        box[0] = -left;
        box[1] = top;
        box[2] = box[3] = side;
    } else bytes = 0;
    cairo_destroy(cr);
    cairo_surface_destroy(surface);
    return bytes;
}

// Draws a letter `quarter` quarters of a pixel to the right of the pen: how much of each pixel it
// covers. `box` gets how far left of and above the pen that starts, and its size. Returns that in
// bytes, and writes them when there is space. Nothing for a letter without ink.
uint64_t look_up_font_draw(void *font, float size, uint32_t glyph, uint32_t quarter, uint8_t *out, uint64_t space, int32_t *box) {
    Font *f = font;
    memset(box, 0, 4 * sizeof *box);
    if (f->colour) return colour(f, size, glyph, out, space, box);
    if (set_size(f, size)) return 0;
    FT_Vector shift = { (FT_Pos)quarter * 16, 0 };
    FT_Set_Transform(f->face, NULL, &shift);
    if (FT_Load_Glyph(f->face, glyph, FT_LOAD_TARGET_LIGHT | FT_LOAD_RENDER)) return 0;
    const FT_GlyphSlot slot = f->face->glyph;
    const FT_Bitmap *b = &slot->bitmap;
    if (b->pixel_mode != FT_PIXEL_MODE_GRAY || b->pitch < 0) return 0;
    uint64_t bytes = (uint64_t)b->width * b->rows;
    if (bytes <= space)
        for (unsigned row = 0; row < b->rows; row++) memcpy(out + (size_t)row * b->width, b->buffer + (size_t)row * (size_t)b->pitch, b->width);
    box[0] = slot->bitmap_left;
    box[1] = slot->bitmap_top;
    box[2] = (int32_t)b->width;
    box[3] = (int32_t)b->rows;
    return bytes;
}
