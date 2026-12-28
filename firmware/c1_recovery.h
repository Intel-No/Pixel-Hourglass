#ifndef PH_C1_RECOVERY_H
#define PH_C1_RECOVERY_H
#include "refresh.h"
#include "editor.h"

/* A key held during a failed transaction or its recovery must not
 * become a delayed edit or save when the screen comes back. Only a
 * fresh BACK hold while awaiting recovery may request the reset. */
static inline PH_Key c1_screen_key(PH_Keys *keys, unsigned mask, uint32_t now,
                                    const PH_Scheduler *s, bool resetting)
{
    bool waiting = s->state == PH_RECOVER || s->state == PH_STOPPED;
    bool block = resetting || (waiting ? mask != 2U : s->retry_used);
    if (block && mask) keys->consumed = true;
    PH_Key key = ph_key_event(keys,mask,now);
    if (block || (waiting && key != BACK_LONG)) return KEY_NONE;
    return key;
}

/* A failed attempt waits for the next RTC boundary. -1 means no valid
 * minute event. Never wake the panel just because the CPU woke up. */
static inline bool c1_retry_requested(const PH_Scheduler *s, int minute_now,
                                      bool manual)
{
    if (s->state != PH_RECOVER && s->state != PH_STOPPED) return false;
    if (s->last_fault != PH_IO_ERROR && s->last_fault != PH_TIMEOUT &&
        s->last_fault != PH_RECOVERY_FAILED) return false;
    return manual || (minute_now >= 0 && minute_now < 60 &&
                      minute_now % PH_RECOVERY_INTERVAL == 0);
}
#endif
