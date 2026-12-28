#include "../firmware/refresh.h"
#include "../firmware/c1_recovery.h"
#include <assert.h>
#include <stdio.h>

#ifdef NDEBUG
#error Tests need assertions enabled
#endif

typedef struct {
    PH_PanelResult start_result, status_result;
    int calls, checks;
    PH_Refresh mode;
    PH_Time submitted;
} Fake;

static PH_PanelResult start(void *ctx, PH_Time t, PH_Refresh mode)
{
    Fake *f = ctx;
    ++f->calls;
    f->mode = mode;
    f->submitted = t;
    return f->start_result;
}

static PH_PanelResult status(void *ctx)
{
    Fake *f = ctx;
    ++f->checks;
    return f->status_result;
}

static void test_day(void)
{
    Fake f = {.start_result = PH_PANEL_DONE};
    PH_Panel p = {&f, start, status};
    PH_Scheduler s;
    assert(ph_scheduler_init(&s, 100));
    PH_Time t = {2026,12,31,0,0};
    for (int m = 0; m < 1440; ++m) {
        assert(t.hour == m/60 && t.minute == m%60 && ph_ordinal(t) == 365);
        uint32_t ms = (uint32_t)m * 60000u;
        bool boundary = (m % PH_FULL_INTERVAL == 0);
        int count = (PH_UPDATE_INTERVAL == 1) ? m + 1 : (m / PH_FULL_INTERVAL + 1);
        assert(ph_step(&s,&p,t,false,ms) == PH_IDLE);
        if (PH_UPDATE_INTERVAL == 1)
            assert(f.mode == (boundary ? PH_FULL : PH_PARTIAL));
        else if (boundary)
            assert(f.mode == PH_FULL);
        if (PH_UPDATE_INTERVAL == 1)
            assert(f.calls == count);
        if (PH_UPDATE_INTERVAL == 1 || boundary)
            assert(f.submitted.hour == m/60 && f.submitted.minute == m%60);
        assert(ph_step(&s,&p,t,false,ms+100)==PH_IDLE &&
               (PH_UPDATE_INTERVAL != 1 || f.calls==count));
        assert(ph_next_minute(&t));
    }
    const int frames = (PH_UPDATE_INTERVAL==1) ? 1440 : 1440/PH_FULL_INTERVAL;
    if (PH_UPDATE_INTERVAL == 1) assert(f.calls==frames && f.checks==0);
    assert(ph_step(&s,&p,t,false,86400000u) == PH_IDLE);
    assert(f.mode==PH_FULL && (PH_UPDATE_INTERVAL != 1 || f.calls==frames+1));
    assert(f.submitted.year == 2027 && ph_ordinal(f.submitted) == 1);
    assert(f.submitted.hour == 0 && f.submitted.minute == 0);
    assert(ph_step(&s,&p,t,false,86400001u)==PH_IDLE &&
           (PH_UPDATE_INTERVAL != 1 || f.calls==frames+1));
    puts(PH_UPDATE_INTERVAL==1 ? "schedule passed: 720 full (every 2 min), 720 partial, midnight merged"
                               : "schedule passed: 1440 minutes, 720 full, 720 skipped, midnight merged");
}

static void test_async(void)
{
    Fake f = {.start_result = PH_PANEL_STARTED, .status_result = PH_PANEL_BUSY};
    PH_Panel p = {&f, start, status};
    PH_Scheduler s;
    assert(ph_scheduler_init(&s, 100));
    PH_Time a = {2026,12,11,21,9};
    assert(ph_step(&s,&p,a,false,10) == PH_IN_FLIGHT && f.mode == PH_FULL);
    assert(!ph_valid(s.last_success));
    assert(ph_step(&s,&p,a,false,11) == PH_IN_FLIGHT && f.calls == 1);
    PH_Time b = {2028,2,29,6,1};
    assert(ph_step(&s,&p,b,true,12) == PH_IN_FLIGHT && f.calls == 1);
    f.status_result = PH_PANEL_DONE;
    assert(ph_step(&s,&p,b,false,13) == PH_IN_FLIGHT);
    assert(s.last_success.year == 2026 && s.last_success.minute == 9);
    assert(f.calls == 2 && f.mode == PH_FULL && ph_ordinal(f.submitted) == 60);
    assert(ph_step(&s,&p,b,false,14) == PH_IDLE && f.calls == 2);
    assert(s.last_success.year == 2028 && s.last_success.minute == 1);
    PH_Time invalid = {0};
    assert(ph_step(&s,&p,invalid,true,15) == PH_IDLE && f.calls == 2);
    b.minute = 2;
#ifdef PH_C1_MINUTE
    assert(ph_step(&s,&p,b,false,15)==PH_IN_FLIGHT && f.mode==PH_FULL && f.calls==3);
    assert(ph_step(&s,&p,b,false,16)==PH_IDLE && s.last_success.minute==2);
#else
    assert(ph_step(&s,&p,b,false,15) == PH_IN_FLIGHT && f.mode == PH_FULL && f.calls == 3);
#endif
    b.minute = 5;
    assert(ph_step(&s,&p,b,false,16) == PH_IN_FLIGHT);
    assert(f.mode == PH_FULL); /* five-minute boundary */
    assert(ph_step(&s,&p,invalid,false,17) == PH_IDLE && s.last_success.minute == 5);

    f.start_result = PH_PANEL_BUSY;
    b.minute = 10;
    assert(ph_step(&s,&p,b,false,18) == PH_WAIT_READY);
    assert(s.last_success.minute == 5);
    b.minute = 11;
    assert(ph_step(&s,&p,b,false,19) == PH_WAIT_READY && s.since_ms == 18);
    b.minute = 12;
    f.start_result = PH_PANEL_DONE;
    assert(ph_step(&s,&p,b,false,20) == PH_IDLE);
    /* 12 is a five-minute boundary relative to the last success at :05. */
    assert(f.mode == PH_FULL && s.last_success.minute == 12);
    b.minute = 13;
    assert(ph_step(&s,&p,b,true,21) == PH_IDLE && f.mode == PH_FULL);
    assert(ph_step(&s,&p,b,false,22) == PH_IDLE &&
           (PH_UPDATE_INTERVAL != 1 || f.calls == 8));
    b.minute = 1;
    assert(ph_step(&s,&p,b,false,23) == PH_IDLE && f.mode == PH_FULL);
    puts("async passed: commit snapshot, time edit, invalid RTC, delayed wake and rewind");
}

static void test_faults(void)
{
    Fake f = {.start_result = PH_PANEL_BUSY, .status_result = PH_PANEL_BUSY};
    PH_Panel p = {&f, start, status};
    PH_Scheduler s;
    PH_Time t = {2026,12,11,21,9};
    assert(!ph_scheduler_init(NULL,10));
    assert(!ph_scheduler_init(&s,0) && s.last_fault == PH_BAD_CONFIG);
    assert(!ph_scheduler_init(&s,UINT32_MAX));
    assert(ph_scheduler_init(&s,10));
    assert(ph_step(&s,NULL,t,false,0) == PH_STOPPED);
    assert(ph_scheduler_init(&s,10));
    assert(!ph_recovery_complete(&s,true));
    assert(ph_step(&s,&p,t,false,UINT32_MAX-4) == PH_WAIT_READY);
    assert(ph_step(&s,&p,t,false,4) == PH_WAIT_READY);
    assert(ph_step(&s,&p,t,false,5) == PH_RECOVER && f.calls == 2);
    assert(s.last_fault == PH_TIMEOUT && !ph_valid(s.last_success));
    assert(ph_step(&s,&p,t,false,6) == PH_RECOVER && f.calls == 2);
    assert(ph_recovery_complete(&s,true));
    f.start_result = PH_PANEL_STARTED;
    assert(ph_step(&s,&p,t,false,7) == PH_IN_FLIGHT && f.calls == 3);
    assert(ph_step(&s,&p,t,false,16) == PH_IN_FLIGHT && f.checks == 1);
    assert(ph_step(&s,&p,t,false,17) == PH_STOPPED && s.last_fault == PH_TIMEOUT);
    f.status_result = PH_PANEL_DONE;
    assert(ph_step(&s,&p,t,false,18) == PH_STOPPED && f.checks == 1);
    assert(!ph_valid(s.last_success) && !ph_recovery_complete(&s,true));

    assert(ph_scheduler_init(&s,10));
    f.start_result = PH_PANEL_DONE;
    assert(ph_step(&s,&p,t,false,20) == PH_IDLE);
    t.minute = 10;
    f.start_result = PH_PANEL_STARTED;
    f.status_result = PH_PANEL_ERROR;
    assert(ph_step(&s,&p,t,false,21) == PH_IN_FLIGHT);
    assert(ph_step(&s,&p,t,false,22) == PH_RECOVER && s.last_success.minute == 9);
    assert(s.last_fault == PH_IO_ERROR && ph_recovery_complete(&s,true));
    t.minute = 11;
    f.start_result = PH_PANEL_DONE;
    assert(ph_step(&s,&p,t,false,23) == PH_IDLE && f.mode == PH_FULL);
    assert(s.last_success.minute == 11 && !s.retry_used && s.last_fault == PH_IO_ERROR);
    t.minute = 14;
    assert(ph_step(&s,&p,t,false,23) == PH_IDLE);
    assert(s.last_success.minute==14);
    t.minute = 15;
    f.start_result = PH_PANEL_UNSUPPORTED;
    assert(ph_step(&s,&p,t,false,24) == PH_STOPPED);
    assert(f.mode == (PH_UPDATE_INTERVAL==1 ? PH_PARTIAL : PH_FULL));
    assert(s.last_success.minute==14 && s.last_fault==PH_UNSUPPORTED);
    int calls = f.calls;
    assert(ph_step(&s,&p,t,true,25) == PH_STOPPED && f.calls == calls);
    assert(ph_scheduler_init(&s,10));
    f.start_result = PH_PANEL_ERROR;
    assert(ph_step(&s,&p,t,false,26) == PH_RECOVER);
    assert(!ph_recovery_complete(&s,false) && s.last_fault == PH_RECOVERY_FAILED);
    assert(s.state == PH_STOPPED);
    puts("faults passed: BUSY, wraparound, timeout, bounded retry, unsupported mode, halt");
}

static void test_recovery_keys(void)
{
    PH_Keys k={0};
    PH_Scheduler s={.state=PH_STOPPED,.retry_used=true,.last_fault=PH_IO_ERROR};
    assert(c1_screen_key(&k,2,0,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,2,1000,&s,false)==BACK_LONG);
    assert(c1_screen_key(&k,0,1050,&s,true)==KEY_NONE);
    assert(c1_screen_key(&k,0,1100,&s,true)==KEY_NONE);
    s.state=PH_IN_FLIGHT;
    /* SET during the full retry, still down after completion. */
    assert(c1_screen_key(&k,1,1200,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,1,2300,&s,false)==KEY_NONE);
    s.state=PH_IDLE;
    s.retry_used=false;
    assert(c1_screen_key(&k,1,2400,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,0,2500,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,0,2550,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,1,2600,&s,false)==KEY_NONE);
    assert(c1_screen_key(&k,1,3600,&s,false)==SET_LONG);
}

int main(void)
{
    test_recovery_keys();
    PH_Scheduler stopped = {.state=PH_RECOVER, .last_fault=PH_IO_ERROR};
    for (int m = 0; m < 60; ++m)
        assert(c1_retry_requested(&stopped,m,false) == (m % 5 == 0));
    assert(!c1_retry_requested(&stopped,-1,false));
    assert(c1_retry_requested(&stopped,-1,true));
    stopped.retry_used = true;
    stopped.state = PH_STOPPED;
    assert(!c1_retry_requested(&stopped,6,false));
    assert(c1_retry_requested(&stopped,10,false));
    assert(c1_retry_requested(&stopped,12,true));
    stopped.last_fault = PH_RECOVERY_FAILED;
    assert(!c1_retry_requested(&stopped,59,false));
    assert(c1_retry_requested(&stopped,0,false));
    assert(c1_retry_requested(&stopped,-1,true));
    stopped.last_fault = PH_TIMEOUT;
    assert(c1_retry_requested(&stopped,55,false));
    stopped.last_fault = PH_BAD_CONFIG;
    assert(!c1_retry_requested(&stopped,0,true));
    stopped.last_fault = PH_UNSUPPORTED;
    assert(!c1_retry_requested(&stopped,15,false));
    test_day();
    test_async();
    test_faults();
    return 0;
}
