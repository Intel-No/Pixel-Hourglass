/* Host only. One 400 x 200, 1-bit, MSB-first frame per input line. */
#include "../firmware/refresh.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifdef NDEBUG
#error Tests need assertions enabled
#endif
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static unsigned char frame[PH_HEIGHT][PH_ROW_BYTES];
static unsigned char visible[PH_HEIGHT][PH_ROW_BYTES];

/* Apply only the scheduled region, one row at a time, without clearing the
 * simulated screen. The independent rectangle renderer checks the composite. */
static PH_PanelResult apply_rows(void *ctx, PH_Time t, PH_Refresh mode)
{
    (void)ctx;
    PH_Window area;
    if (!ph_window(mode, &area)) return PH_PANEL_ERROR;
    for (int row = 0; row < area.height; ++row) {
        uint8_t *dst = &visible[area.y + row][area.x / 8];
        if (!ph_draw_update(t, mode, row, 1, dst, (size_t)area.width / 8))
            return PH_PANEL_ERROR;
    }
    return PH_PANEL_DONE;
}

static PH_PanelResult unexpected_status(void *ctx)
{
    (void)ctx;
    return PH_PANEL_ERROR;
}

static void paint(int x, int y, int w, int h, void *unused)
{
    (void)unused;
    assert(w > 0 && h > 0 && x >= 0 && y >= 0 && x+w <= 400 && y+h <= 200);
    for (int j = y; j < y+h; ++j)
        for (int i = x; i < x+w; ++i)
            frame[j][i/8] |= (unsigned char)(128u >> (i%8));
}

int main(void)
{
    PH_Time t;
    PH_Scheduler s;
    PH_Panel p = {NULL, apply_rows, unexpected_status};
    if (!ph_scheduler_init(&s,100)) return 5;
#ifdef _WIN32
    if (_setmode(_fileno(stdout), _O_BINARY) == -1) return 1;
#endif
    while (scanf("%d %d %d %d %d", &t.year, &t.month, &t.day, &t.hour, &t.minute) == 5) {
        if (ph_step(&s, &p, t, false, 0) != PH_IDLE) return 6;
        /* The glass holds the last scheduled frame between five-minute
         * boundaries. Check it separately from the full set of UI samples. */
        memset(frame, 0, sizeof frame);
        if (!ph_draw(s.last_success, paint, NULL)) return 2;
        if (memcmp(visible, frame, sizeof frame)) return 7;
        memset(frame, 0, sizeof frame);
        if (!ph_draw(t, paint, NULL)) return 2;
        if (fwrite(frame, 1, sizeof frame, stdout) != sizeof frame) return 3;
    }
    return feof(stdin) && fflush(stdout) == 0 ? 0 : 4;
}
