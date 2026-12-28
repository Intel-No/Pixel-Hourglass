#ifndef PH_REFRESH_H
#define PH_REFRESH_H
#include "hal.h"

/* The display fault retry cadence is independent of normal minute updates. */
enum { PH_RECOVERY_INTERVAL = 5,
       /* Even while minutes update every minute, do a full refresh every
        * two minutes so the e-paper does not bloom or smear. */
       PH_FULL_INTERVAL = 2,
#ifdef PH_C1_MINUTE
       PH_UPDATE_INTERVAL = 1
#else
       PH_UPDATE_INTERVAL = 5
#endif
};
typedef enum {
    PH_IDLE,          /* wait for RTC / user event */
    PH_WAIT_READY,    /* no job accepted, wait for ready event or timeout */
    PH_IN_FLIGHT,     /* wait for completion event or timeout */
    PH_RECOVER,       /* require driver confirmation before retry */
    PH_STOPPED        /* intervention needed */
} PH_State;

typedef enum {
    PH_NO_FAULT, PH_TIMEOUT, PH_IO_ERROR, PH_UNSUPPORTED, PH_RECOVERY_FAILED, PH_BAD_CONFIG
} PH_Fault;

typedef struct {
    PH_Time last_success; /* invalid until the first successful update */
    PH_Time pending;
    PH_State state;
    PH_Fault last_fault;
    uint32_t since_ms, timeout_ms;
    bool force_full, retry_used;
} PH_Scheduler;

/* timeout_ms must be nonzero and less than half the monotonic timer range. */
bool ph_scheduler_init(PH_Scheduler *s, uint32_t timeout_ms);
/* Call once per wake event. time_set is a one-shot event after a valid RTC edit.
 * For both wait states arm the timeout at since_ms + timeout_ms (modulo 2^32).
 * The driver must keep the same panel/context for the lifetime of an operation. */
PH_State ph_step(PH_Scheduler *s, const PH_Panel *panel, PH_Time now,
                 bool time_set, uint32_t ms);
/* Only acknowledge success after the panel is idle and stale events are drained.
 * One display retry is allowed per failure sequence, on a subsequent event. */
bool ph_recovery_complete(PH_Scheduler *s, bool recovered);
#endif
