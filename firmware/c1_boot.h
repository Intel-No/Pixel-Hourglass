#ifndef PH_C1_BOOT_H
#define PH_C1_BOOT_H
#include <stdbool.h>
#include <stdint.h>

#include "editor.h"

/* POR is sticky across soft resets. Date/time words can outlive START.
 * Use only the reset control tuple to enter the uncommitted editor. */
static inline bool c1_stopped_clock(bool por, uint32_t cr0, uint32_t cr1,
                                    uint32_t ier, uint32_t psc)
{
    return por && !cr0 && !cr1 && !ier && psc == 0x3fffU;
}

static inline int c1_decimal(uint32_t byte)
{
    unsigned ten = byte >> 4;
    unsigned one = byte & 15U;
    return (ten <= 9U && one <= 9U) ? (int)(ten * 10U + one) : -1;
}

/* UM 10.5.2, 10.5.6-7. CR0=0 selects a 12-hour BCD clock, bit 21 PM.
 * Reuse only a complete, consistent civil timestamp. Never start the RTC. */
static inline void c1_seed_editor(PH_Editor *e, uint32_t date, uint32_t time)
{
    ph_cold_editor(e);
    int hour = c1_decimal((time >> 16) & 31U);
    int second = c1_decimal(time & 255U);
    if ((time >> 22) || hour < 1 || hour > 12 || second < 0 || second > 59) return;
    PH_Time t = {
        2000 + c1_decimal((date >> 16) & 255U),
        c1_decimal((date >> 8) & 255U), c1_decimal(date & 255U),
        (hour == 12 ? 0 : hour) + ((time & (1UL << 21)) ? 12 : 0),
        c1_decimal((time >> 8) & 255U)
    };
    if (ph_valid(t) && (uint32_t)ph_weekday(t) == (date >> 24)) e->draft = t;
}
#endif
