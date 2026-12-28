#ifndef PH_DRAW_INTERNAL_H
#define PH_DRAW_INTERNAL_H
#include "core.h"

/* Call with validated time and a non-null rectangle sink. */
void ph_hourglass(int hour, PH_Rect rect, void *ctx);
int ph_text_width(const char *s, int scale);
bool ph_text(const char *s, int center, int y, int scale, PH_Rect rect, void *ctx);
#endif
