#include "../firmware/editor.h"
#include "../firmware/c1_boot.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifdef NDEBUG
#error Assertions required
#endif

static unsigned char ink[200][400];
static void mark(int x,int y,int w,int h,void *unused)
{
    (void)unused;
    assert(x>=0 && x+w<=400 && y>=0 && y+h<=200);
    for (int j=y; j<y+h; ++j) memset(&ink[j][x],1,(size_t)w);
}

static void gestures(void)
{
    PH_Keys k={0};
    uint32_t now=UINT32_MAX-200;
    assert(ph_key_event(&k,1,now)==KEY_NONE);
    assert(ph_key_event(&k,0,now+12)==KEY_NONE);
    assert(ph_key_event(&k,0,now+43)==KEY_NONE);
    now+=60;
    assert(ph_key_event(&k,1,now)==KEY_NONE);
    assert(ph_key_event(&k,1,now+30)==KEY_NONE);
    assert(ph_key_event(&k,1,now+999)==KEY_NONE);
    assert(ph_key_event(&k,1,now+1000)==SET_LONG);
    assert(ph_key_event(&k,1,now+3000)==KEY_NONE);
    assert(ph_key_event(&k,0,now+3020)==KEY_NONE);
    assert(ph_key_event(&k,0,now+3050)==KEY_NONE);
    for (unsigned key=1;key<=3;++key) {
        now+=4000;
        assert(ph_key_event(&k,key,now)==KEY_NONE);
        assert(ph_key_event(&k,key,now+50)==KEY_NONE);
        assert(ph_key_event(&k,0,now+130)==KEY_NONE);
        assert(ph_key_event(&k,0,now+161)==(key==1?SET_SHORT:key==2?BACK_SHORT:KEY_NONE));
    }
    now+=4000;
    assert(ph_key_event(&k,2,now)==KEY_NONE);
    assert(ph_key_event(&k,2,now+30)==KEY_NONE);
    assert(ph_key_event(&k,2,now+1000)==BACK_LONG);
}

int main(void)
{
    /* Captured stopped clocks and retained RTC on C1 A1.4. */
    assert(c1_stopped_clock(true,0,0,0,0x3fff));
    assert(!c1_stopped_clock(false,0,0,0,0x3fff));
    assert(!c1_stopped_clock(true,0x8b,0,0,0x3fff));
    assert(!c1_stopped_clock(true,0,4,0,0x3fff));
    assert(!c1_stopped_clock(true,0,0,64,0x3fff));
    assert(!c1_stopped_clock(true,0,0,0,0));
    assert(!c1_stopped_clock(true,0x8b,0,64,0x3fff));
    PH_Editor seed;
    c1_seed_editor(&seed,0x04261217,0x083508);
    assert(seed.cold && seed.field==PH_YEAR && seed.draft.year==2026 &&
           seed.draft.month==12 && seed.draft.day==17 &&
           seed.draft.hour==8 && seed.draft.minute==35);
    c1_seed_editor(&seed,0x1000,0x120000);
    assert(seed.cold && seed.field==PH_YEAR && seed.draft.day==15 &&
           seed.draft.hour==0 && seed.draft.minute==0);
    gestures();
    PH_Editor e={0};
    PH_Time now={2028,2,29,23,59};
    assert(ph_edit(&e,SET_SHORT,now)==EDIT_NONE && e.field==PH_CLOCK);
    assert(ph_edit(&e,BACK_LONG,now)==EDIT_FULL);
    assert(ph_edit(&e,SET_LONG,now)==EDIT_REDRAW && e.field==PH_YEAR);
    assert(ph_edit(&e,SET_SHORT,now)==EDIT_REDRAW && e.draft.day==28);
    assert(ph_edit(&e,BACK_LONG,now)==EDIT_FULL && !e.field);
    assert(ph_edit(&e,SET_LONG,now)==EDIT_REDRAW && e.draft.day==29);
    for (int i=PH_MONTH;i<=PH_MINUTES;++i) {
        assert(ph_edit(&e,SET_LONG,now)==EDIT_REDRAW && (int)e.field==i);
        assert(ph_edit(&e,SET_SHORT,now)==EDIT_REDRAW);
        if (i==PH_DAY) assert(e.draft.day==1);
        if (i==PH_HOUR) assert(e.draft.hour==0);
        if (i==PH_MINUTES) assert(e.draft.minute==0);
        assert(ph_edit(&e,BACK_SHORT,now)==EDIT_REDRAW);
        assert(ph_valid(e.draft));
    }
    assert(ph_edit(&e,SET_LONG,now)==EDIT_SAVE && e.field==PH_MINUTES);
    uint32_t date, time;
    assert(ph_rtc_words(e.draft,&date,&time));
    assert(date==0x02280229U && time==0x235900U);
    assert(ph_rtc_words((PH_Time){2026,12,15,20,14},&date,&time));
    assert(date==0x02261215U && time==0x201400U);
    assert(!ph_rtc_words((PH_Time){2026,2,29,0,0},&date,&time));
    ph_cold_editor(&e);
    assert(e.cold && e.field==PH_YEAR);
    assert(ph_edit(&e,SET_SHORT,now)==EDIT_REDRAW);
    assert(ph_edit(&e,BACK_LONG,now)==EDIT_FULL && e.cold && e.draft.year==2026);
    for(int y=2000;y<2100;++y) for(int m=1;m<=12;++m) {
        e.draft=(PH_Time){y,m,ph_month_days(y,m),0,0};
        e.field=PH_MONTH;
        assert(ph_edit(&e,SET_SHORT,now)==EDIT_REDRAW && ph_valid(e.draft));
        assert(e.draft.month==m%12+1);
    }
    for (int d=1;d<=7;++d) {
        PH_Time t={2026,12,d,0,0};
        for (int field=PH_YEAR;field<=PH_MINUTES;++field) {
            memset(ink,0,sizeof ink);
            assert(ph_draw_field(t,(PH_Field)field,mark,NULL));
            int y=field>=PH_HOUR?83:124, count=0, last=0, end=0;
            for (int x=200;x<400;++x) {
                if (ink[y][x]) {++count; last=x;}
                int top=field>=PH_HOUR?34:105;
                for (int row=top;row<top+(field>=PH_HOUR?45:15);++row)
                    if (ink[row][x]) end=x;
            }
            assert(count==(field>=PH_HOUR?63:21));
            assert(last==end-(field>=PH_HOUR?90*(PH_MINUTES-field):36*(PH_DAY-field)));
        }
    }
    memset(ink,0,sizeof ink);
    assert(ph_draw_field(now,PH_SMILE,mark,NULL));
    for (int y=0;y<200;++y) for(int x=0;x<400;++x) assert(ink[y][x]==ink[y][399-x]);
    assert(ink[55][200] && ink[122][200] && !ink[100][200]);
    puts("PASS keys, rollover, calendar edit, save, cancel, RTC words, underline and smile");
    return 0;
}
