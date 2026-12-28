#ifndef PH_CORE_H
#define PH_CORE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { PH_WIDTH = 400, PH_HEIGHT = 200, PH_ROW_BYTES = PH_WIDTH / 8 };
typedef struct { int year, month, day, hour, minute; } PH_Time;
typedef enum { PH_NONE, PH_PARTIAL, PH_FULL } PH_Refresh;
typedef void (*PH_Rect)(int x, int y, int w, int h, void *ctx);

bool ph_valid(PH_Time t);
int ph_days(int year);
int ph_month_days(int year, int month); /* 0 if invalid month */
int ph_ordinal(PH_Time t);  /* 1-based, -1 for invalid input */
int ph_weekday(PH_Time t);  /* Sunday = 0, -1 for invalid input */
/* Leaves *time unchanged for invalid input or at 2099-12-31 23:59. */
bool ph_next_minute(PH_Time *time);

/* Interval 1 updates just the minute window. Larger intervals group full
 * updates by wall clock. Nonpositive intervals request full updates. */
PH_Refresh ph_refresh(PH_Time now, const PH_Time *last_success, bool force, int full_interval);

/* Emit black rectangles onto a cleared logical canvas. */
bool ph_draw(PH_Time t, PH_Rect rect, void *ctx);
/* Render contiguous logical rows. MSB first, 1 = ink, no panel-specific encoding. */
bool ph_draw_band(PH_Time t, int first, int rows, uint8_t *data, size_t capacity);
/* Byte-aligned logical update region. Partial is available for explicit
 * same-hour minute changes. The panel adapter still owns native pixel mapping. */
typedef struct { int x, y, width, height; } PH_Window;
bool ph_window(PH_Refresh mode, PH_Window *out);
/* first is relative to the window, not to the full logical canvas. */
bool ph_draw_update(PH_Time t, PH_Refresh mode, int first, int rows,
                    uint8_t *data, size_t capacity);
#endif
