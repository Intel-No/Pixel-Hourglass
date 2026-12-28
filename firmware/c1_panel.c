/* MindReset C1-0266 Rev A1.4. See docs/C1-DISPLAY.md for evidence.
 * Cooperative transport. No polling loop on BUSY or an unready SPI port.
 * Only the future board runtime calls this module, never the debug tools. */
#include "c1_panel.h"
#include "c1_0266.h"
#include "cw32l010_gpio.h"
#include "cw32l010_spi.h"
#include "c1_wave_local.h"
#include <string.h>

enum { RST = GPIO_PIN_2, CS = GPIO_PIN_3, DC = GPIO_PIN_4,
       OUTPUTS = RST | CS | DC | GPIO_PIN_5 | GPIO_PIN_6,
       PINS = OUTPUTS | GPIO_PIN_1 };
enum { RESET_HIGH, RESET_LOW, RESET_RISE, RESET_SETTLE, RESET_WAIT, CONFIGURE,
       POWER_WAIT, WINDOW, PART_IN, OLD_FRAME, NEW_FRAME, REFRESH,
       REFRESH_WAIT, PART_OUT, POWER_OFF, OFF_WAIT, DEEP_SLEEP, FINISH };
enum { IDLE, COMMAND, COMMAND_END, DATA, DATA_END };
enum { IO_FAIL, IO_PENDING, IO_DRAINED };

static const struct { uint8_t command, count, data[5]; } config[] = {
    {0x00,2,{0xf3,0x0e}}, {0x01,5,{3,0,0x3f,0x3f,3}},
    {0x06,3,{0x17,0x17,0x17}}, {0x61,3,{0x98,1,0x28}},
    {0x30,1,{0x1a}}, {0x60,1,{0x22}}, {0x82,1,{0x13}},
    {0x03,1,{0x10}}, {0x50,1,{0x97}} /* fixed black on white */
};

static uint32_t ticks(void *ctx)
{
    PH_C1Panel *p = ctx;
    return p->platform.monotonic_ms(p->platform.ctx);
}

static uint32_t remaining(uint32_t due, uint32_t now)
{
    uint32_t delay = due - now;
    return delay <= UINT32_MAX/2 ? delay : 0;
}

static void sleep_event(void *ctx, bool timed, uint32_t deadline)
{
    PH_C1Panel *p = ctx;
    if (p->active) {
        uint32_t now = ticks(p);
        uint32_t delay = remaining(p->due, now);
        if (!delay) return; /* board event loop must immediately dispatch PH_WAKE */
        if (!timed || delay < remaining(deadline, now)) deadline = p->due;
        timed = true;
    }
    p->platform.sleep_until_event(p->platform.ctx, timed, deadline);
}

static void spi_clock(bool enable)
{
    uint32_t gate = CW_SYSCTRL->APBEN1 & 0xffffUL;
    if (enable) gate |= SYSCTRL_APBEN1_SPI1_Msk;
    else gate &= ~SYSCTRL_APBEN1_SPI1_Msk;
    CW_SYSCTRL->APBEN1 = 0x5a5a0000UL | gate;
}

static bool open_bus(PH_C1Panel *p)
{
    /* Dedicated SPI, no taking over another client or changing SYSCLK. */
    if (!(CW_SYSCTRL->AHBEN & SYSCTRL_AHBEN_GPIOA_Msk) ||
        (CW_SYSCTRL->APBEN1 & SYSCTRL_APBEN1_SPI1_Msk)) return false;
    spi_clock(true);
    if (!(CW_SYSCTRL->APBEN1 & SYSCTRL_APBEN1_SPI1_Msk)) return false;
    p->owned = true;
    CW_SPI->CR2 = 0;
    CW_SPI->IER = 0;
    CW_SPI->CR1 = SPI_Direction_1Line_TxOnly | SPI_Mode_Master | SPI_DataSize_8b |
                  SPI_CPOL_Low | SPI_CPHA_1Edge | SPI_NSS_Soft |
                  SPI_BaudRatePrescaler_2 | SPI_FirstBit_MSB | SPI_Speed_High;
    CW_SPI->SSI = SPI_SSI_SSI_Msk;
    /* Preload outputs before connecting digital drivers. Never touch PA07/08. */
    CW_GPIOA->BSRR = CS | DC | RST;
    CW_GPIOA->BRR = GPIO_PIN_5 | GPIO_PIN_6;
    CW_GPIOA->OPENDRAIN &= ~(uint32_t)OUTPUTS;
    CW_GPIOA->PUR &= ~(uint32_t)PINS;
    CW_GPIOA->DIR = (CW_GPIOA->DIR & ~(uint32_t)OUTPUTS) | GPIO_PIN_1;
    /* PA01..04 GPIO, PA05/06 AF3. Keep PA00 and SWD pins as configured. */
    CW_GPIOA->AFRL = (CW_GPIOA->AFRL & ~0x07777770UL) | 0x03300000UL;
    CW_GPIOA->ANALOG &= ~(uint32_t)PINS;
    CW_SPI->CR2 = SPI_CR2_EN_Msk;
    return (CW_SPI->CR2 & SPI_CR2_EN_Msk) != 0;
}

static void close_bus(PH_C1Panel *p, bool ok)
{
    if (p->owned) {
        CW_GPIOA->BSRR = CS;
        CW_SPI->CR2 = 0;
        if (ok) CW_GPIOA->ANALOG |= PINS;
        else CW_GPIOA->BRR = RST; /* isolate failure until explicit recovery */
        spi_clock(false);
        p->owned = false;
    }
    /* A reset before the display refresh command (0x12) only loses
     * controller RAM. Reconstruct the last completed image for 0x10.
     * Once 0x12 is queued, even a failed transfer may have reached glass. */
    if (!ok && p->active && p->stage >= REFRESH_WAIT)
        p->visible = (PH_Time){0};
    p->active = false;
    p->tx = IDLE;
    if (!ok) {
        p->reset_phase = C1_NO_RESET;
        p->failed_stage = p->stage;
        p->failed_at = ticks(p);
        ++p->failures;
    }
}

/* close_bus(false) held the panel in reset with CS high. Confirm the
 * actual pins, release reset after >=10 ms, then await BUSY high before
 * granting the scheduler a single forced full transaction. */
bool ph_c1_screen_ready(PH_C1Panel *p, PH_Scheduler *s, bool requested)
{
    if (p->reset_phase == C1_NO_RESET && !requested) return false;
    if (p->active || p->owned || p->tx != IDLE ||
        (CW_SYSCTRL->APBEN1 & SYSCTRL_APBEN1_SPI1_Msk) ||
        !(CW_SYSCTRL->AHBEN & SYSCTRL_AHBEN_GPIOA_Msk) ||
        (CW_GPIOA->ANALOG & (CS|RST|GPIO_PIN_1)) ||
        (CW_GPIOA->DIR & (CS|RST|GPIO_PIN_1)) != GPIO_PIN_1 ||
        !(CW_GPIOA->IDR & CS)) {
        s->state = PH_STOPPED;
        s->last_fault = PH_RECOVERY_FAILED;
        p->reset_phase = C1_NO_RESET;
        return false;
    }
    uint32_t now = ticks(p);
    if (p->reset_phase == C1_NO_RESET) {
        if (s->state == PH_STOPPED) s->state = PH_RECOVER; /* new boundary or manual */
        ++p->reset_attempts;
        p->reset_phase = C1_RESET_LOW;
        CW_GPIOA->BRR = RST;
        p->wait_start = now;
        p->due = now + 10;
        return false;
    }
    if (remaining(p->due,now)) return false;
    if (p->reset_phase == C1_RESET_LOW) {
        p->reset_phase = C1_AWAIT_READY;
        CW_GPIOA->BSRR = RST;
        p->due = now + 10;
        return false;
    }
    bool high = false;
    if (now-p->wait_start >= 10000U || !ph_c1_epd_busy_level(&high)) {
        p->reset_phase = C1_NO_RESET;
        CW_GPIOA->BRR = RST;
        return ph_recovery_complete(s,false);
    }
    if (!high) {
        p->due = now + 5;
        return false;
    }
    p->reset_phase = C1_RESTART_READY;
    return ph_recovery_complete(s,true);
}

/* A single CS assertion spans all stripes of one frame plane. */
static void queue(PH_C1Panel *p, uint8_t command, const uint8_t *data, size_t length)
{
    p->command = command;
    p->sent = 0;
    p->len = length;
    p->more = false;
    if (length && data != p->bytes) memcpy(p->bytes, data, length);
    p->tx = COMMAND;
}

static int transfer(PH_C1Panel *p)
{
    /* Bound each pass to one prepared stripe. Every iteration either makes
     * progress or yields immediately. TXE alone cannot authorize CS release. */
    while (p->tx != IDLE) {
        uint32_t sr = CW_SPI->ISR;
        if (sr & (SPI_ISR_MODF_Msk | SPI_ISR_SSERR_Msk | SPI_ISR_OV_Msk | SPI_ISR_UD_Msk))
            return IO_FAIL;
        if (!(sr & SPI_ISR_TXE_Msk)) return IO_PENDING;
        switch (p->tx) {
        case COMMAND:
            CW_GPIOA->BRR = DC;
            CW_GPIOA->BRR = CS;
            CW_SPI->DR = p->command;
            p->tx = COMMAND_END;
            break;
        case COMMAND_END:
            if (sr & SPI_ISR_BUSY_Msk) return IO_PENDING;
            CW_GPIOA->BSRR = CS;
            if (!p->len) { p->tx = IDLE; break; }
            CW_GPIOA->BSRR = DC;
            CW_GPIOA->BRR = CS;
            p->tx = DATA;
            break;
        case DATA:
            CW_SPI->DR = p->bytes[p->sent++];
            if (p->sent == p->len) p->tx = DATA_END;
            break;
        case DATA_END:
            if (sr & SPI_ISR_BUSY_Msk) return IO_PENDING;
            if (!p->more) CW_GPIOA->BSRR = CS;
            p->tx = IDLE;
            break;
        default: return IO_FAIL;
        }
    }
    return IO_DRAINED;
}

static bool plane(PH_C1Panel *p)
{
    int n = p->area.end_line - p->line;
    if (n > C1_STRIPE) n = C1_STRIPE;
    bool old = p->stage == OLD_FRAME;
    size_t size;
    if (old && !ph_valid(p->visible)) {
        if (p->mode != PH_FULL) return false;
        size = (size_t)(n*C1_STRIDE);
        memset(p->bytes, 0xff, size);
    } else {
        /* The edit window can span date, time and changed hourglass. */
        PH_Refresh crop = p->pending_field == PH_CLOCK ? p->mode : PH_FULL;
        size = c1_pixels_field(old ? p->visible : p->pending,
                               old ? p->visible_field : p->pending_field,
                               crop, p->line, n, p->bytes, sizeof p->bytes);
        if (!size) return false;
    }
    queue(p, old ? 0x10 : 0x13, p->bytes, size);
    if (p->line != p->area.line) p->tx = DATA;
    p->line += n;
    p->more = p->line < p->area.end_line;
    if (!p->more) {
        p->line = p->area.line;
        p->stage = old ? NEW_FRAME : REFRESH;
    }
    return true;
}

static void window(PH_C1Panel *p)
{
    C1_Area a = p->area;
    int last = a.end_line - 1;
    uint8_t bounds[7] = {(uint8_t)a.x, (uint8_t)(a.end_x-1),
                         (uint8_t)(a.line>>8), (uint8_t)a.line,
                         (uint8_t)(last>>8), (uint8_t)last, 1};
    queue(p, 0x90, bounds, sizeof bounds);
}

static PH_PanelResult start(void *ctx, PH_Time frame, PH_Refresh mode)
{
    PH_C1Panel *p = ctx;
    if (p->active) return PH_PANEL_BUSY;
    if (!ph_valid(frame) || !c1_area(mode, &p->area)) return PH_PANEL_ERROR;
    PH_Time old = p->visible;
    if (mode == PH_PARTIAL && (!ph_valid(old) || frame.year != old.year ||
        frame.month != old.month || frame.day != old.day || frame.hour != old.hour))
        return PH_PANEL_ERROR;
    if (!open_bus(p)) { close_bus(p, false); return PH_PANEL_ERROR; }
    p->pending_field = p->requested_field;
    /* Knowing the old pixels does not make a recovery a partial job. */
    if (p->reset_phase != C1_RESTART_READY &&
        p->pending_field >= PH_YEAR && p->pending_field <= PH_MINUTES &&
        ph_valid(old) && p->visible_field != PH_SMILE) {
        /* Full source width on every row. Use the partial waveform for edits,
         * covering the left side only when the hourglass changes. */
        mode = PH_PARTIAL;
        p->area = (C1_Area){0,C1_WIDTH,0,old.hour==frame.hour ? 152 : C1_LINES};
    }
    p->pending = frame;
    p->mode = mode;
    p->config = 0;
    p->line = p->area.line;
    p->stage = p->reset_phase == C1_RESTART_READY ? CONFIGURE : RESET_HIGH;
    p->reset_phase = C1_NO_RESET;
    p->due = ticks(p) + 10;
    p->active = true;
    return PH_PANEL_STARTED;
}

static void wait_panel(PH_C1Panel *p, unsigned next, uint32_t now)
{
    p->stage = next;
    p->due = now + 1;
    p->wait_start = now;
    p->saw_busy = false;
}

static PH_PanelResult status(void *ctx)
{
    PH_C1Panel *p = ctx;
    const unsigned count = sizeof config / sizeof config[0];
    uint32_t now = ticks(p);
    if (!p->active) return PH_PANEL_ERROR;
    if (remaining(p->due, now)) return PH_PANEL_BUSY;
    if (p->tx != IDLE) {
        unsigned prior = p->tx;
        size_t sent = p->sent;
        int progress = transfer(p);
        if (progress == IO_FAIL) goto error;
        if (progress == IO_PENDING) {
            /* Yield to a timer when SPI made no progress, even on a stuck bus. */
            if (p->tx == prior && p->sent == sent) p->due = now + 1;
            return PH_PANEL_BUSY;
        }
        now = ticks(p);
        if (p->stage == POWER_WAIT || p->stage == REFRESH_WAIT || p->stage == OFF_WAIT) {
            wait_panel(p, p->stage, now);
            return PH_PANEL_BUSY;
        }
    }
    p->due = now;
    switch (p->stage) {
    case RESET_HIGH: CW_GPIOA->BSRR = RST; p->stage = RESET_LOW; p->due += 10; break;
    case RESET_LOW: CW_GPIOA->BRR = RST; p->stage = RESET_RISE; p->due += 10; break;
    case RESET_RISE: CW_GPIOA->BSRR = RST; p->stage = RESET_SETTLE; p->due += 10; break;
    case RESET_SETTLE: wait_panel(p, RESET_WAIT, now); break;
    case RESET_WAIT:
    case POWER_WAIT:
    case REFRESH_WAIT:
    case OFF_WAIT: {
        bool high;
        if (!ph_c1_epd_busy_level(&high) || now-p->wait_start >= 10000U) goto error;
        if (!high) p->saw_busy = true;
        if (!high || (p->stage == REFRESH_WAIT && !p->saw_busy)) {
            p->due += 1;
            break;
        }
        p->due += 10;
        if (p->stage == RESET_WAIT) p->stage = CONFIGURE;
        else if (p->stage == POWER_WAIT) p->stage = p->mode == PH_PARTIAL ? WINDOW : OLD_FRAME;
        else if (p->stage == REFRESH_WAIT) p->stage = p->mode == PH_PARTIAL ? PART_OUT : POWER_OFF;
        else p->stage = DEEP_SLEEP;
        break;
    }
    case CONFIGURE:
        if (p->config < count) {
            unsigned i = p->config++;
            queue(p, config[i].command, config[i].data, config[i].count);
        } else if (p->config < count+5) {
            unsigned k = p->config++ - count;
            queue(p, (uint8_t)(0x20U+k), c1_wave[p->mode == PH_PARTIAL][k], 56);
        } else {
            queue(p, 0x04, NULL, 0);
            p->stage = POWER_WAIT;
        }
        break;
    case WINDOW: window(p); p->stage = PART_IN; break;
    case PART_IN: queue(p, 0x91, NULL, 0); p->stage = OLD_FRAME; break;
    case OLD_FRAME:
    case NEW_FRAME: if (!plane(p)) goto error; break;
    case REFRESH: queue(p, 0x12, NULL, 0); p->stage = REFRESH_WAIT; break;
    case PART_OUT: queue(p, 0x92, NULL, 0); p->stage = POWER_OFF; break;
    case POWER_OFF: queue(p, 0x02, NULL, 0); p->stage = OFF_WAIT; break;
    case DEEP_SLEEP:
        queue(p, 0x07, (const uint8_t[]){0xa5}, 1);
        p->stage = FINISH;
        break;
    case FINISH:
        close_bus(p, true);
        p->visible = p->pending;
        p->visible_field = p->pending_field;
        return PH_PANEL_DONE;
    default: goto error;
    }
    return PH_PANEL_BUSY;
error:
    close_bus(p, false);
    return PH_PANEL_ERROR;
}

bool ph_c1_init(PH_App *app, PH_C1Panel *p, PH_Rtc rtc, PH_Power platform,
                uint32_t timeout, uint32_t retry)
{
    if (!p || !platform.sleep_until_event || !platform.monotonic_ms) return false;
    *p = (PH_C1Panel){.platform = platform};
    return ph_app_init(app, rtc, (PH_Power){p, ticks, sleep_event},
                       (PH_Panel){p, start, status}, timeout, retry);
}

PH_State ph_c1_wake(PH_App *app, PH_C1Panel *p, unsigned events)
{
    if (!app || !p || app->panel.ctx != p) return PH_STOPPED;
    PH_State state = ph_app_wake(app, events);
    if ((state == PH_RECOVER || state == PH_STOPPED) && p->active) close_bus(p, false);
    return state;
}
