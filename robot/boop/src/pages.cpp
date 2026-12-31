// pages.cpp - the screens. Each one is a small class: build() makes its things, fresh() fills in what is known, tick() moves.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "boop.h"
#include "posters.h"
#include "stage.h"

namespace boop {

const About ABOUT[PAGES + 2] = {
    {"Face", ICON_FACE, tint::PINK}, {"Words", ICON_DAWN, tint::ORANGE}, {"Trains", ICON_TRAIN, tint::GREEN}, {"Weather", ICON_WEATHER, tint::BLUE}, {"Today", ICON_TODAY, tint::ORANGE},
    {"Timers", ICON_TIMER, tint::YELLOW}, {"Weekend", ICON_PARTY, tint::VIOLET}, {"Food", ICON_FOOD, tint::TEAL}, {"Music", ICON_MUSIC, tint::PINK},
    {"Dance", ICON_MUSIC, tint::PINK}, {"Drawing", ICON_FACE, tint::PINK},
};

namespace {

void short_time(char* to, size_t size, int seconds)                             // 4:05 or 1:02:09
{
    if (seconds < 0) seconds = 0;
    if (seconds >= 3600) snprintf(to, size, "%d:%02d:%02d", seconds / 3600, seconds / 60 % 60, seconds % 60);
    else snprintf(to, size, "%d:%02d", seconds / 60, seconds % 60);
}

void away_text(char* to, size_t size, int seconds)                              // in 25 min, in 2 h
{
    const int m = (seconds + 59) / 60;
    if (m <= 1) put(to, size, "now");
    else if (m < 90) snprintf(to, size, "in %d min", m);
    else snprintf(to, size, "in %d h", (m + 30) / 60);
}

int minutes_to(int seconds, bool walks)                                        // 2:50 is "3 min" for a train that comes, as the voice says it; but somebody who has to leave gets the full minutes that are left
{
    const int m = walks ? seconds / 60 : (seconds + 30) / 60;
    return m < 1 ? 1 : m > 99 ? 99 : m;
}

const lv_font_t& name_and_time(char* to, size_t size, const char* name, const char* time, int room)       // "Dentist in 35 min". A long name gets smaller letters, then dots; the time always stays
{
    snprintf(to, size, "%s %s", name, time);
    if (width_of(to, boop_20) <= room) return boop_20;
    char part[56];
    shorten(part, sizeof part, name, room - width_of(time, boop_16) - 5, boop_16);
    snprintf(to, size, "%s %s", part, time);
    return boop_16;
}

void rail_sign(lv_obj_t* parent, int x, int y, int size, const Train& t)        // the round sign of a line, as in the station
{
    const Ink back = t.ink;
    const bool light = (back >> 16 & 255) * 3 + (back >> 8 & 255) * 6 + (back & 255) > 1750;
    const lv_font_t& font = size >= 36 ? boop_20 : boop_16;
    const int need = width_of(t.tag, font) + 8, w = need > size ? need : size, h = need > size ? size - 6 : size;
    lv_obj_t* o = card(parent, x, y + (size - h) / 2, w, h, back, h / 2);       // round, or longer for a sign such as SL1
    words(o, 0, (h - font.line_height) / 2, w, font, light ? 0x141414 : 0xFFFFFF, t.tag, MIDDLE);
}

// ---------------------------------------------------------------- the face
class FacePage : public Page {
public:
    using Page::Page;
    Sketch face;
    lv_obj_t *time = nullptr, *late = nullptr, *sky = nullptr, *sky_i = nullptr, *chip = nullptr, *chip_i = nullptr, *chip_t = nullptr, *said = nullptr, *bell = nullptr, *bell_i = nullptr, *corner[2] = {}, *stop = nullptr;
    int chip_go = 0;
    char chip_was[80] = "", hour[16] = "";                                      // what the two clocks should say
    bool nightly = false;                                                       // it sleeps, or somebody woke it in the dark: a big clock
    bool wakes = false, tells = false;                                          // an alarm will ring in the next hours; there is something for the chip
    static constexpr float DEEP = 62;                                           // so far down the blanket and the big clock are out of sight
    float low = DEEP;
    static constexpr int ROOM = 246;                                            // for the words on the chip
    float up = 0;                                                               // 0: the face in the middle, 1: a bit higher and smaller, to make room for words
    bool ears = false;                                                          // it listens, and a button under the face says how to end that
    static constexpr int STOP_W = 210, STOP_H = 40, STOP_Y = 194, STOP_X = (WIDE_PX - STOP_W) / 2;

    void build(lv_obj_t* root) override
    {
        const Look& l = app.look();
        face.make(root, 0, 0, WIDE_PX, HIGH_PX);
        lv_obj_t* top = pane(root, 0, 0, WIDE_PX, 46);                          // together: LVGL asks everything on the page about every strip, and most strips lie below
        time = words(top, 12, 7, 66, boop_20, l.quiet);
        sky = words(top, 218, 7, 66, boop_20, l.quiet, "", RIGHT);
        sky_i = words(top, 288, 9, 20, icons_20, l.quiet, "", MIDDLE);
        chip = card(root, 60, 199, 200, 34, l.card, 17);
        chip_i = words(chip, 0, 7, 20, icons_20, l.text);
        chip_t = words(chip, 0, 4, 150, boop_20, l.text);
        on_tap(chip, [](void* self, int) { static_cast<FacePage*>(self)->open(); }, this);
        lv_obj_set_ext_click_area(chip, 10);                                    // a finger that lands just beside it does not want to talk
        for (int i = 0; i < 2; i++) corner[i] = pane(top, i ? 212 : 0, 0, i ? 108 : 100, 46), on_tap(corner[i], [](void* self, int n) { Boop& b = static_cast<FacePage*>(self)->app; b.host->sound("tick"), b.go(PageId(n), 1); }, this, i ? WEATHER : TODAY);      // the clock and the weather open their screens
        said = lines(root, 12, 186, 296, 2, boop_20, l.text, "", MIDDLE);
        late = words(root, 100, 198, 120, boop_36, l.quiet, "", MIDDLE);
        bell_i = words(root, 230, 210, 20, icons_20, l.quiet, ICON_ALARM, MIDDLE);          // at night: when it will wake somebody
        bell = words(root, 254, 207, 62, boop_20, l.quiet);
        stop = pane(root, STOP_X, STOP_Y, STOP_W, STOP_H);                       // see-through: the bars move inside, so all of it is painted with the face
        words(stop, 84, (STOP_H - boop_20.line_height) / 2, STOP_W - 88, boop_20, l.text, "Tap to stop");
        lv_obj_add_flag(stop, LV_OBJ_FLAG_CLICKABLE), lv_obj_set_ext_click_area(stop, 6);
        on_tap(stop, [](void* self, int) { static_cast<FacePage*>(self)->app.talk(); }, this);
        show(chip, false), show(said, false), show(stop, false);
    }

    void open()
    {
        app.host->sound("tick");
        if (chip_go < 0) chip_go == -1 ? app.open_mail() : app.open_self();
        else if (chip_go) app.go(PageId(chip_go), 1);
    }

    void put_chip(const char* icon, Ink c, const char* text, int page)
    {
        chip_go = page;
        tint_to(chip_i, app.look().tone(c)), set(chip_i, icon);
        if (!strcmp(chip_was, text)) return;
        put(chip_was, text);
        const bool small = width_of(text, boop_20) > ROOM;
        const lv_font_t& font = small ? boop_16 : boop_20;
        int w = width_of(text, font) + 2;
        if (w > ROOM + 2) w = ROOM + 2;
        const int all = w + 56;
        lv_obj_set_size(chip, all, 34), lv_obj_set_x(chip, (WIDE_PX - all) / 2);
        lv_obj_set_pos(chip_i, 14, 7), lv_obj_set_pos(chip_t, 42, small ? 6 : 4);
        lv_obj_set_style_text_font(chip_t, &font, 0), lv_obj_set_size(chip_t, w, font.line_height), set(chip_t, text);
    }

    void fresh() override
    {
        const Know& k = app.know;
        const char* below = app.says()[0] ? app.says() : k.self.state;          // while it starts, it says what it is busy with
        const bool asleep = app.life.asleep(), idle = app.life.mode() == Life::IDLE, words_now = below[0] != 0, light = app.look().light;
        char t[80];

        // what is next: one thing, or nothing
        const Timer *timer = k.next_timer(), *alarm = k.next_alarm();
        const Plan* plan = k.next_plan();
        const bool on_battery = k.self.known && !k.self.plugged && k.self.battery >= 0;
        bool have = true;
        if (timer && (!k.mail.on || timer->at < k.now + 600)) short_time(t, sizeof t, int(timer->at - k.now)), put_chip(ICON_TIMER, tint::YELLOW, t, TIMER_PAGE);
        else if (k.mail.on) snprintf(t, sizeof t, "For %s", k.mail.to), put_chip(ICON_MAIL, tint::PINK, t, -1);
        else if (on_battery && k.self.battery <= 15) snprintf(t, sizeof t, "%d%%, plug me in", k.self.battery), put_chip(ICON_BATTERY, tint::ORANGE, t, -2);
        else if (on_battery && alarm && alarm->at < k.now + 10 * 3600) put_chip(ICON_BATTERY, tint::ORANGE, "Plug me in for the alarm", -2);          // it saves its battery, so it would be asleep by then
        else if (plan && plan->at < k.now + 3600) {
            char in[16];
            away_text(in, sizeof in, int(plan->at) - int(k.now));
            name_and_time(t, sizeof t, plan->what, in, ROOM), put_chip(ICON_TODAY, tint::ORANGE, t, TODAY);
        } else if (k.notices.n && k.notices.row[0].bad && !k.old() && light) put_chip(k.notices.row[0].trains ? ICON_TRAIN : ICON_WARN, tint::ORANGE, k.notices.row[0].trains ? "Train trouble" : k.notices.row[0].title, k.notices.row[0].trains ? TRAIN_PAGE : WEATHER);
        else if (app.new_words()) put_chip(ICON_DAWN, tint::ORANGE, "Words for today", WORDS_PAGE);
        else if (k.music.playing && !app.alone()) put_chip(ICON_MUSIC, tint::VIOLET, k.music.name, MUSIC_PAGE);
        else if (const int h = k.clock().hour; k.words.on && !k.words.done && light && k.zoned && k.now < k.words.day + 20 * 3600 && ((h >= 4 && h < 12) || h >= 18)) put_chip(ICON_DAWN, tint::ORANGE, h < 12 ? "Today's goal" : "How did it go?", WORDS_PAGE);
        else have = false;
        tells = have && idle && !words_now && !asleep;

        const Notice* storm = k.trouble(false);
        nightly = asleep || (!light && idle && !words_now && !have);
        const char* const shown = lv_label_get_text(time);
        const bool at_once = !shown[0] || strcmp(hour, shown);                  // the page is new, or this has waited for a second already: see tick()
        k.time_text(hour, sizeof hour, k.now, false);
        if (at_once) set(time, hour), set(late, hour);
        if (app.alone()) set(sky, ""), set(sky_i, ICON_WIFI_OFF);               // the brain is not there
        else if (k.sky.known) setf(sky, "%d°", k.sky.now), set(sky_i, storm ? ICON_WARN : sky_icon(k.sky.code, k.sky.night));
        tint_to(sky_i, storm && !app.alone() ? app.look().tone(tint::ORANGE) : app.look().quiet);
        show(sky, !asleep), show(sky_i, !asleep), show(time, !nightly);
        for (lv_obj_t* c : corner) show(c, !asleep);                            // the first tap only wakes it
        wakes = alarm && alarm->at < k.now + 16 * 3600;
        if (wakes) k.time_text(t, sizeof t, alarm->at, false), set(bell, t);
        set(said, below), tint_to(said, app.says_heard() || !app.says()[0] ? app.look().quiet : app.look().text);
        if (words_now) lv_obj_set_y(said, width_of(below, boop_20) > 296 ? 184 : 198);
        show(said, words_now);
    }

    void tick(float dt) override
    {
        const float want = app.says()[0] || app.know.self.state[0] ? 1 : nightly ? 0.3f : 0;
        const float way = want - up, step = fabsf(way) * (dt * 7 > 1 ? 1 : dt * 7) + dt * 0.4f;                          // the last bit at a steady pace: a whole face for a fraction of a pixel costs as much as for ten
        up = step >= fabsf(way) ? want : up + (way > 0 ? step : -step);
        const float bed = app.life.sleep.aside();                               // it makes room for a dream
        const float x = 160 - 67 * bed, y = 122 - up * 22 + 14 * bed, size = 1 - up * 0.1f - 0.3f * bed;
        const bool hears = app.life.mode() == Life::HEARING && !app.says()[0];
        if (hears != ears) ears = hears, show(stop, ears);
        face.draw(app.look().back, [&](Scene& s) {
            app.life.draw(s, x, y, size), app.life.draw_bed(s, x, y, size), s.place(0, 0, 1), s.fade(1);
            if (!ears) { s.skip(6); return; }
            s.box(160, STOP_Y + STOP_H / 2, STOP_W, STOP_H, STOP_H / 2, app.look().card), app.life.draw_ears(s, STOP_X + 44, STOP_Y + STOP_H / 2);
        });
        if (face.work < 5000) set(time, hour), set(late, hour);                 // a new minute comes in a picture in which there is little else to paint. That is one of the next few
        // the big clock and the alarm lie on the blanket: they come and go with it. Only in the dark they stay when somebody wakes it
        const float below = app.life.sleep.below(), pace = dt * 150;
        if (nightly) low = app.life.asleep() ? fminf(low, below) : fmaxf(0, low - pace);
        else low = below < DEEP ? below : fminf(DEEP, low + pace);
        const bool big = low < 44;
        show(late, big), show(bell, big && wakes), show(bell_i, big && wakes), show(chip, tells && !big);
        if (const int at = int(low + 0.5f); big) lv_obj_set_y(late, 198 + at), lv_obj_set_y(bell, 207 + at), lv_obj_set_y(bell_i, 210 + at);
    }
};

// ---------------------------------------------------------------- trains
class TrainPage : public Page {
public:
    using Page::Page;
    lv_obj_t *root = nullptr, *all = nullptr, *big = nullptr, *unit = nullptr, *over = nullptr, *under = nullptr, *name[5] = {}, *left[5] = {}, *rest = nullptr;
    unsigned seen = ~0u, noted = ~0u;
    int first = 0;
    bool lost = false;                                                          // no connection, and all trains it knew are gone
    static constexpr int ROOM = 232;                                            // for a name and its minutes, in the small rows

    void build(lv_obj_t* r) override { root = r; }

    static void swap(void* self, int n)
    {
        TrainPage& p = *static_cast<TrainPage*>(self);
        put(p.app.know.train_to, p.app.know.trains.row[n].to);
        lv_obj_scroll_to_y(p.rest, 0, LV_ANIM_OFF);
        p.app.host->sound("tick"), p.app.stay(), p.app.settle(), p.seen = ~0u, p.fresh();
    }
    static void why(void* self, int n) { Boop& b = static_cast<TrainPage*>(self)->app; if (n < b.know.notices.n) b.open_note(b.know.notices.row[n]); }

    void make()
    {
        const Look& l = app.look();
        const Know& k = app.know;
        const int at = rest ? lv_obj_get_scroll_y(rest) : 0;
        if (all) lv_obj_delete(all);
        all = pane(root, 0, 42, WIDE_PX, HIGH_PX - 42);
        big = rest = nullptr;
        for (lv_obj_t*& o : left) o = nullptr;
        const Notice* trouble = nullptr;
        for (const Notice& n : k.notices) if (n.trains && !trouble) trouble = &n;
        if (lost) {
            char t[80], since[20];
            k.last_text(since, sizeof since), snprintf(t, sizeof t, "No train times since %s.\nIs the Mac on?", since);
            fit(all, 8, 60, 304, 50, {&boop_20, &boop_16}, l.quiet, t, MIDDLE);
            return;
        }
        if (!k.trains.n) {
            lines(all, 24, 60, 272, 3, boop_20, l.quiet, k.no_trains[0] ? k.no_trains : "No trains right now.", MIDDLE);
            return;
        }
        const Train* wanted = k.next_train();                                   // the big card: the one they asked about, or the one to leave for first
        for (const Train& x : k.trains) if (k.train_to[0] && !strcmp(x.to, k.train_to)) wanted = &x;
        first = wanted ? int(wanted - k.trains.row) : 0;
        const Train& t = k.trains.row[first];
        lv_obj_t* c = card(all, 8, 0, 304, 100, l.wash(t.ink, 0.26f), 18);
        rail_sign(c, 12, 12, 40, t);
        fit(c, 62, 7, 128, 50, {&boop_20, &boop_16}, l.text, t.to);
        char s[60];
        snprintf(s, sizeof s, "%s, %d min walk", t.stop, t.walk);
        if (t.walk <= 0 || width_of(s, boop_16) > 180) put(s, t.stop);
        words(c, 12, 70, 180, boop_16, mix(l.quiet, l.text, 0.5f), s);
        over = words(c, 196, 3, 100, boop_16, mix(l.quiet, l.text, 0.5f), "", MIDDLE);
        big = words(c, 196, 23, 70, boop_56, l.text);
        unit = words(c, 260, 45, 40, boop_20, l.text, "min");
        under = words(c, 196, 72, 100, boop_16, mix(l.quiet, l.text, 0.5f), "", MIDDLE);
        int slot = 0;
        rest = scroller(all, 0, 106, WIDE_PX, trouble ? 42 : 92);               // the others: two have room, or one and the trouble; a finger brings the next ones
        for (int i = 0; i < k.trains.n && slot < 5; i++) {
            if (i == first) continue;
            const Train& o = k.trains.row[i];
            lv_obj_t* b = card(rest, 8, slot * 46, 304, 42, l.card, 14);
            rail_sign(b, 6, 6, 30, o);
            name[slot] = words(b, 50, 9, 150, boop_20, l.text, o.to);
            left[slot] = words(b, 196, 9, 98, boop_20, l.text, "", RIGHT);
            on_tap(b, swap, this, i), slot++;
        }
        lv_obj_scroll_to_y(rest, at, LV_ANIM_OFF);
        if (trouble) {                                                          // the first two lines stand still, a tap shows all of it
            lv_obj_t* strip = card(all, 8, 151, 304, 45, l.wash(tint::ORANGE, 0.3f), 14);
            words(strip, 10, 12, 20, icons_20, l.tone(tint::ORANGE), ICON_WARN);
            lines(strip, 38, 1, 260, 2, boop_16, l.text, trouble->text);
            on_tap(strip, why, this, int(trouble - k.notices.row));
        }
    }

    static void make_room(lv_obj_t* label, const char* text, int room)          // smaller letters when a long name would touch the minutes, and dots when that is not enough
    {
        const bool tight = width_of(text, boop_20) > room;
        const lv_font_t& font = tight ? boop_16 : boop_20;
        lv_obj_set_style_text_font(label, &font, 0), lv_obj_set_pos(label, 50, tight ? 12 : 9), lv_obj_set_size(label, room, font.line_height);
    }

    void minutes(char* to, size_t size, const Train& t)                         // the next two, such as 3, 11 min
    {
        int n = 0;
        size_t have = 0;
        to[0] = 0;
        for (int i = 0; i < t.n && n < 2; i++) {
            const int s = int(t.at[i]) - int(app.know.now);
            if (s < -15) continue;
            have += size_t(snprintf(to + have, size - have, "%s%d", n ? ", " : "", s < 30 ? 0 : (s + 30) / 60)), n++;
        }
        if (n) snprintf(to + have, size - have, " min");
    }

    void fresh() override
    {
        const Know& k = app.know;
        const bool gone = app.alone() && !k.next_train();
        if (seen != k.seen[TRAINS] || noted != k.seen[NOTICES] || lost != gone) seen = k.seen[TRAINS], noted = k.seen[NOTICES], lost = gone, make();
        if (!big) return;
        const Train& t = k.trains.row[first];
        uint32_t which = 0;
        const int go = k.leave_in(t, &which);
        char s[40], u[16];
        const bool walks = t.walk > 0, none = go <= -9999, now = !none && go < 45;
        const lv_font_t& font = now ? boop_36 : boop_56;
        if (none) put(s, "–"); else if (now) put(s, walks ? "Go!" : "now"); else snprintf(s, sizeof s, "%d", minutes_to(go, walks));
        set(over, none ? "no train" : now ? (walks ? "leave" : "it is here") : walks ? "leave in" : "comes in");
        const int w = width_of(s, font), x = 246 - (w + (now || none ? 0 : 42)) / 2;
        font_to(big, font), lv_obj_set_pos(big, x, now ? 30 : 23), lv_obj_set_size(big, w + 4, font.line_height), set(big, s);
        lv_obj_set_x(unit, x + w + 5), show(unit, !now && !none);
        tint_to(big, walks && !none && go < 120 ? app.look().tone(tint::ORANGE) : app.look().text);
        if (none) set(under, ""); else k.time_text(u, sizeof u, which, false), setf(under, walks ? "for the %s" : "at %s", u);
        int slot = 0;
        for (int i = 0; i < k.trains.n && slot < 5; i++) if (i != first && left[slot]) {
            const char* to = k.trains.row[i].to;
            minutes(s, sizeof s, k.trains.row[i]);
            if (char* unit = strstr(s, " min"); unit && width_of(to, boop_16) > ROOM - width_of(s, boop_20)) *unit = 0;      // "5, 14" is clear enough
            if (set(left[slot], s)) make_room(name[slot], to, ROOM - width_of(s, boop_20));
            slot++;
        }
    }
};

// ---------------------------------------------------------------- weather
class WeatherPage : public Page {
public:
    using Page::Page;
    Sketch sky;
    lv_obj_t *root = nullptr, *all = nullptr;
    unsigned seen = ~0u, noted = ~0u;
    float wait = 0;
    bool old = false, warned = false;

    void build(lv_obj_t* r) override { root = r; }
    static void why(void* self, int n) { Boop& b = static_cast<WeatherPage*>(self)->app; if (n < b.know.notices.n) b.open_note(b.know.notices.row[n]); }

    void fresh() override
    {
        const Know& k = app.know;
        if (seen == k.seen[SKY] && noted == k.seen[NOTICES] && old == k.old()) return;
        seen = k.seen[SKY], noted = k.seen[NOTICES], old = k.old();
        const Look& l = app.look();
        const Sky& s = k.sky;
        sky.off();
        if (all) lv_obj_delete(all);
        all = pane(root, 0, 40, WIDE_PX, HIGH_PX - 40);
        char t[80], since[20];
        if (!s.known || old) {
            if (s.known) k.last_text(since, sizeof since), snprintf(t, sizeof t, "No weather since %s.\nIs the Mac on?", since); else put(t, "I don't know the weather yet.");
            fit(all, 8, 60, 304, 50, {&boop_20, &boop_16}, l.quiet, t, MIDDLE);
            return;
        }
        const Notice* warn = nullptr;
        int others = 0;
        for (const Notice& n : k.notices) if (!n.trains) { if (warn) others++; else warn = &n; }
        warned = warn != nullptr;
        sky.make(all, 10, 0, 108, warned ? 82 : 100);
        snprintf(t, sizeof t, "%d°", s.now);
        fit(all, 126, 2, 134, boop_56.line_height, {&boop_56, &boop_36}, l.text, t);
        snprintf(t, sizeof t, "%d°", s.high), words(all, 244, -2, 66, boop_20, l.text, t, RIGHT);       // level with the top and the foot of the big number
        snprintf(t, sizeof t, "%d°", s.low), words(all, 244, 24, 66, boop_20, l.quiet, t, RIGHT);

        if (warn) {                                                             // it takes the line of "feels like 29°", stands still, and a tap shows all of it
            snprintf(t, sizeof t, "%s, %s", s.text, s.more);
            fit(all, 128, 54, 184, boop_20.line_height, {&boop_16}, l.text, width_of(t, boop_16) > 184 ? s.more : t);       // the picture shows the rain anyway
            lv_obj_t* tip = card(all, 8, 84, 304, 48, l.wash(tint::ORANGE, 0.3f), 14);
            words(tip, 11, others ? 4 : 14, 20, icons_20, l.tone(tint::ORANGE), ICON_WARN);
            if (others) snprintf(t, sizeof t, "+%d", others), words(tip, 4, 24, 34, boop_16, l.text, t, MIDDLE);         // so many more, under the sign
            shorten(t, sizeof t, warn->title, 256, boop_16), words(tip, 39, 3, 256, boop_16, l.text, t);
            shorten(t, sizeof t, warn->text, 256, boop_16), words(tip, 39, 24, 256, boop_16, l.text, t);
            on_tap(tip, why, this, int(warn - k.notices.row));
        } else {
            words(all, 128, 54, 184, boop_20, l.text, s.text);
            words(all, 128, 78, 184, boop_16, l.quiet, s.more);
            lv_obj_t* tip = card(all, 8, 103, 304, 30, l.card, 15);
            words(tip, 12, 5, 20, icons_20, l.tone(tint::BLUE), !strcmp(s.take, "umbrella") ? ICON_UMBRELLA : !strcmp(s.take, "coat") ? ICON_COAT : s.rain >= 40 ? ICON_DROP : ICON_CHECK);
            roll(words(tip, 40, 4, 254, boop_16, l.text, s.say[0] ? s.say : "Nothing special today."), boop_16);
        }

        const int n = s.hours.n;
        for (int i = 0; i < n; i++) {
            const Hour& h = s.hours.row[i];
            const int x = 6 + i * 308 / n, wide = 308 / n;
            const Know::Clock c = k.clock(h.at);
            snprintf(t, sizeof t, "%d%s", (c.hour + 11) % 12 + 1, c.hour < 12 ? "am" : "pm"), words(all, x, 137, wide, boop_16, l.quiet, t, MIDDLE);
            words(all, x, 158, wide, icons_20, l.tone(sky_ink(h.code, h.night)), sky_icon(h.code, h.night), MIDDLE);
            snprintf(t, sizeof t, "%d°", h.temp), words(all, x + 3, 178, wide, boop_16, l.text, t, MIDDLE);             // the digits in the middle: the little circle does not count
        }
        wait = 0;
    }

    void tick(float dt) override
    {
        if (!sky.on() || (wait -= dt) > 0) return;
        wait = 0.06f;                                                           // calm movement, half as many pictures
        sky.draw(app.look().back, [this](Scene& s) { draw_sky(s, app.look(), 54, warned ? 41 : 50, warned ? 82 : 100, app.know.sky.code, app.know.sky.night, app.phase()); });
    }
};

// ---------------------------------------------------------------- today
class TodayPage : public Page {
public:
    using Page::Page;
    lv_obj_t *root = nullptr, *all = nullptr;
    unsigned seen = ~0u;
    uint32_t minute = 0;

    void build(lv_obj_t* r) override { root = r; }
    int day_of(uint32_t at) const { return int((int64_t(at) + app.know.zone) / 86400); }

    void date()                                                                 // says more than "Today"
    {
        const Know::Clock c = app.know.clock();
        char t[32] = "Today";
        if (app.know.zoned) snprintf(t, sizeof t, "%s, %.3s %d", Know::weekday(c.weekday), Know::month(c.month), c.day);
        app.headline(t);
    }

    void fresh() override
    {
        const Know& k = app.know;
        if (seen == k.seen[PLANS] && minute == k.now / 60) return;
        const int at = all ? lv_obj_get_scroll_y(all) : 0;
        seen = k.seen[PLANS], minute = k.now / 60;
        const Look& l = app.look();
        date();
        if (all) lv_obj_delete(all);
        all = scroller(root, 0, 42, WIDE_PX, HIGH_PX - 42);
        const Plan* next = k.next_plan();
        int y = 0, day = 0, shown = 0;
        char t[80], d[20];
        for (const Plan& p : k.plans) {
            const bool hot = &p == next, over = !p.all_day && p.at + 300 < k.now;
            const int ahead = day_of(p.at) - day_of(k.now);                     // 1 is tomorrow; what began days ago and still goes on belongs to today
            if (ahead < 0 && k.old()) continue;                                 // but without news nobody knows whether it still goes on
            shown++;
            if (ahead > day) day = ahead, words(all, 16, y, 280, boop_16, l.quiet, ahead == 1 ? "Tomorrow" : ahead < 7 ? Know::weekday(k.clock(p.at).weekday) : (k.day_text(d, sizeof d, p.at), d)), y += 24;
            const Ink c = p.kind == 'e' ? tint::ORANGE : p.kind == 'b' ? tint::PINK : p.kind == 'c' ? tint::TEAL : p.kind == 'a' ? tint::YELLOW : tint::VIOLET;
            const char* icon = p.kind == 'b' ? ICON_CAKE : p.kind == 'c' ? ICON_TRASH : p.kind == 'a' ? ICON_ALARM : p.kind == 'e' ? ICON_TODAY : ICON_BELL;
            const int h = hot ? 56 : 40;
            lv_obj_t* o = card(all, 8, y, 304, h, hot ? l.wash(c, 0.24f) : l.card, 14);
            words(o, 10, (h - 20) / 2, 22, icons_20, over ? l.quiet : l.tone(c), icon, MIDDLE);
            if (hot) {
                fit(o, 42, 5, 252, 25, {&boop_20, &boop_16}, l.text, p.what);
                char in[16];
                k.time_text(t, sizeof t, p.at), away_text(in, sizeof in, int(p.at) - int(k.now));
                setf(words(o, 42, 30, 252, boop_16, mix(l.quiet, l.text, 0.5f)), "%s, %s", t, in);
            } else {
                if (p.all_day) t[0] = 0; else k.time_text(t, sizeof t, p.at);
                fit(o, 42, 8, 252 - (t[0] ? width_of(t, boop_16) + 12 : 0), 25, {&boop_20, &boop_16}, over ? l.quiet : l.text, p.what);
                words(o, 194, 11, 100, boop_16, l.quiet, t, RIGHT);
            }
            y += h + 5;
        }
        const int room = HIGH_PX - 42 - y;                                      // what is left under the last one
        if (!shown && app.alone()) lines(all, 24, 62, 272, 3, boop_20, l.quiet, "Nothing that I know of.\nIs the Mac on?", MIDDLE);
        else if (!shown) fit(all, 16, 44, 288, 72, {&verse_28, &verse_22}, l.text, k.calm, MIDDLE), words(all, 16, 122, 288, boop_16, l.quiet, "Nothing planned.", MIDDLE);
        else if (room > 60) fit(all, 16, y, 288, room - 8, {&verse_22, &verse_18}, l.quiet, k.calm, MIDDLE);
        else pane(all, 0, y, 10, 6);
        lv_obj_scroll_to_y(all, at, LV_ANIM_OFF);
    }
};

// ---------------------------------------------------------------- timers, and a calm place while none runs
class TimerPage : public Page {
public:
    using Page::Page;
    enum State : uint8_t { CALM, CHOICE, RUNS } state = CALM;                   // Boop sits and breathes; six buttons; a ring that gets smaller
    Sketch art;
    static constexpr int MORE = 3;                                              // so many other timers have room beside the ring
    static constexpr float IN = 4, OUT = 6;                                     // seconds: a slow breath, longer out than in
    lv_obj_t *root = nullptr, *all = nullptr, *left = nullptr, *line = nullptr, *add = nullptr, *name[MORE] = {}, *rest[MORE] = {};
    unsigned seen = ~0u;
    char id[14] = "", calm[sizeof Know::calm] = "";
    bool alone = false, choose = false;                                         // choose: somebody wants to set one
    float t = 0, idle = 0;

    void build(lv_obj_t* r) override { root = r; }
    int where() const override { return state; }
    void keep(float (&to)[8]) const override { to[0] = t, to[1] = choose; }
    void take(const float (&from)[8]) override { t = from[0]; if (from[1] > 0) choose = true, fresh(); }

    bool nobody()                                                               // the brain is not there, so it cannot be done
    {
        app.stay(), app.host->sound("tick");
        app.life.act(app.alone() ? SAD : HAPPY, 1.2f);
        return app.alone();
    }
    static void start(void* self, int minutes)
    {
        TimerPage& p = *static_cast<TimerPage*>(self);
        if (p.nobody()) return;
        p.app.settle();                                                         // two quick taps are one timer
        p.app.send("{\"do\":\"remind\",\"kind\":\"timer\",\"what\":\"timer\",\"when\":\"%d minutes\"}", minutes);
    }
    static void longer(void* self, int minutes)                                 // more time for the one in the ring: a new one with its name takes its place
    {
        TimerPage& p = *static_cast<TimerPage*>(self);
        const Timer* t = p.app.know.next_timer();
        if (!t || p.nobody()) return;
        const int all_of_it = int(t->at - p.app.know.now) + minutes * 60;
        p.app.send("{\"do\":\"remind\",\"kind\":\"timer\",\"what\":\"%s\",\"when\":\"%d minutes %d seconds\"}", Quoted(t->what).s, all_of_it / 60, all_of_it % 60);
        p.app.stop_timer(t->id);
    }
    static void stop(void* self, int)
    {
        TimerPage& p = *static_cast<TimerPage*>(self);
        p.app.stay(), p.app.host->sound("tick"), p.app.stop_timer(p.id);
    }
    static void set_one(void* self, int)
    {
        TimerPage& p = *static_cast<TimerPage*>(self);
        p.app.stay(), p.app.host->sound("tick"), p.choose = true, p.fresh();
    }

    void alarm_text(char* to, size_t size) const                                // the next one, or nothing
    {
        const Know& k = app.know;
        const Timer* a = k.next_alarm();
        to[0] = 0;
        if (!a) return;
        char u[16], d[20];
        k.time_text(u, sizeof u, a->at), k.day_text(d, sizeof d, a->at), snprintf(to, size, "Alarm %s at %s", d, u);
    }

    void fresh() override
    {
        const Know& k = app.know;
        const Timer* t = k.next_timer();
        if (t) choose = false;
        const State want = t ? RUNS : choose ? CHOICE : CALM;
        if (seen != k.seen[TIMERS] || want != state || (t ? strcmp(t->id, id) : id[0]) || alone != app.alone() || (line && strcmp(calm, k.calm))) {
            if (all && want != state) app.settle();                             // "Stop" is where "5 minutes" was
            seen = k.seen[TIMERS], put(id, t ? t->id : ""), put(calm, k.calm), alone = app.alone(), state = want, idle = 0;
            art.off(), left = line = nullptr;
            if (all) lv_obj_delete(all);
            all = pane(root, 0, state == CALM ? 0 : 42, WIDE_PX, HIGH_PX - (state == CALM ? 0 : 42));
            app.headline(state == CALM ? nullptr : "Timers"), app.head(state != CALM);                    // one Boop is enough for a calm place
            if (state == RUNS) running(*t); else if (state == CHOICE) choices(); else quiet_place();
        }
        if (t && left) count(*t);
    }

    void running(const Timer& t)
    {
        const Look& l = app.look();
        art.make(all, 8, 2, 180, 180);
        left = words(all, 8, 66, 180, boop_36, l.text, "", MIDDLE);
        words(all, 38, 104, 120, boop_16, l.quiet, t.what, MIDDLE);
        button(all, 200, 6, 112, 52, l.card2, ICON_CLOSE, "Stop", l.text, stop, this);
        button(all, 200, 66, 112, 52, l.card2, ICON_PLUS, "5 min", l.text, longer, this, 5);
        line = fit(all, 198, 124, 116, 66, {&verse_22, &verse_18}, l.quiet, fits(calm, 116, 66, verse_18) ? calm : "Be here now.", MIDDLE);          // while nothing else waits
        for (int i = 0; i < MORE; i++) name[i] = words(all, 200, 126 + i * 23, 60, boop_16, l.quiet), rest[i] = words(all, 200, 126 + i * 23, 112, boop_16, l.text, "", RIGHT);
    }

    void choices()
    {
        const Look& l = app.look();
        static const int M[] = {1, 3, 5, 10, 20, 30};
        for (int i = 0; i < 6; i++) {
            lv_obj_t* b = card(all, 8 + i % 3 * 103, 4 + i / 3 * 84, 98, 78, l.card, 20);
            char s[8];
            snprintf(s, sizeof s, "%d", M[i]);
            words(b, 0, 10, 98, boop_36, alone ? l.quiet : l.tone(tint::SUN), s, MIDDLE);
            words(b, 0, 47, 98, boop_16, l.quiet, M[i] == 1 ? "minute" : "minutes", MIDDLE);
            on_tap(b, start, this, M[i]);
        }
        char s[60];
        if (alone) put(s, "I can't set timers now. Is the Mac on?"); else alarm_text(s, sizeof s);
        words(all, 10, 172, 300, boop_16, l.quiet, s, MIDDLE);
    }

    void quiet_place()
    {
        const Look& l = app.look();
        char s[60];
        alarm_text(s, sizeof s);
        art.make(all, 72, 4, 176, 168);
        line = fit(all, 10, 172, 300, s[0] ? 40 : 56, {&verse_28, &verse_22, &verse_18}, l.text, calm, MIDDLE);
        words(all, 10, 213, 300, boop_16, l.quiet, s, MIDDLE);
        add = button(all, 268, 8, 44, 38, l.card, ICON_TIMER, nullptr, l.tone(tint::YELLOW), set_one, this), show(add, !app.listens());
    }

    void count(const Timer& t)                                                  // the numbers of all that run
    {
        const Know& k = app.know;
        char s[20];
        short_time(s, sizeof s, int(t.at - k.now));
        set(left, s);
        int n = 0;
        for (const Timer& o : k.timers) if (&o != &t && !o.alarm && o.at > k.now && n < MORE) {
            const int wait = int(o.at - k.now);
            if (wait < 3600) short_time(s, sizeof s, wait); else snprintf(s, sizeof s, "%d:%02d h", wait / 3600, wait / 60 % 60);
            if (set(rest[n], s)) {
                for (char* c = s; *c; c++) if (*c > '0' && *c <= '9') *c = '0';                            // all digits as wide as a zero, or the name would jump every second
                lv_obj_set_width(name[n], 112 - 6 - width_of(s, boop_16));
            }
            set(name[n++], o.what);
        }
        show(line, !n);
        for (; n < MORE; n++) set(name[n], ""), set(rest[n], "");
    }

    void tick(float dt) override
    {
        t += dt, idle = app.finger_down ? 0 : idle + dt;
        if (state == CHOICE && idle > 15) choose = false, fresh();              // nobody wants one after all
        if (state == CALM) {
            show(add, !app.listens());                                          // the same corner
            if (idle < 180 && !app.night()) app.stay();                         // somebody breathes with it. Three minutes are a long time for that
            const float u = fmodf(t, IN + OUT), in = u < IN ? ease(u / IN) : 1 - ease((u - IN) / OUT);
            art.draw(app.look().back, [&](Scene& s) { draw_calm(s, app.look(), 88, 88, floorf(in * 24 + 0.5f) / 24); });         // in steps of a pixel: nobody sees less, and the chip has more time
            return;
        }
        const Timer* n = app.know.next_timer();
        if (!art.on() || !n) return;
        const float all_of_it = float(n->at > n->made ? n->at - n->made : 1), part = float(n->at - app.know.now) / all_of_it;
        art.draw(app.look().back, [&](Scene& s) {
            s.place(90, 90);
            s.ring(0, 0, 78, 12, 0, 1, app.look().card2);
            if (part > 0.004f) s.ring(0, 0, 78, 12, 0, part > 1 ? 1 : part, part < 0.12f ? tint::ORANGE : app.look().spark);
        });
    }
};

// ---------------------------------------------------------------- music
class MusicPage : public Page {
public:
    using Page::Page;
    static constexpr int BESIDE = 122, ROOM = 188, SIDE = Cover::SIDE, LEFT_PX = 13, TOP_PX = 62;      // the words beside the cover; the cover
    enum { STOP = 10, QUIETER, LOUDER, PLAY, NEXT, BACK_ONE };
    Sketch face, record;                                                        // the record turns when there is no picture
    lv_obj_t *root = nullptr, *all = nullptr, *sleeve = nullptr, *cover = nullptr, *clock = nullptr, *ask = nullptr, *bar = nullptr, *from = nullptr, *to = nullptr;
    uint16_t* px = nullptr;
    unsigned seen = ~0u, notes = 0;
    bool alone = false, song = false;
    char shown[18] = "", was[74] = "";                                          // the picture and the name that are on the screen
    int kind = 0;                                                               // and which buttons
    float waits = 0, says = 0, loud = 0, comes = 0;                             // seconds: looking for a wish; telling why it did not work; showing the volume; the cover slides in

    ~MusicPage() override { free(px); }

    void build(lv_obj_t* r) override { root = r, notes = app.know.notes; }

    void order(const char* what) { app.send("{\"do\":\"music\",\"act\":\"%s\"}", what); }

    void wish(int n)
    {
        app.send("{\"do\":\"music\",\"what\":\"%s\"}", Quoted(app.know.music.picks.row[n].say).s);
        waits = 18, says = 0, question();
        app.life.act(THINKING, 1.6f);
    }

    static void press(void* self, int n)
    {
        MusicPage& p = *static_cast<MusicPage*>(self);
        Music& m = p.app.know.music;
        p.app.stay(), p.app.host->sound("tick");
        if (n < m.picks.n) return p.wish(n);
        if (n == QUIETER || n == LOUDER) {
            const int v = m.volume + (n == LOUDER ? 10 : -10);
            m.volume = v < 5 ? 5 : v > 100 ? 100 : v, p.loud = 1.6f, p.line();                         // at once, so that three quick taps are three steps
            p.app.send("{\"do\":\"volume\",\"level\":%.2f}", m.volume / 100.0);
        } else p.order(n == STOP ? "stop" : n == NEXT ? "next" : n == BACK_ONE ? "back" : m.playing ? "pause" : "play");
    }

    bool shaken() override                                                      // the next song, or: you choose
    {
        const Music& m = app.know.music;
        if (alone || (m.kind ? !song : !m.picks.n)) return false;
        app.stay(), app.host->sound("pop");
        if (song) order("next"); else wish(app.life.pick(m.picks.n));
        return true;
    }

    void question()                                                             // the line above the six buttons
    {
        if (!ask) return;
        const Music& m = app.know.music;
        const char* text = alone ? "The music is on the Mac. Is it awake?" : waits > 0 ? "Let me look…" : says > 0 ? app.know.note : m.hint[0] ? m.hint : "What are you in the mood for?";
        const bool two = width_of(text, boop_20) > 300;
        if (!set(ask, text)) return;
        lv_obj_set_style_text_font(ask, two ? &boop_16 : &boop_20, 0), lv_obj_set_y(ask, two ? 82 : 94), lv_obj_set_height(ask, two ? 42 : 25);
    }

    void line()                                                                 // how far the song is, or for a moment: how loud
    {
        if (!bar) return;
        const Music& m = app.know.music;
        const bool level = !song || loud > 0;
        const int whole = lv_obj_get_style_width(lv_obj_get_parent(bar), LV_PART_MAIN), at = m.second(app.know.now);
        const int w = level ? whole * m.volume / 100 : m.length ? int(int64_t(whole) * at / m.length) : 0;
        lv_obj_set_width(bar, w < 8 ? 8 : w);
        lv_obj_set_style_bg_color(bar, ink(level ? tint::TEAL : tint::PINK), 0);
        if (!from) return;
        char t[16];
        if (level) snprintf(t, sizeof t, "%d%%", m.volume), set(from, "Volume"), set(to, t);
        else { short_time(t, sizeof t, at), set(from, t); if (m.length) short_time(t, sizeof t, m.length), set(to, t); else set(to, ""); }
    }

    void meter(int x, int y, int w) { bar = card(card(all, x, y, w, 8, app.look().card2, 4), 0, 0, 8, 8, tint::PINK, 4); }

    void keys(int n, const int* what, const char* const* icon)                  // a row of big buttons at the bottom; the third one of five, or the middle one of three, is the important one
    {
        const Look& l = app.look();
        const int gap = 5, big = n == 5 ? 74 : 98, w = (306 - big - gap * (n - 1)) / (n - 1);
        for (int i = 0, x = 7; i < n; i++) {
            const bool main = i == n / 2;
            button(all, x, 180, main ? big : w, 54, main ? tint::PINK : l.card, icon[i], nullptr, main ? 0x3A0A1E : l.text, press, this, what[i]);
            x += (main ? big : w) + gap;
        }
    }

    void picture()                                                              // the cover with round corners, a bit darker at night
    {
        const Cover& c = app.know.cover;
        const Look& l = app.look();
        if (!px) px = static_cast<uint16_t*>(malloc(sizeof c.px));
        const auto part = [](uint16_t p, int i) { return i == 0 ? (p >> 11) * 255 / 31 : i == 1 ? (p >> 5 & 63) * 255 / 63 : (p & 31) * 255 / 31; };
        constexpr int R = 14;
        for (int y = 0; y < SIDE; y++) for (int x = 0; x < SIDE; x++) {
            const uint16_t p = c.px[y * SIDE + x];
            if (const bool corner = (x < R || x >= SIDE - R) && (y < R || y >= SIDE - R); l.light && !corner) { px[y * SIDE + x] = p; continue; }
            const float dx = fmaxf(fmaxf(R - x - 0.5f, x + 0.5f - (SIDE - R)), 0), dy = fmaxf(fmaxf(R - y - 0.5f, y + 0.5f - (SIDE - R)), 0);
            const float in = !dx || !dy ? 1 : fmaxf(0, fminf(1, R + 0.5f - sqrtf(dx * dx + dy * dy)));                    // 1 inside, 0 outside of the round corner
            const Ink full = Ink(part(p, 0)) << 16 | Ink(part(p, 1)) << 8 | Ink(part(p, 2)), soft = mix(l.back, l.light ? full : mix(full, 0, 0.35f), in);
            px[y * SIDE + x] = uint16_t((soft >> 19 & 31) << 11 | (soft >> 10 & 63) << 5 | (soft >> 3 & 31));
        }
    }

    void fresh() override
    {
        const Know& k = app.know;
        const Look& l = app.look();
        const Music& m = k.music;
        if (k.notes != notes) { if (waits > 0) says = 6, app.life.act(SAD, 1.4f); notes = k.notes, waits = 0; }
        if (seen != k.seen[MUSIC] || alone != app.alone()) {
            if (strcmp(was, m.name)) {
                if (waits > 0 && m.kind) app.life.act(HAPPY, 1.6f);
                waits = says = 0, put(was, m.name);
            }
            seen = k.seen[MUSIC], alone = app.alone(), song = m.kind == Music::SONG && !alone;
            if (all && kind != m.kind) app.settle();
            kind = m.kind;
            face.off(), record.off();
            if (all) lv_obj_delete(all);
            all = pane(root, 0, 0, WIDE_PX, HIGH_PX), sleeve = cover = clock = ask = bar = from = to = nullptr;
            const bool calm = m.kind == Music::CALM && !alone;
            const char* const play = m.playing ? ICON_PAUSE : ICON_PLAY;
            if (song) {
                build_song();
                const int what[] = {QUIETER, BACK_ONE, PLAY, NEXT, LOUDER};
                const char* const icon[] = {ICON_MINUS, ICON_BACK, play, ICON_NEXT, ICON_PLUS};
                keys(5, what, icon);
            } else if (calm) {
                face.make(all, 0, 0, WIDE_PX, 118);
                words(all, 14, 118, 292, boop_26, l.text, m.name, MIDDLE);
                words(all, 62, 153, 20, icons_20, l.tone(tint::TEAL), ICON_VOLUME), meter(92, 159, 166);
                const int what[] = {QUIETER, STOP, LOUDER};
                const char* const icon[] = {ICON_MINUS, ICON_STOP, ICON_PLUS};
                keys(3, what, icon);
            } else {
                face.make(all, 0, 0, WIDE_PX, 82);
                ask = lines(all, 10, 94, 300, 2, boop_20, l.quiet, "", MIDDLE);
                if (!alone) for (int i = 0; i < m.picks.n; i++) button(all, 10 + i % 3 * 102, 128 + i / 3 * 54, 96, 48, l.card, nullptr, m.picks.row[i].name, l.tone(m.picks.row[i].calm ? tint::BLUE : tint::PINK), press, this, i);
            }
            lv_obj_t* home = pane(all, song ? 0 : 90, 0, song ? 120 : 140, song ? 54 : 82);
            on_tap(home, [](void* self, int) { static_cast<MusicPage*>(self)->app.go(FACE, -1); }, this);
        }
        question(), line();
        if (clock) { char t[16]; k.time_text(t, sizeof t, k.now, false), set(clock, t); }
    }

    void build_song()
    {
        const Look& l = app.look();
        const Music& m = app.know.music;
        face.make(all, 0, 0, 120, TOP_PX);
        const bool have = m.cover[0] && !strcmp(m.cover, app.know.cover.id);
        sleeve = pane(all, LEFT_PX, TOP_PX, SIDE, SIDE);
        on_tap(sleeve, press, this, PLAY);                                      // the cover is a button, too
        if (have) {
            picture();
            cover = lv_canvas_create(sleeve);
            lv_canvas_set_buffer(cover, px, SIDE, SIDE, LV_COLOR_FORMAT_RGB565);
            lv_obj_remove_flag(cover, LV_OBJ_FLAG_CLICKABLE);
            if (strcmp(shown, m.cover)) comes = 1;
            put(shown, m.cover);
        } else record.make(sleeve, 0, 0, SIDE, SIDE), shown[0] = 0;
        for (int i = 0; i < 2; i++) {                                           // two paws hold it
            lv_obj_t* paw = card(all, LEFT_PX + (i ? SIDE - 25 : 5), TOP_PX - 6, 20, 13, l.light ? 0xFFFFFF : 0xC6CDE4, 7);
            lv_obj_set_style_border_width(paw, 2, 0), lv_obj_set_style_border_color(paw, ink(0x232845), 0);
        }
        clock = words(all, 236, 11, 74, boop_16, l.quiet, "", RIGHT);

        // the name: two big lines when it has room, else smaller ones; the artist right below
        const lv_font_t* font = fits(m.name, ROOM, 64, boop_26) ? &boop_26 : fits(m.name, ROOM, 50, boop_20) ? &boop_20 : &boop_16;
        const int rows = fits(m.name, ROOM, font->line_height, *font) ? 1 : font == &boop_16 ? 3 : 2, high = rows * font->line_height, y = 38 + (98 - high - 26) / 2;
        lines(all, BESIDE, y, ROOM, rows, *font, l.text, m.name);
        lv_obj_t* by = words(all, BESIDE, y + high + 1, ROOM, boop_20, l.quiet, m.by);
        roll(by, boop_20), meter(BESIDE, 140, ROOM);
        from = words(all, BESIDE, 150, 80, boop_16, l.quiet), to = words(all, BESIDE + ROOM - 80, 150, 80, boop_16, l.quiet, "", RIGHT);
    }

    void tick(float dt) override
    {
        const float before = waits + says + loud;
        for (float* t : {&waits, &says, &loud}) if (*t > 0 && (*t -= dt) < 0) *t = 0;
        if (before > 0 && (!waits || !says || !loud)) question(), line();
        if (comes > 0 && cover) {
            comes = comes > dt * 3 ? comes - dt * 3 : 0;
            lv_obj_set_x(cover, -int(comes * comes * (SIDE + LEFT_PX)));
        }
        if (sleeve) lv_obj_set_y(sleeve, TOP_PX + (lv_obj_has_state(sleeve, LV_STATE_PRESSED) ? 3 : 0));                 // it gives way under a finger
        const bool on = app.know.music.kind && !alone;
        face.draw(app.look().back, [&](Scene& s) { if (song) app.life.draw(s, 61, 38, 0.3f); else app.life.draw(s, 160, on ? 62 : 44, on ? 0.52f : 0.42f); });
        record.draw(app.look().back, [this](Scene& s) { vinyl(s, app.know.music.playing ? app.phase() : 0); });
    }

    void vinyl(Scene& s, float t) const
    {
        const float r = SIDE * 0.5f;
        s.place(r, r);
        s.oval(0, 0, SIDE - 1, SIDE - 1, 0x232845);
        for (int i = 0; i < 3; i++) s.ring(0, 0, 41 - i * 7.f, 1.2f, 0, 1, 0x3B4268);
        for (int i = 0; i < 2; i++) for (int j = 0; j < 3; j++) s.ring(0, 0, 41 - j * 7.f, 2, t * 0.55f + i * 0.5f, t * 0.55f + i * 0.5f + 0.09f, 0x7C86B8);      // the light on it turns
        s.oval(0, 0, 36, 36, tint::PINK), s.text(0, 0, "note", 19, 0x3A0A1E);
    }
};

// ---------------------------------------------------------------- he dances, on a stage of his own (dance.h)
class DancePage : public Page {
public:
    using Page::Page;
    Sketch floor;
    void build(lv_obj_t* root) override
    {
        floor.make(root, 0, 0, WIDE_PX, HIGH_PX);
        words(root, 6, 217, WIDE_PX - 12, boop_16, mix(dance_ink(app.which_dance(), 0), 0xFFFFFF, 0.78f), dance_credit(app.which_dance()), MIDDLE);
    }
    void tick(float) override
    {
        const Dance d = app.which_dance();
        const float t = app.dance_time();
        floor.draw(dance_ink(d, t), [&](Scene& s) { draw_dance(s, d, t); });
    }
    bool moves() const override { return true; }
};

// ---------------------------------------------------------------- he draws whoever sits there (drawing.h)
class DrawPage : public Page {
public:
    using Page::Page;
    Sketch paper;
    bool still = false;
    void build(lv_obj_t* root) override { paper.make(root, 0, 0, WIDE_PX, HIGH_PX); }
    void tick(float dt) override
    {
        if (still) return;                                                      // it is finished, and costs nothing any more
        Drawing& d = app.know.drawing;
        d.step(dt), still = d.rests();
        paper.draw(Drawing::paper(app.look()), [&](Scene& s) { d.paint(s, app.look()); });
    }
    int where() const override { return app.know.drawing.drawn(); }
};

}  // namespace

Page* make_dance(Boop& app) { return new DancePage(app); }

Page* make_page(PageId id, Boop& app)
{
    switch (id) {
        case DANCE_PAGE: return make_dance(app);
        case DRAW_PAGE: return new DrawPage(app);
        case TRAIN_PAGE: return new TrainPage(app);
        case WEATHER: return new WeatherPage(app);
        case TODAY: return new TodayPage(app);
        case TIMER_PAGE: return new TimerPage(app);
        case OUT_PAGE: return make_weekend(app);
        case SPOT_PAGE: return make_spot(app);
        case MUSIC_PAGE: return new MusicPage(app);
        case WORDS_PAGE: return make_words(app);
        default: return new FacePage(app);
    }
}

}  // namespace boop
