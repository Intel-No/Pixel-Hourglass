/* Host-only storage for the fields accessed by c1_panel.c.
 * No MCU layout, register addresses or electrical behavior. */
#include <stdint.h>
static struct { uint32_t APBEN1, AHBEN; } sys_regs;
static struct { uint32_t BSRR, BRR, OPENDRAIN, PUR, DIR, AFRL, ANALOG, IDR; } gpio_regs;
#define CW_SYSCTRL (&sys_regs)
#define CW_GPIOA (&gpio_regs)
#define SYSCTRL_APBEN1_SPI1_Msk 1U
#define SYSCTRL_AHBEN_GPIOA_Msk 1U
enum {
    GPIO_PIN_1 = 2, GPIO_PIN_2 = 4, GPIO_PIN_3 = 8, GPIO_PIN_4 = 16,
    GPIO_PIN_5 = 32, GPIO_PIN_6 = 64
};
