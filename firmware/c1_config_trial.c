/* 24ec12e3 only. RAM experiment for the nine C1 startup commands.
 * Reference offsets 0x326a..0x3318, 0x3894, 0x38d0, 0x3212 and 0x338c.
 * The normal driver still supplies every command, value and timing limit.
 * Each byte gets its own CS assertion. No panel start, clock or reset here. */
#include "c1_panel.h"
#ifndef C1_CONFIG_HOST
#include "cw32l010_gpio.h"
#include "cw32l010_spi.h"
#define original_status ((PH_PanelResult (*)(void *))(uintptr_t)0xb81)
#define driver (*(volatile PH_App *)(uintptr_t)0x2000004c)
#define completed_bytes (*(volatile uint32_t *)(uintptr_t)0x20000500)
#define SELECT_BYTE() (CW_GPIOA->BRR = GPIO_PIN_3)
#define END_BYTE() (CW_GPIOA->BSRR = GPIO_PIN_3)
#define SET_CMD() (CW_GPIOA->BRR = GPIO_PIN_4)
#define SET_DATA() (CW_GPIOA->BSRR = GPIO_PIN_4)
#define WRITE_BYTE(v) (CW_SPI->DR = (v))
_Static_assert(offsetof(PH_App, panel.status)==92 && sizeof(PH_C1Panel)==284 &&
               offsetof(PH_C1Panel, stage)==84 && offsetof(PH_C1Panel, config)==88 &&
               offsetof(PH_C1Panel, tx)==92 && offsetof(PH_C1Panel, command)==104 &&
               offsetof(PH_C1Panel, pending_field)==262, "Wrong panel ABI");
#endif

enum { CFG_STAGE=5, SEND_CMD=1, WAIT_CMD=2, SEND_DATA=3, WAIT_DATA=4 };

PH_PanelResult c1_trial_config(void *ctx)
{
    PH_C1Panel *p = ctx;
    if (p->active && p->owned && p->stage==CFG_STAGE && p->mode==PH_FULL &&
        p->pending_field==PH_CLOCK && p->config>=1 && p->config<=9 &&
        p->tx>=SEND_CMD && p->tx<=WAIT_DATA && p->len && p->len<=5 && !p->more) {
        uint32_t now = p->platform.monotonic_ms(p->platform.ctx);
        if ((int32_t)(p->due-now)>0) return PH_PANEL_BUSY;
        uint32_t sr = CW_SPI->ISR;
        if (!(sr & (SPI_ISR_MODF_Msk|SPI_ISR_SSERR_Msk|SPI_ISR_OV_Msk|SPI_ISR_UD_Msk))) {
            if (!(sr & SPI_ISR_TXE_Msk) || (sr & SPI_ISR_BUSY_Msk)) {
                p->due = now + 1;
                return PH_PANEL_BUSY;
            }
            if (p->tx == SEND_CMD) {
                SELECT_BYTE();
                SET_CMD();
                WRITE_BYTE(p->command);
                p->tx = WAIT_CMD;
            } else if (p->tx == SEND_DATA && p->sent < p->len) {
                SELECT_BYTE();
                SET_DATA();
                WRITE_BYTE(p->bytes[p->sent++]);
                p->tx = WAIT_DATA;
            } else if (p->tx == WAIT_CMD || p->tx == WAIT_DATA) {
                END_BYTE();
                ++completed_bytes;
                p->tx = p->sent==p->len ? 0 : SEND_DATA;
            } else {
                driver.panel.status = original_status;
                return PH_PANEL_ERROR;
            }
            return PH_PANEL_BUSY;
        }
    }
    /* Stock code also handles SPI errors, waveforms and all timeout paths. */
    PH_PanelResult result = original_status(ctx);
    if (result == PH_PANEL_ERROR || result == PH_PANEL_UNSUPPORTED)
        driver.panel.status = original_status;
    return result;
}
