#include "app.h"

bool ph_app_init(PH_App *app, PH_Rtc rtc, PH_Power power, PH_Panel panel,
                 uint32_t display_timeout_ms, uint32_t rtc_retry_ms)
{
    if (!app) return false;
    *app = (PH_App){0};
    if (!ph_scheduler_init(&app->display, display_timeout_ms) ||
        !rtc.read || !rtc.arm_next_minute ||
        !power.monotonic_ms || !power.sleep_until_event ||
        !panel.start || !panel.status ||
        !rtc_retry_ms || rtc_retry_ms > UINT32_MAX / 2) {
        app->display.state = PH_STOPPED;
        app->display.last_fault = PH_BAD_CONFIG;
        return false;
    }
    app->rtc = rtc;
    app->power = power;
    app->panel = panel;
    app->rtc_retry_ms = rtc_retry_ms;
    return true;
}

PH_State ph_app_wake(PH_App *app, unsigned events)
{
    if (!app) return PH_STOPPED;
    PH_Scheduler *s = &app->display;
    if (s->state == PH_STOPPED) return PH_STOPPED;
    const unsigned allowed = PH_MINUTE | PH_TIME_COMMITTED | PH_FORCE_REFRESH;
    if (!s->timeout_ms || (events & ~allowed)) {
        s->state = PH_STOPPED;
        s->last_fault = PH_BAD_CONFIG;
        return PH_STOPPED;
    }
    if (events & (PH_TIME_COMMITTED | PH_FORCE_REFRESH))
        s->force_full = true; /* retain even if this RTC read fails */
    if (events & (PH_MINUTE | PH_TIME_COMMITTED))
        app->alarm_armed = false;
    if (s->state == PH_RECOVER) return PH_RECOVER;

    /* Arm before reading the snapshot so a boundary during rendering stays pending. */
    if (!app->alarm_armed)
        app->alarm_armed = app->rtc.arm_next_minute(app->rtc.ctx);
    PH_Time now = {0};
    app->rtc_valid = app->rtc.read(app->rtc.ctx, &now) && ph_valid(now);
    if (!app->rtc_valid) now = (PH_Time){0};
    PH_Power *p = &app->power;
    uint32_t started = p->monotonic_ms(p->ctx);
    PH_State state = ph_step(s, &app->panel, now, false, started);
    if (state == PH_RECOVER || state == PH_STOPPED) return state;

    /* Compare relative intervals. Both may span the uint32_t wrap. */
    uint32_t end = p->monotonic_ms(p->ctx);
    bool timed = !app->alarm_armed || !app->rtc_valid;
    uint32_t delay = timed ? app->rtc_retry_ms : 0;
    if (state == PH_IN_FLIGHT || state == PH_WAIT_READY) {
        uint32_t elapsed = end - s->since_ms;
        if (elapsed >= s->timeout_ms)
            return ph_step(s, &app->panel, now, false, end); /* timeout, no panel I/O */
        uint32_t remaining = s->timeout_ms - elapsed;
        if (!timed || remaining < delay) delay = remaining;
        timed = true;
    }
    p->sleep_until_event(p->ctx, timed, timed ? end + delay : 0);
    return state;
}
