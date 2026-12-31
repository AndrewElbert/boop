// boop.h - Boop's whole screen. The preview in the browser and the robot talk to it only through this file.
//
//   Host    what the device can do for us: send a message to the brain, listen, dim the light, make a sound
//   Boop    begin(), then tick() for every picture; message() for news from the brain; touch(), pet(), shake() for hands
#pragma once
#include <cmath>
#include "dance.h"
#include "ui.h"

struct cJSON;

namespace boop {

struct Host {
    virtual void send(const char* json) = 0;                // a command for the brain, such as {"do": "cancel", "id": "a1"}
    virtual void listen(bool on) = 0;                       // the AI should listen now, or stop
    virtual void light(int percent) = 0;                    // brightness of the screen
    virtual void sound(const char* name) = 0;               // tick, pop, ring; hush: not one more ring
    virtual void keep(const char* name, int value) = 0;     // remember a setting
    virtual void menu() {}                                  // leave this program: M5Stack's menu
};

enum PageId : uint8_t { FACE, WORDS_PAGE, TRAIN_PAGE, WEATHER, TODAY, TIMER_PAGE, OUT_PAGE, SPOT_PAGE, MUSIC_PAGE, PAGES,      // in the order in which a finger finds them: the words for the day come first
                        DANCE_PAGE = PAGES, DRAW_PAGE,  // no finger finds these two: the brain opens them, and they go by themselves
                        NO_PAGE };                      // nothing is there yet

class Boop;

class Page {                                                // one screen. It is made when somebody opens it, and deleted afterwards
public:
    Page(Boop& app) : app(app) {}
    virtual ~Page() {}
    virtual void build(lv_obj_t* root) = 0;
    virtual void tick(float) {}                             // for every picture: only for things that move
    virtual void fresh() {}                                 // once a second, and at once when the brain sent something new
    virtual bool shaken() { return false; }                 // true: this screen does something with it itself
    virtual void hears(const char*) {}                      // Boop says this right now
    virtual void told() {}                                  // it was opened because Boop reads it out loud
    virtual Ink glow() const { return 0; }                  // for the lights on the body; 0: whatever the face wants
    virtual int where() const { return 0; }                 // for the tests: how far somebody has turned the pages in it
    virtual bool moves() const { return false; }            // in the next picture all of it is at another place
    virtual void keep(float (&)[8]) const {}                // somebody switches the light on or off, and the page is made again in other colors:
    virtual void take(const float (&)[8]) {}                // up to 8 numbers from the old one, so that the new one goes on at the same place
    virtual void details(lv_obj_t*) {}                      // open_details() was called: write them on this card, as large as the screen
    Boop& app;
};
Page* make_page(PageId id, Boop& app);
Page* make_weekend(Boop& app);                              // weekend.cpp: a list of ideas
Page* make_spot(Boop& app);                                 // and the restaurant
Page* make_words(Boop& app);                                // words.cpp
Page* make_dance(Boop& app);                                // pages.cpp
struct About { const char* name; const char* icon; Ink tint; };
extern const About ABOUT[PAGES + 2];                        // the last two: the stage, and his paper

class Boop {
public:
    Know know;
    Life life;
    Host* host = nullptr;
    double time = 0;                                        // seconds since the start. As a float it would run almost twice as fast after six days, and on the tenth day stand still
    float phase() const { return float(fmod(time, double(LAP))); }              // the same clock for everything that swings

    void begin(Host& host, uint32_t seed);
    void tick(float seconds, uint32_t now);                 // now: seconds since 1970
    bool message(const char* json);                         // false: not understood
    bool take(const cJSON* m);                              // the same, for somebody who has taken the text apart already

    // hands
    void touch(int x, int y, bool down);
    void pet(bool on);
    void shake();
    void lift();
    void dark(bool on);
    void loud(float v) { life.loud(v); }
    void body(float yaw, float pitch, bool looks, bool covered);               // where his head turns to, and what his camera does: see Life

    // for the pages
    const Look& look() const { return *life.face.look; }
    PageId page() const { return page_; }
    void go(PageId id, int way = 0);
    void set_light(int percent, bool keep = true);
    void set_volume(int percent, bool keep = true);
    int light() const { return light_; }
    int volume() const { return volume_; }
    void send(const char* format, ...) __attribute__((format(printf, 2, 3)));
    void talk();                                            // start listening, or stop
    void open_mail();
    void open_self();                                       // how the robot itself is
    void open_note(const Notice& n);                        // a warning, all of it
    void open_details() { open(DETAILS); }                  // of something on this page. A flick down closes them
    bool details() const { return pop_ == DETAILS; }
    void stop_timer(const char* id);
    void stay() { rest_ = 0; }                              // somebody uses the screen
    bool night() const;
    bool alone() const { return !know.online && time > seen_ + 8; }        // the brain is not there, and it had time to come (back)
    const char* says() const { return says_; }
    bool says_heard() const { return says_heard_; }
    bool busy() const { return overlay_ != nullptr; }
    void whole();                                           // a new screen that is only just coming is there at once: something else needs the glass
    bool hides() const { return wipes_ && shown_.x1 == shown_.x2; }        // there is a new screen, and nobody has seen anything of it yet. The next picture should come at once
    int where() const { return now_ ? now_->where() : 0; }
    bool moves() const { return slide_ > 0 || sheet_ > 0 || (now_ && now_->moves()); }          // for a moment there is much to paint: the device may give it more of its time
    Ink glow() const { const Ink c = now_ && !overlay_ ? now_->glow() : 0; return c ? c : life.glow(); }
    void head(bool on);                                     // the small face in the corner is there, or not
    void headline(const char* text);                        // a page knows a better title than its name; nullptr: nothing is written there, not even the time
    bool new_words() const;                                 // it is morning, and nobody has seen the words for today
    uint32_t dawned = 0;                                    // for which day the sun has risen on the screen already
    bool again = false;                                     // the preview wants to see it once more
    void close();                                           // the pop-up, the details or the panel goes away
    lv_point_t finger{};                                    // for LVGL
    bool finger_down = false;
    lv_point_t land{};                                      // where this finger came down
    bool pulls() const { return y0_ < 42 && y_ > y0_; }     // from the top down: that is for the panel
    bool flicked(int far) const { return down_t_ < 0.4f && (far > 24 || far < -24); }            // a short quick move. Its speed is hard to measure in two or three pictures
    bool listens() const { return stop_ != nullptr; }       // the corner at the top right is taken
    void settle() { new_ = 0.4f; }                          // something else is on the screen from now on
    void dance(Dance d, float at);                          // he dances, and the song is so many seconds after its first count. The brain goes on telling it, because two clocks never run alike. Earlier than -15: it is not there yet
    bool dances() const { return page_ == DANCE_PAGE && pop_ == NONE; }
    bool alone_on_it() const { return page_ == DANCE_PAGE || page_ == DRAW_PAGE; }           // a screen without a header, and without a neighbor to the side
    Dance which_dance() const { return dance_; }
    float dance_time() const { return dance_t_; }
    Stance stance() const;                                  // the head and the lights: in a dance as the dance wants it, or else as his face does

private:
    enum Pop : uint8_t { NONE, PANEL, RINGING, NOTE_POP, MAIL_POP, SELF_POP, DETAILS };
    PageId page_ = NO_PAGE;
    Page* now_ = nullptr;
    lv_obj_t* root_ = nullptr;
    lv_obj_t* overlay_ = nullptr;
    lv_obj_t *stage_ = nullptr, *leaving_ = nullptr;        // under the words of a pop-up: the plain card with its face; and a pop-up that is on its way out
    Pop pop_ = NONE;
    Sketch mini_, pop_sketch_;
    lv_obj_t *title_ = nullptr, *clock_ = nullptr, *link_ = nullptr;           // in the header: its title, the time, and a sign when there is no connection
    lv_obj_t* wake_ = nullptr;                              // the big time while an alarm rings
    lv_obj_t* dot_ = nullptr;                               // green, at the top, on every screen: his camera is on. Whatever takes the pictures lights it, so it can't lie
    lv_obj_t* stop_ = nullptr;                              // "Stop" at the top right of a screen, while it listens. On the face there is a larger one
    int note_ = 0;                                          // which warning the pop-up shows
    int light_ = 80, volume_ = 60, shown_light_ = -1;
    float lamp_ = 100;                                      // how bright the screen is right now
    float rest_ = 0, second_ = 0, says_t_ = 0, slide_ = 0, answer_ = 0;
    int slide_way_ = 0, sheet_way_ = 0;
    lv_area_t shown_ = {0, 0, WIDE_PX - 1, HIGH_PX - 1};    // a new screen is uncovered from one side: this much of it is on the glass
    bool wipes_ = false, paints_ = false, made_ = false;    // made: in this very picture
    void hide();
    void uncover();
    static void only_shown(lv_event_t* e);
    float sheet_ = 0, pop_y_ = 0, pop_k_ = 0;               // from 1 to 0 while a pop-up comes or goes (its way: -1 at the top, 1 at the bottom); place and size of its face
    bool grows_ = false;                                    // it opened over the big face, so that face makes room, and there is never a second one
    bool stale_ = true, dark_ = false, says_heard_ = false, answered_ = false;
    char says_[96] = "", queue_[600] = "";
    struct Noted { uint32_t title, at; } noted_[8] = {};    // warnings that were shown before
    void ring_here();                                       // ringing without the brain
    bool snooze_here(int minutes);
    void tell_rung();
    uint32_t rang_ = 0;                                     // when the thing was due that rang here for the last time
    double seen_ = 0, came_ = 0;                            // when the brain was there for the last time, and when it came (back)
    uint32_t news_ = 0;                                     // the mark of the new warning
    Dance dance_ = NO_DANCE;
    float dance_t_ = 0, dance_off_ = 0, dance_early_ = -99; // seconds since its first count; so much his clock still has to catch up with the song; the best of the messages that say he is early
    float dance_over_ = 0;                                  // he has just stopped: so many seconds a message about that dance may still be on its way
    int dance_late_ = 0;                                    // so many of those came one after the other
    bool note_due_ = false;
    float dawn_in_ = 0;                                     // somebody got up: in so many seconds the sun rises
    // the gesture that is going on
    int x0_ = 0, y0_ = 0, x_ = 0, y_ = 0;
    float down_t_ = 0;
    bool used_ = false, moved_ = false, watched_ = false;
    bool woke_ = false, button_ = false;                    // it began on a sleeping face; it began on a button
    bool unseen_ = false;                                   // it did something that no picture has shown to the pages yet
    struct Step { int x, y; bool down; } later_[8] = {};    // what it did after that
    int waits_ = 0;
    lv_point_t seen_at_{};                                  // where it was in the last picture
    bool held_ = false;                                     // it was down in the last picture
    bool looked_ = false;                                   // it was seen twice: only the second look at a landing finger is exact
    int light0_ = 0, volume0_ = 0;                          // the sliders as this finger found them
    float new_ = 0;                                         // above 0: so new that a finger may still mean what was there before
    bool side_ = false;                                     // the finger pulls the screen to the side

    void dress(const Look& l);
    void header();
    void dot();
    void small_faces();
    void open(Pop p);
    void drop();
    void build_panel();
    void build_ring();
    void build_note();
    bool known(const Notice& n);                            // was this warning here in the last hours? Remembers it
    void build_mail();
    void build_self();
    void say(const char* text, bool heard);
    void next_words();
    bool camera(const cJSON* m);
    bool read(const cJSON* m);
    void take_back();
    void hear_music();                                      // the face hears what is on: a song has a beat, a calm sound has none
    static void tapped(void* self, int number);
};

}  // namespace boop
