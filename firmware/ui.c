#include "draw_internal.h"
#include "editor.h"
#include <string.h>

static void two_digits(char *out, int value)
{
    out[0] = (char)('0' + value / 10);
    out[1] = (char)('0' + value % 10);
}

static bool draw_time(PH_Time t, PH_Rect rect, void *ctx)
{
    char clock[] = "00:00";
    two_digits(clock, t.hour);
    two_digits(clock + 3, t.minute);
    return ph_text(clock, 300, 34, 9, rect, ctx);
}

bool ph_draw(PH_Time t, PH_Rect rect, void *ctx)
{
    return ph_draw_field(t, PH_CLOCK, rect, ctx);
}

bool ph_draw_field(PH_Time t, PH_Field field, PH_Rect rect, void *ctx)
{
    static const char weekdays[][4] = {"SUN","MON","TUE","WED","THU","FRI","SAT"};
    if (!ph_valid(t) || !rect) return false;

    if (field == PH_SMILE) {
        static const uint16_t face[15] = {
            0x03e0,0x0c18,0x1004,0x2002,0x2002,
            0x4631,0x4631,0x4001,0x4001,0x4809,
            0x2412,0x23e2,0x1004,0x0c18,0x03e0
        };
        for (int j=0; j<15; ++j)
            for (int i=0; i<15; ++i)
                if (face[j] & (1U<<i)) rect(155+i*6,55+j*6,6,6,ctx);
        return true;
    }
    ph_hourglass(t.hour, rect, ctx);
    if (!draw_time(t, rect, ctx)) return false;

    char date[] = "SUN 00-00-00";
    memcpy(date, weekdays[ph_weekday(t)], 3);
    two_digits(date + 4, t.year % 100);
    two_digits(date + 7, t.month);
    two_digits(date + 10, t.day);
    if (!ph_text(date, 300, 105, 3, rect, ctx)) return false;

    if (field >= PH_YEAR && field <= PH_DAY) {
        int width = ph_text_width(date,3);
        int right = 300-width/2+width;
        /* YY-MM-DD spans 93 dots regardless of weekday width. */
        rect(right-93+36*((int)field-(int)PH_YEAR),124,21,3,ctx);
    } else if (field == PH_HOUR || field == PH_MINUTES) {
        rect(field == PH_HOUR ? 224 : 314,83,63,3,ctx);
    }

    int n = ph_ordinal(t);
    char year[] = "000/365";
    year[0] = (char)('0' + n / 100);
    two_digits(year + 1, n % 100);
    two_digits(year + 5, ph_days(t.year) % 100);
    /* No leading zeroes on the day of year. */
    return ph_text(year + (n < 10 ? 2 : n < 100 ? 1 : 0), 300, 145, 4, rect, ctx);
}

bool ph_window(PH_Refresh mode, PH_Window *out)
{
    if (!out) return false;
    if (mode == PH_FULL) *out = (PH_Window){0, 0, PH_WIDTH, PH_HEIGHT};
    /* V10.1 minute glyphs occupy [314,377) x [34,79). Round X to whole bytes. */
    else if (mode == PH_PARTIAL) *out = (PH_Window){312, 34, 72, 45};
    else return false;
    return true;
}

typedef struct {
    int first, end, left, right, stride;
    uint8_t *data;
} Band;

static void paint_band(int x, int y, int w, int h, void *ctx)
{
    Band *b = ctx;
    int start = y > b->first ? y : b->first;
    int end = y + h < b->end ? y + h : b->end;
    int left = x > b->left ? x : b->left;
    int right = x + w < b->right ? x + w : b->right;
    for (int j = start; j < end; ++j) {
        uint8_t *row = b->data + (j - b->first) * b->stride;
        for (int i = left - b->left; i < right - b->left; ++i)
            row[i / 8] |= (uint8_t)(128u >> (i % 8));
    }
}

bool ph_draw_update(PH_Time t, PH_Refresh mode, int first, int rows,
                    uint8_t *data, size_t capacity)
{
    PH_Window region;
    if (!ph_window(mode, &region) || !data || !ph_valid(t) ||
        first < 0 || first >= region.height || rows <= 0 || rows > region.height - first)
        return false;
    int stride = region.width / 8;
    size_t length = (size_t)rows * (size_t)stride;
    if (capacity < length) return false;
    Band band = {region.y + first, region.y + first + rows, region.x,
                 region.x + region.width, stride, data};
    memset(data, 0, length);
    if (mode == PH_PARTIAL) return draw_time(t, paint_band, &band);
    return ph_draw(t, paint_band, &band);
}

bool ph_draw_band(PH_Time t, int first, int rows, uint8_t *data, size_t capacity)
{
    return ph_draw_update(t, PH_FULL, first, rows, data, capacity);
}
