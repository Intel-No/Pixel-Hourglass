#include "draw_internal.h"

typedef struct { char c; uint8_t width, row[5]; } Glyph;

static const Glyph font[] = {
    {'F',3,{7,4,6,4,4}},
    {'R',3,{6,5,6,5,5}},
    {'I',3,{7,2,2,2,7}},
    {'S',3,{7,4,7,1,7}},
    {'U',3,{5,5,5,5,7}},
    {'N',4,{9,13,11,9,9}},
    {'M',5,{17,27,21,17,17}},
    {'O',3,{7,5,5,5,7}},
    {'T',3,{7,2,2,2,2}},
    {'E',3,{7,4,6,4,7}},
    {'W',5,{17,17,21,27,17}},
    {'D',3,{6,5,5,5,6}},
    {'H',3,{5,5,7,5,5}},
    {'A',3,{2,5,7,5,5}},
    {'0',3,{7,5,5,5,7}},
    {'1',3,{2,6,2,2,7}},
    {'2',3,{7,1,7,4,7}},
    {'3',3,{7,1,7,1,7}},
    {'4',3,{5,5,7,1,1}},
    {'5',3,{7,4,7,1,7}},
    {'6',3,{7,4,7,5,7}},
    {'7',3,{7,1,2,2,2}},
    {'8',3,{7,5,7,5,7}},
    {'9',3,{7,5,7,1,7}},
    {':',1,{0,1,0,1,0}},
    {'.',1,{0,0,0,0,1}},
    {'/',3,{1,1,2,4,4}},
    {'%',3,{5,1,2,4,5}},
    {'-',3,{0,0,7,0,0}},
    {' ',1,{0,0,0,0,0}}
};

static const Glyph *find(char c)
{
    for (size_t i = 0; i < sizeof font / sizeof *font; ++i)
        if (font[i].c == c) return &font[i];
    return NULL;
}

int ph_text_width(const char *s, int scale)
{
    int width = -scale;
    for (const char *p = s; *p; ++p) {
        const Glyph *g = find(*p);
        if (!g) return -1;
        width += (g->width + 1) * scale;
    }
    return width;
}

bool ph_text(const char *s, int center, int y, int scale, PH_Rect rect, void *ctx)
{
    int width = ph_text_width(s, scale);
    if (width < 0 && *s) return false;
    /* Same rounding as Math.round(center - width / 2) in the prototype. */
    int x = center - width / 2;
    for (; *s; ++s) {
        const Glyph *g = find(*s);
        for (int j = 0; j < 5; ++j) {
            for (int i = 0; i < g->width; ++i) {
                if (g->row[j] & (1u << (g->width - 1 - i)))
                    rect(x + i*scale, y + j*scale, scale, scale, ctx);
            }
        }
        x += (g->width + 1) * scale;
    }
    return true;
}
