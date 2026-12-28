#include "editor.h"

PH_Key ph_key_event(PH_Keys *s, unsigned mask, uint32_t now)
{
    if (mask != s->raw) {
        s->raw = mask;
        s->changed = now;
        if (mask == 3 || (s->stable && mask && s->stable != mask))
            s->consumed = true; /* suppress chords until a stable release */
    }
    if (now-s->changed < 30U) return KEY_NONE;
    if (s->stable != mask) {
        unsigned prior = s->stable;
        s->stable = mask;
        if (!mask) {
            bool sent = s->consumed;
            s->consumed = false;
            if (!sent && prior) return prior == 1 ? SET_SHORT : BACK_SHORT;
        } else s->pressed = s->changed;
    }
    if (!mask) s->consumed = false;
    if (mask && !s->consumed && now-s->pressed >= 1000U) {
        s->consumed = true;
        return mask == 1 ? SET_LONG : BACK_LONG;
    }
    return KEY_NONE;
}

/* Editable seed only. Never publish or start a clock from it automatically. */
void ph_cold_editor(PH_Editor *e)
{
    *e = (PH_Editor){{2026,12,15,0,0},PH_YEAR,true};
}

static int step(int value, int low, int high, int delta)
{
    value += delta;
    return value > high ? low : value < low ? high : value;
}

PH_Action ph_edit(PH_Editor *e, PH_Key key, PH_Time now)
{
    if (key == KEY_NONE || e->field == PH_SMILE) return EDIT_NONE;
    if (e->field == PH_CLOCK) {
        if (key == BACK_LONG) return EDIT_FULL;
        if (key != SET_LONG || !ph_valid(now)) return EDIT_NONE;
        *e = (PH_Editor){now,PH_YEAR,false};
        return EDIT_REDRAW;
    }
    if (key == BACK_LONG) {
        if (e->cold) {
            ph_cold_editor(e);
            return EDIT_FULL; /* no running clock to return to */
        }
        *e = (PH_Editor){0};
        return EDIT_FULL;
    }
    if (key == SET_LONG) {
        if (e->field == PH_MINUTES) return EDIT_SAVE; /* only exit on RTC success */
        e->field = (PH_Field)(e->field+1);
        return EDIT_REDRAW;
    }
    if (key != SET_SHORT && key != BACK_SHORT) return EDIT_NONE;
    int delta = key == SET_SHORT ? 1 : -1;
    PH_Time *t = &e->draft;
    switch (e->field) {
    case PH_YEAR: t->year = step(t->year,2000,2099,delta); break;
    case PH_MONTH: t->month = step(t->month,1,12,delta); break;
    case PH_DAY: t->day = step(t->day,1,ph_month_days(t->year,t->month),delta); break;
    case PH_HOUR: t->hour = step(t->hour,0,23,delta); break;
    case PH_MINUTES: t->minute = step(t->minute,0,59,delta); break;
    default: return EDIT_NONE;
    }
    int last = ph_month_days(t->year,t->month);
    if (t->day > last) t->day = last;
    return EDIT_REDRAW;
}

static uint32_t bcd(int value) { return (uint32_t)((value/10)*16 + value%10); }

bool ph_rtc_words(PH_Time t, uint32_t *date, uint32_t *time)
{
    if (!date || !time || date==time || !ph_valid(t)) return false;
    *date = (uint32_t)ph_weekday(t)<<24 | bcd(t.year-2000)<<16 |
            bcd(t.month)<<8 | bcd(t.day);
    *time = bcd(t.hour)<<16 | bcd(t.minute)<<8; /* confirmed save resets seconds */
    return true;
}
