// ui.cpp - see ui.h
#include "ui.h"

#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace boop {

// ---------------------------------------------------------------- Sketch
long Sketch::painted = 0, Sketch::looked = 0;
int Sketch::fullest = 0;

Scene& Sketch::desk()
{
    static Scene* scene = new Scene;
    return *scene;
}

void Sketch::make(lv_obj_t* parent, int x, int y, int w, int h)
{
    off();
    w_ = w, h_ = h;
    px_ = static_cast<uint16_t*>(malloc(size_t(w) * h * 2 + 8));
    scene_ = new Scene;
    scene_->begin(w, h, 0);
    due_[0] = {0, 0, w, h}, n_ = 1;                                             // nothing is painted yet
    obj_ = lv_canvas_create(parent);
    lv_canvas_set_buffer(obj_, px_, w, h, LV_COLOR_FORMAT_RGB565);
    lv_obj_set_pos(obj_, x, y);
    lv_obj_remove_flag(obj_, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(obj_, [](lv_event_t* e) { static_cast<Sketch*>(lv_event_get_user_data(e))->paint(lv_event_get_layer(e)->_clip_area); }, LV_EVENT_DRAW_MAIN_BEGIN, this);
}

void Sketch::off()
{
    if (obj_) lv_obj_delete(obj_);                                              // first the LVGL object: it still points at the pixels
    free(px_);
    delete scene_;
    px_ = nullptr, scene_ = nullptr, obj_ = nullptr;
}

void Sketch::keep()                                                             // the list on the desk is what should be there from now on
{
    Area areas[Scene::AREAS];
    if (desk().full() > fullest) fullest = desk().full();
    const int n = desk().changed(*scene_, areas);
    if (!n) return;
    scene_->copy(desk());
    lv_area_t at;
    lv_obj_get_coords(obj_, &at);
    for (int i = 0; i < n; i++) {
        Area a = areas[i];
        const lv_area_t place = {at.x1 + a.x0, at.y1 + a.y0, at.x1 + a.x1 - 1, at.y1 + a.y1 - 1};
        lv_obj_invalidate_area(obj_, &place);
        for (int k = 0; k < n_;) {                                              // there may be places from before that LVGL has not fetched yet. Two that overlap a lot become one, or the same pixels would be painted twice
            const Area both = a.with(due_[k]);
            if (n_ == PLACES || both.size() <= a.size() + due_[k].size()) a = both, due_[k] = due_[--n_], k = 0; else k++;
        }
        due_[n_++] = a;
    }
}

void Sketch::paint(const lv_area_t& strip)                                      // LVGL is about to copy this part of the screen
{
    lv_area_t at;
    lv_obj_get_coords(obj_, &at);
    const Area want = {strip.x1 - at.x1, strip.y1 - at.y1, strip.x2 - at.x1 + 1, strip.y2 - at.y1 + 1};
    Picture pic{px_, w_, h_};
    int left = 0;
    for (int i = 0; i < n_; i++) {
        Area& a = due_[i];
        const Area both = a.cut(want);
        // Strips come from the top down, so everything above the lower edge of this one is due. It is painted in bands of about 120 lines of the cache,
        // which has 512: so the pixels stay in there while one shape after the other is painted on top of them, and until LVGL copies them
        const int end = both.empty() ? a.y0 : both.y1, rows = 120 / ((a.x1 - a.x0) / 32 + 2) + 1;
        while (a.y0 < end) {
            const Area band = {a.x0, a.y0, a.x1, end < a.y0 + rows ? end : a.y0 + rows};
            looked += scene_->paint(pic, band), painted += band.size(), a.y0 = band.y1;
        }
        if (!a.empty()) due_[left++] = a;
    }
    n_ = left;
}

// ---------------------------------------------------------------- building blocks
lv_color_t ink(Ink c) { return lv_color_hex(c); }

// After every setting of an object, be it only its x, LVGL notes that this place has to be drawn again, and looks through all other things on the screen for that.
// That was more than half of the work of building a page, and all for nothing: a thing that is just being made has no place yet, and is noted when it gets one.
// lv_obj_enable_style_refresh(false) below is the same for its size and its letters: it is enough to work them out once, at the end
struct Quiet {
    Quiet() { lv_display_enable_invalidation(nullptr, false); }
    ~Quiet() { lv_display_enable_invalidation(nullptr, true); }
};

lv_obj_t* pane(lv_obj_t* parent, int x, int y, int w, int h)
{
    const Quiet quiet;
    lv_obj_t* o = lv_obj_create(parent);
    lv_obj_remove_style_all(o);
    lv_obj_enable_style_refresh(false);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_enable_style_refresh(true);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLLABLE);
    return o;
}

lv_obj_t* card(lv_obj_t* parent, int x, int y, int w, int h, Ink c, int round)
{
    const Quiet quiet;
    lv_obj_t* o = pane(parent, x, y, w, h);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_set_style_bg_color(o, ink(c), 0);
    lv_obj_set_style_radius(o, round, 0);
    return o;
}

void place(lv_obj_t* o)
{
    { const Quiet quiet; lv_obj_refr_size(o), lv_obj_refr_pos(o); }
    lv_obj_invalidate(o);
}

lv_obj_t* scroller(lv_obj_t* parent, int x, int y, int w, int h)
{
    const Quiet quiet;
    lv_obj_t* o = pane(parent, x, y, w, h);
    lv_obj_add_flag(o, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_flag(o, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_scroll_dir(o, LV_DIR_VER);
    lv_obj_set_scrollbar_mode(o, LV_SCROLLBAR_MODE_AUTO);                       // a thin bar in the margin, only when there is more than one sees
    lv_obj_set_style_width(o, 3, LV_PART_SCROLLBAR), lv_obj_set_style_radius(o, 2, LV_PART_SCROLLBAR), lv_obj_set_style_pad_right(o, 2, LV_PART_SCROLLBAR);
    lv_obj_set_style_bg_color(o, ink(0x868AA2), LV_PART_SCROLLBAR), lv_obj_set_style_bg_opa(o, LV_OPA_COVER, LV_PART_SCROLLBAR);
    lv_obj_remove_flag(o, LV_OBJ_FLAG_SCROLL_ELASTIC);
    lv_obj_add_event_cb(o, [](lv_event_t* e) {                                  // without it LVGL 9.5 only stops at the upper end. A quick finger threw a list 100 px past its last row, and it crept back
        lv_obj_t* list = static_cast<lv_obj_t*>(lv_event_get_target(e));
        const int past = -lv_obj_get_scroll_bottom(list), room = lv_obj_get_scroll_y(list);
        if (past > 0 && room > 0) lv_obj_scroll_by(list, 0, past < room ? past : room, LV_ANIM_OFF);
    }, LV_EVENT_SCROLL, nullptr);
    return o;
}

static lv_obj_t* text_at(lv_obj_t* parent, int x, int y, int w, int h, const lv_font_t& font, Ink c, const char* text, Side side)
{
    const Quiet quiet;
    lv_obj_t* o = lv_label_create(parent);
    lv_obj_enable_style_refresh(false);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_style_text_font(o, &font, 0);
    lv_obj_set_style_text_color(o, ink(c), 0);
    lv_obj_set_style_text_align(o, side == LEFT ? LV_TEXT_ALIGN_LEFT : side == MIDDLE ? LV_TEXT_ALIGN_CENTER : LV_TEXT_ALIGN_RIGHT, 0);
    lv_obj_set_size(o, w, h);
    lv_obj_enable_style_refresh(true);
    lv_label_set_long_mode(o, LV_LABEL_LONG_MODE_DOTS);
    set(o, text);
    return o;
}

bool fits(const char* text, int w, int h, const lv_font_t& font)
{
    char word[40];
    for (const char* c = text; *c; c += *c == ' ') {                            // a word that is wider than the place would be cut in two
        size_t n = 0;
        while (*c && *c != ' ') { if (n + 1 < sizeof word) word[n++] = *c; c++; }
        word[n] = 0;
        if (width_of(word, font) > w) return false;
    }
    lv_point_t size;
    lv_text_get_size(&size, text, &font, 0, 0, w, LV_TEXT_FLAG_NONE);
    return size.y <= h;
}

lv_obj_t* fit(lv_obj_t* parent, int x, int y, int w, int h, std::initializer_list<const lv_font_t*> fonts, Ink c, const char* text, Side side)
{
    const lv_font_t* font = nullptr;
    for (const lv_font_t* f : fonts) if (font = f; fits(text, w, h, *f)) break;
    lv_point_t size;
    lv_text_get_size(&size, text, font, 0, 0, w, LV_TEXT_FLAG_NONE);
    const int line = font->line_height, most = h / line * line, tall = size.y < line ? line : size.y > most ? most : size.y;
    return text_at(parent, x, y + (h - tall) / 2, w, tall, *font, c, text, side);
}

lv_obj_t* words(lv_obj_t* parent, int x, int y, int w, const lv_font_t& font, Ink c, const char* text, Side side)
{
    return text_at(parent, x, y, w, font.line_height, font, c, text, side);
}

lv_obj_t* lines(lv_obj_t* parent, int x, int y, int w, int rows, const lv_font_t& font, Ink c, const char* text, Side side)
{
    const Quiet quiet;
    lv_obj_t* o = text_at(parent, x, y, w, font.line_height * rows, font, c, text, side);
    lv_obj_set_style_max_height(o, font.line_height * rows, 0);
    return o;
}

void roll(lv_obj_t* label, const lv_font_t& font)
{
    const int wide = width_of(lv_label_get_text(label), font);
    if (wide <= lv_obj_get_style_width(label, LV_PART_MAIN)) return;
    static lv_anim_t rest;                                                      // the beginning stands still first, so that one can start to read; and again after every round
    if (!rest.duration) lv_anim_init(&rest), lv_anim_set_delay(&rest, 1800), lv_anim_set_repeat_delay(&rest, 1800), lv_anim_set_repeat_count(&rest, LV_ANIM_REPEAT_INFINITE);
    lv_obj_set_style_anim(label, &rest, 0);
    lv_label_set_long_mode(label, LV_LABEL_LONG_MODE_SCROLL_CIRCULAR);
    lv_obj_set_style_anim_duration(label, uint32_t(wide) * 24, 0);
}

void shorten(char* to, size_t size, const char* from, int room, const lv_font_t& font)
{
    put(to, size, from);
    for (size_t n = strlen(to); n && width_of(to, font) > room;) {
        do n--; while (n && (to[n] & 0xC0) == 0x80);                            // whole letters only
        size_t end = n, word = n;
        while (word && to[word - 1] != ' ') word--;
        if (word && end - word < 3) end = word;                                 // one or two letters of a word say nothing
        while (end && to[end - 1] == ' ') end--;
        if (end + 4 <= size) strcpy(to + end, "…"); else to[end] = 0;
        n = end;
    }
}

uint32_t mark_of(const char* text)
{
    uint32_t h = 2166136261u;
    for (; *text; text++) h = (h ^ uint8_t(*text)) * 16777619u;
    return h;
}

bool set(lv_obj_t* label, const char* text)                                     // LVGL writes its dots into the text, so comparing the texts would repaint a long line for ever
{
    void* const mark = reinterpret_cast<void*>(uintptr_t(mark_of(text) | 1));
    if (!label || lv_obj_get_user_data(label) == mark) return false;
    lv_obj_set_user_data(label, mark);
    lv_label_set_text(label, text);
    return true;
}

void setf(lv_obj_t* label, const char* format, ...)
{
    char text[200];
    va_list list;
    va_start(list, format);
    vsnprintf(text, sizeof text, format, list);
    va_end(list);
    set(label, text);
}

void tint_to(lv_obj_t* label, Ink c)
{
    if (!lv_color_eq(lv_obj_get_style_text_color(label, LV_PART_MAIN), ink(c))) lv_obj_set_style_text_color(label, ink(c), 0);
}

void font_to(lv_obj_t* label, const lv_font_t& font)
{
    if (lv_obj_get_style_text_font(label, LV_PART_MAIN) != &font) lv_obj_set_style_text_font(label, &font, 0);
}

void show(lv_obj_t* o, bool on)
{
    if (o && lv_obj_has_flag(o, LV_OBJ_FLAG_HIDDEN) == on) on ? lv_obj_remove_flag(o, LV_OBJ_FLAG_HIDDEN) : lv_obj_add_flag(o, LV_OBJ_FLAG_HIDDEN);
}

int width_of(const char* text, const lv_font_t& font)
{
    lv_point_t size;
    lv_text_get_size(&size, text, &font, 0, 0, LV_COORD_MAX, LV_TEXT_FLAG_NONE);
    return size.x;
}

struct Tap { Click f; void* self; int number; lv_point_t from; bool off; };

static void tapped(lv_event_t* e)
{
    Tap* t = static_cast<Tap*>(lv_event_get_user_data(e));
    const lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_DELETE) { delete t; return; }
    lv_point_t p = t->from;
    if (lv_indev_t* finger = lv_indev_active()) lv_indev_get_point(finger, &p);
    if (code == LV_EVENT_PRESSED) {
        t->from = p, t->off = early;
        if (early) lv_obj_remove_state(static_cast<lv_obj_t*>(lv_event_get_current_target(e)), LV_STATE_PRESSED);
        return;
    }
    if (code == LV_EVENT_PRESSING) {                                            // the finger slid off the button before it was lifted: it swipes, or somebody changed their mind
        lv_obj_t* o = static_cast<lv_obj_t*>(lv_event_get_current_target(e));
        lv_area_t a;
        lv_obj_get_coords(o, &a);
        const bool beside = p.x < a.x1 - 3 || p.x > a.x2 + 3 || p.y < a.y1 - 3 || p.y > a.y2 + 3, rolled = abs(p.x - t->from.x) + abs(p.y - t->from.y) <= 12;     // a fingertip rolls a little
        if (beside && !rolled) t->off = true, lv_obj_remove_state(o, LV_STATE_PRESSED);
        return;
    }
    if (t->off) return;
    const Tap copy = *t;                                                        // the tap may take the whole screen away, and this with it
    copy.f(copy.self, copy.number);
}

Ink touched(Ink c)                                                              // a button under a finger: one clear step darker and warmer, and in the dark one step lighter
{
    if (contrast(c, 0x000000) < 5) return mix(c, 0xFFFFFF, 0.12f);
    return Ink((c >> 16 & 255) * 0.97f) << 16 | Ink((c >> 8 & 255) * 0.84f) << 8 | Ink((c & 255) * 0.72f);
}

void on_tap(lv_obj_t* o, Click f, void* self, int number)
{
    Tap* t = new Tap{f, self, number, {0, 0}, false};
    lv_obj_add_flag(o, LV_OBJ_FLAG_CLICKABLE);
    for (lv_event_code_t code : {LV_EVENT_PRESSED, LV_EVENT_PRESSING, LV_EVENT_CLICKED, LV_EVENT_DELETE}) lv_obj_add_event_cb(o, tapped, code, t);
    if (lv_obj_get_style_bg_opa(o, LV_PART_MAIN) < LV_OPA_50) return;           // see-through: whoever uses it shows the touch in another way
    lv_obj_set_ext_click_area(o, 3);                                            // the thin gap between two buttons belongs to them, so no tap falls through
    const lv_color_t c = lv_obj_get_style_bg_color(o, LV_PART_MAIN);
    lv_obj_set_style_bg_color(o, ink(touched(Ink(c.red) << 16 | Ink(c.green) << 8 | c.blue)), LV_STATE_PRESSED);
    lv_obj_set_style_translate_y(o, 1, LV_STATE_PRESSED);
}

lv_obj_t* button(lv_obj_t* parent, int x, int y, int w, int h, Ink c, const char* icon, const char* text, Ink text_ink, Click f, void* self, int number)
{
    const Quiet quiet;
    lv_obj_t* o = card(parent, x, y, w, h, c, h < 46 ? h / 2 : 16);
    const bool both = icon && text && *text;
    const lv_font_t& font = h < 40 || (text && width_of(text, boop_20) > w - (icon ? 48 : 14)) ? boop_16 : boop_20;
    if (both && h >= 56) {                                                      // the icon above the text
        words(o, 0, h / 2 - 24, w, icons_28, text_ink, icon, MIDDLE);
        words(o, 2, h / 2 + 5, w - 4, boop_16, text_ink, text, MIDDLE);
    } else if (both) {
        const int iw = 24, tw = width_of(text, font), x0 = (w - iw - 4 - tw) / 2;
        words(o, x0, (h - 20) / 2, 20, icons_20, text_ink, icon, MIDDLE);
        words(o, x0 + iw + 4, (h - font.line_height) / 2, tw + 4, font, text_ink, text);
    } else if (icon) words(o, 0, (h - 28) / 2, w, icons_28, text_ink, icon, MIDDLE);
    else words(o, 4, (h - font.line_height) / 2, w - 8, font, text_ink, text, MIDDLE);
    on_tap(o, f, self, number);
    if (h < 46) lv_obj_set_ext_click_area(o, 8);                                // a finger needs 7 mm, and may land a bit beside a low one
    return o;
}

// ---------------------------------------------------------------- the weather as a drawing
enum Weather : uint8_t { CLEAR, FEW_CLOUDS, CLOUDS, FOG, RAIN, SNOW, STORM };

static Weather weather(int code)                                                // WMO numbers, as Open-Meteo gives them
{
    if (code <= 1) return CLEAR;
    if (code == 2) return FEW_CLOUDS;
    if (code == 3) return CLOUDS;
    if (code < 50) return FOG;
    if (code >= 95) return STORM;
    if ((code >= 70 && code < 80) || code == 85 || code == 86) return SNOW;
    return RAIN;
}

const char* sky_icon(int code, bool night)
{
    switch (weather(code)) {
        case CLEAR: return night ? ICON_MOON : ICON_SUN;
        case FEW_CLOUDS: return night ? ICON_MOON : ICON_WEATHER;
        case CLOUDS: case FOG: return ICON_CLOUD;
        case RAIN: return ICON_RAIN;
        case SNOW: return ICON_COAT;
        default: return ICON_BOLT;
    }
}

Ink sky_ink(int code, bool night)
{
    switch (weather(code)) {
        case CLEAR: case FEW_CLOUDS: return night ? tint::MOON : tint::SUN;
        case CLOUDS: case FOG: return tint::CLOUD;
        case RAIN: return tint::BLUE;
        case SNOW: return tint::SNOW;
        default: return tint::YELLOW;
    }
}

static void cloud_shape(Scene& s, float x, float y, float k, Ink c)
{
    s.box(x, y + 9 * k, 62 * k, 24 * k, 12 * k, c);
    s.oval(x - 11 * k, y - 1 * k, 30 * k, 30 * k, c);
    s.oval(x + 12 * k, y - 6 * k, 38 * k, 38 * k, c);
}

void draw_sky(Scene& s, const Look& l, float x, float y, float size, int code, bool night, float t)
{
    const Ink front = l.light ? 0xBCC8DF : 0xDCE4F1, sun = l.light ? 0xFFB931 : 0xFFC94D, moon = l.light ? 0xEDB944 : 0xF4E9B8, flakes = l.light ? 0x76A3E8 : 0xEAF2FF;      // white things need some color on cream
    const float k = size / 96;
    const Weather w = weather(code);
    const float drift = sinf(t * 0.7f) * 3 * k;
    s.place(0, 0);
    if (w == CLEAR || w == FEW_CLOUDS) {
        const float sx = w == CLEAR ? x : x - 14 * k, sy = w == CLEAR ? y : y - 14 * k, r = (w == CLEAR ? 25 : 19) * k;
        if (night) {
            s.moon(sx, sy, r * 2.3f, moon);
            for (int i = 0; i < 3; i++) {
                const float a = 0.6f + 0.4f * sinf(t * 2 + i * 2);
                s.fade(a), s.spark(sx + (i == 0 ? 30 : i == 1 ? 38 : 20) * k, sy + (i == 0 ? -22 : i == 1 ? 6 : 26) * k, (11 - i * 2) * k, 0.24f, 0, l.light ? moon : 0xFFF3C4), s.fade(1);
            }
        } else {
            for (int i = 0; i < 8; i++) {
                const float a = i * 0.7853982f + t * 0.25f, in = r + 8 * k, out = r + (15 + 2.5f * sinf(t * 2 + i * 3.14159f)) * k;
                Point p[] = {{sx + cosf(a) * in, sy + sinf(a) * in}, {sx + cosf(a) * out, sy + sinf(a) * out}};
                s.line(p, 2, 6 * k, l.light ? 0xFFA01E : 0xFFB93B);
            }
            s.oval(sx, sy, r * 2, r * 2, sun);
        }
        if (w == FEW_CLOUDS) cloud_shape(s, x + 8 * k + drift, y + 14 * k, 0.92f * k, l.light ? 0xCAD5E9 : 0xEDF2FB);
        return;
    }
    if (w == FOG) {
        cloud_shape(s, x, y - 12 * k, k, 0xB9C4D6);
        for (int i = 0; i < 3; i++) {
            const float dx = sinf(t * 0.8f + i * 1.7f) * 6 * k, yy = y + (18 + i * 11) * k;
            Point p[] = {{x - (30 - i * 5) * k + dx, yy}, {x + (30 - i * 7) * k + dx, yy}};
            s.line(p, 2, 6 * k, 0x8E9BB2);
        }
        return;
    }
    const bool dark = w == STORM || w == RAIN;
    if (w == CLOUDS) cloud_shape(s, x + 18 * k - drift, y - 15 * k, 0.7f * k, 0x8291AB);
    if (w == STORM) {
        const bool flash = fmodf(t, 2.6f) < 0.22f || (fmodf(t, 2.6f) > 0.34f && fmodf(t, 2.6f) < 0.5f);
        Point p[] = {{x + 4 * k, y + 14 * k}, {x - 8 * k, y + 32 * k}, {x + 3 * k, y + 31 * k}, {x - 5 * k, y + 48 * k}};
        s.line(p, 4, 7 * k, flash ? 0xFFF2B0 : sun);
    }
    if (w == RAIN || w == STORM) {
        const int n = code == 65 || code == 67 || code >= 82 ? 5 : code == 51 || code == 61 || code == 80 ? 3 : 4;
        for (int i = 0; i < n; i++) {
            const float f = fmodf(t * 1.3f + i * 0.37f, 1), dx = (i - (n - 1) * 0.5f) * 52 / n, xx = x + (dx - f * 5) * k, yy = y + (20 + f * 26) * k;
            if (w == STORM && fabsf(dx) < 8) { s.skip(1); continue; }
            Point p[] = {{xx, yy}, {xx - 3 * k, yy + 9 * k}};
            s.fade(f > 0.8f ? (1 - f) * 5 : 1), s.line(p, 2, 4.6f * k, l.light ? 0x3D8FF0 : tint::BLUE), s.fade(1);
        }
    }
    if (w == SNOW) {
        for (int i = 0; i < 4; i++) {
            const float f = fmodf(t * 0.4f + i * 0.29f, 1), xx = x + ((i - 1.5f) * 15 + sinf(t * 1.5f + i * 2) * 4) * k, yy = y + (20 + f * 28) * k;
            s.fade(f > 0.8f ? (1 - f) * 5 : 1), s.oval(xx, yy, (6 + i % 2 * 2) * k, (6 + i % 2 * 2) * k, flakes), s.fade(1);
        }
    }
    cloud_shape(s, x + drift * 0.6f, y - 6 * k, k, dark ? 0xA9B6CC : front);
}

}  // namespace boop
