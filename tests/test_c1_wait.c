#include <assert.h>
#include <stdio.h>
#include "../firmware/c1_panel.h"

static unsigned tick_ms, elapsed_ms, minute, edge, SCR_VALUE, periods, wakes, bench;
static PH_App app;
static PH_Editor editor;
static PH_C1Panel panel;
static PH_Key queued;
static PH_Keys keys;
static bool masked;

static void tick_period(uint32_t ms)
{
    assert(masked && ((ms == 4000 && tick_ms == 1) || (ms == 1 && tick_ms == 4000)));
    ++periods;
    tick_ms = ms;
}
static void bench_wait(void *ctx, bool timed, uint32_t due)
{
    assert(!ctx && !timed && !due && !masked);
    ++bench;
}
static void __disable_irq(void) { assert(!masked); masked = true; }
static void __enable_irq(void) { assert(masked); masked = false; }
static void __ISB(void) { assert(!masked); }
static void __DSB(void) { assert(masked); }
static void __WFI(void)
{
    assert(masked && wakes < 20);
    ++wakes;
    elapsed_ms += tick_ms;
    if (tick_ms == 4000 && wakes == 3) minute = PH_MINUTE;
}

#define C1_WAIT_HOST
#include "../firmware/c1_wait_trial.c"

int main(void)
{
    tick_ms = 1;
    app.rtc_valid = app.alarm_armed = true;
    c1_trial_wait(NULL,false,0);
    assert(minute && periods == 2 && wakes == 3 && tick_ms == 1 && !masked);
    c1_trial_wait(NULL,false,0);
    minute = 0;
    edge = 1;
    c1_trial_wait(NULL,true,elapsed_ms+10);
    edge = 0;
    assert(wakes == 3 && periods == 2 && !masked);
    elapsed_ms = UINT32_MAX-1;
    panel.active = true;
    c1_trial_wait(NULL,true,2);
    c1_trial_wait(NULL,true,1);
    assert(wakes == 7 && elapsed_ms == 2 && !masked && periods == 2);
    panel.active = false;
    SCR_VALUE = 4;
    c1_trial_wait(NULL,false,0);
    SCR_VALUE = 0;
    keys.raw = 1;
    c1_trial_wait(NULL,false,0);
    keys.raw = 0;
    editor.field = PH_YEAR;
    c1_trial_wait(NULL,false,0);
    editor.field = PH_CLOCK;
    queued = BACK_LONG;
    c1_trial_wait(NULL,false,0);
    queued = KEY_NONE;
    app.alarm_armed = false;
    c1_trial_wait(NULL,false,0);
    assert(bench == 5 && wakes == 7 && !masked);
    puts("C1 temporary Sleep callback: idle, deadline, wrap, pending work and fallback OK");
    return 0;
}
