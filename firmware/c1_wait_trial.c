/* Volatile PH_Power callback for the 24ec12e3 build only. No reset vector.
 * CW32L010 UM 3.3, 23.8 and SDK pwr_sleep_gpio_wakeup. Normal Sleep
 * retains SysTick. Never set SLEEPDEEP, modify clocks or change IRQ sources.
 * Install between minute events then disconnect before the next wake. */
#include "c1_panel.h"

#ifndef C1_WAIT_HOST
#include "cw32l010.h"
#define AT(type, addr) (*(volatile type *)(uintptr_t)(addr))
#define tick_ms    AT(uint32_t, 0x2000000c)
#define elapsed_ms AT(uint32_t, 0x20000010)
#define minute     AT(unsigned, 0x20000014)
#define editor     AT(PH_Editor, 0x20000018)
#define edge       AT(unsigned, 0x20000030)
#define queued     AT(PH_Key, 0x20000034)
#define keys       AT(PH_Keys, 0x20000038)
#define app        AT(PH_App, 0x2000004c)
#define panel      AT(PH_C1Panel, 0x200000cc)
#define tick_period ((void (*)(uint32_t))(uintptr_t)0x17d)
#define bench_wait ((void (*)(void *, bool, uint32_t))(uintptr_t)0x1fd)
#define SCR_VALUE (SCB->SCR)
_Static_assert(offsetof(PH_C1Panel, platform.sleep_until_event)==8 &&
               offsetof(PH_C1Panel, active)==258 && sizeof(PH_C1Panel)==284 &&
               offsetof(PH_App, alarm_armed)==100 && offsetof(PH_App, rtc_valid)==101 &&
               offsetof(PH_Editor, field)==20 && offsetof(PH_Editor, cold)==21 &&
               sizeof(PH_Key)==1 && offsetof(PH_Keys, consumed)==16, "24ec12e3 ABI");
#endif

void c1_trial_wait(void *ctx, bool timed, uint32_t deadline)
{
    /* Leave button scanning, edits and unarmed clock faults to bench code. */
    if (SCR_VALUE || tick_ms != 1 || !app.alarm_armed || !app.rtc_valid ||
        editor.field != PH_CLOCK || editor.cold || keys.raw || keys.stable ||
        keys.consumed || (!panel.active && queued)) {
        bench_wait(ctx, timed, deadline);
        return;
    }
    __disable_irq();
    if (!timed && !minute && !edge) tick_period(4000);
    while (!edge && !minute && (!timed || (int32_t)(deadline - elapsed_ms) > 0)) {
        /* Check pending work with interrupts masked. An enabled IRQ becoming
         * pending wakes WFI. Let its handler publish work before checking again. */
        __DSB();
        __WFI();
        __enable_irq();
        __ISB();
        __disable_irq();
    }
    if (tick_ms != 1) tick_period(1);
    __enable_irq();
}
