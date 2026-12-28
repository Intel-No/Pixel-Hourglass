/* Host-only byte verification of the actual wire encoder. No peripheral model. */
#include "../firmware/c1_pixels.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifdef NDEBUG
#error Assertions required
#endif

static uint8_t logical[PH_HEIGHT][PH_ROW_BYTES];
static uint8_t previous[C1_LINES][C1_STRIDE];
static uint8_t wire[C1_LINES][C1_STRIDE];

/* Count every dot in adjacent cells, including their shared edges. The
 * V10.1 seven has a deliberate diagonal step, not an orthogonal bridge. */
static void digit(int n, const int x[4], const int y[6])
{
    static const unsigned glyph[10][5] = {
        {7,5,5,5,7},{2,6,2,2,7},{7,1,7,4,7},{7,1,7,1,7},{5,5,7,1,1},
        {7,4,7,1,7},{7,4,7,5,7},{7,1,2,2,2},{7,5,7,5,7},{7,5,7,1,7}
    };
    for (int j=0;j<5;++j) for (int i=0;i<3;++i) {
        bool black = (glyph[n][j] & (4U>>i)) != 0;
        for (int col=x[i];col<x[i+1];++col) for (int row=y[j];row<y[j+1];++row)
            assert(((wire[295-col][row/8] & (128U>>(row%8))) == 0) == black);
    }
}

/* Sample the matching HTML glyph cell. Independently enumerate physical
 * glyph starts to catch spacing, clipping, and any last-digit special case. */
static bool time_ink(int x, int y)
{
    static const int start[] = {165,192,219,232,259};
    static const int source[] = {224,260,296,314,350};
    if (y < 26 || y >= 61) return false;
    for (int k=0; k<5; ++k) {
        int dx = x-start[k];
        if (dx < 0 || dx >= (k==2 ? 7 : 21)) continue;
        int sx = source[k]+9*(dx/7)+4;
        int sy = 34+9*((y-26)/7)+4;
        return (logical[sy][sx/8] & (128U >> (sx%8))) != 0;
    }
    return false;
}

static void verify(PH_Time t, bool compare_previous)
{
    assert(ph_draw_band(t, 0, PH_HEIGHT, (uint8_t *)&logical, sizeof logical));
    for (int line = 0; line < C1_LINES; line += C1_STRIPE) {
        int rows = C1_LINES-line < C1_STRIPE ? C1_LINES-line : C1_STRIPE;
        size_t n = (size_t)rows*C1_STRIDE;
        assert(c1_pixels(t, PH_FULL, line, rows, (uint8_t *)&wire + line*C1_STRIDE, n) == n);
    }
    /* Inverse mapping by physical pixel center. A tie belongs to the
     * smaller source coordinate for a half-up rounded rectangle edge. */
    for (int i = 0; i < 296; ++i) {
        int sx = ((2*(295-i)+1)*400-1)/(2*296);
        for (int j = 0; j < 152; ++j) {
            int sy = ((2*j+1)*200-1)/(2*152);
            /* Native x=75 is the extra column of the central grains only. */
            static const int grain_rows[] = {33,41,49,56,93,100,108,116};
            bool ink = (logical[sy][sx/8] & (128U >> (sx%8))) != 0;
            if (295-i >= 160 && j < 64) ink = time_ink(295-i,j);
            if (i == 220) {
                for (unsigned k = 0; k < sizeof grain_rows/sizeof *grain_rows; ++k) {
                    if (j >= grain_rows[k] && j < grain_rows[k]+3)
                        ink = (logical[sy][101/8] & (128U >> (101%8))) != 0;
                }
            }
            bool white = (wire[i][j/8] & (128U >> (j%8))) != 0;
            assert(ink != white);
        }
    }
    const int y[] = {26,33,40,47,54,61};
    digit(t.hour/10,  (int[]){165,172,179,186},y);
    digit(t.hour%10,  (int[]){192,199,206,213},y);
    digit(t.minute/10,(int[]){232,239,246,253},y);
    digit(t.minute%10,(int[]){259,266,273,280},y);
    if (ph_ordinal(t) == 349 && ph_days(t.year)==365)
        digit(5,(int[]){253,256,259,262},(int[]){110,113,116,119,122,125});
    C1_Area area;
    assert(c1_area(PH_PARTIAL, &area));
    assert(area.x == 0 && area.end_x == 152 && area.line == 16 && area.end_line == 64);
    size_t total = 0;
    for (int line = 16; line < 64; line += C1_STRIPE) {
        int count = C1_STRIPE;
        uint8_t bytes[C1_BYTES+2];
        memset(bytes, 0x55, sizeof bytes);
        size_t n = c1_pixels(t, PH_PARTIAL, line, count, bytes+1, C1_BYTES);
        assert(n == (size_t)(19*count) && bytes[0] == 0x55 && bytes[n+1] == 0x55);
        for (int j = 0; j < count; ++j) {
            const uint8_t *row = bytes+1+j*19;
            assert(!memcmp(row, wire[line+j], 19));
            if (compare_previous) {
                /* All changed bits belong above the date and 349/365. */
                assert(!memcmp(previous[line+j], row, 3));
                assert(!memcmp(previous[line+j]+8, row+8, 11));
                memcpy(previous[line+j], row, 19);
            }
        }
        total += n;
    }
    assert(total == 912);
    if (compare_previous) assert(!memcmp(previous, wire, sizeof wire));
    memcpy(previous, wire, sizeof wire);
}

int main(void)
{
    for (int i = 0; i < 1440; ++i)
        verify((PH_Time){2026,12,11,i/60,i%60}, i%5 != 0);
    for (int d = 1; d <= 7; ++d) verify((PH_Time){2000,1,d,0,0}, false);
    verify((PH_Time){2028,2,29,23,59}, false);
    verify((PH_Time){2099,12,31,23,59}, false);
    /* Regression from IMG_5999 and IMG_6001, both five-minute boundaries. */
    for (int i = 55; i < 65; ++i)
        verify((PH_Time){2026,12,15,19+i/60,i%60}, i%5 != 0);
    /* IMG_6005/6006. Cover the full refresh and all four partials. */
    for (int i = 45; i < 50; ++i)
        verify((PH_Time){2026,12,15,20,i}, i != 45);
    PH_Time t = {2026,12,11,21,9};
    uint8_t tmp[C1_BYTES];
    assert(!c1_pixels(t,PH_FULL,0,C1_STRIPE+1,tmp,sizeof tmp));
    assert(!c1_pixels(t,PH_FULL,0,C1_STRIPE,tmp,sizeof tmp-1));
    assert(!c1_pixels(t,PH_FULL,0,8,tmp,151));
    assert(!c1_pixels(t,PH_PARTIAL,15,8,tmp,152));
    assert(!c1_pixels(t,PH_PARTIAL,16,8,tmp,151));
    assert(!c1_pixels(t,PH_PARTIAL,57,8,tmp,152));
    assert(!c1_pixels(t,PH_FULL,288,9,tmp,152));
    assert(!c1_pixels(t,PH_NONE,0,1,tmp,152));
    puts("PASS 1464 native frame comparisons, 1164 minute updates, four uniform digits, static date and year, bounds and capacity");
    return 0;
}
