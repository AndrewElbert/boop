// main.cpp - plays the "tape" (tools/shoot.mjs) with the real screen program on a simulated ESP32-S3: every touch, every message and every
// picture step that the browser version got. It writes the same pictures, and measures what the chip had to do for them.
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "boop.h"
#include "cJSON.h"
#include "door.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

using namespace boop;

#ifndef STRIPS
#define STRIPS 2                                                                // while one strip is on its way to the display, the next one is painted
#define ROWS 20
#endif

// What the program is doing: simulator/slow/slow.c watches this place, and gives the missing lines of the caches to the right picture
extern "C" { volatile uint32_t slow_note; }

namespace {
enum { BEGINS = 1, PAINTS, STRIP_SENT, BELONGS };
void note(uint32_t what, uint32_t v = 0) { slow_note = what << 24 | v; }
constexpr int STRIP = WIDE_PX * ROWS * 2;                                       // bytes
// ---------------------------------------------------------------- the robot around the screen: here it only counts
struct Counts : Host {
    int sent = 0, sounds = 0, kept = 0, listened = 0;
    void send(const char* json) override { sent++, printf("sent %s\n", json); }
    void listen(bool) override { listened++; }
    void light(int) override {}
    void sound(const char*) override { sounds++; }
    void keep(const char*, int) override { kept++; }
} host;

Boop* app;
uint16_t* glass;                                                                // the picture as it is on the robot: 16 bit colors
double now_ms = 1000;
bool started = false;
int pixels;
bool on_the_robot = false;                                                      // the tape of a day: nobody looks at the pictures, and a strip goes out as it is

// The cable carries 40 million bits a second, one strip after the other. Nobody has to wait for it here: the time that the chip would wait is only added up
int64_t skipped = 0, cable_free = 0;
int64_t clock_us() { return esp_timer_get_time() + skipped; }
void wait(lv_display_t*) { if (const int64_t left = cable_free - clock_us(); left > 0) skipped += left; }

void flush(lv_display_t*, const lv_area_t* a, uint8_t* px)
{
    const int w = lv_area_get_width(a);
    if (!on_the_robot) {
        lv_draw_sw_rgb565_swap(px, lv_area_get_size(a));                        // the display wants the upper half of a color first, whoever compares the pictures the lower one
        for (int y = a->y1; y <= a->y2; y++, px += w * 2) memcpy(glass + y * WIDE_PX + a->x1, px, size_t(w) * 2);
    }
    pixels += int(lv_area_get_size(a)), note(STRIP_SENT, lv_area_get_size(a));
    cable_free = clock_us() + lv_area_get_size(a) * 16 / 40 + 30;               // 30: the display must be told where the strip goes
}

void read_finger(lv_indev_t*, lv_indev_data_t* data)
{
    data->point = app->finger;
    data->state = app->finger_down ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
}

// ---------------------------------------------------------------- what it costs
struct Cost { int n; double tick, draw, worst, px, whole, slowest; int late; };  // whole: until the last strip is on the glass. late: longer than 40 ms
enum { POP_UP = DANCE_PAGE + 1, ASLEEP_NOW, NONE_YET, IN_A_TALK, KINDS };
Cost cost[KINDS];                                                               // for every screen, then pop-ups, then asleep, then the face in a talk
char worst_at[KINDS][60];
char last[60] = "the start";
int least_inside = 1 << 30;

double ms_since(int64_t from) { return double(esp_timer_get_time() - from) / 1000; }                     // not the cycle counter: the simulator runs that one six times too slowly

double between = 0;                                                             // what there was to do since the last picture. On the robot the next picture waits for it: a message can open a whole screen
template <class F> bool also(const char* what, F&& f)
{
    note(BEGINS);
    const int64_t from = esp_timer_get_time();
    const bool good = f();
    const double ms = ms_since(from);
    between += ms;
    if (ms >= 3) printf("RESULT %5.1f ms before the next picture: %.70s\n", ms, what);
    return good;
}

void frame(double step, double epoch)                                            // one picture step, and what it cost
{
    const double before = now_ms;
    now_ms += step, pixels = 0;
    const float dt = started ? float((now_ms - before) / 1000) : 0.016f;        // exactly as web/host.cpp does it, or Boop would look around at other moments
    started = true;
    note(BEGINS);
    const int64_t a = esp_timer_get_time(), start = clock_us();
    app->tick(dt, uint32_t(epoch + (now_ms - 1000) / 1000));
    const double think = ms_since(a) + between;
    const int64_t b = esp_timer_get_time();
    note(PAINTS);
    lv_timer_handler();
    const double draw = ms_since(b);
    wait(nullptr);
    const double whole = double(clock_us() - start) / 1000 + between;
    between = 0;
    const int which = app->busy() ? POP_UP : app->life.asleep() ? ASLEEP_NOW : app->page() == FACE && app->life.mode() != Life::IDLE ? IN_A_TALK : app->page() <= DANCE_PAGE ? int(app->page()) : int(NONE_YET);
    note(BELONGS, uint32_t(which));
    Cost& c = cost[which];
    c.n++, c.tick += think, c.draw += draw, c.px += pixels, c.whole += whole, c.late += whole > 40;
    if (whole > c.slowest) c.slowest = whole;
    if (think + draw > c.worst) c.worst = think + draw, snprintf(worst_at[which], sizeof worst_at[0], "%s", last);
    const int inside = int(heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    if (inside < least_inside) least_inside = inside;
}
}  // namespace

static void play(void*)
{
    char* tape = whole_file("/work/tape.txt");
    if (!tape) printf("WRONG no tape\n"), leave(2);
    glass = static_cast<uint16_t*>(heap_caps_calloc(WIDE_PX * HIGH_PX, 2, MALLOC_CAP_SPIRAM));
    char* strip = static_cast<char*>(heap_caps_malloc(STRIPS * STRIP, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
    const int inside0 = int(heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)), outside0 = int(heap_caps_get_free_size(MALLOC_CAP_SPIRAM));

    lv_init();
    lv_tick_set_cb([] { return uint32_t(now_ms); });
    lv_display_t* d = lv_display_create(WIDE_PX, HIGH_PX);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565_SWAPPED);             // as in stackchan_display.cc
    lv_display_set_theme(d, nullptr);
    lv_obj_remove_style_all(lv_screen_active());
    lv_display_set_buffers(d, strip, STRIPS > 1 ? strip + STRIP : nullptr, STRIP, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(d, flush);
    lv_display_set_flush_wait_cb(d, wait);
    app = new Boop;
    lv_indev_t* in = lv_indev_create();
    lv_indev_set_type(in, LV_INDEV_TYPE_POINTER);
    lv_indev_set_read_cb(in, read_finger);
    lv_timer_set_period(lv_indev_get_read_timer(in), 10);
    lv_timer_set_period(lv_display_get_refr_timer(d), 1);

    double epoch = 0;
    int pictures = 0, wrong = 0, frames = 0;
    const int64_t began = esp_timer_get_time();
    for (char* line = tape; line && *line;) {
        char* end = strchr(line, '\n');
        if (end) *end = 0;
        int a = 0, c = 0;
        double x = 0, y = 0;
        if (!strncmp(line, "frame ", 6)) {
            int times = 1;
            sscanf(line, "frame %lf x%d", &x, &times);
            for (int i = 0; i < times; i++) frame(x, epoch), frames++;
        } else if (!strncmp(line, "message ", 8)) {
            snprintf(last, sizeof last, "%.*s", 58, line + 8);
            cJSON* m = cJSON_Parse(line + 8);                                   // on the robot the task of the line does that
            if (!m || !also(line + 8, [m] { const bool good = app->take(m); cJSON_Delete(m); return good; })) wrong++, printf("WRONG not understood: %.60s\n", line + 8);
        } else if (!strncmp(line, "picture ", 8)) {
            char name[40];
            snprintf(name, sizeof name, "/work/out/%02d.565", pictures++);
            const int f = open_file(name, true);
            if (f < 0) wrong++, printf("WRONG cannot write %s\n", name);
            door(4, f, int(glass), WIDE_PX * HIGH_PX * 2), door(6, f);
            snprintf(last, sizeof last, "%s", line + 8);
        } else if (sscanf(line, "start %d %lf", &a, &epoch) == 2) app->begin(host, uint32_t(a));
        else if (sscanf(line, "touch %lf %lf %d", &x, &y, &c) == 3) also(line, [&] { return app->touch(int(x), int(y), c != 0), true; });
        else if (!strcmp(line, "day")) on_the_robot = true;
        else if (sscanf(line, "loud %lf", &x) == 1) app->loud(float(x));
        else if (sscanf(line, "dark %d", &a) == 1) also(line, [&] { return app->dark(a != 0), true; });
        else if (!strncmp(line, "sunrise", 7)) also(line, [] { return app->dark(false), app->go(FACE), app->again = true, app->go(WORDS_PAGE), true; });
        else wrong++, printf("WRONG unknown line: %.60s\n", line);
        line = end ? end + 1 : nullptr;
    }
    const double took = double(esp_timer_get_time() - began) / 1e6;
    if (!heap_caps_check_integrity_all(true)) wrong++, printf("WRONG the memory is damaged\n");
    printf("RESULT pictures %d frames %d wrong %d seconds %.1f\n", pictures, frames, wrong, took);
    printf("RESULT stack: %u bytes were never used\n", unsigned(uxTaskGetStackHighWaterMark(nullptr)));
    printf("RESULT memory inside: %d before, %d at the least, so up to %d used. Outside: %d used\n", inside0, least_inside, inside0 - least_inside, outside0 - int(heap_caps_get_minimum_free_size(MALLOC_CAP_SPIRAM)));
    for (int i = 0; i < KINDS; i++) if (cost[i].n) {
        const Cost& c = cost[i];
        const char* name = i <= DANCE_PAGE ? ABOUT[i].name : i == POP_UP ? "pop-up or panel" : i == ASLEEP_NOW ? "asleep" : i == IN_A_TALK ? "in a talk" : "none";
        printf("RESULT %-16s %5d pictures  think %6.2f ms  draw %6.2f ms  cable %5.1f ms  whole %5.1f ms  slowest %5.1f ms, %3d over 40  most work %6.1f ms (%s)\n", name, c.n, c.tick / c.n, c.draw / c.n, c.px / c.n * 16 / 40000.0,
               c.whole / c.n, c.slowest, c.late, c.worst, worst_at[i]);
    }
    leave(wrong ? 1 : 0);
}

extern "C" void app_main()
{
    xTaskCreatePinnedToCore(play, "play", 12 * 1024, nullptr, 3, nullptr, 1);
}
