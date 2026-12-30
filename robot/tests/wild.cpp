// wild.cpp - days of Boop's that nobody would live: news in any order and with holes in them, fingers everywhere, photos, light and dark, and jumps of the clock.
// test_wild.py builds it for this Mac with a watchdog for the memory (AddressSanitizer), which stops at the first byte that is read or written beside its place.
// The robot has no such watchdog: there, a byte like that is a crash some days later, and nobody knows why. On every second day it also compares: what stands on
// the glass must be the same as if all of it were painted anew.
//   wild DAY PICTURES TAPE...      the tapes come from boop/tools/shoot.mjs and day.mjs: every message in them is news. The same DAY is the same day again
//   wild edge | old  0 TAPE...     makes a mistake on purpose: a byte beside a strip, an old point on the glass. Both must be found, or the watchdog sleeps
//   wild grow PICTURES TAPE...     a long day: whenever only his face is there, he needs as much memory as before
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <random>
#include <string>
#include <vector>

#include "boop.h"
#include "cJSON.h"

using namespace boop;

extern "C" size_t __sanitizer_get_current_allocated_bytes();                    // the watchdog counts them anyway

namespace {
constexpr int ROWS = 20;                                                        // of a strip, as on the robot
std::mt19937 dice;
int any(int n) { return int(dice() % uint32_t(n)); }                            // 0 to n - 1
bool luck(int percent) { return any(100) < percent; }
float part() { return float(dice() % 10001) / 10000; }

std::string did[24];                                                            // the last things that happened
int did_n, pictures, compared, wrongs;
void note(const std::string& s) { did[did_n++ % 24] = s.substr(0, 150); }
void wrong(const char* what)
{
    printf("WRONG after %d pictures: %s\n", pictures, what);
    for (int i = did_n > 24 ? did_n - 24 : 0; i < did_n; i++) printf("      %s\n", did[i % 24].c_str());
    if (++wrongs == 3) exit(1);
}

struct Quiet : Host {
    int sent = 0;
    void send(const char* json) override { cJSON* m = cJSON_Parse(json); if (!m) wrong(json); cJSON_Delete(m), sent++; }
    void listen(bool) override {}
    void light(int p) override { if (p < 0 || p > 100) wrong("a light that does not exist"); }
    void sound(const char*) override {}
    void keep(const char*, int) override {}
} host;

Boop* app;
lv_obj_t* photo;                                                                // what the camera sees, on top of everything, as in boop_display.cc
bool still = false;                                                             // it is there
uint16_t glass[WIDE_PX * HIGH_PX];
double now_ms = 1000, epoch = 0;

void flush(lv_display_t* d, const lv_area_t* a, uint8_t* px)
{
    if (a->x1 < 0 || a->y1 < 0 || a->x2 >= WIDE_PX || a->y2 >= HIGH_PX) return wrong("a strip beside the glass");
    const uint16_t* from = reinterpret_cast<const uint16_t*>(px);
    for (int y = a->y1; y <= a->y2; y++) for (int x = a->x1; x <= a->x2; x++) glass[y * WIDE_PX + x] = *from++;
    lv_display_flush_ready(d);
}

void read_finger(lv_indev_t*, lv_indev_data_t* data)
{
    data->point = app->finger;
    data->state = app->finger_down ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
}

void frame(double ms)                                                           // as Device::round() does it
{
    now_ms += ms;
    layer(lv_layer_top(), still);
    if (still) app->whole(); else app->tick(ms > 250 ? 0.25f : float(ms / 1000), uint32_t(epoch + (now_ms - 1000) / 1000));
    lv_timer_handler();
    pictures++;
}

void compare()                                                                  // all of the glass painted once more: did something old stand on it?
{
    static uint16_t was[WIDE_PX * HIGH_PX];
    if (app->hides()) return;                                                   // a new page that nobody has seen anything of yet: the glass shows the old one on purpose
    lv_refr_now(nullptr);                                                       // what is due comes first: a text that rolls may have moved on since the last picture
    memcpy(was, glass, sizeof was);
    if (!strcmp(did[0].c_str(), "old")) was[4711] ^= 0x0808;
    lv_obj_invalidate(lv_screen_active()), lv_refr_now(nullptr), compared++;
    int n = 0, x1 = WIDE_PX, y1 = HIGH_PX, x2 = 0, y2 = 0;
    for (int y = 0; y < HIGH_PX; y++) for (int x = 0; x < WIDE_PX; x++)
        if (was[y * WIDE_PX + x] != glass[y * WIDE_PX + x]) n++, x1 = LV_MIN(x1, x), x2 = LV_MAX(x2, x), y1 = LV_MIN(y1, y), y2 = LV_MAX(y2, y);
    char text[160];
    snprintf(text, sizeof text, "%d old points on the glass, x %d to %d, y %d to %d. Page %s, %s", n, x1, x2, y1, y2, ABOUT[app->page()].name, app->busy() ? "with something on top" : "nothing on top");
    if (n > 3 || (n && x1 < 315)) wrong(text);                                  // the last row of the thin bar beside a list may be one off when the list gets longer: LVGL's own way to round
}

using News = std::map<std::string, std::vector<std::string>>;
News read_tapes(char** names, int n)
{
    News news;
    for (int i = 0; i < n; i++) {
        std::ifstream f(names[i]);
        for (std::string l; std::getline(f, l);) {
            if (l.rfind("start ", 0) == 0) epoch = atof(l.c_str() + l.rfind(' '));
            const size_t a = l.find("\"t\":\"");
            if (l.rfind("message ", 0) == 0 && a != l.npos) news[l.substr(a + 5, l.find('"', a + 5) - a - 5)].push_back(l.substr(8));
        }
    }
    return news;
}

bool spoil(std::string& m)                                                      // other numbers, and sometimes a hole. false: two numbers grew together, and the year 2160 is nobody's business
{
    for (size_t p = 0; p < m.size(); p++) {
        size_t n = 0;
        while (p + n < m.size() && isdigit(m[p + n])) n++;
        for (size_t k = n > 9 ? 4 : 0; k < n; k++) if (luck(8)) m[p + k] = char('0' + any(10));                  // a moment stays within a few weeks
        p += n;
    }
    if (luck(20)) m.erase(size_t(any(int(m.size()))), size_t(any(30)));
    for (size_t p = 0, n = 0; p < m.size(); p++) if (n = isdigit(m[p]) ? n + 1 : 0; n > 10 || (n == 10 && m[p - 9] > '1')) return false;
    return true;
}

void something(const News& news)                                                // happens between two pictures
{
    static int x, y;
    static bool down;
    static float vx, vy;
    switch (any(18)) {
    case 0: case 1: case 2: case 3: case 4: {
        auto kind = news.begin();
        std::advance(kind, any(int(news.size())));
        std::string m = kind->second[size_t(any(int(kind->second.size())))];
        if (luck(12) && !spoil(m)) break;
        note("message " + m);
        const std::vector<char> text(m.c_str(), m.c_str() + m.size() + 1);      // not a byte more than it needs
        app->message(text.data());
        break;
    }
    case 5: case 6: { const std::string m = std::string("{\"t\":\"show\",\"page\":\"") + ABOUT[any(PAGES)].name + "\"}"; note(m), app->message(m.c_str()); break; }
    case 7: case 8: case 9: case 10:                                            // a finger comes or goes
        down = !down;
        if (down) x = any(WIDE_PX), y = luck(20) ? any(30) : any(HIGH_PX), vx = luck(50) ? 0 : (part() - .5f) * 90, vy = luck(50) ? 0 : (part() - .5f) * 90;
        note((down ? "finger at " : "finger away at ") + std::to_string(x) + " " + std::to_string(y)), app->touch(x, y, down);
        break;
    case 11: { const bool on = luck(50); note(on ? "dark" : "light"), app->dark(on); break; }
    case 12: note("loud"), app->loud(luck(20) ? -1 : part()); break;
    case 13: { const bool on = luck(50); note(on ? "somebody pets him" : "no more petting"), app->pet(on); break; }
    case 14: if (luck(50)) note("shaken"), app->shake(); else note("lifted"), app->lift(); break;
    case 15:
        if (luck(30)) note("sunrise"), app->dark(false), app->go(FACE), app->again = true, app->go(WORDS_PAGE);
        else if (luck(50)) { const int n = any(12); note("dream " + std::to_string(n)), app->dark(true), app->life.dream(n); }
        break;
    case 16: if (luck(10)) { const double far = part() * 400000; note("his clock jumps"), app->time += far, epoch += luck(50) ? far : 0; } break;
    case 17: if (luck(still ? 60 : 15)) still = !still, note(still ? "a photo" : "the photo goes"), still ? lv_obj_remove_flag(photo, LV_OBJ_FLAG_HIDDEN) : lv_obj_add_flag(photo, LV_OBJ_FLAG_HIDDEN); break;
    }
    if (down) x = LV_CLAMP(0, x + int(vx), WIDE_PX - 1), y = LV_CLAMP(0, y + int(vy), HIGH_PX - 1), app->touch(x, y, true);          // it moves on, also while something else happens
}

size_t alone()                                                                  // everything is over, and only his face is there: the bytes that he needs then
{
    still = false, lv_obj_add_flag(photo, LV_OBJ_FLAG_HIDDEN), app->touch(0, 0, false);
    do {
        app->dark(false), app->pet(false), app->loud(-1), app->close();
        for (const char* m : {R"({"t":"mode","name":"idle"})", R"({"t":"ring","id":""})", R"({"t":"mail","id":""})", R"({"t":"notices","rows":[]})", R"({"t":"timers","rows":[]})", R"({"t":"show","page":"Face"})"}) app->message(m);
        for (int i = 0; i < 300; i++) frame(33);
    } while (app->page() != FACE || app->busy());
    return __sanitizer_get_current_allocated_bytes();
}
}  // namespace

int main(int count, char** args)
{
    if (count < 4) return 2;
    const int day = atoi(args[1]), most = atoi(args[2]);
    const News news = read_tapes(args + 3, count - 3);
    if (news.size() < 15 || !epoch) return printf("WRONG there is no news on the tapes\n"), 1;
    dice.seed(uint32_t(day));

    lv_init();
    lv_tick_set_cb([] { return uint32_t(now_ms); });
    lv_display_t* d = lv_display_create(WIDE_PX, HIGH_PX);
    lv_display_set_color_format(d, LV_COLOR_FORMAT_RGB565_SWAPPED);
    constexpr size_t STRIP = WIDE_PX * ROWS * 2;
    void *one = malloc(STRIP), *two = malloc(STRIP);                            // each of them alone, so that the watchdog sees a step over the edge
    lv_display_set_buffers(d, one, two, STRIP, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(d, flush);
    app = new Boop;
    lv_indev_t* in = lv_indev_create();
    lv_indev_set_type(in, LV_INDEV_TYPE_POINTER);
    lv_indev_set_read_cb(in, read_finger);
    lv_timer_set_period(lv_indev_get_read_timer(in), 10);
    lv_timer_set_period(lv_display_get_refr_timer(d), 1);
    static uint16_t seen[WIDE_PX * HIGH_PX];                                    // as large as the glass, like the camera's
    static lv_image_dsc_t dsc = {};
    dsc.header.magic = LV_IMAGE_HEADER_MAGIC, dsc.header.cf = LV_COLOR_FORMAT_RGB565, dsc.header.w = WIDE_PX, dsc.header.h = HIGH_PX, dsc.header.stride = WIDE_PX * 2;
    dsc.data = reinterpret_cast<const uint8_t*>(seen), dsc.data_size = sizeof seen;
    for (size_t i = 0; i < sizeof seen / 2; i++) seen[i] = uint16_t(i * 77);
    photo = lv_image_create(lv_layer_top());
    lv_obj_set_size(photo, WIDE_PX, HIGH_PX), lv_obj_center(photo), lv_image_set_src(photo, &dsc);
    lv_obj_add_flag(photo, LV_OBJ_FLAG_HIDDEN);
    app->begin(host, uint32_t(day));

    if (!strcmp(args[1], "edge")) frame(33), static_cast<volatile uint8_t*>(one)[STRIP] = 1;
    if (!strcmp(args[1], "old")) { note("old"); for (int i = 0; i < 40; i++) frame(33); compare(); }
    const bool exact = day % 2;
    if (exact) Sketch::most = 1 << 30;                                          // nothing waits for its turn, so the glass can be compared
    const int busy = any(3) ? 12 : 60;                                          // on a quiet and on a mad day: how often something happens, in percent
    const bool grow = !strcmp(args[1], "grow");
    size_t before = 0;
    while (pictures < most) {
        if (grow && !before && pictures > most / 4) before = alone();           // by then everything was there once that stays, such as the place for an album's cover
        if (luck(busy)) something(news);
        frame(luck(90) ? 33 + any(50) : luck(80) ? 5 + any(20) : 250 + any(3000));
        if (exact && luck(3)) compare();
    }
    if (grow) {
        const size_t after = alone();
        printf("      with his face alone %zu bytes, and later in the day %zu\n", before, after);
        if (after > before + 5000) wrong("his memory grows");
    }
    if (!wrongs) printf("good %d pictures, compared %d times, he sent %d things\n", pictures, compared, host.sent);
    return wrongs != 0;
}
