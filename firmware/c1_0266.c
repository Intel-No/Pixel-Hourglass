/* CW32L010 UM Rev 1.2 sections 8.4.2, 10.3.6, 10.5.6 and 10.5.7.
 * This board module is linked only by the Arm build. No GPIO drive, RTC
 * writes, clock configuration or assumptions about switch/BUSY polarity. */
#include "c1_0266.h"
#include "c1_boot.h"
#include "cw32l010_gpio.h"

bool ph_c1_rtc_read(void *ctx, PH_Time *out)
{
    (void)ctx;
    if (!out || !(CW_SYSCTRL->APBEN2 & SYSCTRL_APBEN2_RTC_Msk)) return false;
    const uint32_t flags = RTC_CR0_START_Msk | RTC_CR0_H24_Msk;
    if ((CW_RTC->CR0 & flags) != flags ||
        (CW_RTC->CR1 & (RTC_CR1_WAIT_Msk | RTC_CR1_ACCESS_Msk))) return false;

    /* Bound sampling to one attempt. Bracket the time pair with matching
     * dates so a midnight rollover cannot join two days. The application
     * can schedule another wake on a failed read. */
    uint32_t date = CW_RTC->DATE;
    if (date != CW_RTC->DATE) return false;
    uint32_t time = CW_RTC->TIME;
    if (time != CW_RTC->TIME || date != CW_RTC->DATE ||
        (CW_RTC->CR0 & flags) != flags ||
        (CW_RTC->CR1 & (RTC_CR1_WAIT_Msk | RTC_CR1_ACCESS_Msk))) return false;

    int sec = c1_decimal(time & RTC_TIME_SECOND_Msk);
    if (sec < 0 || sec > 59) return false;
    PH_Time t = {
        2000 + c1_decimal((date & RTC_DATE_YEAR_Msk) >> RTC_DATE_YEAR_Pos),
        c1_decimal((date & RTC_DATE_MONTH_Msk) >> RTC_DATE_MONTH_Pos),
        c1_decimal(date & RTC_DATE_DAY_Msk),
        c1_decimal((time & RTC_TIME_HOUR_Msk) >> RTC_TIME_HOUR_Pos),
        c1_decimal((time & RTC_TIME_MINUTE_Msk) >> RTC_TIME_MINUTE_Pos)
    };
    if (!ph_valid(t)) return false;
    *out = t;
    return true;
}

static bool digital_inputs(const GPIO_TypeDef *port, uint32_t mask)
{
    return !(port->ANALOG & mask) && (port->DIR & mask) == mask;
}

bool ph_c1_epd_busy_level(bool *pa01_high)
{
    if (!pa01_high || !(CW_SYSCTRL->AHBEN & SYSCTRL_AHBEN_GPIOA_Msk) ||
        !digital_inputs(CW_GPIOA, GPIO_PIN_1)) return false;
    *pa01_high = (CW_GPIOA->IDR & GPIO_PIN_1) != 0;
    return true;
}

bool ph_c1_key_levels(bool *pb02_high, bool *pb03_high)
{
    if (!pb02_high || !pb03_high || pb02_high == pb03_high ||
        !(CW_SYSCTRL->AHBEN & SYSCTRL_AHBEN_GPIOB_Msk) ||
        !digital_inputs(CW_GPIOB, GPIO_PIN_2 | GPIO_PIN_3)) return false;
    uint32_t levels = CW_GPIOB->IDR;
    *pb02_high = (levels & GPIO_PIN_2) != 0;
    *pb03_high = (levels & GPIO_PIN_3) != 0;
    return true;
}
