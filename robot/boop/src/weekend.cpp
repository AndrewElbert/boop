// weekend.cpp - This weekend: ideas in a list, one below the other. And the restaurant, which has a screen of its own.
//
// An idea is one row: a small picture of Boop doing it, what it is, when and where. A finger moves the list, and a tap opens the details:
// where exactly, how to get there, what it costs, a code for the phone, and "I'm in" for a reminder.
// Whoever shakes Boop on the list lets it choose.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <initializer_list>

#include "boop.h"
#include "posters.h"
#include "stage.h"

namespace boop {
namespace {

// ---------------------------------------------------------------- words that both screens need
int night_of(const Know& k, uint32_t t) { return int((int64_t(t) + k.zone - 5 * 3600) / 86400); }        // the day to which an evening belongs: a party at half past midnight is still the night before

void hour_text(const Know& k, char* to, size_t size, uint32_t t)                // 9 PM is shorter than 9:00 PM
{
    k.time_text(to, size, t);
    if (char* full = strstr(to, ":00")) memmove(full, full + 3, strlen(full + 3) + 1);
}

void when_text(const Know& k, char* to, size_t size, uint32_t t)                // Tonight 9 PM, Tomorrow 5:30 PM, Fri night 12:30 AM
{
    char d[15], u[16];
    hour_text(k, u, sizeof u, t), k.day_text(d, sizeof d, t);
    if (k.clock(t).hour < 5) {                                                  // "Sat 12:30 AM" would send half of all people there a day too late
        if (night_of(k, t) == night_of(k, k.now)) put(d, "Tonight"); else snprintf(d, sizeof d, "%.3s night", Know::weekday(k.clock(t - 6 * 3600).weekday));
    }
    d[0] = d[0] >= 'a' && d[0] <= 'z' ? char(d[0] - 32) : d[0];
    snprintf(to, size, "%s %s", d, u);
}

// ---------------------------------------------------------------- the details of an idea or of the restaurant: on the left what one has to know, on the right a code for the phone
constexpr int FACTS_X = 36, FACTS_W = 142, FACTS_Y = 61, FACTS_ROWS = 6;

struct Fact { const char* icon; Ink c; const char *text, *shorter = nullptr; };                       // shorter: for when all of it has no room

void facts(lv_obj_t* on, const Look& l, std::initializer_list<Fact> all)        // the first one is the longest: it may use the lines that the others leave
{
    const auto rows = [](const char* t) { return !t[0] ? 0 : fits(t, FACTS_W, 21, boop_16) ? 1 : 2; };
    int left = FACTS_ROWS, y = FACTS_Y;
    for (const Fact& f : all) if (&f != all.begin()) left -= rows(f.text);
    const int air = left < 3 && !fits(all.begin()->text, FACTS_W, (left - 1) * 21, boop_16) ? 1 : 4;      // six lines stand close together
    for (const Fact& f : all) {
        const char* t = f.text;
        int n = rows(t);
        if (&f == all.begin()) {
            if (f.shorter && !fits(t, FACTS_W, left * 21, boop_16)) t = f.shorter, n = rows(t);
            n = n > left ? left : n;
            while (n > 1 && n < left && !fits(t, FACTS_W, n * 21, boop_16)) n++;
        }
        if (n < 1) continue;
        words(on, 11, y, 20, icons_20, l.tone(f.c), f.icon, MIDDLE);
        lines(on, FACTS_X, y, FACTS_W, n, boop_16, l.text, t);
        y += n * 21 + air;
    }
}

void walk_text(char* to, size_t size, const char* way)                          // "Hynes Convention Center, 5 min" needs three lines and has two: the minutes must not be what is missing
{
    const char* c = strrchr(way, ',');
    if (c && c[1] == ' ' && !fits(way, FACTS_W, 42, boop_16)) snprintf(to, size, "%s from %.*s", c + 2, int(c - way), way); else put(to, size, way);
}

void frame(Boop& app, lv_obj_t* on, const char* title, const char* link, const char* under)              // the name above, the code on the right, and the way back
{
    const Look& l = app.look();
    fit(on, 14, 7, 246, 50, {&boop_26, &boop_20, &boop_16}, l.text, title);
    button(on, 268, 8, 44, 38, l.card2, ICON_CLOSE, nullptr, l.text, [](void* self, int) { Boop& b = *static_cast<Boop*>(self); b.host->sound("tick"), b.close(); }, &app);
    lv_obj_t* paper = card(on, 182, 60, 132, 132, 0xFFFFFF, 12);
    words(on, 182, 201, 132, boop_16, l.quiet, link[0] ? under : "no link", MIDDLE);
    if (!link[0]) { words(paper, 0, 52, 132, icons_28, l.quiet, ICON_WIFI_OFF, MIDDLE); return; }
    lv_obj_t* q = lv_qrcode_create(paper);
    lv_qrcode_set_size(q, 126);
    lv_qrcode_set_dark_color(q, ink(0x232845)), lv_qrcode_set_light_color(q, ink(0xFFFFFF));
    lv_obj_set_pos(q, 3, 3);
    lv_qrcode_update(q, link, uint32_t(strlen(link)));
}

struct Key {                                                                    // the one button of the details: what stands on it is always true
    lv_obj_t *back = nullptr, *icon = nullptr, *text = nullptr;
    static constexpr int W = 162;
    void make(lv_obj_t* on, Ink c, Ink dark, Click f, void* self)
    {
        back = card(on, 10, 192, W, 42, c, 21);
        icon = words(back, 0, 10, 20, icons_20, dark, "", MIDDLE), text = words(back, 0, 8, 134, boop_20, dark);
        on_tap(back, f, self);
    }
    void say(const char* i, const char* t)
    {
        const bool small = width_of(t, boop_20) > 118;
        const int w = width_of(t, small ? boop_16 : boop_20) + 2, x = (W - 26 - w) / 2;
        font_to(text, small ? boop_16 : boop_20), set(icon, i), set(text, t);
        lv_obj_set_x(icon, x), lv_obj_set_pos(text, x + 26, small ? 11 : 8);
    }
};

// ---------------------------------------------------------------- the ideas
class WeekendPage : public Page {
public:
    using Page::Page;
    static constexpr int ROW = 54, STEP = 59, ART_W = 58, ART_H = 46, MOST = 12;
    lv_obj_t *root = nullptr, *all = nullptr, *row[MOST] = {};
    Sketch art[MOST];
    bool pressed[MOST] = {};
    unsigned seen = ~0u, picked = 0;
    int marked = -1, chosen = -1;                                               // the idea that Boop is talking about; the one whose details are open
    Outing what{};                                                              // what is written there: the brain may send another list meanwhile
    Key key;

    const Know& know() const { return app.know; }
    static bool same(const Outing& a, const Outing& b) { return a.at == b.at && !strcmp(a.title, b.title); }
    bool begun(const Outing& o) const { return o.at < know().now + 300; }       // too late for a reminder: the brain wants five minutes

    void build(lv_obj_t* r) override { root = r, picked = know().picked; }

    void fill()
    {
        const Look& l = app.look();
        const Know& k = know();
        const int at = all ? lv_obj_get_scroll_y(all) : 0;
        for (Sketch& a : art) a.off();
        for (lv_obj_t*& o : row) o = nullptr;
        if (all) lv_obj_delete(all);
        all = scroller(root, 0, 42, WIDE_PX, HIGH_PX - 42);
        for (int i = 0; i < k.out.n; i++) {
            const Outing& o = k.out.row[i];
            lv_obj_t* c = row[i] = card(all, 8, i * STEP, 304, ROW, i == marked ? l.wash(tint::VIOLET, 0.3f) : l.card, 16);
            on_tap(c, [](void* self, int n) { static_cast<WeekendPage*>(self)->open(n); }, this, i);
            art[i].make(c, 4, 4, ART_W, ART_H), pressed[i] = false, stamp(i);
            fit(c, 72, 3, o.going ? 198 : 224, 26, {&boop_20, &boop_16}, l.text, o.title);
            char when[32], t[80];
            when_text(k, when, sizeof when, o.at), snprintf(t, sizeof t, "%s · %s", when, o.place);
            words(c, 72, 29, o.going ? 198 : 224, boop_16, l.quiet, o.place[0] ? t : when);
            if (o.going) words(c, 274, 17, 22, icons_20, l.tone(tint::PINK), ICON_CHECK, MIDDLE);
        }
        if (k.out.n) pane(all, 0, k.out.n * STEP, 10, 3);                       // a little air under the last one
        else lines(all, 24, 56, 272, 3, boop_20, l.quiet, app.alone() ? "No news yet.\nIs the Mac on?" : "Ask \"what's going on this weekend?\"", MIDDLE);
        lv_obj_scroll_to_y(all, at, LV_ANIM_OFF);
    }

    void stamp(int i)                                                           // its round corners have the color of the row, also under a finger
    {
        const Look& l = app.look();
        const Ink c = i == marked ? l.wash(tint::VIOLET, 0.3f) : l.card;
        art[i].draw(pressed[i] ? touched(c) : c, [&](Scene& s) { draw_stamp(s, l, ART_W, ART_H, Show(know().out.row[i].show)); });
    }

    void fresh() override
    {
        app.headline(know().out_title);
        if (!know().online) sweep();
        if (key.back && app.details()) label();
        if (seen == know().seen[OUT] || (all && app.finger_down)) return;       // not under a finger that moves it
        seen = know().seen[OUT];
        if (chosen >= 0) for (int i = chosen = 0; i < know().out.n; i++) if (same(know().out.row[i], what)) chosen = i;            // in a new list the same evening may have another number
        fill();
    }

    void sweep()                                                                // what is over goes away. That is the work of the brain, so only while it is not there
    {
        Know& k = app.know;
        int n = 0;
        for (const Outing& o : k.out) if (o.at + 3 * 3600 > k.now) k.out.row[n++] = o;
        if (n != k.out.n) k.out.n = n, k.seen[OUT]++;
    }

    void bring(int i)                                                           // this row can be seen
    {
        const int y = lv_obj_get_scroll_y(all), high = HIGH_PX - 42, top = i * STEP, want = top < y ? top : top + ROW > y + high ? top + ROW + 4 - high : y;
        if (want != y) lv_obj_scroll_to_y(all, want, LV_ANIM_ON);
    }

    void tick(float) override
    {
        for (int i = 0; i < know().out.n && row[i]; i++) if (const bool now = lv_obj_has_state(row[i], LV_STATE_PRESSED); now != pressed[i]) pressed[i] = now, stamp(i);
        if (know().picked == picked) return;
        picked = know().picked;                                                 // Boop is talking about this one
        if (know().pick < know().out.n) marked = know().pick, fill(), bring(marked);
    }

    bool shaken() override                                                      // nobody can decide? Boop can
    {
        const int n = know().out.n;
        if (n < 2 || app.busy()) return false;
        int i = app.life.pick(chosen < 0 ? n : n - 1);
        if (chosen >= 0 && i >= chosen) i++;                                    // not the same one again
        bring(i), open(i), app.life.act(LAUGHING, 1.8f);
        return true;
    }

    bool moves() const override { return all && lv_obj_is_scrolling(all); }
    int where() const override { return app.details() ? 100 + chosen : all ? (lv_obj_get_scroll_y(all) + STEP / 2) / STEP : 0; }
    void keep(float (&to)[8]) const override { to[0] = all ? float(lv_obj_get_scroll_y(all)) : 0, to[1] = float(chosen); }
    void take(const float (&from)[8]) override                                  // the same place in the list, and the code that somebody is scanning
    {
        if (all) lv_obj_scroll_to_y(all, int(from[0]), LV_ANIM_OFF);
        if (chosen = int(from[1]); chosen >= know().out.n) chosen = -1;
        if (chosen >= 0) what = know().out.row[chosen];
    }

    // ------------------------------------------------------------ the details
    void open(int i)
    {
        if (i >= know().out.n) return;
        app.host->sound("tick"), chosen = i, what = know().out.row[i], app.open_details();
    }

    void details(lv_obj_t* on) override
    {
        const Look& l = app.look();
        char when[32], where[110], way[64], cost[40];
        when_text(know(), when, sizeof when, what.at), walk_text(way, sizeof way, what.way);
        snprintf(where, sizeof where, what.address[0] ? "%s, %s" : "%s", what.place, what.address);
        snprintf(cost, sizeof cost, what.price[0] && what.ages[0] ? "%s, %s" : "%s%s", what.price, what.ages);
        frame(app, on, what.title, what.link, what.map ? "Scan for the map" : "Scan for details");       // most links lead to a page about the evening
        facts(on, l, {{ICON_PIN, tint::PINK, where, what.place}, {ICON_CLOCK, tint::BLUE, when}, {ICON_WALK, tint::GREEN, way}, {ICON_TICKET, tint::VIOLET, cost}});
        key = {};
        if (begun(what)) { words(on, 13, 203, 158, boop_16, l.quiet, what.at > know().now ? "It's about to start!" : "It's on right now!"); return; }
        key.make(on, tint::PINK, 0x3A0A20, [](void* self, int) { static_cast<WeekendPage*>(self)->going(); }, this), label();
    }

    void label() { key.say(app.alone() ? ICON_WIFI_OFF : what.going ? ICON_BELL : ICON_PLUS, app.alone() ? "Is the Mac on?" : what.going ? "I'll remind you" : "I'm in"); }

    void going()
    {
        app.stay();
        if (app.alone()) { app.host->sound("tick"), label(), app.life.act(SAD, 1.6f); return; }           // nobody there who could remind them
        app.host->sound("pop"), what.going = !what.going, label();                                        // the brain makes a reminder of it, and sends all evenings again
        for (Outing& x : app.know.out) if (same(x, what)) x.going = what.going;
        app.send("{\"do\":\"going\",\"on\":%d,\"at\":%u,\"title\":\"%s\"}", what.going, unsigned(what.at), Quoted(what.title).s);
        app.know.seen[OUT]++;                                                   // a check on its row
        if (what.going) app.life.act(LAUGHING, 1.6f);
    }
};

// ---------------------------------------------------------------- the restaurant
void first_dish(char* to, size_t size, const char* order, int w)                // "Birria tacos, house-made tamales" is too long for its line. The first of them is better than half of the second
{
    put(to, size, order);
    if (width_of(to, boop_16) <= w) return;
    for (const char* between : {", ", " and ", " with "}) {
        char part[sizeof Spot::order];
        put(part, sizeof part, order);
        for (char* c = part; (c = strstr(c, between)); ) { *c = 0; if (width_of(part, boop_16) <= w) { put(to, size, part); return; } *c = between[0], c++; }
    }
}

class SpotPage : public Page {
public:
    using Page::Page;
    lv_obj_t *root = nullptr, *things = nullptr, *neon = nullptr;               // things: all that is written
    Sketch art;
    Dish dish = NOODLES;
    char name[48] = "";
    float t = 0;                                                                // how long the scene has been playing
    unsigned seen = ~0u;
    bool lit = false;
    Key key;

    const Spot& spot() const { return app.know.spot; }

    void build(lv_obj_t* r) override
    {
        root = pane(r, 0, 0, WIDE_PX, HIGH_PX);
        lv_obj_move_to_index(root, 0);                                          // Boop's small face stays in front
        art.make(root, 0, 0, POSTER_W, POSTER_H);
        lv_obj_t* open = pane(root, 0, 46, WIDE_PX, HIGH_PX - 46);              // all of it is one button
        on_tap(open, [](void* self, int) { Boop& b = static_cast<SpotPage*>(self)->app; if (b.know.spot.on) b.host->sound("tick"), b.open_details(); }, this);
    }

    void fill()
    {
        const Look& l = app.look();
        const Spot& p = spot();
        if (things) lv_obj_delete(things);
        things = pane(root, 0, 0, WIDE_PX, HIGH_PX), neon = nullptr, lit = false;
        if (strcmp(name, p.name)) t = 0;                                        // another one: a new lid to lift
        put(name, p.name), dish = Dish(p.dish);
        if (!p.on) { lines(things, 24, 158, 272, 3, boop_20, l.quiet, app.alone() ? "No tip yet.\nIs the Mac on?" : "No tip yet. Ask \"where should we eat?\"", MIDDLE); return; }
        neon = words(things, 70, 9, 132, boop_26, 0x7A3460, "Must try", MIDDLE), lv_obj_add_flag(neon, LV_OBJ_FLAG_USER_1);                    // the tests know: it may go out
        fit(things, 14, 144, 292, 34, {&boop_26, &boop_20, &boop_16}, l.text, p.name);
        char t[80];
        snprintf(t, sizeof t, "%s · %s", p.food, p.area);
        words(things, 14, 178, 262, boop_16, l.quiet, width_of(t, boop_16) <= 262 ? t : p.food);
        words(things, 13, 206, 20, icons_20, l.tone(tint::ORANGE), ICON_FOOD, MIDDLE);
        first_dish(t, sizeof t, p.order, 238), words(things, 38, 205, 238, boop_16, l.text, t);
        words(things, 284, 203, 28, icons_28, l.tone(tint::VIOLET), ICON_QR, MIDDLE);                     // there is more behind it, for a phone
    }

    void fresh() override
    {
        if (key.back && app.details()) label();
        if (seen == app.know.seen[OUT]) return;
        seen = app.know.seen[OUT], fill();
    }

    void tick(float dt) override
    {
        t += dt;
        art.draw(show_ink(SPOT_SHOW), [&](Scene& s) { draw_poster(s, app.look(), SPOT_SHOW, dish, t); });
        const bool on = neon_on(floorf(t * 15) / 15);                // in the same picture as its glow
        if (neon && (on != lit || t == dt)) lit = on, tint_to(neon, on ? 0xFFD3E8 : 0x7A3460);
    }

    int where() const override { return app.details() ? 100 : 0; }
    void keep(float (&to)[8]) const override { to[0] = t; }
    void take(const float (&from)[8]) override { t = from[0]; }

    void details(lv_obj_t* on) override
    {
        const Spot& p = spot();
        char way[64], t[80];
        walk_text(way, sizeof way, p.way), snprintf(t, sizeof t, p.price[0] ? "%s, %s" : "%s", p.when, p.price);
        frame(app, on, p.name, p.link, "Scan for the map");
        facts(on, app.look(), {{ICON_FOOD, tint::ORANGE, p.order}, {ICON_CLOCK, tint::BLUE, t}, {ICON_WALK, tint::GREEN, way}});
        key = {}, key.make(on, tint::VIOLET, 0x1B1238, [](void* self, int) { static_cast<SpotPage*>(self)->another(); }, this), label();
    }

    void label() { key.say(app.alone() ? ICON_WIFI_OFF : ICON_SHUFFLE, app.alone() ? "Is the Mac on?" : "Another one"); }

    void another()
    {
        app.stay();
        if (app.alone()) { app.host->sound("tick"), label(), app.life.act(SAD, 1.6f); return; }           // nobody there who knows another one
        app.host->sound("pop"), app.send("{\"do\":\"spot\"}"), app.close(), app.life.act(HAPPY, 1);
    }
};
}  // namespace

Page* make_weekend(Boop& app) { return new WeekendPage(app); }
Page* make_spot(Boop& app) { return new SpotPage(app); }

}  // namespace boop
