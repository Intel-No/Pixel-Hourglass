/* CW32L010F8U6, UM table 2-1. Only the application Flash and SRAM.
 * Keep the final 512-byte page (including the security word area) unallocated.
 * This is a layout guard, not a programming or erase plan. */
ENTRY(Reset_Handler)
MEMORY {
    FLASH (rx) : ORIGIN = 0, LENGTH = 0xFE00
    RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 4K
}
__stack_top = ORIGIN(RAM) + LENGTH(RAM);
SECTIONS {
    .vectors : { KEEP(*(.vectors)) } > FLASH
    .text : {
        /* Thumb helpers land first. The reviewed Reset_Handler slot used to
         * be pinned at 0x158c; the five-minute refresh policy makes the code
         * slightly larger, so keep the reset handler right after .text and
         * let the linker place it instead of forcing an overlap. */
        *ltrans*.o(.text)
        *(.c1_reset)
        *(.text*) *(.rodata*) . = ALIGN(4);
    } > FLASH
    .ARM.exidx : { *(.ARM.exidx*) } > FLASH
    .data : {
        __data_start = .;
        *(.data*)
        . = ALIGN(4);
        __data_end = .;
    } > RAM AT> FLASH
    __data_load = LOADADDR(.data);
    .bss (NOLOAD) : {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(8);
        __bss_end = .;
    } > RAM
    ASSERT(ADDR(.vectors) == 0 && SIZEOF(.vectors) == 192, "Invalid vector layout")
    ASSERT(__stack_top - __bss_end >= 2048, "Insufficient stack reserve")
    /DISCARD/ : { *(.comment) *(.note*) }
}
