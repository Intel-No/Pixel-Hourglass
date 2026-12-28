#ifndef PH_HAL_H
#define PH_HAL_H
#include "core.h"

/* Platform contracts only. No device selection, GPIO, transport or power assumptions. */
typedef enum {
    PH_PANEL_BUSY,       /* start: not accepted; status: still running */
    PH_PANEL_STARTED,    /* start only: accepted, completion pending */
    PH_PANEL_DONE,       /* controller reported completion, optical result unverified */
    PH_PANEL_ERROR,
    PH_PANEL_UNSUPPORTED /* e.g. no partial refresh */
} PH_PanelResult;

typedef struct {
    void *ctx;
    /* Nonblocking. Retain the submitted time by value. Never silently downgrade a mode. */
    PH_PanelResult (*start)(void *ctx, PH_Time frame, PH_Refresh mode);
    PH_PanelResult (*status)(void *ctx);
} PH_Panel;

typedef struct {
    void *ctx;
    bool (*read)(void *ctx, PH_Time *time);
    bool (*set)(void *ctx, PH_Time time);
    /* One-shot. Keep any already pending minute interrupt latched. */
    bool (*arm_next_minute)(void *ctx);
} PH_Rtc;

typedef struct {
    void *ctx;
    /* Logical pressed states after board-specific polarity and debounce. */
    bool (*read)(void *ctx, bool *set_pressed, bool *back_pressed);
} PH_Buttons;

typedef struct {
    void *ctx;
    uint32_t (*monotonic_ms)(void *ctx); /* must advance through sleep */
    /* Wake on RTC, buttons, panel event or the optional absolute monotonic deadline.
     * Atomically check pending events and deadline before sleep, including rollover.
     * If work is pending or time expired, return immediately and dispatch the event. */
    void (*sleep_until_event)(void *ctx, bool has_deadline, uint32_t deadline_ms);
} PH_Power;
#endif
