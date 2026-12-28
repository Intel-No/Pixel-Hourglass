#ifndef PH_C1_PIXELS_H
#define PH_C1_PIXELS_H
#include "editor.h"

/* Native coordinates, exclusive ends. A landscape column is a scanline. */
enum { C1_WIDTH = 152, C1_LINES = 296, C1_STRIDE = C1_WIDTH/8,
#ifdef PH_C1_BATCH
       /* Experimental board build. 6 x 48 + 8 native lines per plane.
        * The partial window still spans exactly 48 lines. */
       C1_STRIPE = 48,
#else
       C1_STRIPE = 8,
#endif
       C1_BYTES = C1_STRIPE*C1_STRIDE };
typedef struct { int x, end_x, line, end_line; } C1_Area;
bool c1_area(PH_Refresh mode, C1_Area *out);
/* Return the number of bytes, or zero for an invalid request.
 * Monochrome wire format: MSB first, white = 1. */
size_t c1_pixels(PH_Time t, PH_Refresh mode, int line, int count,
                 uint8_t *dst, size_t capacity);
size_t c1_pixels_field(PH_Time t, PH_Field field, PH_Refresh crop, int line, int count,
                       uint8_t *dst, size_t capacity);
#endif
