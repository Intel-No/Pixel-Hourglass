/* Host-only emulator. Full image arrays never enter the firmware library. */
#include "../firmware/app.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

#ifdef NDEBUG
#error Tests require assertions
#endif

typedef struct {
    PH_Time time;
    uint32_t ms, deadline, submit_ms;
    bool arm_ok, read_ok, timed, emulate;
    int arms, reads, sleeps, full, partial, checks;
    PH_PanelResult start, status;
} Board;

static uint8_t pixels[PH_HEIGHT * PH_ROW_BYTES];
static uint8_t reference[PH_HEIGHT * PH_ROW_BYTES];

static bool arm(void *ctx)
{
    Board *b = ctx;
    ++b->arms;
    return b->arm_ok;
}

static bool read_time(void *ctx, PH_Time *t)
{
    Board *b = ctx;
    assert(b->arms > 0);
    *t = b->time; /* Even plausible stale data must be ignored on failure. */
    ++b->reads;
    return b->read_ok;
}

static uint32_t ticks(void *ctx) { return ((Board *)ctx)->ms; }

static void sleep_event(void *ctx, bool timed, uint32_t end)
{
    Board *b = ctx;
    b->timed = timed;
    b->deadline = end;
    ++b->sleeps;
}

static PH_PanelResult start(void *ctx, PH_Time t, PH_Refresh mode)
{
    Board *b = ctx;
    b->ms += b->submit_ms;
    PH_Window w;
    assert(ph_window(mode, &w));
    if (mode == PH_FULL) ++b->full;
    else ++b->partial;
    if (!b->emulate) return b->start;
    assert(w.x % 8 == 0 && w.width % 8 == 0);
    assert(w.x >= 0 && w.x + w.width <= PH_WIDTH);
    assert(w.y >= 0 && w.y + w.height <= PH_HEIGHT);
    size_t stride = (size_t)w.width / 8;
    assert(stride == (mode == PH_FULL ? 50u : 9u));
    uint8_t strip[PH_ROW_BYTES * 5 + 1];
    for (int y = 0; y < w.height; y += 5) {
        size_t bytes = 5 * stride;
        strip[bytes] = 0x5a;
        assert(ph_draw_update(t, mode, y, 5, strip, bytes));
        assert(strip[bytes] == 0x5a);
        for (int j = 0; j < 5; ++j)
            memcpy(pixels + (w.y+y+j)*PH_ROW_BYTES + w.x/8, strip + (size_t)j*stride, stride);
    }
    assert(ph_draw_band(t, 0, PH_HEIGHT, reference, sizeof reference));
    assert(!memcmp(pixels, reference, sizeof pixels));
    return PH_PANEL_DONE;
}

static PH_PanelResult status(void *ctx)
{
    Board *b = ctx;
    ++b->checks;
    return b->status;
}

static void setup(PH_App *a, Board *b)
{
    *b = (Board){.time={2028,2,28,0,0}, .arm_ok=true, .read_ok=true, .start=PH_PANEL_DONE};
    PH_Rtc rtc = {b,read_time,NULL,arm};
    PH_Power power = {b,ticks,sleep_event};
    PH_Panel panel = {b,start,status};
    assert(ph_app_init(a, rtc, power, panel, 100, 30));
}

static void test_composition(void)
{
    PH_App a;
    Board b;
    setup(&a,&b);
    b.emulate = true;
    memset(pixels, 0xa5, sizeof pixels);
    for (int m=0; m<1440; ++m) {
        assert(ph_app_wake(&a, m ? PH_MINUTE : PH_WAKE) == PH_IDLE);
        assert(ph_app_wake(&a, PH_WAKE) == PH_IDLE);
        assert(!b.timed && b.arms == m+1);
        if (PH_UPDATE_INTERVAL == 1)
            assert(b.full==m/2+1 && b.partial==m-m/2);
        else
            assert(b.full >= m/2+1 && !b.partial);
        assert(ph_next_minute(&b.time));
        b.ms += 60000u;
    }
    assert(b.sleeps == 2880 && b.full >= 720);
    assert(b.partial==(PH_UPDATE_INTERVAL==1 ? 720 : 0));
    assert(ph_app_wake(&a, PH_MINUTE) == PH_IDLE);
    assert(b.full >= 721 && a.display.last_success.day == 29);
    b.time = (PH_Time){2026,12,31,23,59};
    assert(ph_app_wake(&a,PH_TIME_COMMITTED) == PH_IDLE);
    assert(ph_next_minute(&b.time));
    assert(ph_app_wake(&a, PH_MINUTE) == PH_IDLE && b.full >= 723);
    assert(a.display.last_success.year == 2027);
    puts("app passed: 1440 minute wakes, leap midnight, edit, new year");
}

static void test_deadlines(void)
{
    PH_App a;
    Board b;
    setup(&a,&b);
    b.ms = UINT32_MAX - 49u;
    b.start = PH_PANEL_STARTED;
    b.status = PH_PANEL_BUSY;
    assert(ph_app_wake(&a,PH_WAKE) == PH_IN_FLIGHT);
    assert(b.timed && b.deadline == 50);
    b.ms += 10;
    b.read_ok = false;
    assert(ph_app_wake(&a,PH_FORCE_REFRESH) == PH_IN_FLIGHT);
    assert(b.deadline == b.ms+30 && !a.rtc_valid && a.display.force_full);
    b.ms = 30;
    assert(ph_app_wake(&a,PH_WAKE) == PH_IN_FLIGHT && b.deadline == 50);
    b.ms = 50;
    assert(ph_app_wake(&a,PH_WAKE) == PH_RECOVER);
    assert(b.sleeps == 3 && b.checks == 2);
    assert(ph_recovery_complete(&a.display,true));
    b.read_ok = true;
    b.start = PH_PANEL_DONE;
    assert(ph_app_wake(&a,PH_WAKE) == PH_IDLE && b.full == 2 && !b.timed);
    b.arm_ok = false;
    b.time.minute = 1;
    assert(ph_app_wake(&a,PH_MINUTE) == PH_IDLE && b.timed && b.deadline == 80);
    assert(b.partial==(PH_UPDATE_INTERVAL==1) && !a.alarm_armed);
    b.arm_ok = true;
    b.ms = 80;
    assert(ph_app_wake(&a,PH_WAKE)==PH_IDLE && !b.timed && b.partial==(PH_UPDATE_INTERVAL==1));
    b.read_ok = false;
    assert(ph_app_wake(&a,PH_TIME_COMMITTED) == PH_IDLE && b.timed && b.full == 2);
    b.read_ok = true;
    assert(ph_app_wake(&a,PH_WAKE) == PH_IDLE && b.full == 3);
    assert(ph_app_wake(&a,PH_FORCE_REFRESH) == PH_IDLE && b.full == 4);
    b.time.minute = 2;
    int arms = b.arms;
    assert(ph_app_wake(&a,PH_MINUTE|PH_FORCE_REFRESH|PH_TIME_COMMITTED) == PH_IDLE);
    assert(b.full==5 && b.arms==arms+1 && b.partial==(PH_UPDATE_INTERVAL==1));
    assert(ph_app_wake(&a,PH_WAKE) == PH_IDLE && b.full == 5);
    assert(ph_app_wake(&a,8u) == PH_STOPPED && a.display.last_fault == PH_BAD_CONFIG);

    setup(&a,&b);
    b.submit_ms = 101;
    b.start = PH_PANEL_STARTED;
    assert(ph_app_wake(&a,PH_WAKE) == PH_RECOVER && !b.sleeps && !b.checks);
    assert(!ph_recovery_complete(&a.display,false));
    assert(ph_app_wake(&a,PH_MINUTE) == PH_STOPPED && b.reads == 1);
    puts("app passed: RTC failure, forced refresh, deadline priority, rollover, recovery");
}

static void test_pending_rtc_failure(void)
{
    PH_App a;
    Board b;
    setup(&a,&b);
    b.start = PH_PANEL_BUSY;
    assert(ph_app_wake(&a,PH_WAKE) == PH_WAIT_READY);
    b.ms = 85;
    b.read_ok = false;
    assert(ph_app_wake(&a,PH_WAKE) == PH_WAIT_READY);
    assert(b.deadline == 100 && b.full == 1);
    b.ms = 100;
    assert(ph_app_wake(&a,PH_WAKE) == PH_RECOVER && b.sleeps == 2);
    puts("app passed: bad RTC cannot erase an outstanding BUSY deadline");
}

static void test_guards(void)
{
    uint8_t data[9] = {0x55};
    PH_Time t = {2026,12,11,21,9};
    PH_Window w;
    assert(!ph_window(PH_NONE,&w) && !ph_window(PH_FULL,NULL));
    assert(!ph_draw_update(t,PH_PARTIAL,44,2,data,sizeof data));
    assert(!ph_draw_update(t,PH_PARTIAL,0,INT_MAX,data,sizeof data));
    assert(!ph_draw_update(t,PH_PARTIAL,0,1,data,8));
    assert(!ph_draw_update(t,PH_NONE,0,1,data,9) && data[0] == 0x55);
    assert(ph_draw_update(t,PH_PARTIAL,44,1,data,9));
    PH_App a = {0};
    assert(ph_app_wake(&a,PH_WAKE) == PH_STOPPED);
    Board b;
    setup(&a,&b);
    assert(!ph_app_init(&a,a.rtc,a.power,a.panel,100,0));
    assert(ph_app_wake(&a,PH_WAKE) == PH_STOPPED);
    setup(&a,&b);
    assert(!ph_app_init(&a,(PH_Rtc){0},a.power,a.panel,100,20));
    assert(b.sleeps == 0 && b.reads == 0);
}

int main(void)
{
    test_guards();
    test_composition();
    test_deadlines();
    test_pending_rtc_failure();
    return 0;
}
