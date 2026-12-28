#ifndef PH_C1_0266_H
#define PH_C1_0266_H
#include "core.h"

/* MindReset C1-0266 Rev A1.4, CW32L010F8U6. These routines perform
 * no initialization. Clock gating and pin direction belong to board startup.
 * Outputs are unchanged on failure. */
bool ph_c1_rtc_read(void *ctx, PH_Time *out);  /* PH_Rtc.read */
bool ph_c1_epd_busy_level(bool *pa01_high);
bool ph_c1_key_levels(bool *pb02_high, bool *pb03_high);
#endif
