/* Test the production state machine on host-only dummy registers. The
 * real SPI bus, drive waveforms, panel and power source are not modeled. */
#include <assert.h>
#include <stdio.h>
#include "../firmware/c1_panel.c"

static uint32_t ms;
static bool high;
static uint32_t clock_ms(void *ctx) { (void)ctx; return ms; }
bool ph_c1_epd_busy_level(bool *level) { *level=high; return true; }

#ifndef PH_C1_BATCH
static PH_App driver;
static uint32_t completed_bytes;
static bool selected, wrote;
static int data_type;
static unsigned sent_group[27];
static void send_byte(unsigned v)
{
    assert(selected && !wrote && data_type>=0 && completed_bytes<27);
    sent_group[completed_bytes] = v | (unsigned)data_type;
    wrote = true;
}
#define C1_CONFIG_HOST
#define original_status status
#define SELECT_BYTE() do { assert(!selected); selected=true; data_type=-1; } while (0)
#define END_BYTE() do { assert(selected && wrote); selected=false; wrote=false; } while (0)
#define SET_CMD() (data_type=0)
#define SET_DATA() (data_type=256)
#define WRITE_BYTE(v) send_byte(v)
#include "../firmware/c1_config_trial.c"

static struct { uint32_t CR0, CR1, SR; } lvd;
static unsigned stopped;
#ifdef PH_C1_MINUTE
#define C1_GUARD_RECOVERY
#define C1_GUARD_DETAIL
#define C1_GUARD_FIELDS
#define C1_GUARD_LIGHT
#define normal_sleep sleep_event
static unsigned wake_pending;
#define work_pending() wake_pending
static unsigned resumed;
#define guard_resume() (++resumed)
#endif
#define C1_GUARD_HOST
#define CW_LVD (&lvd)
#define guard_now ms
#define guard_stop() (++stopped)
#include "../firmware/c1_guard_trial.c"

static int guard_minute;
#ifdef C1_GUARD_LIGHT
static unsigned reads, pulses, inject;
#endif
static bool guard_time(void *ctx, PH_Time *out)
{
    (void)ctx;
#ifdef C1_GUARD_LIGHT
    ++reads;
#endif
    *out = (PH_Time){2026,12,19,22,guard_minute};
    return true;
}
static bool guard_arm(void *ctx) { (void)ctx; return true; }
static void guard_sleep(void *ctx, bool timed, uint32_t deadline)
{
    (void)ctx;
    if (timed) ms = deadline;
#ifdef C1_GUARD_LIGHT
    if (inject) {
        ++pulses;
        if (inject==1 && pulses==32) { lvd.CR1=0x100; lvd.SR=2; }
        if (inject==2 && pulses==8) high=true;
        if (inject==3 && pulses==4) wake_pending=1;
    }
#endif
}

#ifdef C1_GUARD_LIGHT
static void power_wait_test(unsigned scenario)
{
    PH_App a;
    PH_C1Panel p;
    PH_Rtc rtc={.read=guard_time,.arm_next_minute=guard_arm};
    PH_Power power={NULL,clock_ms,guard_sleep};
    assert(ph_c1_init(&a,&p,rtc,power,35000,500));
    a.panel.status=c1_trial_guard;
    a.power.sleep_until_event=c1_power_wait;
    a.display.state=PH_IN_FLIGHT;
    a.display.retry_used=true;
    p.mode=PH_FULL;
    p.active=p.owned=true;
    p.stage=POWER_WAIT;
    p.command=4;
    ms=UINT32_MAX-20U;
    guard=(GuardLog){.active=1,.start=ms-80};
    a.display.since_ms=ms-90;
    p.wait_start=ms;
    p.due=ms+1;
    high=false;
    stopped=reads=pulses=wake_pending=0;
    lvd.CR0=0x121;
    lvd.CR1=lvd.SR=0;
    inject=scenario;
    assert(ph_c1_wake(&a,&p,PH_WAKE)==PH_IN_FLIGHT);
    if (scenario==1) {
        assert(guard.power_checks==16 && pulses==16 && reads==1);
        assert(ph_c1_wake(&a,&p,PH_WAKE)==PH_IN_FLIGHT);
        assert(guard.power_checks==32 && pulses==32 && reads==2);
        assert(guard.reason==1 && guard.sr==2 && guard.at-p.wait_start==32);
        assert(!guard.active && !lvd.CR0 && stopped==1 && !guard.completed);
        assert(ph_c1_wake(&a,&p,PH_WAKE)==PH_STOPPED && !p.active && !p.owned);
    } else if (scenario==2) {
        assert(p.stage==OLD_FRAME && pulses==8 && guard.power_checks==8 && !guard.reason);
    } else {
        assert(wake_pending && pulses==4 && guard.power_checks==3 && !guard.reason);
    }
    inject=wake_pending=lvd.CR0=lvd.CR1=lvd.SR=0;
}
#endif

static void guard_trial(unsigned failure)
{
    PH_App a;
    PH_C1Panel p;
    PH_Time prev = {2026,12,19,22,9};
    PH_Rtc rtc = {.read=guard_time,.arm_next_minute=guard_arm};
    PH_Power power = {NULL,clock_ms,guard_sleep};
    guard = (GuardLog){0};
    guard_minute=10;
    stopped = lvd.CR0 = lvd.CR1 = lvd.SR = 0;
    ms = UINT32_MAX - 35U;
    assert(ph_c1_init(&a,&p,rtc,power,35000,500));
    a.display.last_success = p.visible = prev;
    a.panel.status = c1_trial_guard;
#ifdef C1_GUARD_RECOVERY
    resumed=0;
    a.display.state=failure>=7 ? PH_STOPPED : PH_RECOVER;
    a.display.retry_used=failure>=7;
    high=true;
    gpio_regs.ANALOG &= ~(uint32_t)PINS;
    gpio_regs.DIR=GPIO_PIN_1;
    assert(!ph_c1_screen_ready(&p,&a.display,true));
    ms+=10;
    assert(!ph_c1_screen_ready(&p,&a.display,false));
    ms+=10;
    assert(ph_c1_screen_ready(&p,&a.display,false));
    assert(ph_c1_wake(&a,&p,PH_FORCE_REFRESH)==PH_IN_FLIGHT);
    assert(p.stage==CONFIGURE && p.mode==PH_FULL && !p.config);
#else
    assert(ph_c1_wake(&a,&p,PH_MINUTE)==PH_IN_FLIGHT);
    assert(p.stage==RESET_HIGH);
#endif
    assert(ph_c1_wake(&a,&p,PH_WAKE)==PH_IN_FLIGHT);
    assert(guard.active && !guard.samples && ms==guard.start+50U);
    assert(lvd.CR0==0x121 && !p.config);
    for (unsigned i=0;i<350 && a.display.state==PH_IN_FLIGHT;++i) {
        high = p.stage!=REFRESH_WAIT || p.saw_busy;
#ifdef C1_GUARD_DETAIL
        /* The field record had two clean status reads and a stop during
         * CONFIGURE. Either control mismatch used to yield the same trace. */
        if (failure==5 || failure==6) spi_regs.ISR=guard.samples==1 ? 0U : SPI_ISR_TXE_Msk;
        if (guard.samples==2) {
            if (failure==5) lvd.CR0=0x120;
            if (failure==6) lvd.CR1=0x10;
        }
#endif
        if (p.stage==POWER_WAIT && p.tx==IDLE) {
            if (failure==1) lvd.SR=2;
            if (failure==2) { high=false; ms=p.wait_start+10000U; }
            if (failure==3) lvd.SR=1;
            if (failure==4) ms=guard.start+32000U;
#ifdef C1_GUARD_FIELDS
            if (failure>=7) {
                lvd.CR1=0x100U;
                if (failure==8) lvd.SR=2;
                if (failure==9) lvd.CR1|=0x10U;
                if (failure==10) lvd.SR=1;
                if (failure==11) lvd.CR1|=0x200U;
            }
#endif
        }
        ph_c1_wake(&a,&p,PH_WAKE);
#ifdef C1_GUARD_FIELDS
        if (failure>=7) lvd.CR1=0;
#endif
    }
    assert(!guard.active && !lvd.CR0 && !p.active && !p.owned);
#ifdef C1_GUARD_DETAIL
    if (failure==5 || failure==6) {
        assert(guard.samples==2 && guard.reason==3 && guard.sr==0 && guard.site==2);
        assert(guard.stage==CONFIGURE && guard.command==0 && !guard.completed);
        assert(guard.cr0==(failure==5 ? 0x120U : 0x121U));
        assert(guard.cr1==(failure==6 ? 0x10U : 0U));
        assert(stopped==1 && !resumed && a.display.state==PH_STOPPED);
        assert(!p.owned && !p.active && !lvd.CR0 && a.rtc_valid);
        lvd.CR1=0;
        return;
    }
#ifdef C1_GUARD_FIELDS
    if (failure>=7) {
        assert(guard.first_stage==POWER_WAIT && guard.reserved_hits);
        assert(guard.first_sr==(failure==8 ? 2U : (failure==10 ? 1U : 0U)));
        if (failure!=7) assert(guard.sr==guard.first_sr && guard.cr0==0x121U);
        failure=failure==7 ? 0 : (failure==8 ? 1 : 3);
    }
#endif
#endif
    assert(!lvd.CR1 && guard.samples && guard.reason==failure && a.rtc_valid);
    if (failure) {
        assert(stopped==1 && guard.stage==POWER_WAIT && guard.command==4);
        assert(a.display.last_success.minute==9 && p.failures==1 && p.failed_stage==POWER_WAIT);
#ifdef C1_GUARD_RECOVERY
        assert(a.display.state==PH_STOPPED && p.reset_attempts==1 && !resumed);
#else
        assert(a.display.state==PH_RECOVER && !p.reset_attempts);
#endif
        assert(!guard.completed && c1_trial_guard(&p)==PH_PANEL_ERROR && stopped==1);
    } else {
        assert(guard.completed==1 && !stopped && !p.failures);
        assert(a.display.state==PH_IDLE && a.display.last_success.minute==10);
#ifdef C1_GUARD_RECOVERY
#ifdef C1_GUARD_ONCE
        assert(!resumed && !p.active && !p.owned);
        assert(!stopped && !lvd.CR0 && !lvd.CR1 && !guard.active);
        return;
#endif
        assert(resumed==1 && !p.active && !p.owned);
        assert(ph_c1_wake(&a,&p,PH_MINUTE)==PH_IDLE); /* pending minute deduplicated */
        ++guard_minute;
        assert(ph_c1_wake(&a,&p,PH_MINUTE)==PH_IN_FLIGHT && p.mode==PH_PARTIAL);
        for (unsigned i=0;i<350 && a.display.state==PH_IN_FLIGHT;++i) {
            high = p.stage!=REFRESH_WAIT || p.saw_busy;
            ph_c1_wake(&a,&p,PH_WAKE);
        }
        assert(a.display.last_success.minute==11 && guard.completed==2 && resumed==1);
        assert(!stopped && !lvd.CR0 && !lvd.CR1 && !guard.active);
#endif
    }
    lvd.SR=0;
}

static void config_trial(void)
{
    PH_C1Panel p = {.platform={.monotonic_ms=clock_ms}};
    driver.panel.status = c1_trial_config;
    assert(start(&p,(PH_Time){2026,12,19,21,40},PH_FULL)==PH_PANEL_STARTED);
    high = true;
    bool stall = false;
    for (unsigned i=0;i<150 && !(p.stage==POWER_WAIT && !p.tx);++i) {
        ms = p.due;
        if (p.tx==COMMAND_END && !stall) {
            spi_regs.ISR |= SPI_ISR_BUSY_Msk;
            assert(c1_trial_config(&p)==PH_PANEL_BUSY && selected && !completed_bytes);
            spi_regs.ISR = SPI_ISR_TXE_Msk;
            assert(p.due==ms+1);
            ms = p.due;
            stall = true;
        }
        assert(driver.panel.status(&p)==PH_PANEL_BUSY);
    }
    const unsigned reference[] = {
        0,0x1f3,0x10e, 1,0x103,0x100,0x13f,0x13f,0x103, 6,0x117,0x117,0x117,
        0x61,0x198,0x101,0x128, 0x30,0x11a, 0x60,0x122, 0x82,0x113, 3,0x110, 0x50,0x197
    };
    assert(stall && !selected && completed_bytes==27);
    assert(!memcmp(sent_group,reference,sizeof reference));
    assert(p.stage==POWER_WAIT && p.command==4 && !p.tx);
    high=false;
    ms=p.wait_start+10000U;
    assert(driver.panel.status(&p)==PH_PANEL_ERROR && p.failed_stage==POWER_WAIT);
    assert(driver.panel.status==status && !p.owned && !p.active);
    puts("PASS startup trial: 9 commands, 18 data bytes, individual CS, BUSY and rollback");
}
#endif

static void advance(PH_C1Panel *p, unsigned target)
{
    for (unsigned steps=0;steps<256;++steps) {
        if (p->stage == target && (p->tx == IDLE || target==OLD_FRAME ||
                                   target==NEW_FRAME || target==FINISH)) return;
        ms = p->due;
        high = p->stage != REFRESH_WAIT || p->saw_busy;
        assert(status(p) == PH_PANEL_BUSY);
    }
    assert(0 && "stage not reached");
}

static void timeout_at(PH_C1Panel *p, unsigned stage)
{
    advance(p,stage);
    high=false;
    ms=p->wait_start+10000U;
    assert(status(p)==PH_PANEL_ERROR);
    assert(!p->active && !p->owned && p->failed_stage==stage);
}

static void recover(PH_C1Panel *p)
{
    PH_Scheduler s={.state=PH_RECOVER};
    high=true;
    assert(!ph_c1_screen_ready(p,&s,true));
    ms+=10;
    assert(!ph_c1_screen_ready(p,&s,false));
    ms+=10;
    assert(ph_c1_screen_ready(p,&s,false));
    assert(s.force_full && s.retry_used);
}

static void compare_plane(PH_C1Panel *p, unsigned stage, PH_Time frame, PH_Field field)
{
    advance(p,stage);
    int limit=p->area.end_line;
    for (int i=p->area.line;i<limit;i+=C1_STRIPE) {
        uint8_t expected[C1_BYTES];
        int rows=limit-i<C1_STRIPE ? limit-i : C1_STRIPE;
        ms=p->due;
        assert(status(p)==PH_PANEL_BUSY);
        assert(p->command==(stage==OLD_FRAME ? 0x10 : 0x13));
        size_t n=c1_pixels_field(frame,field,PH_FULL,i,rows,expected,sizeof expected);
        assert(n>0 && p->len==n && !memcmp(p->bytes,expected,n));
    }
}

static void finish(PH_C1Panel *p)
{
    advance(p,FINISH);
    ms=p->due;
    assert(status(p)==PH_PANEL_DONE);
}

int main(void)
{
    sys_regs.AHBEN=SYSCTRL_AHBEN_GPIOA_Msk;
    gpio_regs.IDR=CS;
    spi_regs.ISR=SPI_ISR_TXE_Msk;
#ifndef PH_C1_BATCH
    config_trial();
    for (unsigned i=0;i<=4;++i) guard_trial(i);
#ifdef C1_GUARD_DETAIL
    guard_trial(5);
    guard_trial(6);
    puts("PASS both CONFIGURE control mismatches preserve their distinct evidence");
#ifdef C1_GUARD_FIELDS
    for (unsigned i=7;i<=11;++i) guard_trial(i);
    puts("PASS stopped clock view, CR1 bit 8, simultaneous low VDD, invalid control and status");
#ifdef C1_GUARD_LIGHT
    for (unsigned i=1;i<=3;++i) power_wait_test(i);
    puts("PASS 32 power polls, two calendar snapshots, stop at +32 ms, BUSY ready and IRQ wake");
#endif
#endif
#endif
    puts("PASS guarded 22:09 to 22:10, low VDD, BUSY timeout, detector fault and deadline");
#endif
    PH_Time before={2026,12,16,21,8}, after={2026,12,16,21,9};
    PH_C1Panel p={.platform={.monotonic_ms=clock_ms},.visible=before};
    assert(start(&p,after,PH_PARTIAL)==PH_PANEL_STARTED);
    timeout_at(&p,POWER_WAIT);
    /* No 0x12. The clock face still shows the previous minute. */
    assert(ph_valid(p.visible) && p.visible.minute==8);
    recover(&p);
    assert(start(&p,after,PH_FULL)==PH_PANEL_STARTED && p.mode==PH_FULL);
    compare_plane(&p,OLD_FRAME,before,PH_CLOCK);
    compare_plane(&p,NEW_FRAME,after,PH_CLOCK);
    finish(&p);
    /* Entering year edit should only add a line, never change the digit. */
    p.requested_field=PH_YEAR;
    assert(start(&p,after,PH_FULL)==PH_PANEL_STARTED && p.mode==PH_PARTIAL);
    assert(p.area.end_line==152);
    compare_plane(&p,OLD_FRAME,after,PH_CLOCK);
    compare_plane(&p,NEW_FRAME,after,PH_YEAR);
    finish(&p);
    p.requested_field=PH_MONTH;
    assert(start(&p,after,PH_FULL)==PH_PANEL_STARTED);
    timeout_at(&p,POWER_WAIT);
    recover(&p);
    assert(start(&p,after,PH_FULL)==PH_PANEL_STARTED);
    assert(p.mode==PH_FULL && p.area.end_line==C1_LINES);
    compare_plane(&p,OLD_FRAME,after,PH_YEAR);
    compare_plane(&p,NEW_FRAME,after,PH_MONTH);
    /* An interrupted 0x12 no longer has a reliable old plane. */
    timeout_at(&p,REFRESH_WAIT);
    assert(!ph_valid(p.visible));
    recover(&p);
    assert(start(&p,after,PH_FULL)==PH_PANEL_STARTED && p.mode==PH_FULL);
    advance(&p,OLD_FRAME);
    assert(status(&p)==PH_PANEL_BUSY);
    for (size_t i=0;i<p.len;++i) assert(p.bytes[i]==0xff);
    finish(&p);
    assert(p.visible_field==PH_MONTH && p.failures==3);
    puts("PASS C1 pre-refresh frame retention, forced full edit recovery, uncertain frame after refresh");
    return 0;
}
