// boop.cpp - moving between the screens, gestures, pop-ups. See boop.h
#include "boop.h"
#include "src/core/lv_refr_private.h"                                            // only for lv_inv_area(): nothing public empties the list of what is due

#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>

namespace boop {

constexpr int SLIDE_PX = 26;                                                     // so far the old screen comes along with a finger

// what a button of the frame (not of a page) does
enum Button { GO = 0, HOME = 20, CLOSE, STOP_RING, SNOOZE_RING, TALK, HANG_UP, READ_MAIL, HEART_BACK, ASK_SELF, MENU };

void Boop::begin(Host& h, uint32_t seed)
{
    host = &h;
    life.begin(seed);
    lv_screen_load(card(nullptr, 0, 0, WIDE_PX, HIGH_PX, look().back, 0));      // what was there before stays as it is, only out of sight
    for (lv_obj_t* o : {lv_layer_top(), lv_layer_sys()}) layer(o, false);        // LVGL's own, above everything: nobody is there, and yet it draws them in every strip
    for (lv_event_code_t code : {LV_EVENT_INVALIDATE_AREA, LV_EVENT_RENDER_START, LV_EVENT_RENDER_READY, LV_EVENT_REFR_READY}) lv_display_add_event_cb(lv_display_get_default(), only_shown, code, this);
    dress(DAY);
}

void Boop::dress(const Look& l)                                                 // everything is made again in the new colors
{
    life.face.look = &l;
    lv_obj_set_style_bg_color(lv_screen_active(), ink(look().back), 0);
    const Pop open_now = pop_;
    if (open_now) close();
    const PageId id = page_ == NO_PAGE ? FACE : page_;
    float kept[8] = {};
    if (now_) now_->keep(kept);
    const bool here = answered_;
    page_ = NO_PAGE;
    go(id);
    answered_ = here;
    now_->take(kept);
    if (open_now) {                                                             // it is there already, only its colors change
        open(open_now), sheet_ = 0;
        for (lv_obj_t* o : {stage_, overlay_}) if (o) lv_obj_set_y(o, 0);
        small_faces();
    }
    hide(), made_ = true;                                                       // and in the next picture everybody sees all of it
}

// A new screen does not slide in, it stands there and is uncovered from one side. A picture in which everything is at another place takes the robot 40 to 60 ms,
// one in which 60 more columns appear 10. What is not uncovered yet stays on the glass as it was: nothing out there is painted.
// To make a screen takes as long as to paint the half of it. So the picture in which it is made shows nothing of it, and the next one begins, right after it
void Boop::only_shown(lv_event_t* e)
{
    Boop& b = *static_cast<Boop*>(lv_event_get_user_data(e));
    if (const lv_event_code_t code = lv_event_get_code(e); code != LV_EVENT_INVALIDATE_AREA) {
        b.paints_ = code == LV_EVENT_RENDER_START;
        if (code == LV_EVENT_REFR_READY) b.made_ = false;
        return;
    }
    if (!b.wipes_ || b.paints_) return;                                         // while it paints, LVGL only asks how high a strip may be
    lv_area_t& a = *lv_event_get_invalidated_area(e);
    const lv_area_t& s = b.shown_;
    a = {LV_MAX(a.x1, s.x1), LV_MAX(a.y1, s.y1), LV_MIN(a.x2, s.x2), LV_MIN(a.y2, s.y2)};
    if (a.x1 > a.x2 || a.y1 > a.y2) a = {s.x1, s.y1, s.x1, s.y1};
}

void Boop::hide()                                                               // LVGL wants to paint something. So it gets a single point, in the corner from which the new screen comes
{
    wipes_ = true, lv_inv_area(nullptr, nullptr);                               // a row that was pressed, or news on the page under it: painted now it would show a piece of the new screen too early
    const bool far = slide_ > 0 ? slide_way_ > 0 : sheet_way_ > 0;
    const int x = far ? WIDE_PX - 1 : 0, y = far ? HIGH_PX - 1 : 0;
    shown_ = {x, y, x, y};
}

void Boop::uncover()                                                            // as much as slide_ and sheet_ say. What opens over the big face moves by itself, so all of that is there at once
{
    const lv_area_t was = shown_;
    const float sheet = grows_ ? 0 : sheet_;
    shown_ = {0, 0, WIDE_PX - 1, HIGH_PX - 1};
    if (const int x = int(WIDE_PX * slide_); slide_ > 0) (slide_way_ > 0 ? shown_.x1 : shown_.x2) = slide_way_ > 0 ? x : WIDE_PX - 1 - x;
    if (const int y = int(HIGH_PX * sheet); sheet > 0) (sheet_way_ > 0 ? shown_.y1 : shown_.y2) = sheet_way_ > 0 ? y : HIGH_PX - 1 - y;
    lv_area_t strip = shown_;
    constexpr int OVER = 3;                                                     // a letter may hang over beside its text, and LVGL leaves it out where it paints nothing but that. So each piece takes a bit of the one before
    if (was.x1 < was.x2) {                                                      // otherwise this is the first piece, and all of it is new
        if (was.x1 > shown_.x1) strip.x2 = was.x1 + OVER; else if (was.x2 < shown_.x2) strip.x1 = was.x2 - OVER;
        if (was.y1 > shown_.y1) strip.y2 = was.y1 + OVER; else if (was.y2 < shown_.y2) strip.y1 = was.y2 - OVER;
    }
    lv_obj_invalidate_area(lv_screen_active(), &strip);
    wipes_ = slide_ > 0 || sheet > 0;
}

void Boop::whole() { if (wipes_) slide_ = 0, sheet_ = grows_ ? sheet_ : 0, wipes_ = false, lv_obj_invalidate(lv_screen_active()); }

void Boop::hear_music()
{
    const Music& m = know.music;
    life.music(!m.playing || alone() ? Life::SILENT : m.kind == Music::SONG ? Life::BEAT : Life::SOFT);        // without the brain nobody knows what is on
}

void Boop::set_light(int percent, bool keep)
{
    light_ = percent < 5 ? 5 : percent > 100 ? 100 : percent;
    if (keep) host->keep("light", light_);
}

void Boop::set_volume(int percent, bool keep)
{
    volume_ = percent < 0 ? 0 : percent > 100 ? 100 : percent;
    if (keep) host->keep("volume", volume_);
}

bool Boop::new_words() const
{
    const Words& w = know.words;
    const int h = know.clock().hour;
    return again ? w.on : w.on && !w.seen && !w.done && know.zoned && dawned != w.day && h >= 4 && h < 12 && know.now < w.day + 20 * 3600;
}

bool Boop::night() const
{
    const int h = know.clock().hour;
    return dark_ || h >= 23 || h < 6;
}

void Boop::send(const char* format, ...)
{
    char text[400];
    va_list list;
    va_start(list, format);
    vsnprintf(text, sizeof text, format, list);
    va_end(list);
    host->send(text);
}

void Boop::talk()
{
    const bool on = life.mode() == Life::IDLE;
    host->sound(on ? "pop" : "tick");
    host->listen(on);
    settle();                                                                   // two quick taps are one wish. Otherwise the second one would take it back
}

// ---------------------------------------------------------------- screens
void Boop::go(PageId id, int way)
{
    if (id == page_) return;
    if (pop_ == DETAILS) close();                                               // they belong to the page that goes
    drop();
    used_ |= finger_down, settle();                                             // a finger that is down now meant the page that goes
    if (page_ == TRAIN_PAGE) know.train_to[0] = 0;
    if (page_ == DANCE_PAGE) send("{\"do\":\"danced\",\"all\":%d}", dance_t_ >= dance_ends(dance_)), dance_over_ = 3;             // the music ends with it
    if (way) dawn_in_ = 0;                                                      // somebody has other plans for the morning
    slide_ = way && !overlay_ ? 1 : 0, slide_way_ = way, side_ = false;         // under a pop-up nobody sees a page come
    if (!overlay_) sheet_ = 0, wipes_ = false;
    if (slide_ > 0) hide(), made_ = true;                                       // the new screen comes from that side
    delete now_;
    mini_.off(), title_ = clock_ = link_ = stop_ = nullptr;
    if (root_) lv_obj_delete(root_);
    if (page_ == DRAW_PAGE) know.drawing.forget();                              // nobody keeps it
    page_ = id, rest_ = 0, answered_ = side_ = false, stale_ = true;            // stale: the clock in the header does not wait for the next second
    root_ = pane(lv_screen_active(), 0, 0, WIDE_PX, HIGH_PX);
    for (lv_obj_t* o : {stage_, overlay_}) if (o) lv_obj_move_foreground(o);
    dot();
    if (id != FACE && id != MUSIC_PAGE && id != DANCE_PAGE && id != DRAW_PAGE) header();
    now_ = make_page(id, *this);
    now_->build(root_);
    now_->fresh();
    now_->tick(0);
    small_faces();
}

// ---------------------------------------------------------------- he dances
void Boop::dance(Dance d, float at)
{
    if (d == NO_DANCE || at > dance_ends(d)) { if (page_ == DANCE_PAGE) go(FACE, -1); return; }
    const bool starts = at < -15;
    if (page_ == DANCE_PAGE && d == dance_ && !starts) {                        // two clocks. A message can come late, but never early
        const float off = at - dance_t_;
        dance_early_ = off < 0 ? fmaxf(dance_early_, off) : off, dance_late_ = off < 0 ? dance_late_ + 1 : 0;
        const bool jumps = fabsf(dance_early_) > 0.3f;                          // nobody sees his clock catch up. A jump everybody sees
        if (off < 0 && dance_late_ < (jumps ? 2 : 4)) return;                   // one that says he is early was only slow on its way. Four of them are right, or two when it is much: then somebody has moved the song
        dance_off_ = jumps ? 0 : dance_early_, dance_t_ += jumps ? dance_early_ : 0, dance_early_ = -99, dance_late_ = 0;
        return;
    }
    if (page_ != DANCE_PAGE && dance_over_ > 0 && !starts) return;              // it was still on its way when he stopped
    if (pop_ == RINGING) { send("{\"do\":\"danced\",\"all\":0}"); return; }   // that comes first, and the song goes again
    host->listen(false);                                                        // the song would go straight into his ear
    if (pop_ != NONE) close();
    if (page_ == DANCE_PAGE && d != dance_) go(FACE);
    dance_ = d, dance_t_ = at, dance_off_ = 0, dance_early_ = -99, dance_late_ = 0;
    go(DANCE_PAGE, 1);
}

Stance Boop::stance() const
{
    if (dances()) return dance_stance(dance_, dance_t_);
    Stance s;
    life.head(s.yaw, s.pitch), life.home(s.home_yaw, s.home_pitch), s.left = s.right = glow(), s.open = life.open();
    if (page_ == DRAW_PAGE && know.drawing.draws()) s.yaw = s.home_yaw, s.pitch = s.home_pitch - (know.drawing.looks_up() ? 0 : 8);             // to whoever he draws, and down to his paper
    return s;
}

void Boop::body(float yaw, float pitch, bool looks, bool covered)
{
    life.body(yaw, pitch, looks, covered);
    if (looks != (dot_ != nullptr)) dot();
}

void Boop::dot()                                                                // made again after every new screen, so it lies on top of all of them
{
    if (dot_) lv_obj_delete(dot_), dot_ = nullptr;
    if (life.looks()) dot_ = card(lv_screen_active(), WIDE_PX / 2 - 4, 3, 8, 8, 0x2FBF4F, 4), lv_obj_remove_flag(dot_, LV_OBJ_FLAG_CLICKABLE);
}

void Boop::header()
{
    const About& a = ABOUT[page_];
    const bool poster = page_ == SPOT_PAGE;                                     // that one needs the whole screen, so only the small face stays, in a corner
    lv_obj_t* back = poster ? card(root_, -12, -12, 74, 54, look().back, 14) : pane(root_, 0, 0, 66, 42);
    mini_.make(back, poster ? 20 : 8, poster ? 15 : 3, 50, 36);
    on_tap(back, tapped, this, HOME);
    if (poster) lv_obj_set_style_bg_color(back, ink(look().back), LV_STATE_PRESSED);                          // the face ducks, and that is enough: a darker card would look like a frame around it
    if (poster || page_ == WORDS_PAGE) return;
    title_ = words(root_, 66, 8, 184, boop_20, look().tone(a.tint), a.name);
    clock_ = words(root_, 236, 11, 74, boop_16, look().quiet, "", RIGHT);       // on one line with the title
    link_ = words(root_, 240, 10, 20, icons_20, look().quiet, "", MIDDLE);
}

void Boop::headline(const char* text)
{
    for (lv_obj_t* o : {title_, clock_, link_}) if (o) show(o, text);
    if (!text || !title_) return;
    const bool small = width_of(text, boop_20) > 172;                           // a long one must not run into the sign beside the time
    font_to(title_, small ? boop_16 : boop_20), lv_obj_set_y(title_, small ? 11 : 8), set(title_, text);
}

void Boop::head(bool on) { if (mini_.on()) show(lv_obj_get_parent(mini_.obj()), on), small_faces(); }

void Boop::small_faces()                                                        // the one in the header and the one in a pop-up
{
    if (mini_.on() && !overlay_ && !lv_obj_has_flag(lv_obj_get_parent(mini_.obj()), LV_OBJ_FLAG_HIDDEN)) {
        const bool finger = lv_obj_has_state(lv_obj_get_parent(mini_.obj()), LV_STATE_PRESSED);                         // it ducks a little
        mini_.draw(look().back, [&](Scene& s) { life.draw(s, 25, finger ? 20 : 19, finger ? 0.18f : 0.21f, true); });
    }
    if (pop_sketch_.on()) pop_sketch_.draw(look().back, [this](Scene& s) {
        const float ring = pop_ == RINGING ? sinf(phase() * 34) * 3 * (fmodf(phase(), 1.1f) < 0.55f) : 0;
        const float gone = 1 - sheet_, big = !grows_ ? 0 : leaving_ ? gone * gone * (3 - 2 * gone) : sheet_ * sheet_;    // 1: where the face page has it. It starts softly, so that it never runs into the words
        life.draw(s, 160 + ring, pop_y_ + (122 - pop_y_) * big, pop_k_ + (1 - pop_k_) * big);
    });
}

void Boop::tick(float dt, uint32_t now)
{
    if (waits_ && !unseen_) {                                                   // what the finger did next
        Step next[8];
        const int n = waits_;
        memcpy(next, later_, sizeof next), waits_ = 0;
        for (int i = 0; i < n; i++) touch(next[i].x, next[i].y, next[i].down);
    }
    unseen_ = false, seen_at_ = finger;
    time += dt, rest_ += dt, second_ += dt, down_t_ += held_ ? dt : 0, new_ -= new_ > 0 ? dt : 0;
    const bool next = now != know.now;
    know.now = now;
    if (know.online) know.last = now, seen_ = time;
    if (dance_over_ > 0) dance_over_ -= dt;
    if (page_ == DANCE_PAGE) {
        rest_ = 0, life.wake();                                                 // on the stage nobody gets sleepy, and in a dark room the screen stays on
        const float catches = fmaxf(-dt * 0.12f, fminf(dt * 0.12f, dance_off_));
        dance_t_ += dt + catches, dance_off_ -= catches;
        if (dance_t_ >= dance_ends(dance_)) go(FACE, -1), life.act(PROUD, 3);
        else if (pop_ != NONE) go(FACE);                                        // something rings
    }
    if (page_ == DRAW_PAGE && know.drawing.draws()) rest_ = 0, life.wake();     // and whoever is being drawn wants to see how it goes on
    if (page_ != FACE || pop_ != NONE || know.next_timer()) life.hears();       // no nap and no long look around: there is something to see, or somebody waits for a timer
    const bool slept = life.asleep();
    life.step(dt);
    if (life.asleep() != slept) stale_ = true;                                  // not up to a second later
    if (const char* d = life.sleep.news()) { char t[48]; snprintf(t, sizeof t, "{\"do\":\"dreamed\",\"what\":\"%s\"}", d), host->send(t); }
    // cream would light up a dark bedroom: night colors from the moment it falls asleep until somebody switches the light on.
    // So a look at the clock at 3 AM stays dark, too
    const Look& wear = life.asleep() || (dark_ && !look().light) ? NIGHT : DAY;
    if (&wear != &look()) dress(wear);

    // a new second, or news from the brain
    stale_ |= next;
    const bool holds = (finger_down || held_) && !used_ && down_t_ < 1;         // news may build the page anew, and take the button away from under the finger. It is pressed in the picture in which the finger goes
    held_ = finger_down;
    if (stale_ && !holds) {
        stale_ = false;
        if (clock_) { char t[16]; know.time_text(t, sizeof t, now, false); set(clock_, t); }
        if (link_) set(link_, alone() ? ICON_WIFI_OFF : "");
        hear_music();
        if (wake_) { char t[16]; know.time_text(t, sizeof t, now, false); set(wake_, t); }
        now_->fresh();
    }
    const float piece = made_ ? 0 : hides() ? 0.25f : fminf(dt * 9, 0.25f);     // of a new screen: never more than a quarter in one picture, and that much in the first one
    if (slide_ > 0) {
        const float far = wipes_ ? piece : dt * 8;
        if (!side_) slide_ = slide_ > far + (wipes_ ? 0 : 0.48f) ? slide_ - far : 0;
        if (!wipes_) lv_obj_set_x(root_, int(slide_way_ * SLIDE_PX * slide_ * slide_));          // a finger pulls the old one a bit
    }
    if (wipes_ && !grows_ && sheet_ > 0) sheet_ = sheet_ > piece ? sheet_ - piece : 0;
    else if (lv_obj_t* moves = leaving_ ? leaving_ : overlay_; moves && sheet_ > 0 && !made_) {    // over the big face a pop-up slides: it brakes when it comes, and gathers speed when it goes
        sheet_ = sheet_ > dt * (leaving_ ? 7 : 11) ? sheet_ - dt * 6 : 0;       // slow pictures: what is left goes with this one, instead of 60 ms more for a few points
        const float far = leaving_ ? 1 - sheet_ : sheet_;
        const int y = int(sheet_way_ * HIGH_PX * far * far);
        lv_obj_set_y(moves, y);
        if (sheet_ <= 0) drop();
    }
    if (wipes_ && !made_) uncover();
    if (const bool ears = life.mode() == Life::HEARING && page_ != FACE && !alone_on_it() && pop_ == NONE; ears != listens()) {        // it goes on listening after an answer, and everybody should see how to end that
        if (stop_) lv_obj_delete(stop_), stop_ = nullptr;
        else stop_ = button(root_, 234, 3, 78, 36, look().card, ICON_MIC, "Stop", look().text, tapped, this, HANG_UP);
        if (clock_) show(clock_, !ears);
        stale_ = true;
    }
    if (!overlay_) now_->tick(dt);                                              // a pop-up covers everything: what moves under it would only cost time
    small_faces();

    // words under the face
    if (says_t_ > 0 && (says_t_ -= dt) <= 0) next_words();

    // back to the face when nobody uses the screen
    const bool quiet = life.mode() == Life::IDLE;
    if (!quiet) rest_ = 0;
    if (answered_ && quiet && rest_ > answer_ && pop_ == NONE) go(FACE, -1);
    else if (page_ != FACE && quiet && rest_ > 45 && pop_ == NONE) go(FACE, -1);
    if (note_due_ && pop_ == NONE && !alone_on_it() && !dark_ && quiet && !finger_down) {                 // a warning waits until nobody talks or dances
        note_due_ = false;
        const Notice* n = nullptr;
        for (const Notice& x : know.notices) if (x.bad && !x.trains && (!n || mark_of(x.title) == news_)) n = &x;       // the new one is the headline, the others stand under it
        if (n) open_note(*n);
    }
    if (dawn_in_ > 0 && page_ == FACE && pop_ == NONE && quiet && !finger_down && !note_due_ && (dawn_in_ -= dt) <= 0 && new_words()) go(WORDS_PAGE);           // the day begins
    if (next) ring_here();
    if (pop_ == PANEL && rest_ > 12) close();
    if (pop_ == NOTE_POP && rest_ > 25) close();
    if (pop_ == MAIL_POP && rest_ > 60) close();
    if (pop_ == SELF_POP && rest_ > 25) close();
    if (pop_ == DETAILS && rest_ > (dark_ ? 6 : 90)) go(FACE, -1);               // somebody gets the phone, or two people talk about it. But when the light goes off it is bedtime

    // The lamp. In the dark it goes down slowly, together with the eyelids; a hand or an alarm brings it back at once, but not to full power: its white eyes would dazzle whoever touches it at 3 AM
    const bool dim = dark_ && (rest_ > 10 || (page_ == FACE && life.dreamy()));
    const int most = dark_ && pop_ != PANEL && light_ > 40 ? 40 : light_;
    // By day it takes a nap when nobody is there: a third of the light. It ages by the hour, and faster the brighter it is
    const float want = pop_ == RINGING ? 100 : life.asleep() ? 4 : dim && most > 12 ? 12 : life.naps() ? fmaxf(most / 3.f, fminf(most, 20)) : most;
    lamp_ = want < light_ && lamp_ > want ? fmaxf(want, lamp_ * (1 - dt * (dark_ ? 0.8f : 0.3f))) : want;
    if (const int now_shown = int(lamp_ + 0.5f); now_shown != shown_light_) host->light(shown_light_ = now_shown);
}

// ---------------------------------------------------------------- words: what it heard and what it says, two lines at a time
void Boop::say(const char* text, bool heard)
{
    if (heard) { queue_[0] = 0, says_heard_ = true, put(says_, text), says_t_ = 6, stale_ = true; return; }
    if (int i; know.mentioned(text, &i)) know.pick = i, know.picked++;          // its poster comes up while Boop talks about it
    if (now_) now_->hears(text);
    const size_t have = strlen(queue_);
    if (have + 2 < sizeof queue_) {
        if (have) strcat(queue_, " ");
        put(queue_ + strlen(queue_), sizeof queue_ - strlen(queue_), text);
    }
    if (says_t_ <= 0 || !says_[0] || says_heard_) next_words();
}

void Boop::next_words()
{
    char* q = queue_;
    while (*q == ' ') q++;
    if (!*q) { says_[0] = 0, says_t_ = 0, stale_ = true; return; }
    // as many words as fit into two lines
    size_t cut = 0;
    char part[96];
    for (size_t i = 1;; i++) {
        if (q[i] != ' ' && q[i]) continue;
        if (i >= sizeof part - 1) break;
        memcpy(part, q, i), part[i] = 0;
        lv_point_t size;
        lv_text_get_size(&size, part, &boop_20, 0, 0, 296, LV_TEXT_FLAG_NONE);
        if (size.y > 2 * boop_20.line_height) break;
        cut = i;
        if (!q[i]) break;
    }
    if (!cut) cut = strlen(q) < sizeof part - 1 ? strlen(q) : sizeof part - 1;
    memcpy(says_, q, cut), says_[cut] = 0;
    memmove(queue_, q + cut, strlen(q + cut) + 1);
    says_heard_ = false;
    says_t_ = 1.0f + cut * 0.058f;                                              // about as long as the voice needs
    stale_ = true;
}

// ---------------------------------------------------------------- hands
void Boop::take_back()                                                          // the finger means something else by now, and no longer the button on which it landed
{
    if (lv_obj_t* o = lv_indev_search_obj(root_, &land)) lv_obj_remove_state(o, LV_STATE_PRESSED);
    lv_indev_wait_release(lv_indev_get_next(nullptr));
}

void Boop::touch(int x, int y, bool down)
{
    // Buttons and pages look at the finger once for every picture. When it comes or goes and they have not seen yet what it did before, that waits for the
    // next picture: so no tap is too short, two quick ones are two, and a flick is seen before the finger has gone
    if (waits_ || (down != finger_down && unseen_)) {
        if (waits_ > 1 && down && later_[waits_ - 1].down && later_[waits_ - 2].down) waits_--;                 // on its way only the last place counts
        later_[waits_ < 8 ? waits_++ : 7] = {x, y, down};
        return;
    }
    const bool first = down && !finger_down, last = !down && finger_down;
    finger_down = down;
    if (down) finger = {x, y};
    if (!first && !last && !down) return;
    if (first || last || ((page_ != FACE || pop_ != NONE || button_) && abs(x - seen_at_.x) + abs(y - seen_at_.y) > 8)) unseen_ = true;      // the big face itself follows every step right here
    if (last) life.let_go();
    rest_ = 0, answered_ &= dark_;                                              // Boop showed it as an answer, and now a hand uses it: so it stays as long as any other screen
    const float fx = x - 160.f, fy = y - 122.f;
    if (first) early = new_ > 0.15f || (new_ > 0 && abs(x - x0_) < 30 && abs(y - y0_) < 30);               // a quarter of a second for everybody, and longer for the second one of two quick taps
    if (first) x0_ = x, y0_ = y, land = finger, down_t_ = 0, used_ = moved_ = watched_ = woke_ = looked_ = false, button_ = lv_indev_search_obj(root_, &finger);       // LVGL's "active object" is only there while LVGL itself is at work
    if (first && page_ != FACE) life.wake();                                    // nobody can sleep while somebody turns the pages
    if (first && alone_on_it() && pop_ == NONE) { used_ = true, lv_indev_wait_release(lv_indev_get_next(nullptr)), host->sound("pop"), go(FACE, -1); return; }         // a finger ends it, wherever it lands
    x_ = down ? x : x_, y_ = down ? y : y_;
    const int dx = x_ - x0_, dy = y_ - y0_;
    lv_indev_t* in = lv_indev_get_next(nullptr);
    if (first && sheet_ > 0) used_ = true, lv_indev_wait_release(in);           // while a pop-up comes or goes a tap was meant for something else
    if (down && !first && !looked_) {                                           // the first look at a landing finger can be a millimeter off. The second one is right, so it landed there
        looked_ = true;
        if (!used_ && !woke_ && (x != x0_ || y != y0_) && abs(x - x0_) < 14 && abs(y - y0_) < 14) {
            land = finger, button_ = lv_indev_search_obj(root_, &finger);
            finger_down = false, lv_indev_wait_release(in), lv_indev_read(in), finger_down = true, lv_indev_read(in);         // for LVGL, too: the button beside it is free again, without a click
        }
    }
    if (abs(x_ - land.x) > 10 || abs(y_ - land.y) > 10) moved_ = true;
    if (used_) return;
    if (pop_ == PANEL) {
        if (first) light0_ = light_, volume0_ = volume_;
        if (dy < -30 && dy < -abs(dx)) {                                        // pushed up again. Who began on a slider did not mean the slider
            if (y0_ <= 96) set_light(light0_), set_volume(volume0_);
            used_ = true, lv_indev_wait_release(in), close();
        }
        return;
    }
    if (pop_ == DETAILS && down && dy > 40 && dy > abs(dx)) { used_ = true, lv_indev_wait_release(in), host->sound("tick"), close(); return; }
    if (pop_ != NONE) return;
    if (down && pulls() && dy > 34 && dy > abs(dx)) {                           // pulled down from the top
        used_ = true, lv_indev_wait_release(in), life.let_go(), open(PANEL);
        return;
    }
    if (page_ == FACE) {
        if (first && life.asleep()) woke_ = true, lv_indev_wait_release(in), life.tap(fx, fy), host->sound("pop");          // the first touch only wakes it, no matter where it lands and how long the finger stays
        if (down) {                                                             // the eyes go to the finger at once: that is the quickest answer there is
            if (!watched_) watched_ = true, life.watch(x0_ - 160.f, y0_ - 122.f);
            life.watch(fx, fy);
        }
        if (button_ && abs(dx) > 16) button_ = false, take_back();
        if (last) {
            const bool flick = abs(dx) > 60 && abs(dx) * 5 > abs(dy) * 6 && down_t_ < 0.8f && !life.wiggled();     // see below
            if (flick) go(PageId(dx < 0 ? 1 : PAGES - 1), dx < 0 ? 1 : -1), new_ = 0;                   // who turns the pages may press at once
            else if (!moved_ && down_t_ < 1 && !button_ && !woke_ && !early) {
                const Life::Spot hit = life.tap(fx, fy);
                if (hit == Life::NOWHERE) talk();
                else host->sound("pop");
            }
        }
        return;
    }
    // to the side: from 2 mm on the screen comes along, half as far as the finger, and after 5 mm the next one is there. Let go before that, and it slides back
    // Up to 40 degrees it may be slanted: a thumb swipes in an arc. The direction counts from where the finger really landed, or 10 pixels at the start would turn it by 30 degrees
    if (down && !side_ && abs(dx) > 16 && abs(x_ - land.x) * 5 > abs(y_ - land.y) * 6 && !lv_indev_get_scroll_obj(in)) side_ = true, take_back();
    if (!side_) return;
    if (down && abs(dx) > 40 && abs(dx) > abs(dy)) {
        used_ = true;
        go(PageId((page_ + (dx < 0 ? 1 : PAGES - 1)) % PAGES), dx < 0 ? 1 : -1), new_ = 0;
        return;
    }
    side_ = !last;
    whole();                                                                    // it is only just coming, and somebody pulls it on already
    if (down && down_t_ < 0.12f) return;                                        // a quick finger is there in no time: moving the old screen a bit first would only make the new one 60 ms late
    slide_way_ = dx < 0 ? -1 : 1, slide_ = 0.01f + sqrtf((abs(dx) > 16 ? abs(dx) - 16 : 0) / (2.0f * SLIDE_PX));        // tick() moves it by SLIDE_PX * slide_ * slide_
}

void Boop::pet(bool on)
{
    rest_ = 0;
    if (on && pop_ == RINGING) { tapped(this, STOP_RING); return; }             // patting it on the head stops the alarm
    life.pet(on);
    if (on && page_ != FACE && pop_ == NONE && !answered_) go(FACE, -1);
}

void Boop::shake()
{
    if (dances()) return;                                                       // the sensor for that sits in his head, and right now he shakes it himself
    rest_ = 0;
    if (page_ != FACE && pop_ == NONE && !(now_ && now_->shaken())) go(FACE, -1);
    life.shake();
}

void Boop::lift() { rest_ = 0; life.lift(); }

void Boop::dark(bool on)
{
    dark_ = on, rest_ = 0, stale_ = true;
    if (on && page_ != FACE) answered_ = true, answer_ = 6;       // somebody goes to bed: back to the face, so it can fall asleep
    dawn_in_ = on ? 0 : 2.6f;                                     // the light goes on in the morning: first a yawn, then the sun
    life.dark(on);
}

// ---------------------------------------------------------------- pop-ups
void Boop::drop()                                                               // what was on its way out is gone now
{
    if (!leaving_) return;
    pop_sketch_.off();
    lv_obj_delete(leaving_);
    if (stage_) lv_obj_delete(stage_);
    leaving_ = stage_ = nullptr, sheet_ = 0;
}

void Boop::close()
{
    drop();
    used_ |= finger_down, settle();
    if (pop_ == RINGING) host->sound("hush");                                   // not one more bell
    if (overlay_) leaving_ = overlay_, sheet_ = 0.65f;                          // it goes the way it came. From a full 1 its first step is 6 points, and nobody sees that for 100 ms
    grows_ = grows_ && page_ == FACE;
    if (leaving_ && !grows_) sheet_way_ = -sheet_way_, slide_ = 0, hide(), drop(), sheet_ = 1;       // it is gone at once, and what was under it is uncovered from the other side
    overlay_ = wake_ = nullptr, pop_ = NONE, rest_ = 0, stale_ = true;
    if (know.ring.on) return;
    life.act(HAPPY, 0.6f);
}

void Boop::open(Pop p)
{
    drop();
    if (overlay_) leaving_ = overlay_, overlay_ = nullptr, drop();              // one after the other: the old one makes way at once
    used_ |= finger_down;
    if (p != PANEL) settle();                                                   // that one is pulled down by a hand, which then has a long way to its buttons
    pop_ = p, rest_ = 0, side_ = false, wake_ = nullptr;
    sheet_way_ = p == PANEL ? -1 : 1, grows_ = p != PANEL && p != DETAILS && page_ == FACE, sheet_ = grows_ ? 0.85f : 1;
    slide_ = 0, hide(), made_ = true;                                           // nobody sees how it is built
    lv_obj_t* all = card(lv_screen_active(), 0, 0, WIDE_PX, HIGH_PX, look().back, 0);
    lv_obj_set_style_outline_width(all, 3, 0), lv_obj_set_style_outline_color(all, ink(look().card2), 0);               // its edge, which one only sees while it moves
    overlay_ = p == PANEL || p == DETAILS ? all : pane(lv_screen_active(), 0, 0, WIDE_PX, HIGH_PX);
    lv_obj_add_flag(overlay_, LV_OBJ_FLAG_CLICKABLE);
    dot();
    if (p == PANEL || p == DETAILS) {
        if (p == PANEL) build_panel(); else now_->details(overlay_);
        return;
    }
    stage_ = all, pop_y_ = p == RINGING ? 64 : 48, pop_k_ = p == RINGING ? 0.58f : 0.5f;
    pop_sketch_.make(stage_, 0, 0, WIDE_PX, grows_ ? HIGH_PX : p == RINGING ? 120 : 96);
    if (p == RINGING) build_ring();
    if (p == NOTE_POP) build_note();
    if (p == MAIL_POP) build_mail();
    if (p == SELF_POP) build_self();
    if (grows_) lv_obj_set_y(overlay_, int(HIGH_PX * sheet_ * sheet_));         // a part of it is there in the first picture already
    small_faces();                                                              // right now, or the first picture has a black hole
}

void Boop::open_mail() { if (know.mail.on) open(MAIL_POP); }
void Boop::open_self() { open(SELF_POP); }

void Boop::build_ring()
{
    life.wake();
    life.act(SURPRISED, 0.6f);
    life.feel(HAPPY);
    host->sound("ring");
    const char* what = know.ring.what[0] ? know.ring.what : !know.ring.alarm ? "Time is up!" : know.clock().hour < 12 ? "Good morning!" : "Wake up!";
    if (know.ring.alarm && fits(what, 292, boop_20.line_height, boop_16)) {     // the first question of somebody who wakes up: what time is it?
        pop_y_ = 42, pop_k_ = 0.42f, pop_sketch_.make(stage_, 0, 0, WIDE_PX, grows_ ? HIGH_PX : 84);
        char t[16];
        know.time_text(t, sizeof t, know.now, false);
        fit(overlay_, 14, 82, 292, boop_20.line_height, {&boop_20, &boop_16}, look().quiet, what, MIDDLE);
        wake_ = words(overlay_, 0, 110, WIDE_PX, boop_56, look().text, t, MIDDLE);
    } else fit(overlay_, 14, 110, 292, 54, {&boop_26, &boop_20, &boop_16}, look().text, what, MIDDLE);
    button(overlay_, 14, 166, 140, 60, look().card2, ICON_SNOOZE, know.ring.alarm ? "9 more min" : "5 more min", look().text, tapped, this, SNOOZE_RING);
    button(overlay_, 166, 166, 140, 60, tint::ORANGE, ICON_CHECK, "Stop", 0x2A1405, tapped, this, STOP_RING);
}

bool Boop::known(const Notice& n)
{
    const uint32_t h = mark_of(n.title);
    Noted* old = noted_;
    for (Noted& x : noted_) {
        if (x.title == h) { const bool recent = know.now - x.at < 6 * 3600; x.at = know.now; return recent; }
        if (x.at < old->at) old = &x;
    }
    *old = {h, know.now};
    return false;
}

// ---------------------------------------------------------------- ringing, also without the brain
// Usually the brain rings, and takes what rang off its lists within two seconds. But when the Mac sleeps or the Wi-Fi is gone, nobody does, and the pizza burns.
// So what is still on a list 8 seconds after its time rings here.
void Boop::ring_here()
{
    if (know.ring.on) {
        if ((know.now - rang_) % 15 == 8 && rest_ < (know.ring.alarm ? 300 : 60)) host->sound("ring");       // again and again, an alarm longer than a timer. The brain rings, too, but maybe in another room
        if (rest_ > 600) know.ring.on = false, close();                         // nobody is at home
        return;
    }
    if (time < came_ + 8) return;                                               // it is just back and may want to do it itself
    const auto due = [this](const auto& x) { return !x.rung && x.at + 8 <= know.now && x.at + 600 > know.now; };
    const auto ring = [this](auto& x, const char* plain, bool alarm) {
        x.rung = know.ring.on = true, know.ring.alarm = alarm, know.ring.id[0] = 0, rang_ = x.at;
        put(know.ring.what, strcmp(x.what, plain) ? x.what : "");
        open(RINGING);
    };
    for (Timer& t : know.timers) if (due(t)) {
        for (Plan& p : know.plans) if (p.kind == 'a' && p.at == t.at) p.rung = true;                       // an alarm stands on both lists
        return ring(t, t.alarm ? "Alarm" : "Timer", t.alarm);
    }
    for (Plan& p : know.plans) if (p.kind == 'r' && !p.all_day && due(p)) return ring(p, "Reminder", false);
}

bool Boop::snooze_here(int minutes)                                             // true: it rang here, so it waits here
{
    bool mine = false;
    const auto later = [&](auto& x) { if (x.rung && x.at == rang_) x.at = know.now + minutes * 60, x.rung = false, mine = true; };
    if (!know.ring.id[0]) { for (Timer& t : know.timers) later(t); for (Plan& p : know.plans) later(p); }
    return mine;
}

void Boop::tell_rung()                                                          // what rang here does not have to ring again there
{
    for (const Timer& t : know.timers) if (t.rung) send("{\"do\":\"cancel\",\"id\":\"%s\"}", Quoted(t.id).s);
}

void Boop::stop_timer(const char* id)
{
    if (!alone()) { send("{\"do\":\"cancel\",\"id\":\"%s\"}", Quoted(id).s); return; }
    for (Timer& t : know.timers) if (!strcmp(t.id, id)) t.at = know.now, t.rung = true, stale_ = true;          // the brain hears about it when it is back
}

void Boop::open_note(const Notice& n) { note_ = int(&n - know.notices.row), open(NOTE_POP); }

void Boop::build_note()
{
    const Notice& n = know.notices.row[note_ < know.notices.n ? note_ : 0];
    char more[160] = "";
    if (!n.trains) for (const Notice& x : know.notices) if (&x != &n && !x.trains) {
        const size_t have = strlen(more);
        snprintf(more + have, sizeof more - have, "%s%s", have ? ", " : "Also: ", x.title);
    }
    life.act(SURPRISED, 1.4f);
    host->sound("pop");
    const int row = boop_16.line_height, below = !more[0] ? 0 : fits(more, 292, row, boop_16) ? row : 2 * row;       // the names of the others stand under it
    const bool face = fits(n.text, 292, 68 - below, boop_16);                   // else the words need its place
    if (!face) pop_sketch_.off(), grows_ = false;
    const int top = face ? 92 : 8, high = (face ? 68 : 148) - below;
    const bool one = width_of(n.text, boop_20) > 292 && width_of(n.text, boop_16) <= 292;             // better one smaller line than a lonely "PM" in a second one
    fit(overlay_, 8, top, 304, 34, {&boop_26, &boop_20}, look().tone(tint::ORANGE), n.trains ? "Train trouble" : n.title, MIDDLE);
    fit(overlay_, 14, top + 34, 292, high, {one ? &boop_16 : &boop_20, &boop_16}, look().text, n.text, MIDDLE);
    if (more[0]) lines(overlay_, 14, top + 34 + high, 292, below / row, boop_16, look().quiet, more, MIDDLE);
    button(overlay_, 100, 197, 120, 38, look().card2, nullptr, "Got it", look().text, tapped, this, CLOSE);
}

void Boop::build_mail()
{
    life.feel(LOVING);
    char title[60];
    snprintf(title, sizeof title, "From %s", know.mail.from[0] ? know.mail.from : "somebody");
    const char* text = width_of(know.mail.text, boop_20) ? know.mail.text : "Only an emoji. I can't draw those yet!";       // the brain takes them out, and nothing is left
    const bool long_one = !fits(text, 292, 80, boop_16);                        // then the words need the place of the face
    if (long_one) pop_sketch_.off(), grows_ = false;
    words(overlay_, 14, long_one ? 10 : 94, 292, boop_16, look().tone(tint::PINK), title, MIDDLE);
    if (!long_one || fits(text, 292, 158, boop_16)) fit(overlay_, 14, long_one ? 34 : 115, 292, long_one ? 158 : 80, {&boop_20, &boop_16}, look().text, text, MIDDLE);
    else {                                                                      // a very long one moves with the finger
        lv_point_t size;
        lv_text_get_size(&size, text, &boop_16, 0, 0, 292, LV_TEXT_FLAG_NONE);
        lv_obj_t* all = scroller(overlay_, 14, 34, 304, 158);
        lines(all, 0, 0, 292, size.y / boop_16.line_height, boop_16, look().text, text);
        pane(all, 0, size.y, 10, 12);
    }
    if (know.mail.from[0]) button(overlay_, 14, 198, 170, 38, look().card2, ICON_HEART, "Heart back", look().tone(tint::PINK), tapped, this, HEART_BACK);
    button(overlay_, know.mail.from[0] ? 196 : 100, 198, know.mail.from[0] ? 110 : 120, 38, look().card2, nullptr, "Got it", look().text, tapped, this, READ_MAIL);
}

void Boop::build_self()                                                         // battery, Wi-Fi and the Mac: what somebody wants to know when it behaves strangely
{
    const Self& s = know.self;
    char t[80], since[24];
    const auto row = [this](int i, const char* icon, Ink c, const char* text) { words(overlay_, 40, 95 + i * 30, 24, icons_20, look().tone(c), icon, MIDDLE), words(overlay_, 74, 92 + i * 30, 236, boop_20, look().text, text); };
    if (s.battery < 0) put(t, "I can't feel my battery");
    else snprintf(t, sizeof t, "%d%%, %s", s.battery, s.plugged ? "plugged in" : "on battery");
    row(0, s.plugged ? ICON_BOLT : ICON_BATTERY, s.plugged || s.battery > 15 ? tint::GREEN : tint::ORANGE, t);
    static const char* const WIFI[] = {"No Wi-Fi", "Weak Wi-Fi", "Good Wi-Fi", "Strong Wi-Fi"};
    row(1, s.wifi > 0 ? ICON_WORLD : ICON_WIFI_OFF, s.wifi > 1 ? tint::GREEN : tint::ORANGE, WIFI[s.wifi < 0 ? 0 : s.wifi > 3 ? 3 : s.wifi]);
    if (know.online) put(t, "The Mac is there");
    else if (know.last) know.last_text(since, sizeof since), snprintf(t, sizeof t, "No Mac since %s", since);
    else put(t, "I can't find the Mac");
    row(2, ICON_HOME, know.online ? tint::GREEN : tint::ORANGE, t);
    words(overlay_, 170, 8, 142, boop_16, look().quiet, s.version, RIGHT);
    button(overlay_, 14, 198, 170, 38, look().card2, nullptr, "M5Stack menu", look().text, tapped, this, MENU);
    button(overlay_, 196, 198, 110, 38, look().card2, nullptr, "Got it", look().text, tapped, this, CLOSE);
}

static void slid(lv_event_t* e)                                                 // the bar goes to the finger as soon as it lands. LVGL alone would wait until it has moved by 10 pixels, or has gone
{
    Boop* b = static_cast<Boop*>(lv_event_get_user_data(e));
    lv_obj_t* o = static_cast<lv_obj_t*>(lv_event_get_target(e));
    const lv_event_code_t code = lv_event_get_code(e);
    const bool light = lv_obj_get_user_data(o) != nullptr, done = code == LV_EVENT_RELEASED;
    if (!b->busy()) return;                                                     // the panel was pushed up, and is on its way out
    if (code == LV_EVENT_PRESSED || code == LV_EVENT_PRESSING) {
        const int low = lv_slider_get_min_value(o), all = lv_slider_get_max_value(o) - low, w = lv_obj_get_width(o);
        lv_slider_set_value(o, low + ((b->finger.x - lv_obj_get_x(o)) * all + w / 2) / w, LV_ANIM_OFF);
    }
    b->stay();
    if (light) b->set_light(lv_slider_get_value(o), done);
    else b->set_volume(lv_slider_get_value(o), done);
}

static void slider(Boop* b, lv_obj_t* parent, int y, const char* icon, Ink c, int value, bool light)
{
    words(parent, 12, y + 6, 28, icons_28, b->look().tone(c), icon, MIDDLE);
    lv_obj_t* s = lv_slider_create(parent);
    lv_obj_remove_style_all(s);
    lv_obj_set_pos(s, 50, y);
    lv_obj_set_size(s, 262, 40);
    lv_slider_set_range(s, light ? 5 : 0, 100);
    lv_slider_set_value(s, value, LV_ANIM_OFF);
    for (lv_part_t part : {LV_PART_MAIN, LV_PART_INDICATOR}) {
        lv_obj_set_style_bg_opa(s, LV_OPA_COVER, part);
        lv_obj_set_style_radius(s, 14, part);
        lv_obj_set_style_bg_color(s, ink(part == LV_PART_MAIN ? b->look().card2 : c), part);
    }
    lv_obj_set_user_data(s, light ? b : nullptr);
    for (lv_event_code_t code : {LV_EVENT_PRESSED, LV_EVENT_PRESSING, LV_EVENT_VALUE_CHANGED, LV_EVENT_RELEASED}) lv_obj_add_event_cb(s, slid, code, b);
}

void Boop::build_panel()
{
    slider(this, overlay_, 8, ICON_SUN, tint::YELLOW, light_, true);
    slider(this, overlay_, 54, ICON_VOLUME, tint::TEAL, volume_, false);
    for (int row = 0; row < 2; row++) {                                         // four above, the others below. A long name gets a wider button, and both rows go from edge to edge
        const int first = row ? 5 : 1, n = row ? PAGES - 5 : 4;
        int rest = 304 - 4 * (n - 1), x = 8;
        for (int i = 0; i < n; i++) rest -= width_of(ABOUT[first + i].name, boop_16);
        for (int i = 0; i < n; i++) {
            const About& a = ABOUT[first + i];
            const int w = width_of(a.name, boop_16) + rest * (i + 1) / n - rest * i / n;
            lv_obj_t* o = card(overlay_, x, 100 + row * 49, w, 45, look().card, 14);
            words(o, 0, 3, w, icons_20, look().tone(a.tint), a.icon, MIDDLE);
            words(o, 0, 23, w, boop_16, look().text, a.name, MIDDLE);
            on_tap(o, tapped, this, GO + first + i);
            x += w + 4;
        }
    }
    const Self& s = know.self;
    const int w = s.known ? 113 : 150;                                          // on the robot there is a third button: how it is
    button(overlay_, 8, 200, w, 36, look().card2, ICON_MIC, "Talk", look().text, tapped, this, TALK);
    button(overlay_, 12 + w, 200, w, 36, look().card2, nullptr, "Back", look().text, tapped, this, CLOSE);      // to the screen under the panel; the way home is the little Boop
    if (!s.known) return;
    char t[12] = "?";
    if (s.battery >= 0) snprintf(t, sizeof t, "%d", s.battery);
    button(overlay_, 242, 200, 70, 36, look().card2, s.plugged ? ICON_BOLT : ICON_BATTERY, t, s.plugged || s.battery > 15 ? look().text : look().tone(tint::ORANGE), tapped, this, ASK_SELF);
}

void Boop::tapped(void* self, int number)
{
    Boop& b = *static_cast<Boop*>(self);
    b.rest_ = 0;
    b.host->sound("tick");
    if (number < PAGES) { b.close(); b.go(PageId(number), 1); return; }
    switch (number) {
        case HOME: if (b.overlay_) b.close(); b.go(FACE, -1); break;
        case STOP_RING: b.know.ring.on = false; b.send("{\"do\":\"heard\",\"id\":\"%s\"}", Quoted(b.know.ring.id).s); b.tell_rung(); b.close(); b.life.act(HAPPY, 1.6f); if (b.know.ring.alarm) b.go(FACE, -1), b.dawn_in_ = 1.8f; break;
        case SNOOZE_RING: {
            const int minutes = b.know.ring.alarm ? 9 : 5;
            b.know.ring.on = false;
            if (!b.snooze_here(minutes)) b.send("{\"do\":\"snooze\",\"minutes\":%d,\"id\":\"%s\"}", minutes, Quoted(b.know.ring.id).s);
            b.close();
            break;
        }
        case TALK: b.close(); b.go(FACE, -1); if (b.life.mode() == Life::IDLE) b.talk(); break;
        case HANG_UP: if (b.life.mode() != Life::IDLE) b.talk(); break;
        case ASK_SELF: b.open_self(); break;
        case MENU: b.close(); b.host->menu(); break;
        case HEART_BACK:
            b.send("{\"do\":\"message\",\"to\":\"%s\",\"sender\":\"%s\",\"text\":\"A heart, just for you.\"}", Quoted(b.know.mail.from).s, Quoted(b.know.mail.to).s);
            [[fallthrough]];
        case READ_MAIL: b.send("{\"do\":\"read\",\"id\":\"%s\"}", Quoted(b.know.mail.id).s); b.know.mail.on = false; b.close(); b.life.act(number == HEART_BACK ? KISSY : HAPPY, 1.6f); break;
        default: if (b.overlay_) b.close();
    }
}

}  // namespace boop
