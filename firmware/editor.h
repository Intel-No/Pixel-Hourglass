#ifndef PH_EDITOR_H
#define PH_EDITOR_H
#include "core.h"

typedef enum { PH_CLOCK, PH_YEAR, PH_MONTH, PH_DAY, PH_HOUR, PH_MINUTES, PH_SMILE } PH_Field;
typedef enum { KEY_NONE, SET_SHORT, BACK_SHORT, SET_LONG, BACK_LONG } PH_Key;
typedef enum { EDIT_NONE, EDIT_REDRAW, EDIT_SAVE, EDIT_FULL } PH_Action;
typedef struct { PH_Time draft; PH_Field field; bool cold; } PH_Editor;
typedef struct {
    uint32_t changed, pressed;
    unsigned raw, stable;
    bool consumed;
} PH_Keys;

/* Bit 0 = SET depressed, bit 1 = BACK depressed. */
PH_Key ph_key_event(PH_Keys *s, unsigned mask, uint32_t now);
void ph_cold_editor(PH_Editor *e);
PH_Action ph_edit(PH_Editor *e, PH_Key key, PH_Time now);
bool ph_draw_field(PH_Time t, PH_Field field, PH_Rect rect, void *ctx);
bool ph_rtc_words(PH_Time t, uint32_t *date, uint32_t *time);
#endif
