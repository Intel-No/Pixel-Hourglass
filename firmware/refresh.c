#include "refresh.h"

#ifndef PH_NO_DISPLAY
static bool same_hour(PH_Time a, PH_Time b)
{
    return a.year == b.year && a.month == b.month && a.day == b.day && a.hour == b.hour;
}
#endif

PH_Refresh ph_refresh(PH_Time now, const PH_Time *last, bool force, int interval)
{
#ifdef PH_NO_DISPLAY
    /* Verification build: keep the RTC ticking, never drive the panel. */
    (void)now; (void)last; (void)force; (void)interval;
    return PH_NONE;
#else
    if (!ph_valid(now)) return PH_NONE;
    if (force || !last || !ph_valid(*last)) return PH_FULL;
    if (!same_hour(now, *last) || now.minute < last->minute) return PH_FULL;
    if (now.minute == last->minute) return PH_NONE;
    /* Full refresh on every five-minute boundary to keep the panel clean. */
    if (now.minute / PH_FULL_INTERVAL != last->minute / PH_FULL_INTERVAL)
        return PH_FULL;
    if (interval == 1) return PH_PARTIAL;
    /* Align to wall-clock boundaries even after an off-cycle boot or retry.
     * A delayed wake draws the current time once, never a stale boundary. */
    if (interval > 0 && now.minute / interval == last->minute / interval)
        return PH_NONE;
    return PH_FULL;
#endif
}

bool ph_scheduler_init(PH_Scheduler *s, uint32_t timeout_ms)
{
    if (!s) return false;
    *s = (PH_Scheduler){0};
    if (timeout_ms == 0 || timeout_ms > UINT32_MAX / 2) {
        s->state = PH_STOPPED;
        s->last_fault = PH_BAD_CONFIG;
        return false;
    }
    s->timeout_ms = timeout_ms;
    return true;
}

static PH_State fail(PH_Scheduler *s, PH_Fault fault)
{
    s->last_fault = fault;
    s->state = (s->retry_used || fault == PH_UNSUPPORTED || fault == PH_BAD_CONFIG)
               ? PH_STOPPED : PH_RECOVER;
    return s->state;
}

bool ph_recovery_complete(PH_Scheduler *s, bool recovered)
{
    if (!s || s->state != PH_RECOVER) return false;
    if (!recovered) {
        s->last_fault = PH_RECOVERY_FAILED;
        s->state = PH_STOPPED;
        return false;
    }
    s->state = PH_IDLE;
    s->retry_used = true;
    s->force_full = true; /* panel contents are uncertain after a failure */
    return true;
}

static void commit(PH_Scheduler *s)
{
    s->last_success = s->pending;
    s->state = PH_IDLE;
    s->retry_used = false;
}

static PH_State panel_failure(PH_Scheduler *s, PH_PanelResult result)
{
    return fail(s, result == PH_PANEL_UNSUPPORTED ? PH_UNSUPPORTED : PH_IO_ERROR);
}

PH_State ph_step(PH_Scheduler *s, const PH_Panel *panel, PH_Time now,
                 bool time_set, uint32_t ms)
{
    if (!s) return PH_STOPPED;
    if (s->state == PH_STOPPED) return s->state;
    if (!s->timeout_ms || !panel || !panel->start || !panel->status)
        return fail(s, PH_BAD_CONFIG);
    if (time_set && ph_valid(now)) s->force_full = true;
    if (s->state == PH_RECOVER) return s->state;

    if (s->state == PH_IN_FLIGHT || s->state == PH_WAIT_READY) {
        if ((uint32_t)(ms - s->since_ms) >= s->timeout_ms) return fail(s, PH_TIMEOUT);
    }
    if (s->state == PH_IN_FLIGHT) {
        PH_PanelResult result = panel->status(panel->ctx);
        if (result == PH_PANEL_BUSY) return s->state;
        if (result != PH_PANEL_DONE) return panel_failure(s, result);
        commit(s); /* only the submitted snapshot succeeded, even if now has changed */
    }

    /* Preserve an unaccepted job's original deadline across an RTC read failure. */
    if (s->state == PH_WAIT_READY && !ph_valid(now)) return s->state;
    PH_Time last = s->last_success;
    PH_Refresh mode = ph_refresh(now, &last, s->force_full, PH_UPDATE_INTERVAL);
    if (mode == PH_NONE) {
        s->state = PH_IDLE;
        return s->state;
    }
    PH_PanelResult result = panel->start(panel->ctx, now, mode);
    if (result == PH_PANEL_BUSY) {
        if (s->state != PH_WAIT_READY) s->since_ms = ms;
        s->state = PH_WAIT_READY;
        return s->state;
    }
    if (result != PH_PANEL_STARTED && result != PH_PANEL_DONE)
        return panel_failure(s, result);
    s->pending = now;
    s->force_full = false;
    s->since_ms = ms;
    s->state = PH_IN_FLIGHT;
    if (result == PH_PANEL_DONE) commit(s);
    return s->state;
}
