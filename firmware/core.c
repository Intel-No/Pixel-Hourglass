#include "core.h"

static bool leap(int year)
{
    return year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
}

int ph_days(int year)
{
    return leap(year) ? 366 : 365;
}

int ph_month_days(int year, int month)
{
    if (month < 1 || month > 12) return 0;
    static const uint8_t lengths[] = {31,28,31,30,31,30,31,31,30,31,30,31};
    return lengths[month - 1] + (month == 2 && leap(year));
}

bool ph_valid(PH_Time t)
{
    return t.year >= 2000 && t.year <= 2099 && t.month >= 1 && t.month <= 12 &&
           t.day >= 1 && t.day <= ph_month_days(t.year, t.month) &&
           t.hour >= 0 && t.hour < 24 && t.minute >= 0 && t.minute < 60;
}

int ph_ordinal(PH_Time t)
{
    if (!ph_valid(t)) return -1;
    int n = t.day;
    for (int m = 1; m < t.month; ++m) n += ph_month_days(t.year, m);
    return n;
}

int ph_weekday(PH_Time t)
{
    int n = ph_ordinal(t);
    if (n < 0) return -1;
    /* 2000-01-01 was Saturday. Within 2000..2099 every fourth year is leap. */
    int years = t.year - 2000;
    /* 365 mod 7 = 1. Keep the intermediate sum small even on a 16-bit int. */
    return (n + 5 + years + (years + 3) / 4) % 7;
}

bool ph_next_minute(PH_Time *time)
{
    if (!time || !ph_valid(*time)) return false;
    PH_Time t = *time;
    if (++t.minute == 60) {
        t.minute = 0;
        if (++t.hour == 24) {
            t.hour = 0;
            if (++t.day > ph_month_days(t.year, t.month)) {
                t.day = 1;
                if (++t.month > 12) {
                    t.month = 1;
                    if (++t.year > 2099) return false;
                }
            }
        }
    }
    *time = t;
    return true;
}
