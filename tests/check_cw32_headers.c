/* Compile only. CW32L010 UM Rev 1.2, table 2-1 and sections 4.7.11, 7.10, 24.
 * No register accesses, startup code, main function or hardware operations. */
#include <stddef.h>
#include "cw32l010_digitalsign.h"
#include "app.h"

#define CHECK(name, condition) typedef char check_##name[(condition) ? 1 : -1]

CHECK(cpu, __CORTEX_M == 0);
CHECK(product, CHIP_TYPE_BASE == 0x001007E0UL && CHIP_TYPE_LENGTH == 16);
CHECK(flash_size, FLASH_SIZE_BASE == 0x001007D8UL);
CHECK(ram_size, RAM_SIZE_BASE == 0x001007D6UL);
CHECK(pins, PIN_COUNT_BASE == 0x001007D5UL);
CHECK(clock, SYSCTRL_BASE + offsetof(SYSCTRL_TypeDef, AHBEN) == 0x40004030UL);
CHECK(clock_mask, SYSCTRL_AHBEN_FLASH_Msk == 2UL);
CHECK(flash_cr1, FLASH_BASE + offsetof(FLASH_TypeDef, CR1) == 0x40022000UL);
CHECK(security, FLASH_CR1_SECURITY_Msk == 0x60UL);
CHECK(library, FLASH_BASE + offsetof(FLASH_TypeDef, SDKCFR) == 0x40022070UL);
CHECK(library_masks, FLASH_SDKCFR_START_Msk == 0x7FUL && FLASH_SDKCFR_END_Msk == 0x7F00UL);

/* UM tables 8-4, 10 RTC register list, SYSCTRL APBEN2. */
CHECK(ports, GPIOA_BASE == 0x48000000UL && GPIOB_BASE == 0x48000100UL);
CHECK(direction, offsetof(GPIO_TypeDef, DIR) == 0);
CHECK(analog, offsetof(GPIO_TypeDef, ANALOG) == 0x1cUL);
CHECK(inputs, offsetof(GPIO_TypeDef, IDR) == 0x50UL);
CHECK(rtc_clock, offsetof(SYSCTRL_TypeDef, APBEN2) == 0x34UL && SYSCTRL_APBEN2_RTC_Msk == 2UL);
CHECK(rtc_base, RTC_BASE == 0x40004400UL && offsetof(RTC_TypeDef, CR0) == 4);
CHECK(rtc_format, RTC_CR0_START_Msk == 0x80UL && RTC_CR0_H24_Msk == 8UL);
CHECK(rtc_date, offsetof(RTC_TypeDef, DATE) == 0x14UL);
CHECK(rtc_time, offsetof(RTC_TypeDef, TIME) == 0x18UL);

/* C1-0266 Rev A1.4 SPI and GPIO path, UM sections 8, 17. */
#include "c1_panel.h"
CHECK(spi_base, SPI_BASE == 0x40000800UL && SYSCTRL_APBEN1_SPI1_Msk == 4UL);
CHECK(spi_regs, offsetof(SPI_TypeDef, ISR) == 0x14 && offsetof(SPI_TypeDef, DR) == 0x1c);
CHECK(spi_flags, SPI_ISR_BUSY_Msk == 0x100UL && SPI_ISR_TXE_Msk == 1UL);
CHECK(port_controls, offsetof(GPIO_TypeDef, BSRR) == 0x5c && offsetof(GPIO_TypeDef, BRR) == 0x58);
CHECK(display_ram, sizeof(PH_C1Panel) + sizeof(PH_App) - C1_BYTES <= 360);
#ifdef PH_C1_BATCH
CHECK(stripe, C1_BYTES == 912 && C1_STRIDE * C1_LINES == 5624);
#else
CHECK(stripe, C1_BYTES == 152 && C1_STRIDE * C1_LINES == 5624);
#endif

/* SWD diagnostic samples, first 48 bytes of PH_App, Arm short enums. */
CHECK(scheduler_start, offsetof(PH_App, display) == 0);
CHECK(scheduler_time, sizeof(PH_Time) == 20 && offsetof(PH_Scheduler, pending) == 20);
CHECK(scheduler_state, sizeof(PH_State) == 1 && offsetof(PH_Scheduler, state) == 40);
CHECK(scheduler_fault, sizeof(PH_Fault) == 1 && offsetof(PH_Scheduler, last_fault) == 41);
CHECK(scheduler_since, offsetof(PH_Scheduler, since_ms) == 44);

CHECK(c1_buttons, GPIOB_BASE == 0x48000100UL && GPIOB_IRQn == 6);
CHECK(c1_switches, offsetof(GPIO_TypeDef, FALLIE) == 0x28 &&
      offsetof(GPIO_TypeDef, RISEIE) == 0x24 && offsetof(GPIO_TypeDef, ICR) == 0x38);
CHECK(c1_cold, offsetof(SYSCTRL_TypeDef, RESETFLAG) == 0x4c && SYSCTRL_RESETFLAG_POR_Msk == 1);
CHECK(c1_access, RTC_CR1_WINDOW_Msk == 2 && RTC_CR1_ACCESS_Msk == 1 &&
      RTC_CR1_WAIT_Msk == 4 && RTC_DATE_WEEK_Pos == 24);
CHECK(c1_mode, offsetof(PH_C1Panel, mode) == 68 && offsetof(PH_C1Panel, stage) == 84);
CHECK(c1_alarm, offsetof(PH_App, alarm_armed) == 100 && offsetof(PH_App, rtc_valid) == 101);
CHECK(c1_recovery, offsetof(PH_C1Panel, failures) == C1_BYTES+112 &&
      offsetof(PH_C1Panel, failed_stage) == C1_BYTES+116 &&
      offsetof(PH_C1Panel, reset_attempts) == C1_BYTES+120 &&
      offsetof(PH_C1Panel, failed_at) == C1_BYTES+124 &&
      offsetof(PH_C1Panel, reset_phase) == C1_BYTES+128);
