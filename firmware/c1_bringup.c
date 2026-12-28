/* C1-0266 A1.4 bench image. Retain a live RTC. On POR with an empty
 * calendar, require explicit button confirmation before starting it. */
#include "c1_panel.h"
#include "c1_boot.h"
#include "c1_recovery.h"
#include "c1_0266.h"
#include "cw32l010_rtc.h"
#include "cw32l010_gpio.h"
#include "system_cw32l010.h"

extern uint32_t __stack_top, __data_load, __data_start, __data_end, __bss_start, __bss_end;
static PH_App app;
static PH_Editor editor;
static PH_C1Panel panel;
static volatile uint32_t elapsed_ms, tick_ms;
static volatile unsigned minute;
volatile unsigned c1_diagnostic; /* debugger observation only, never painted */
enum { STARTING, CLOCK_MISMATCH, NO_RETAINED_RTC, RUNNING, NO_TIME,
       DISPLAY_STOP, UNEXPECTED_IRQ, INIT_ERROR, SAVE_ERROR };

static void park(unsigned reason) __attribute__((noreturn));
static void park(unsigned reason)
{
    __disable_irq();
    SysTick->CTRL = 0;
    c1_diagnostic = reason;
    /* UM 23.8: WFI during bring-up may prevent reattachment. Bench only. */
    for (;;) __NOP();
}

void SysTick_Handler(void)
{
    elapsed_ms += tick_ms;
}

void RTC_IRQHandler(void)
{
    if (!(CW_RTC->ISR & RTC_ISR_INTERVAL_Msk)) park(UNEXPECTED_IRQ);
    NVIC_DisableIRQ(RTC_IRQn);
    CW_RTC->ICR = 0x3fU; /* R1W0: clear interval only, UM 10.5.15 */
    minute = PH_MINUTE;
    __DSB();
}

static void unexpected(void) { park(UNEXPECTED_IRQ); }

static bool arm(void *ctx)
{
    (void)ctx;
    if (editor.cold) return true; /* no running minute source until save */
    /* One-shot gating at the NVIC. Never clear a pending minute on re-arm. */
    if (!(CW_RTC->IER & RTC_IER_INTERVAL_Msk)) return false;
    NVIC_EnableIRQ(RTC_IRQn);
    return true;
}

static uint32_t millis(void *ctx)
{
    (void)ctx;
    return elapsed_ms;
}

/* Timer changes only under PRIMASK. Fold the partial interval into the
 * monotonic epoch before returning to a 1 ms operating tick. */
static void tick_period(uint32_t period)
{
    SysTick->CTRL = 0;
    uint32_t left = SysTick->VAL;
    if (SCB->ICSR & SCB_ICSR_PENDSTSET_Msk) {
        elapsed_ms += tick_ms;
        SCB->ICSR = SCB_ICSR_PENDSTCLR_Msk;
    }
    if (left && tick_ms) elapsed_ms += (SysTick->LOAD - left) / 4000U;
    tick_ms = period;
    SysTick->LOAD = period*4000U-1U;
    SysTick->VAL = 0;
    SysTick->CTRL = SysTick_CTRL_CLKSOURCE_Msk | SysTick_CTRL_TICKINT_Msk |
                    SysTick_CTRL_ENABLE_Msk;
}

/* UM 8.6. GPIOB IRQ only signals work, never touches the calendar or EPD. */
enum { BUTTONS = GPIO_PIN_2 | GPIO_PIN_3 };
static PH_Keys keys;
static volatile unsigned edge;
static PH_Key queued;

void GPIOB_IRQHandler(void)
{
    CW_GPIOB->ICR = 0xffU & ~(unsigned)BUTTONS;
    edge = 1;
    __DSB();
}

static bool buttons_init(void)
{
    if ((CW_GPIOB->DIR & BUTTONS) != BUTTONS || (CW_GPIOB->AFRL & 0x7700U) ||
        CW_GPIOB->RISEIE || CW_GPIOB->FALLIE) return false;
    CW_GPIOB->ANALOG &= ~(uint32_t)BUTTONS;
    CW_GPIOB->PUR |= BUTTONS;
    CW_GPIOB->ICR = 0xffU & ~(unsigned)BUTTONS;
    CW_GPIOB->RISEIE = BUTTONS;
    CW_GPIOB->FALLIE = BUTTONS;
    NVIC_EnableIRQ(GPIOB_IRQn);
    /* Ignore keys already down when power was applied. */
    keys.consumed = true;
    edge = 1;
    return (CW_GPIOB->PUR & BUTTONS)==BUTTONS && !(CW_GPIOB->ANALOG & BUTTONS);
}

static bool read_view(void *ctx, PH_Time *time)
{
    if (editor.field == PH_CLOCK) return ph_c1_rtc_read(ctx,time);
    *time = editor.draft;
    return true;
}

static void scan_buttons(void)
{
    bool back, set;
    if (!ph_c1_key_levels(&back,&set)) park(INIT_ERROR);
    unsigned mask = (set ? 0U : 1U) | (back ? 0U : 2U);
    PH_Key event = c1_screen_key(&keys,mask,elapsed_ms,&app.display,
                                 panel.reset_phase != C1_NO_RESET);
    if (!queued && (editor.field != PH_SMILE || (event == BACK_LONG &&
        (app.display.state == PH_RECOVER || app.display.state == PH_STOPPED)))) queued = event;
}

static void sleep_event(void *ctx, bool timed, uint32_t deadline)
{
    (void)ctx;
    /* Default bench builds keep HCLK active per UM 23.8. The separate
     * ordinary Sleep profile retains SysTick, RTC and button interrupts. */
    __disable_irq();
    if (!panel.active && (queued || (editor.field == PH_SMILE && panel.visible_field == PH_SMILE))) {
        __enable_irq();
        return;
    }
    /* Debounce and measure holds only after an edge. Ordinary idle time
     * still waits for an IRQ and never polls the input registers. */
    if (keys.raw || keys.stable || keys.consumed) {
        if (!timed || (int32_t)(deadline-elapsed_ms)>10) deadline=elapsed_ms+10;
        timed = true;
    }
#ifdef PH_C1_SLEEP
    if (!timed && !(minute | edge)) tick_period(4000);
    /* Keep PRIMASK set between checking the flags and WFI. An IRQ can
     * wake the core, then run its handler in the unmasked window. */
    while (!(edge | minute) && (!timed || (int32_t)(deadline - elapsed_ms) > 0)) {
        __DSB();
        __WFI();
        __enable_irq();
        __ISB();
        __disable_irq();
    }
    if (tick_ms != 1) tick_period(1);
    __enable_irq();
#else
    if (!timed && !minute && !edge) tick_period(4000);
    __enable_irq();
    while (!edge && !minute && (!timed || (int32_t)(deadline - elapsed_ms) > 0)) __NOP();
    if (tick_ms != 1) {
        __disable_irq();
        tick_period(1);
        __enable_irq();
    }
#endif
}

/* Preserve evidence of a transient startup failure without touching the UI.
 * The first revision stopped after one sample. The same checks passed when
 * re-entered later on this clock. Do not assume which clock bit was late. */
enum RtcCheck { RTC_READY, RTC_GATE, RTC_OSC, RTC_STABILITY, RTC_POWER,
                RTC_SOURCE, RTC_PRESCALER, RTC_MODE, RTC_INTERVAL_ENABLE };
volatile unsigned c1_rtc_first, c1_rtc_last;

static unsigned rtc_check(void)
{
    if (!(CW_SYSCTRL->APBEN2 & SYSCTRL_APBEN2_RTC_Msk)) return RTC_GATE;
    if (!(CW_SYSCTRL->CR1 & SYSCTRL_CR1_LSEEN_Msk)) return RTC_OSC;
    if (!(CW_SYSCTRL->LSE & SYSCTRL_LSE_STABLE_Msk)) return RTC_STABILITY;
    if (CW_SYSCTRL->CR2 & SYSCTRL_CR2_RTCLPM_Msk) return RTC_POWER;
    if (CW_RTC->CR1 & RTC_CR1_SOURCE_Msk) return RTC_SOURCE;
    if (CW_RTC->PSC != 0x3fffUL) return RTC_PRESCALER;
    if (editor.cold) return !CW_RTC->CR0 && !CW_RTC->CR1 && !CW_RTC->IER ?
                            RTC_READY : RTC_MODE;
    if ((CW_RTC->CR0 & 0x8fUL) != 0x8bUL) return RTC_MODE;
    return RTC_READY;
}

static bool minute_clock(void)
{
    CW_SYSCTRL->AHBEN = 0x5a5a0000UL | (CW_SYSCTRL->AHBEN & 0xffffUL) |
                        SYSCTRL_AHBEN_GPIOA_Msk | SYSCTRL_AHBEN_GPIOB_Msk;
    CW_SYSCTRL->APBEN2 = 0x5a5a0000UL | (CW_SYSCTRL->APBEN2 & 0xffffUL) |
                         SYSCTRL_APBEN2_RTC_Msk;
    /* The C1 can retain a nonzero date with a stopped, reset RTC. */
    if (c1_stopped_clock((CW_SYSCTRL->RESETFLAG & SYSCTRL_RESETFLAG_POR_Msk) != 0,
                         CW_RTC->CR0, CW_RTC->CR1, CW_RTC->IER, CW_RTC->PSC)) {
        c1_seed_editor(&editor,CW_RTC->DATE,CW_RTC->TIME);
        editor.field = PH_SMILE;
        if (!(CW_SYSCTRL->CR1 & SYSCTRL_CR1_LSEEN_Msk)) {
            /* PB00/PB01 analog as in vendor SYSCTRL_LSE_Enable. Keep trim,
             * set crystal mode and the measured C1 drive (LSE=0x1c0a24). */
            CW_GPIOB->ANALOG |= GPIO_PIN_0 | GPIO_PIN_1;
            CW_SYSCTRL->LSE = (CW_SYSCTRL->LSE & ~(SYSCTRL_LSE_MODE_Msk |
                                SYSCTRL_LSE_DRIVER_Msk)) | 4UL;
            CW_SYSCTRL->CR1 = 0x5a5a0000UL | (CW_SYSCTRL->CR1 & 0xffffUL) |
                              SYSCTRL_CR1_LSEEN_Msk;
        }
    }
    /* Timed startup checks, 2 seconds retained or 5 seconds cold. The minute
     * IRQ is armed by the application later. No RTC writes while waiting. */
    c1_rtc_first = c1_rtc_last = rtc_check();
    for (unsigned left = editor.cold ? 250U : 100U; c1_rtc_last != RTC_READY; --left) {
        if (!left) return false;
        sleep_event(NULL, true, elapsed_ms + 20U);
        __disable_irq();
        c1_rtc_last = rtc_check();
    }
    if (editor.cold) return true;
    /* RTC KEY affects RTC register access only. Do not alter the calendar,
     * source, divider, oscillator driver, or stop/start the RTC. */
    if (CW_RTC->IER != RTC_IER_INTERVAL_Msk) {
        RTC_UNLOCK();
        CW_RTC->IER = RTC_IER_INTERVAL_Msk;
        RTC_LOCK();
    }
    if (CW_RTC->IER != RTC_IER_INTERVAL_Msk) c1_rtc_last = RTC_INTERVAL_ENABLE;
    return c1_rtc_last == RTC_READY;
}

/* Nonblocking access handshake, UM 10.3.4-6. No writes on entry, field
 * change, cancellation or startup with a lost calendar. No write retry. */
enum { NOT_SAVING, OPEN_WINDOW, VERIFY_TIME };
static unsigned saving;
static uint32_t start_ms, save_date, save_time;

static void close_calendar(void)
{
    if (!editor.cold) CW_RTC->CR1 = 0;
    RTC_LOCK();
}

static void begin_save(void)
{
    if (rtc_check() || CW_RTC->CR1 || panel.active || tick_ms != 1 ||
        !ph_rtc_words(editor.draft,&save_date,&save_time)) park(SAVE_ERROR);
    start_ms = elapsed_ms;
    RTC_UNLOCK();
    if (!editor.cold) CW_RTC->CR1 = RTC_CR1_ACCESS_Msk;
    saving = OPEN_WINDOW;
}

static bool save_done(void)
{
    if (saving == OPEN_WINDOW) {
        if (elapsed_ms-start_ms >= 750U) {
            close_calendar();
            park(SAVE_ERROR);
        }
        if (editor.cold) {
            CW_RTC->CR0 = RTC_CR0_H24_Msk | 3UL; /* stopped, 24h, minute */
            CW_RTC->CR1 = 0; /* LSE, PSC already verified */
        } else if (CW_RTC->CR1 != (RTC_CR1_WINDOW_Msk | RTC_CR1_ACCESS_Msk)) {
            return false;
        }
        CW_RTC->DATE = save_date;
        CW_RTC->TIME = save_time;
        if (editor.cold) {
            CW_RTC->IER = RTC_IER_INTERVAL_Msk;
            CW_RTC->CR0 = 0x8bUL;
        }
        close_calendar();
        saving = VERIFY_TIME;
        start_ms = elapsed_ms;
        return false;
    }
    if (elapsed_ms-start_ms >= 800U) park(SAVE_ERROR);
    if (CW_RTC->CR1 || CW_RTC->CR0 != 0x8bUL || CW_RTC->IER != RTC_IER_INTERVAL_Msk ||
        CW_RTC->DATE != save_date || CW_RTC->TIME != save_time ||
        CW_RTC->DATE != save_date || CW_RTC->TIME != save_time) return false;
    editor = (PH_Editor){0};
    saving = NOT_SAVING;
    return true;
}

static unsigned handle_key(void)
{
    if (editor.field == PH_SMILE && panel.visible_field == PH_SMILE) {
        editor.field = PH_YEAR;
        return PH_FORCE_REFRESH;
    }
    if (!queued) return 0;
    PH_Key key = queued;
    PH_Time now = {0};
    if (editor.field == PH_CLOCK && key == SET_LONG && !ph_c1_rtc_read(NULL,&now))
        return 0;
    queued = KEY_NONE;
    PH_Action action = ph_edit(&editor,key,now);
    if (action == EDIT_FULL && editor.cold && key == BACK_LONG)
        c1_seed_editor(&editor,CW_RTC->DATE,CW_RTC->TIME);
    if (action == EDIT_SAVE) begin_save();
    if (action == EDIT_FULL || action == EDIT_REDRAW) return PH_FORCE_REFRESH;
    return 0;
}

#ifdef PH_C1_MINUTE
__attribute__((section(".c1_reset")))
#endif
void Reset_Handler(void)
{
    __disable_irq();
    uint32_t *src = &__data_load;
    for (uint32_t *p = &__data_start; p < &__data_end; ++p) *p = *src++;
    for (uint32_t *p = &__bss_start; p < &__bss_end; ++p) *p = 0;
    c1_diagnostic = STARTING;
    SystemInit(); /* vendor trim and SystemCoreClockUpdate */
    if (SystemCoreClock != 4000000UL || (CW_SYSCTRL->CR0 & 0xffUL)) park(CLOCK_MISMATCH);
    tick_period(1);
    if (!minute_clock()) park(NO_RETAINED_RTC);
    if (!buttons_init()) park(INIT_ERROR);
    PH_Rtc rtc = {NULL, read_view, NULL, arm};
    PH_Power power = {NULL, millis, sleep_event};
    if (!ph_c1_init(&app, &panel, rtc, power, 35000, 500)) park(INIT_ERROR);
    c1_diagnostic = RUNNING;
    for (;;) {
        __disable_irq();
        unsigned events = minute;
        bool scan = edge || keys.raw || keys.stable || keys.consumed;
        edge = minute = 0;
        __enable_irq();
        if (scan) scan_buttons();
        if (app.display.state == PH_RECOVER || app.display.state == PH_STOPPED) {
            /* Never allow blind edits or a blind calendar save. A stopped
             * screen must not park the CPU or disable button processing. */
            int minute_now = -1;
            if (events & PH_MINUTE) {
                /* RTC_IRQHandler gates the next event. Re-arm even if this
                 * minute is skipped or panel reset itself subsequently fails.
                 * Use the live calendar, never a stale frame or edit draft. */
                app.alarm_armed = arm(NULL);
                PH_Time now;
                if (!editor.cold && ph_c1_rtc_read(NULL, &now))
                    minute_now = now.minute;
            }
            bool requested = c1_retry_requested(&app.display, minute_now, queued == BACK_LONG);
            queued = KEY_NONE;
            if (!ph_c1_screen_ready(&panel,&app.display,requested)) {
                sleep_event(NULL,panel.reset_phase != C1_NO_RESET,panel.due);
                continue;
            }
            events |= PH_FORCE_REFRESH;
        } else if (!panel.active && !saving) events |= handle_key();
        if (saving) {
            if (!save_done()) {
                sleep_event(NULL,true,elapsed_ms+1U);
                continue;
            }
            events |= PH_TIME_COMMITTED;
        }
        panel.requested_field = editor.field;
        PH_State state = ph_c1_wake(&app, &panel, events);
        c1_diagnostic = app.rtc_valid ? RUNNING : NO_TIME;
        if (state == PH_RECOVER || state == PH_STOPPED) {
            queued = KEY_NONE;
            if (keys.raw || keys.stable) keys.consumed = true;
            c1_diagnostic = DISPLAY_STOP;
        }
    }
}

/* Vector order from CW32L010 SDK MDK startup and IRQn_Type. */
typedef void (*Handler)(void);
__attribute__((used, section(".vectors")))
const Handler c1_vectors[48] = {
    (Handler)&__stack_top, Reset_Handler, unexpected, unexpected, 0, 0, 0, 0,
    0, 0, 0, unexpected, 0, 0, unexpected, SysTick_Handler,
    unexpected, unexpected, RTC_IRQHandler, unexpected, unexpected, unexpected, GPIOB_IRQHandler, 0,
    0, 0, 0, 0, unexpected, unexpected, unexpected, unexpected,
    unexpected, 0, 0, unexpected, unexpected, unexpected, unexpected, unexpected,
    0, unexpected, 0, unexpected, unexpected, 0, 0, unexpected
};
