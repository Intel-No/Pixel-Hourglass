#include "../firmware/core.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

#ifdef NDEBUG
#error Tests need assertions enabled
#endif

static void check_time(PH_Time t, int y, int mo, int d, int h, int mi)
{
    assert(t.year == y && t.month == mo && t.day == d && t.hour == h && t.minute == mi);
}

static void test_calendar(void)
{
    PH_Time example = {2026,12,11,21,9};
    assert(ph_ordinal(example) == 345 && ph_weekday(example) == 5);
    assert(ph_ordinal((PH_Time){2028,2,29,0,0}) == 60);
    assert(ph_days(1900) == 365 && ph_days(2000) == 366 && ph_days(2100) == 365);
    assert(ph_days(2400) == 366);
    const PH_Time bad[] = {
        {1999,12,31,23,59}, {2100,1,1,0,0}, {2026,0,1,0,0}, {2026,13,1,0,0},
        {2026,2,29,0,0}, {2028,2,30,0,0}, {2026,4,31,0,0}, {2026,1,0,0,0},
        {2026,1,1,-1,0}, {2026,1,1,24,0}, {2026,1,1,0,-1}, {2026,1,1,0,60},
        {2000,INT_MIN,1,1,1}, {2099,INT_MAX,1,1,1}
    };
    for (size_t i = 0; i < sizeof bad / sizeof *bad; ++i) {
        PH_Time t = bad[i];
        assert(!ph_valid(t) && ph_ordinal(t) == -1 && ph_weekday(t) == -1);
        assert(!ph_next_minute(&t));
        assert(ph_refresh(t, NULL, true, 5) == PH_NONE);
    }
    assert(!ph_next_minute(NULL));

    /* Enumerate independently of ph_next_minute, advancing the weekday by one per day. */
    int count = 0;
    PH_Time cursor = {2000,1,1,0,0};
    for (int y = 2000; y <= 2099; ++y) {
        int ordinal = 0;
        for (int m = 1; m <= 12; ++m) {
            int days = m == 2 ? 28 + (y % 4 == 0) :
                       (m == 4 || m == 6 || m == 9 || m == 11 ? 30 : 31);
            for (int d = 1; d <= days; ++d) {
                check_time(cursor, y,m,d,0,0);
                ++ordinal;
                assert(ph_valid(cursor) && ph_ordinal(cursor) == ordinal);
                assert(ph_weekday(cursor) == (count + 6) % 7);
                ++count;
                cursor.hour = 23;
                cursor.minute = 59;
                bool advanced = ph_next_minute(&cursor);
                assert(advanced == (count != 36525));
            }
            assert(!ph_valid((PH_Time){y,m,days+1,0,0}));
        }
        assert(ordinal == ph_days(y));
    }
    assert(count == 36525);
    check_time(cursor, 2099,12,31,23,59);
    puts("calendar passed: 36525 dates and midnight boundaries, invalid inputs, range limits");
}

typedef struct {
    int upper, lower, time_left, time_right, date_left, date_right;
    bool occupied[200][200];
    uint8_t frame[PH_HEIGHT][PH_ROW_BYTES];
} Canvas;

static void paint(int x, int y, int w, int h, void *ctx)
{
    Canvas *c = ctx;
    assert(x >= 0 && y >= 0 && w > 0 && h > 0 && x+w <= 400 && y+h <= 200);
    if (x < 200) {
        assert(x+w <= 200);
        if (w == 4 && h == 4) {
            assert(!c->occupied[y][x]);
            c->occupied[y][x] = true;
            if (y < 100) ++c->upper;
            else ++c->lower;
        }
    } else if (y < 100) {
        if (x < c->time_left) c->time_left = x;
        if (x+w > c->time_right) c->time_right = x+w;
    } else if (y < 140) {
        if (x < c->date_left) c->date_left = x;
        if (x+w > c->date_right) c->date_right = x+w;
    }
    for (int j = y; j < y+h; ++j)
        for (int i = x; i < x+w; ++i)
            c->frame[j][i/8] |= (uint8_t)(128u >> (i % 8));
}

static void test_drawing(void)
{
    static Canvas c;
    PH_Time t = {2026,12,11,21,9};
    assert(!ph_draw(t, NULL, NULL));
    assert(!ph_draw((PH_Time){0}, paint, NULL));
    uint8_t strip[7 * PH_ROW_BYTES + 1];
    memset(strip, 0x55, sizeof strip);
    assert(!ph_draw_band(t, -1, 1, strip, sizeof strip));
    assert(!ph_draw_band(t, 199, 2, strip, sizeof strip));
    assert(!ph_draw_band(t, 0, 0, strip, sizeof strip));
    assert(!ph_draw_band(t, 0, INT_MAX, strip, sizeof strip));
    assert(!ph_draw_band(t, 0, 1, strip, PH_ROW_BYTES - 1));
    assert(!ph_draw_band(t, 0, 1, NULL, sizeof strip));
    assert(!ph_draw_band((PH_Time){0}, 0, 1, strip, sizeof strip));
    assert(strip[0] == 0x55);

    int max_width = 0;
    for (t.day = 11; t.day <= 17; ++t.day) {
        for (t.hour = 0; t.hour < 24; ++t.hour) {
            memset(&c, 0, sizeof c);
            c.time_left = c.date_left = 400;
            assert(ph_draw(t, paint, &c));
            assert(c.upper == 24 - t.hour && c.lower == t.hour);
            assert(c.time_right - c.time_left == 153);
            assert(c.date_left >= c.time_left && c.date_right <= c.time_right);
            int width = c.date_right - c.date_left;
            assert(width > 0);
            if (width > max_width) max_width = width;
            int step = t.day == 11 ? 1 : 7;
            for (int y = 0; y < PH_HEIGHT; y += step) {
                int rows = y + step <= PH_HEIGHT ? step : PH_HEIGHT - y;
                size_t length = (size_t)rows * PH_ROW_BYTES;
                strip[length] = 0x55;
                assert(ph_draw_band(t, y, rows, strip, length));
                assert(strip[length] == 0x55);
                assert(memcmp(strip, &c.frame[y], length) == 0);
            }
        }
    }
    assert(max_width == 144);
    puts("drawing passed: 168 frames, grains, 144 <= 153 date width, 1/7-row bands");
}

int main(void)
{
    test_calendar();
    test_drawing();
    PH_Time t = {2026,12,11,21,9}, u = t;
    assert(ph_refresh(t,NULL,false,5) == PH_FULL);
    assert(ph_refresh(t,&t,false,5) == PH_NONE);
    assert(ph_refresh(t,&t,true,5) == PH_FULL);
    u.minute = 10;
    assert(ph_refresh(u,&t,false,5) == PH_FULL);
    u.minute = 11;
    assert(ph_refresh(u,&t,false,5) == PH_FULL); /* delayed past :10 */
    t = u;
    u.minute = 14;
    assert(ph_refresh(u,&t,false,5) == PH_FULL); /* crossed a 2-minute boundary */
    assert(ph_refresh(u,&t,true,5) == PH_FULL);
    assert(ph_refresh(t,&u,false,5) == PH_FULL); /* rewind */
    assert(ph_refresh(u,&t,false,0) == PH_FULL);
    puts("core tests passed");
    return 0;
}
