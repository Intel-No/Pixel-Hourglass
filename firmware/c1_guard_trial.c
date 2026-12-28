/* Volatile guard for the 268c2265 / 45d4b676 C1 status callback. The recovery
 * variant starts at CONFIGURE. CW32L010 UM 22.3-7, SDK LVD and CMSIS.
 * The existing ph_c1_wake owns panel shutdown on an early error. */
#include "c1_panel.h"

typedef struct {
    uint32_t active, start, samples, completed, reason, stage, command, sr, at;
#ifdef C1_GUARD_DETAIL
    /* Detailed trace. Preserve the actual comparison operands
     * before switching the detector off. The old 36-byte layout has no room. */
    uint32_t cr0, cr1, site;
#ifdef C1_GUARD_FIELDS
    uint32_t reserved_hits, first_sr, first_stage;
#ifdef C1_GUARD_LIGHT
    uint32_t power_checks;
#endif
#endif
#endif
} GuardLog;

#ifdef C1_GUARD_HOST
static GuardLog guard;
#else
#include "cw32l010.h"
#ifdef C1_GUARD_LIGHT
/* 45d4b676 only. The active 0x540 callback and 0x200 record are separate. */
#define guard (*(volatile GuardLog *)(uintptr_t)0x20000500)
#define normal_sleep ((void (*)(void *, bool, uint32_t))(uintptr_t)0x34d)
#define work_pending() ((*(volatile uint32_t *)(uintptr_t)0x20000014) | \
                        (*(volatile uint32_t *)(uintptr_t)0x20000030))
_Static_assert(offsetof(PH_App,power.sleep_until_event)==80 &&
               offsetof(PH_App,power.ctx)==72 && offsetof(PH_C1Panel,tx)==92 &&
               offsetof(PH_C1Panel,wait_start)==76 && sizeof(GuardLog)==64,
               "C1 sleep profile power callback");
#elif defined(C1_GUARD_FIELDS)
/* Leave the installed callback at 0x300 and its trace at 0x500 intact. */
#define guard (*(volatile GuardLog *)(uintptr_t)0x20000200)
#else
#define guard (*(volatile GuardLog *)(uintptr_t)0x20000500)
#endif
#define original_status ((PH_PanelResult (*)(void *))(uintptr_t)0xb81)
#define guard_now (*(volatile uint32_t *)(uintptr_t)0x20000010)
#define guard_stop() NVIC_DisableIRQ(RTC_IRQn)
#define guard_resume() NVIC_EnableIRQ(RTC_IRQn)
#ifdef C1_GUARD_FIELDS
_Static_assert(offsetof(GuardLog,first_stage)==56 && offsetof(GuardLog,reserved_hits)==48 &&
               (LVD_CR1_FLTTIME_Msk | LVD_CR1_FALL_Msk | LVD_CR1_RISE_Msk |
                LVD_CR1_LEVEL_Msk | LVD_CR1_IE_Msk)==0xffU, "LVD_CR1 UM 22.7.2");
#elif defined(C1_GUARD_DETAIL)
_Static_assert(sizeof(GuardLog)==48 && offsetof(GuardLog,cr0)==36, "Extended trace");
#else
_Static_assert(sizeof(GuardLog)==36, "Original trace");
#endif
_Static_assert(sizeof(PH_C1Panel)==284 &&
               offsetof(PH_C1Panel,stage)==84 && offsetof(PH_C1Panel,command)==104 &&
               offsetof(PH_C1Panel,due)==72 && offsetof(PH_App,panel.status)==92 &&
               RTC_IRQn==2 && LVD_SR_FLTV_Msk==2, "C1 minute register and RAM layout");
#ifdef C1_GUARD_DETAIL
_Static_assert(sizeof(PH_Editor)==24 && offsetof(PH_Editor,field)==20 &&
               offsetof(PH_Editor,cold)==21 && PH_CLOCK==0 && PH_SMILE==6 &&
               BACK_LONG==4 && offsetof(PH_App,alarm_armed)==100 &&
               offsetof(PH_App,rtc_valid)==101, "C1 cold display transition");
#endif
#endif

PH_PanelResult c1_trial_guard(void *ctx)
{
    PH_C1Panel *p = ctx;
    PH_PanelResult result = PH_PANEL_ERROR;
    uint32_t reason = 0;
    if (guard.reason) return PH_PANEL_ERROR;
#ifdef C1_GUARD_DETAIL
    const uint32_t cr0 = CW_LVD->CR0;
    const uint32_t cr1 = CW_LVD->CR1;
#ifdef C1_GUARD_FIELDS
    /* Read the actual status with the controls, even on an anomalous
     * comparison. Never write CR1 or SR. No CR0 threshold change. */
    const uint32_t sr = CW_LVD->SR;
    guard.sr = sr;
    if (cr1 & 0x100U) {
        if (!guard.reserved_hits) {
            guard.first_sr = sr;
            guard.first_stage = p->stage;
        }
        ++guard.reserved_hits;
    }
#endif
    guard.cr0 = cr0;
    guard.cr1 = cr1;
    guard.site = guard.active ? 2U : 1U; /* idle check or active control check */
#else
#define cr0 (CW_LVD->CR0)
#define cr1 (CW_LVD->CR1)
#endif
    if (!guard.active) {
        bool ready = p->stage == 0;
#ifdef C1_GUARD_RECOVERY
        /* ph_c1_screen_ready has already reset the panel. The first
         * transaction must be a full recovery before CONFIGURE runs. */
        if (!guard.completed)
            ready = p->stage == 5 && p->mode == PH_FULL && !p->config && !p->tx;
#endif
        if (cr0 || cr1 || !p->active || !ready) {
            reason = 3;
        } else {
            /* VDD, nominal 2.6 V, no interrupt or reset. Settle before
             * allowing the existing reset sequence and power-on command. */
            CW_LVD->CR0 = 0x121;
            guard.active = 1;
            guard.start = guard_now;
            p->due = guard.start + 50U;
            return PH_PANEL_BUSY;
        }
#ifdef C1_GUARD_FIELDS
    /* Only bit 8 observed on this part is RFU. Keep rejecting all other
     * unexpected bits, including unrecognized high bits. Never mask SR. */
    } else if (cr0 != 0x121 || (cr1 & ~0x100U)) {
        reason = 3;
    } else if (sr) {
        guard.site = 3U;
        ++guard.samples;
        reason = sr == 2U ? 1U : 3U;
#else
    } else if (cr0 != 0x121 || cr1) {
        reason = 3;
#endif
    } else if (guard_now - guard.start < 50U) {
        return PH_PANEL_BUSY;
    } else {
#ifdef C1_GUARD_DETAIL
        guard.site = 3U;
#endif
        ++guard.samples;
        guard.sr = CW_LVD->SR; /* recheck before advancing the panel */
        if (guard.sr) reason = guard.sr == 2U ? 1U : 3U;
        else if (guard_now - guard.start >= 32000U) reason = 4;
        else {
            result = original_status(ctx);
            if (result == PH_PANEL_BUSY) return result;
            if (result == PH_PANEL_DONE) ++guard.completed;
            else reason = 2;
        }
    }
    if (guard.active) {
        CW_LVD->CR0 = 0;
        guard.active = 0;
    }
    if (reason) {
        guard.reason = reason;
        guard.stage = p->stage;
        guard.command = p->command;
        guard.at = guard_now;
        /* Leave the calendar and buttons alone. No next automatic attempt. */
        guard_stop();
        return PH_PANEL_ERROR;
    }
#if defined(C1_GUARD_RECOVERY) && !defined(C1_GUARD_ONCE)
    /* Release the pending minute once. The regular ISR acknowledges it.
     * This executes only after the driver has put the panel to sleep. */
    if (guard.completed == 1) guard_resume();
#endif
    return result;
}
#ifndef C1_GUARD_DETAIL
#undef cr0
#undef cr1
#endif

#ifdef C1_GUARD_LIGHT
/* The regular PH_Power callback already sleeps to the earlier of the
 * application deadline and the panel's next 1 ms poll. Keep that behavior.
 * Only after the completed 0x04 transfer, service at most 16 due polls
 * between visits to the full calendar / scheduler path. No SPI transfer
 * starts in POWER_WAIT. The first change of stage returns to the app. */
void c1_power_wait(void *ctx, bool timed, uint32_t deadline)
{
    PH_C1Panel *p = ctx;
    for (unsigned count=0; ; ++count) {
        normal_sleep(ctx,timed,deadline);
        uint32_t now=guard_now;
        if (!timed || !p->active || p->stage!=6 || p->tx || !guard.active ||
            work_pending() || (int32_t)(deadline-now)<=0 ||
            (int32_t)(p->due-now)>0 || now-p->wait_start>=10000U)
            return;
        ++guard.power_checks;
        if (c1_trial_guard(ctx)!=PH_PANEL_BUSY || p->stage!=6 || count==15)
            return; /* A latched fault is consumed by the next scheduler step. */
    }
}
#endif
