#include "c1_pixels.h"
#include <string.h>

/* Scale shared edges, never round rectangle widths separately. */
static int horizontal(int x) { return (x*C1_LINES + PH_WIDTH/2) / PH_WIDTH; }
static int vertical(int y) { return (y*C1_WIDTH + PH_HEIGHT/2) / PH_HEIGHT; }

bool c1_area(PH_Refresh mode, C1_Area *out)
{
    if (!out) return false;
    if (mode == PH_FULL) {
        *out = (C1_Area){0, C1_WIDTH, 0, C1_LINES};
    } else if (mode == PH_PARTIAL) {
        /* C1 A1.4 factory window (0x24e2): full 152-dot source span.
         * Crop only landscape X, rounding the minute edges out to 8 columns.
         * A narrow source window put minute changes under the date on glass. */
        *out = (C1_Area){0, C1_WIDTH, C1_LINES-((horizontal(377)+7) & ~7),
                         C1_LINES-(horizontal(314) & ~7)};
    } else return false;
    return true;
}

typedef struct { C1_Area clip; int stride; uint8_t *dst; } Stripe;

static void ink(int x, int y, int width, int height, void *ctx)
{
    Stripe *s = ctx;
    int first = C1_LINES - horizontal(x + width);
    int end = C1_LINES - horizontal(x);
    int left = vertical(y), right = vertical(y+height);
    /* V10.1 HH:MM starts at logical (224,34) with 9-dot cells. Snap the
     * whole run, colon included, to a single grid on the physical panel.
     * 21x35 per digit, 6-dot gaps, centered on the right half. */
    if (width == 9 && height == 9 && x >= 224 && y >= 34 && y < 79) {
        int cell = (x-224)/9;
        int gap = (cell >= 4) + (cell >= 8) + (cell >= 10) + (cell >= 14);
        end = C1_LINES - (165 + 7*cell - gap);
        first = end - 7;
        left = 26 + 7*((y-34)/9);
        right = left + 7;
    }
    /* The V10.1 4x4 grains lose a column at x=98 when rounded edge by
     * edge. Keep their left anchor and use the same 3x3 dots as the others. */
    if (x == 98 && width == 4 && height == 4) first = end - 3;
    if (first >= s->clip.end_line || end <= s->clip.line) return;
    if (first < s->clip.line) first = s->clip.line;
    if (end > s->clip.end_line) end = s->clip.end_line;
    if (left < s->clip.x) left = s->clip.x;
    if (right > s->clip.end_x) right = s->clip.end_x;
    for (int col = left; col < right; ++col) {
        unsigned bit = (unsigned)(col-s->clip.x);
        uint8_t mask = (uint8_t)~(0x80U >> (bit & 7U));
        for (int row = first; row < end; ++row)
            s->dst[(size_t)((row-s->clip.line)*s->stride) + bit/8U] &= mask;
    }
}

size_t c1_pixels(PH_Time t, PH_Refresh mode, int line, int count,
                 uint8_t *dst, size_t capacity)
{
    return c1_pixels_field(t, PH_CLOCK, mode, line, count, dst, capacity);
}

size_t c1_pixels_field(PH_Time t, PH_Field field, PH_Refresh mode, int line, int count,
                       uint8_t *dst, size_t capacity)
{
    C1_Area crop;
    if (!dst || !ph_valid(t) || !c1_area(mode, &crop) ||
        line < crop.line || line >= crop.end_line || count <= 0 ||
        count > C1_STRIPE || count > crop.end_line-line) return 0;
    int stride = (crop.end_x-crop.x)/8;
    size_t n = (size_t)(stride*count);
    if (n > capacity) return 0;
    crop.line = line;
    crop.end_line = line + count;
    Stripe stripe = {crop, stride, dst};
    memset(dst, 0xff, n);
    return ph_draw_field(t, field, ink, &stripe) ? n : 0;
}
