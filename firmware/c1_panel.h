#ifndef PH_C1_PANEL_H
#define PH_C1_PANEL_H
#include "app.h"
#include "c1_pixels.h"

/* Single owner. The lifetime of this object must span every display event. */
typedef struct {
    PH_Power platform;
    PH_Time visible, pending;
    C1_Area area;
    PH_Refresh mode;
    uint32_t due, wait_start;
    int line;
    unsigned stage, config, tx;
    size_t sent, len;
    uint8_t command, bytes[C1_BYTES];
    bool more, active, saw_busy, owned;
    PH_Field requested_field, pending_field, visible_field;
    unsigned failures, failed_stage, reset_attempts;
    uint32_t failed_at;
    enum { C1_NO_RESET, C1_RESET_LOW, C1_AWAIT_READY, C1_RESTART_READY } reset_phase;
} PH_C1Panel;

/* Reopen only a failed screen. No MCU reset or access to RTC/Flash. */
bool ph_c1_screen_ready(PH_C1Panel *p, PH_Scheduler *s, bool requested);

/* No I/O in init. Use ph_c1_wake for all events, outside interrupts.
 * Platform must wake for a requested deadline, including an immediate deadline.
 * The SPI bus is reserved for the display until it has returned to sleep. */
bool ph_c1_init(PH_App *app, PH_C1Panel *panel, PH_Rtc rtc, PH_Power platform,
                uint32_t display_timeout_ms, uint32_t rtc_retry_ms);
PH_State ph_c1_wake(PH_App *app, PH_C1Panel *panel, unsigned events);
#endif
