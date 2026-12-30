// ui.h - the few building blocks that all screens share. LVGL does layout, letters and touch; Scene does what moves.
#pragma once
#include <initializer_list>
#include "fonts.h"
#include "know.h"
#include "life.h"
#include "lvgl.h"
#include "scene.h"

namespace boop {

constexpr int WIDE_PX = 320, HIGH_PX = 240;

// A Scene as a part of an LVGL screen. draw() only writes down what should be there, and tells LVGL which places look different now.
// It is painted when LVGL makes a strip of the picture, and right into that strip: so what nobody sees costs nothing (under a pop-up, or gone again before
// the next picture), and no pixel ever goes through the slow outer memory
class Sketch {
public:
    ~Sketch() { off(); }
    void make(lv_obj_t* parent, int x, int y, int w, int h);
    void off();                                                         // call it before the parent goes away
    bool on() const { return obj_ != nullptr; }
    lv_obj_t* obj() const { return obj_; }
    template <class F> void draw(Ink back, F&& f) { if (obj_) { Scene& s = *desk(); s.begin(w_, h_, back), f(s), keep(); } }
    static long painted;                                                // counters for the speed display
    static long looked;
    static int fullest;                                                 // how full the list of shapes was at most, in percent
    static int most;                                                    // so many points are enough for one picture. What has moved by a pixel at the most can wait for the next one
    int work = 0;                                                       // how much there is to paint in this picture, in points

private:
    static Scene*& desk();                                              // one Scene to work on, for all sketches
    void keep();
    void show(const Area& a);
    void paint(lv_layer_t* strip);
    static const lv_obj_class_t KIND;                                   // for LVGL: a thing of its own, that covers all of its place and has no style
    lv_obj_t* obj_ = nullptr;
    Scene* scene_ = nullptr;                                            // what is there
    int w_ = 0, h_ = 0;
};

enum Side : uint8_t { LEFT, MIDDLE, RIGHT };

lv_color_t ink(Ink c);
lv_obj_t* pane(lv_obj_t* parent, int x, int y, int w, int h);                                   // see-through, holds other things
lv_obj_t* card(lv_obj_t* parent, int x, int y, int w, int h, Ink c, int round = 16);
void place(lv_obj_t* o);                                    // for a big new one that is only just coming: LVGL lays it out at the top left first, and would paint the whole screen once for nothing
lv_obj_t* scroller(lv_obj_t* parent, int x, int y, int w, int h);                               // a finger moves what is inside up and down
lv_obj_t* words(lv_obj_t* parent, int x, int y, int w, const lv_font_t& font, Ink c, const char* text = "", Side side = LEFT);     // one line, ends with ... when too long
lv_obj_t* lines(lv_obj_t* parent, int x, int y, int w, int rows, const lv_font_t& font, Ink c, const char* text = "", Side side = LEFT);
lv_obj_t* fit(lv_obj_t* parent, int x, int y, int w, int h, std::initializer_list<const lv_font_t*> fonts, Ink c, const char* text, Side side = LEFT);      // in the first font in which the whole text has room
bool fits(const char* text, int w, int h, const lv_font_t& font);
bool set(lv_obj_t* label, const char* text);                // does nothing when the text is the same, and says whether it was new
uint32_t mark_of(const char* text);                         // a number that stands for a text
void shorten(char* to, size_t size, const char* from, int room, const lv_font_t& font);         // as much of a text as fits into room, then ...
void roll(lv_obj_t* label, const lv_font_t& font);          // if the text is too long it walks through, slowly enough to read, with a rest at the beginning
void setf(lv_obj_t* label, const char* format, ...) __attribute__((format(printf, 2, 3)));
void tint_to(lv_obj_t* label, Ink c);
void font_to(lv_obj_t* label, const lv_font_t& font);          // the same: LVGL would paint it anew for the font that it has already
void show(lv_obj_t* o, bool on);
void layer(lv_obj_t* o, bool on);                           // the same for lv_layer_top() and lv_layer_sys()
Ink touched(Ink c);                                        // the color of a button while a finger is on it
int width_of(const char* text, const lv_font_t& font);
using Click = void (*)(void* self, int number);
void on_tap(lv_obj_t* o, Click f, void* self, int number = 0);                                  // it changes its color while a finger is on it; sliding off cancels
inline bool early = false;                                                                       // this finger came down before anybody could see what is there now: it may push and swipe, but it presses nothing
lv_obj_t* button(lv_obj_t* parent, int x, int y, int w, int h, Ink c, const char* icon, const char* text, Ink text_ink, Click f, void* self, int number = 0);

// little drawings
void draw_sky(Scene& s, const Look& l, float x, float y, float size, int code, bool night, float time);        // the weather, moving a little; code is the WMO number
const char* sky_icon(int code, bool night);
Ink sky_ink(int code, bool night);

}  // namespace boop
