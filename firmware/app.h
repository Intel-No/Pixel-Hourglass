#ifndef PH_APP_H
#define PH_APP_H
#include "refresh.h"

/* Events from a board adapter, never interpreted as a particular button gesture. */
typedef enum {
    PH_WAKE = 0,              /* startup, panel signal, timeout or unrelated interrupt */
    PH_MINUTE = 1,            /* consumes a one-shot minute alarm */
    PH_TIME_COMMITTED = 2,    /* after a successful date/time edit */
    PH_FORCE_REFRESH = 4  /* an explicit request, not a periodic timer */
} PH_Event;

typedef struct {
    PH_Scheduler display;
    PH_Rtc rtc;
    PH_Power power;
    PH_Panel panel;
    uint32_t rtc_retry_ms;
    bool alarm_armed;
    bool rtc_valid;
} PH_App;

bool ph_app_init(PH_App *app, PH_Rtc rtc, PH_Power power, PH_Panel panel,
                 uint32_t display_timeout_ms, uint32_t rtc_retry_ms);

/* Collect simultaneous PH_Event flags with bitwise OR. Run once per wake outside
 * interrupt context. Sleep via HAL only if safe.
 * PH_RECOVER requires explicit ph_recovery_complete(&app->display, ...).
 * PH_STOPPED requires intervention. Neither enters sleep here. */
PH_State ph_app_wake(PH_App *app, unsigned events);
#endif
