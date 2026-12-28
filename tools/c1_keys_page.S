/* CW32L010 UM Rev 1.2 section 7.5. C1 A1.4 commissioning only.
 * No Flash loader call table or chip erase. SRAM only, IRQs masked.
 * Cmd: page and inverse, armed token, descending count, result.
 * 20 is the initial non-programming handshake. 19..0 run one page each.
 * Return by debug halt. Never continue through the breakpoint.
 */
.syntax unified
.cpu cortex-m0plus
.thumb
.section .text,"ax",%progbits
.global entry, stopped, park
.thumb_func
entry:
    cpsid i
    ldr r4, =0x20000200
    ldr r5, [r4]
    ldr r0, [r4, #4]
    mvns r0, r0
    cmp r0, r5
    bne rejected
    .ifdef C1_SLEEP_1
    cmp r5, #2
    .else
    .ifdef C1_MINUTE_9_10
    cmp r5, #11
    .else
    cmp r5, #20
    .endif
    .endif
    bhi rejected
    ldr r1, [r4, #8]
    cmp r1, #0x5c
    bne rejected
    ldr r0, [r4, #12]
    subs r0, #1
    cmp r0, r5
    bne rejected
    movs r0, #0
    str r0, [r4, #8]
    str r0, [r4, #16]
    str r0, [r4, #12]
    ldr r7, =0x40022000
    ldr r6, =0x5a5a0000
    ldr r1, [r7]
    ldr r0, [r7, #8]
    orrs r1, r0
    ldr r0, [r7, #36]
    orrs r1, r0
    ldr r0, [r7, #32]
    orrs r1, r0
    bne rejected
    .ifdef C1_SLEEP_1
    cmp r5, #2      /* handshake only */
    beq success
    cmp r5, #1
    beq erase
    .else
    .ifdef C1_MINUTE_9_10
    cmp r5, #11
    beq success
    cmp r5, #9
    bhs erase
    .else
    cmp r5, #20
    beq success
    b erase
    .endif
    .endif
rejected:
    movs r0, #1
    b finish
erase:
    lsls r5, r5, #9
    ldr r4, =0x20000400
    movs r3, #2
    bl mode
    movs r0, #0x55
    str r0, [r5]
    bl ready
    bl lock_read
    movs r3, #0
blank:
    ldr r0, [r5, r3]
    adds r0, #1
    bne not_blank
    adds r3, #4
    lsrs r1, r3, #9
    beq blank
    movs r3, #1
    bl mode
    movs r3, #0
write_word:
    ldr r2, [r4, r3]
    adds r0, r2, #1
    beq skip
    str r2, [r5, r3]
    bl ready
skip:
    adds r3, #4
    lsrs r1, r3, #9
    beq write_word
    bl lock_read
    movs r3, #0
verify:
    ldr r0, [r5, r3]
    ldr r1, [r4, r3]
    cmp r0, r1
    bne mismatch
    adds r3, #4
    lsrs r1, r3, #9
    beq verify
    lsrs r5, r5, #9
success:
    ldr r1, =0x20000200
    str r5, [r1, #12]
    movs r0, #0xa5
    b finish

/* r3=2 erase or 1 program, only one 8-page group enabled at a time */
mode:
    adds r0, r6, r3
    str r0, [r7]
    ldr r0, [r7]
    cmp r0, r3
    bne bad_mode
    .ifdef C1_SLEEP_1
    movs r1, #1    /* page 1 only, in group 0 */
    nop
    .else
    .ifdef C1_MINUTE_9_10
    movs r1, #2    /* Only pages 9 and 10, both in group 1 */
    nop
    .else
    lsrs r2, r5, #12
    movs r1, #1
    lsls r1, r2     /* 1 << (page / 8), including group 2 */
    .endif
    .endif
    adds r0, r6, r1
    str r0, [r7, #8]
    ldr r0, [r7, #8]
    cmp r0, r1
    bne bad_mode
    bx lr
ready:
    movs r1, #1
    lsls r1, r1, #17
wait_busy:
    ldr r0, [r7, #36]
    cmp r0, #0
    beq done
    lsls r0, r0, #26
    bpl controller_error
    subs r1, #1
    bne wait_busy
    movs r0, #2
    b finish
lock_read:
    str r6, [r7, #8]
    str r6, [r7]
    ldr r1, [r7, #8]
    ldr r0, [r7]
    orrs r1, r0
    bne bad_lock
done:
    bx lr
controller_error:
    movs r0, #3
    b safe
bad_mode:
    movs r0, #4
safe:
    str r6, [r7, #8]
    str r6, [r7]
    b finish
bad_lock:
    movs r0, #5
    b finish
not_blank:
    movs r0, #6
    b finish
mismatch:
    movs r0, #7
finish:
    ldr r1, =0x20000200
    str r0, [r1, #16]
    dsb
stopped:
    bkpt #0
park:
    b park
    .ltorg
