// host.cpp - the device around Boop's screen when it runs in a browser (or in Node, for tests).
// The page calls the functions marked with OUT; this file calls the page through the functions marked with IN.
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "boop.h"

#define OUT(name) extern "C" __attribute__((export_name(#name)))
#define IN(name) extern "C" __attribute__((import_module("boop"), import_name(#name)))

IN(send) void in_send(const char* text, int size);                              // a command for the brain
IN(listen) void in_listen(int on);
IN(light) void in_light(int percent);
IN(sound) void in_sound(const char* text, int size);
IN(keep) void in_keep(const char* text, int size, int value);
IN(menu) void in_menu();

using namespace boop;

namespace {
struct Browser : Host {
    void send(const char* json) override { in_send(json, int(strlen(json))); }
    void listen(bool on) override { in_listen(on); }
    void light(int percent) override { in_light(percent); }
    void sound(const char* name) override { in_sound(name, int(strlen(name))); }
    void keep(const char* name, int value) override { in_keep(name, int(strlen(name)), value); }
    void menu() override { in_menu(); }
} browser;

Boop* app;
uint8_t glass[WIDE_PX * HIGH_PX * 4];                                           // what the page shows
uint16_t strip[WIDE_PX * 20];                                                   // LVGL draws into 20 rows at a time, as on the robot
double now_ms;
int sent;                                                                       // pixels that went to the glass in this picture
int strips;                                                                     // and in how many pieces, since somebody asked

void flush(lv_display_t* d, const lv_area_t* a, uint8_t* px)
{
    const uint16_t* from = reinterpret_cast<const uint16_t*>(px);
    for (int y = a->y1; y <= a->y2; y++) for (int x = a->x1; x <= a->x2; x++) {
        const uint16_t v = uint16_t(*from << 8 | *from >> 8);
        from++;
        uint8_t* to = glass + (y * WIDE_PX + x) * 4;
        to[0] = uint8_t((v >> 11) * 255 / 31), to[1] = uint8_t((v >> 5 & 63) * 255 / 63), to[2] = uint8_t((v & 31) * 255 / 31), to[3] = 255;
    }
    sent += lv_area_get_size(a), strips++;
    lv_display_flush_ready(d);
}

void read_finger(lv_indev_t*, lv_indev_data_t* data)
{
    data->point = app->finger;
    data->state = app->finger_down ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
}
}  // namespace

OUT(start) void start(int seed)
{
    lv_init();
    lv_tick_set_cb([] { return uint32_t(now_ms); });
    lv_display_t* d = lv_display_create(WIDE_PX, HIGH_PX);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565_SWAPPED);             // the display on the robot wants the upper half of a color first
    lv_display_set_buffers(d, strip, nullptr, sizeof strip, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(d, flush);
    app = new Boop;
    lv_indev_t* in = lv_indev_create();
    lv_indev_set_type(in, LV_INDEV_TYPE_POINTER);
    lv_indev_set_read_cb(in, read_finger);
    lv_timer_set_period(lv_indev_get_read_timer(in), 10);
    lv_timer_set_period(lv_display_get_refr_timer(d), 1);                       // the page decides when a picture is due
    app->begin(browser, uint32_t(seed));
}

OUT(frame) int frame(double ms, double epoch)                                   // draws the next picture; gives the number of pixels that changed
{
    const double dt = now_ms ? (ms - now_ms) / 1000 : 0.016;
    now_ms = ms, sent = 0;
    app->tick(dt > 0.25 ? 0.25f : float(dt), uint32_t(epoch));
    lv_timer_handler();
    return sent;
}

OUT(pixels) uint8_t* pixels() { return glass; }
OUT(again) void again() { lv_obj_invalidate(lv_screen_active()), lv_refr_now(nullptr); }       // for the tests: paints all of the glass once more
OUT(patience) void patience(int on) { Sketch::most = on ? WIDE_PX * HIGH_PX / 4 : 1 << 30; }      // for the tests: 0: nothing waits, whatever moved is painted at once
OUT(room) char* room(int size) { return static_cast<char*>(malloc(size_t(size) + 1)); }        // where the page writes a text
OUT(message) int message(char* text, int size)
{
    text[size] = 0;
    const bool good = app->message(text);
    free(text);
    return good;
}
OUT(touch) void touch(int x, int y, int down) { app->touch(x, y, down != 0); }
OUT(pet) void pet(int on) { app->pet(on != 0); }
OUT(shake) void shake() { app->shake(); }
OUT(lift) void lift() { app->lift(); }
OUT(dark) void dark(int on) { app->dark(on != 0); }
OUT(hears) void hears() { app->life.hears(); }                                  // a sound in the room
OUT(naps) int naps() { return app->life.naps(); }
OUT(dream) void dream(int n) { app->dark(true), app->life.dream(n); }
OUT(sunrise) int sunrise() { app->dark(false), app->go(FACE), app->again = true, app->go(WORDS_PAGE); return app->know.words.on; }              // as often as somebody likes; the real one comes once a day
OUT(loud) void loud(float v) { app->loud(v); }
OUT(act) void act(int feeling, float seconds) { app->life.act(Feeling(feeling), seconds); }
OUT(page) int page() { return app->page(); }
OUT(where) int where() { return app->where(); }
OUT(shows) int shows() { return app->life.shows(); }
OUT(busy) int busy() { return app->busy(); }
OUT(glow) int glow() { return int(app->glow()); }
OUT(lights) int lights(int right) { const Stance s = app->stance(); return int(right ? s.right : s.left); }                // on his body, as one sees them
OUT(danced) float danced() { return app->dances() ? app->dance_time() : -99; }
OUT(older) void older(double seconds) { app->time += seconds; }                 // for the tests: it has been running for that much longer
OUT(yaw) float yaw() { return app->stance().yaw; }
OUT(pitch) float pitch() { return app->stance().pitch; }
OUT(eyes) float eyes(int what)                                                  // for the tests: where they look from side to side (0), up and down (1), how far they are open (2), and if his camera may look through them (3)
{
    const float* now = app->life.face.now;
    return what == 0 ? now[LOOK_X] : what == 1 ? now[LOOK_Y] : what == 2 ? now[OPEN_L] * app->life.face.blink : app->life.open();
}
OUT(work) int work(int what)                                                    // what this picture cost: points measured (0), pixels painted by us (1), strips (3); how full the list of shapes ever was, in percent (2)
{
    if (what == 2) return Sketch::fullest;
    if (what == 3) { const int n = strips; strips = 0; return n; }
    static long last[2];
    long now = what ? Sketch::painted : Sketch::looked, since = now - last[what != 0];
    last[what != 0] = now;
    return int(since);
}
OUT(kilobytes) int kilobytes() { return int(__builtin_wasm_memory_size(0)) * 64; }                    // in kB
OUT(calendar) int calendar(double epoch, int zone)                              // for the tests: the date as 20261229
{
    const int was = app->know.zone;
    app->know.zone = zone;
    const Know::Clock c = app->know.clock(uint32_t(epoch));
    app->know.zone = was;
    return c.year * 10000 + c.month * 100 + c.day;
}
OUT(weekday) int weekday(double epoch) { return app->know.clock(uint32_t(epoch)).weekday; }
OUT(chunks) int chunks()                                                        // for the tests: pieces of memory in use inside LVGL's screen tree
{
    int n = 0;
    lv_obj_tree_walk(lv_screen_active(), [](lv_obj_t*, void* d) { ++*static_cast<int*>(d); return LV_OBJ_TREE_WALK_NEXT; }, &n);
    return n;
}
