// words.cpp - Words for today: one real quote that fits the day, and a goal for the day that grows out of it.
//
//   the first time in the morning    the sun rises, the words appear line by line in the new light, and then the goal comes up from below
//   "I did it"                       it gets dark, and the goal becomes a star among all the others that were lived before
//
// The goal is a card that looks in from the lower edge. A tap or a finger brings it up, and down again.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "boop.h"
#include "dawn.h"

namespace boop {
namespace {

// ---------------------------------------------------------------- setting a text the way a printer does
struct Verse {                                                                  // a text in lines of about the same length: that is calmer to read than one long line and a lonely word under it
    static constexpr int MOST = 7;
    char row[MOST][96];
    int n = 0, wide = 0;

    static int wrap(const char* text, const uint16_t* size, int gap, int w, char (*to)[96])   // gives the number of lines, MOST + 1 when there is no room for all. size: how wide every word is
    {
        int n = 0, x = 0;                                                       // x: where in the line the next word begins
        for (const char* c = text + strspn(text, " "); *c; size++) {
            const int letters = int(strcspn(c, " "));
            if (x && x + *size > w) x = 0;
            if (!x && ++n > MOST) return n;
            if (to) { const size_t have = x ? strlen(to[n - 1]) : 0; snprintf(to[n - 1] + have, sizeof to[0] - have, "%s%.*s", x ? " " : "", letters, c); }
            x += *size + gap;
            c += letters, c += strspn(c, " ");
        }
        return n;
    }

    bool set(const char* text, const lv_font_t& font, int w, int rows)          // false: it needs more lines than that
    {
        // To measure letters is slow, and here many widths are tried. So every word is measured only once: in our fonts no letter moves closer to another one,
        // so a line is as wide as its words and the spaces between them
        uint16_t size[sizeof(Words::say) / 2], *to = size;
        for (const char* c = text + strspn(text, " "); *c && to < size + sizeof size / sizeof *size; c += strspn(c, " ")) {
            char word[64];
            const size_t letters = strcspn(c, " ");
            snprintf(word, sizeof word, "%.*s", int(letters), c), *to++ = uint16_t(width_of(word, font)), c += letters;
        }
        const int gap = width_of(" ", font);
        n = wrap(text, size, gap, w, nullptr);
        if (n > rows || n > MOST) return false;
        int low = w / 3, high = w;                                              // the narrowest place that needs no line more
        while (high - low > 3) { const int mid = (low + high) / 2; (wrap(text, size, gap, mid, nullptr) <= n ? high : low) = mid; }
        wrap(text, size, gap, high, row), wide = 0;
        for (int i = 0; i < n; i++) if (const int x = width_of(row[i], font); x > wide) wide = x;
        return true;
    }
};

bool begins(const char* said, const char* want)                                 // does somebody say the beginning of this text? Only the letters count
{
    char key[16];
    size_t n = 0;
    const auto plain = [](char c) { return c >= 'A' && c <= 'Z' ? char(c + 32) : (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ? c : '\0'; };
    for (const char* c = want; *c && n + 1 < sizeof key; c++) if (const char p = plain(*c)) key[n++] = p;
    if (n < 6) return false;
    for (; *said; said++) {
        size_t i = 0;
        for (const char* c = said; *c && i < n; c++) if (const char p = plain(*c)) { if (p != key[i]) break; i++; }
        if (i == n) return true;
    }
    return false;
}

lv_obj_t* block(lv_obj_t* on, int x, int y, int w, int h, std::initializer_list<const lv_font_t*> fonts, Ink c, const char* text)           // like fit(), but its lines are about equally long
{
    struct Room { Verse v; char all[260]; };
    static Room& room = *new Room;                                              // so it lies in the robot's big memory
    Verse& v = room.v;
    auto& all = room.all;
    for (const lv_font_t* f : fonts) {
        if (!v.set(text, *f, w, h / f->line_height)) continue;
        all[0] = 0;
        for (int i = 0; i < v.n; i++) if (strlen(all) + strlen(v.row[i]) + 2 < sizeof all) strcat(strcat(all, i ? "\n" : ""), v.row[i]);
        return lines(on, x, y + (h - v.n * f->line_height) / 2, w, v.n, *f, c, all);
    }
    return fit(on, x, y, w, h, fonts, c, text);
}

void clear_to(lv_obj_t* o, float v)                                             // letters come out of the light. In 16 steps, so that nothing is painted twice
{
    const lv_opa_t opa = lv_opa_t(hold(v, 0, 1) * 15 + 0.5f) * 17;
    if (lv_obj_get_style_text_opa(o, LV_PART_MAIN) != opa) lv_obj_set_style_text_opa(o, opa, 0);
}

constexpr int AWAY = 244, PEEK = 211, OPEN_Y = 46;                              // where the upper edge of the card with the goal is

class WordsPage : public Page {
public:
    using Page::Page;
    enum State : uint8_t { REST, DAWN, STAR } state = REST;
    Sketch sky;
    Verse verse;
    lv_obj_t *root = nullptr, *things = nullptr, *line[Verse::MOST] = {}, *why = nullptr, *by = nullptr, *note = nullptr, *lost = nullptr;
    lv_obj_t *sheet = nullptr, *title = nullptr, *arrow = nullptr, *star = nullptr, *star_i = nullptr, *star_t = nullptr, *aside = nullptr, *undo = nullptr, *big = nullptr, *small = nullptr;
    float t = 0, gone = 0;                                                      // of the piece that plays; since when the stars go away
    float since = 0, reads = 0;                                                 // since when the words appear; how long somebody has had to read them
    float peek = 0, up = 0, from = 0, asks = 0;                                 // the card: 0 to 1 looks in, 0 to 1 is open; asks: "Is the Mac on?" stays that long
    bool open = false, aloud = false, turns = false, hurry = false, pale = false;          // turns: the goal comes by itself; hurry: the voice is faster than the sun
    unsigned seen = ~0u;
    char id[14] = "", state_text[32] = "";
    // the finger
    bool was_down = true, held = false, drag = false;
    int x0 = 0, y0 = 0, y1 = 0;
    float speed = 0;

    Words& w() const { return app.know.words; }
    int hour() const { return app.know.clock().hour; }
    bool evening() const { return app.know.zoned && hour() >= 17; }

    void build(lv_obj_t* r) override
    {
        root = pane(r, 0, 0, WIDE_PX, HIGH_PX);
        lv_obj_move_to_index(root, 0);                                          // the small face in the corner stays in front
        sky.make(root, 0, 0, WIDE_PX, HIGH_PX);
        was_down = app.finger_down;
        write();
        if (app.new_words()) begin();
        else since = 1e3f, peek = 1, open = w().on && evening() && !w().done, up = open;
    }

    // ------------------------------------------------------------ what is written
    void write()
    {
        const Look& l = app.look();
        if (things) lv_obj_delete(things);
        if (sheet) lv_obj_delete(sheet);
        for (lv_obj_t*& o : line) o = nullptr;
        things = pane(root, 0, 0, WIDE_PX, HIGH_PX), sheet = title = arrow = star = aside = undo = by = note = nullptr;
        put(id, w().id), state_text[0] = 0;
        why = lines(things, 66, 1, 244, 2, boop_16, l.tone(tint::ORANGE));
        lost = words(things, 292, 10, 20, icons_20, l.quiet, "", MIDDLE);
        if (!w().on) {
            lines(things, 24, 92, 272, 3, boop_20, l.quiet, app.alone() ? "No words yet. Is the Mac on?" : "Ask \"what are my words for today?\"", MIDDLE);
            head();
            return;
        }
        struct Set { const lv_font_t* font; int pitch; };
        static const Set SETS[] = {{&verse_28, 34}, {&verse_22, 27}, {&verse_18, 22}};
        const int under = 45;                                                   // for the name and what one should know about them
        const Set* s = SETS;
        bool about = true;
        while (!verse.set(w().say, *s->font, 292, (166 - under) / s->pitch) && s < SETS + 2) s++;
        if (!verse.n || verse.n * s->pitch > 166 - under) about = false, verse.set(w().say, *s->font, 296, Verse::MOST);          // a very long one needs the place of the note
        const int pitch = verse.n * s->pitch > 144 ? s->pitch - 1 : s->pitch, tall = verse.n * pitch + (about ? under : 23);
        const int side = (WIDE_PX - verse.wide) / 2, name = width_of(w().by, boop_16), more = about ? width_of(w().note, boop_16) : 0, last = 310 - (name > more ? name : more);
        int x = side < 14 ? side : (14 + side) / 2, y = 44 + (166 - tall) / 2;                                    // a little left of the middle
        if (x > last) x = last < 6 ? 6 : last;                                  // what stands under it needs room, too
        for (int i = 0; i < verse.n; i++, y += pitch) line[i] = words(things, x, y + (pitch - s->font->line_height) / 2, verse.wide + 6, *s->font, l.text, verse.row[i]);
        by = words(things, x, y + 3, 312 - x, boop_16, l.light ? 0x8A4B00 : 0xFFD98A, w().by);
        if (about) note = words(things, x, y + 22, 312 - x, boop_16, l.quiet, w().note);
        goal_card();
        head();
    }

    void goal_card()
    {
        const Look& l = app.look();
        sheet = card(root, 0, AWAY, WIDE_PX, HIGH_PX - OPEN_Y + 24, l.card, 20);
        words(sheet, 14, 5, 20, icons_20, l.tone(tint::ORANGE), ICON_DAWN, MIDDLE);
        title = words(sheet, 41, 2, 220, boop_20, l.tone(tint::ORANGE));
        arrow = words(sheet, 280, 0, 28, icons_28, l.quiet, ICON_UP, MIDDLE);
        block(sheet, 16, 34, 290, 102, {&boop_26, &boop_20, &boop_16}, l.text, w().goal);
        star = card(sheet, 14, 143, 174, 44, tint::YELLOW, 22);
        star_i = words(star, 0, 12, 20, icons_20, 0x3A2A00, "", MIDDLE), star_t = words(star, 0, 9, 150, boop_20, 0x3A2A00);
        on_tap(star, [](void* self, int) { static_cast<WordsPage*>(self)->did(); }, this);
        aside = lines(sheet, 198, 144, 112, 2, boop_16, l.quiet);
        undo = card(sheet, 214, 147, 92, 36, l.card2, 18);
        words(undo, 0, 7, 92, boop_16, l.text, "Not yet", MIDDLE);
        on_tap(undo, [](void* self, int) { static_cast<WordsPage*>(self)->undone(); }, this);
        label();
    }

    void head()                                                                 // the line at the top
    {
        const bool old = w().on && app.know.now > w().day + 26 * 3600;
        char text[64];
        if (!w().on) put(text, "Words for today");
        else if (old) snprintf(text, sizeof text, "Words from %s", Know::weekday(app.know.clock(w().day).weekday));
        else put(text, w().why);
        const int room = app.listens() ? 160 : app.alone() ? 222 : 244, high = boop_16.line_height * (fits(text, room, boop_16.line_height, boop_16) ? 1 : 2);
        lv_obj_set_y(why, 22 - high / 2), lv_obj_set_size(why, room, high);     // calmer than the headline of other screens: the quote is what counts here
        set(why, text), set(lost, app.alone() ? ICON_WIFI_OFF : "");
    }

    void label()                                                                // the lower part of the card
    {
        if (!sheet) return;
        const bool done = w().done;
        char t[32];
        if (done) snprintf(t, sizeof t, w().stars == 1 ? "Your first star" : "Star number %d", w().stars);
        else put(t, asks > 0 ? "Is the Mac on?" : "I did it");
        set(title, done ? "Well lived!" : evening() ? "How did it go?" : "Today's goal");
        set(aside, w().good == 'w' ? "Good for the world" : w().good == 'y' ? "Good for you" : "Good for you and the world");
        show(aside, !done), show(undo, done);
        lv_obj_set_y(aside, 144 + (fits(lv_label_get_text(aside), 112, 21, boop_16) ? 11 : 0));                  // a single line stands in the middle, beside the button
        if (!strcmp(state_text, t)) return;
        put(state_text, t);
        const Look& l = app.look();
        const int wide = width_of(t, boop_20) + 2, x = done ? 2 : (174 - 26 - wide) / 2;
        lv_obj_set_style_bg_opa(star, done ? LV_OPA_TRANSP : LV_OPA_COVER, 0), lv_obj_set_width(star, done ? 196 : 174);           // a star is nothing to press
        tint_to(star_i, done ? l.tone(tint::ORANGE) : 0x3A2A00), tint_to(star_t, done ? l.text : 0x3A2A00);
        set(star_i, asks > 0 ? ICON_WIFI_OFF : done ? ICON_STAR : ICON_CHECK), set(star_t, t);
        lv_obj_set_x(star_i, x), lv_obj_set_pos(star_t, x + 26, 9), lv_obj_set_width(star_t, wide);
    }

    // ------------------------------------------------------------ what happens
    void begin()                                                                // the sunrise
    {
        state = DAWN, t = 0, since = -1, reads = peek = up = 0, open = hurry = pale = false, turns = true;
        app.again = false, app.dawned = w().day, app.head(false), show(things, false);
        if (sheet) lv_obj_set_y(sheet, AWAY);
        if (!w().seen) w().seen = true, app.send("{\"do\":\"words\",\"act\":\"seen\"}");
    }

    void told() override                                                        // Boop says the words right now
    {
        aloud = true;
        if (!w().on) return;
        if (app.dawned != w().day && hour() >= 4 && hour() < 14) { begin(); return; }
        if (state == REST) since = 0, reads = 0, open = false, turns = true;
    }

    void hears(const char* said) override                                       // the screen follows the voice
    {
        if (!aloud || !w().on) return;
        if (state == DAWN && begins(said, w().say)) hurry = true;
        if (begins(said, w().goal)) { if (state == REST) turns = false, open = true; else hurry = true; }
    }

    void did()
    {
        if (w().done) return;
        if (app.alone()) { app.host->sound("tick"), asks = 3, label(), app.life.act(SAD, 1.6f); return; }          // nobody there who could keep the star
        w().done = true, w().stars++;
        app.host->sound("tick"), app.send("{\"do\":\"words\",\"act\":\"did\"}");
        state = STAR, t = gone = 0, turns = false, app.head(false), show(things, false);
    }

    void undone()
    {
        if (!w().done || app.alone()) return;
        w().done = false, w().stars -= w().stars > 0;
        app.host->sound("tick"), app.send("{\"do\":\"words\",\"act\":\"undo\"}"), label();
    }

    bool shaken() override                                                      // other words, please
    {
        if (!w().on || w().done || state != REST || app.alone() || app.busy()) return false;
        app.send("{\"do\":\"words\",\"act\":\"another\"}"), app.host->sound("pop"), app.life.act(HAPPY, 1.2f);
        return true;
    }

    int where() const override { return state * 100 + (open ? 10 : 0) + (w().done ? 1 : 0); }
    void keep(float (&to)[8]) const override { to[0] = float(1 + state + open * 4 + turns * 8 + aloud * 16 + hurry * 32), to[1] = t, to[2] = gone, to[3] = since, to[4] = reads, to[5] = up, to[6] = peek; }
    void take(const float (&from)[8]) override                                  // the sun goes on rising
    {
        const int all = int(from[0]) - 1;
        if (all < 0 || !w().on) return;
        state = State(all & 3), open = all & 4, turns = all & 8, aloud = all & 16, hurry = all & 32;
        t = from[1], gone = from[2], since = from[3], reads = from[4], up = from[5], peek = from[6];
        if (state != REST) app.head(false), show(things, false);
    }
    Ink glow() const override { return state == DAWN || (turns && since < 3) ? dawn_glow(state == DAWN ? t : RISEN + since) : state == STAR && t > LANDED && gone <= 0 ? 0xFFD257 : 0; }

    void fresh() override
    {
        if (seen != app.know.seen[WORDS]) {
            const bool start = seen == ~0u, other = strcmp(id, w().id) != 0;
            seen = app.know.seen[WORDS];
            if (!start && other && state == REST) write(), since = 0, reads = 0, open = false, turns = w().on, peek = 0, up = 0;
            else if (!start && other) write(), show(things, false);
        }
        if (state == REST) head(), label();
    }

    // ------------------------------------------------------------ hands
    void tap(int x, int y)
    {
        if (x < 66 && y < 42) return;                                           // the small face: home
        if (state == DAWN) { hurry = true; return; }                            // somebody cannot wait
        if (state == STAR) { if (t > LANDED && gone <= 0) gone = 0.01f; return; }
        if (!sheet || since < 0) return;
        if (!open || y < OPEN_Y + 34) open = !open, turns = false, app.host->sound("tick"), app.settle();
    }

    void hand(float dt)
    {
        const bool down = app.finger_down, first = down && !was_down && !app.busy();
        was_down = down;
        const int x = app.finger.x, y = app.finger.y;
        if (first) held = true, drag = false, y1 = app.land.y, speed = 0;
        if (!held) return;
        if (app.busy()) { held = drag = false; return; }
        x0 = app.land.x, y0 = app.land.y;                                       // where it came down, not where this picture sees it for the first time
        const int dx = x - x0, dy = y - y0;
        if (down) {
            turns = turns && state == DAWN;                                     // a hand on the screen: from now on it decides when the goal comes
            speed = speed * 0.6f + float(y - y1) / (dt > 0.001f ? dt : 0.001f) * 0.4f, y1 = y;
            if (state != REST || !sheet) return;
            if (!drag && abs(dy) > 10 && abs(dy) > abs(dx) && !app.pulls()) {   // from the top it pulls down the panel
                drag = true, from = up + float(dy) / (PEEK - OPEN_Y);
                lv_indev_wait_release(lv_indev_get_next(nullptr));              // it does not want to press the button on which it landed
                for (lv_obj_t* o : {star, undo}) lv_obj_remove_state(o, LV_STATE_PRESSED);
            }
            if (drag) up = hold(from - float(dy) / (PEEK - OPEN_Y), 0, 1);
            return;
        }
        held = false;
        if (drag) { const bool was = open; open = app.flicked(dy) ? dy < 0 : fabsf(speed) > 200 ? speed < 0 : up > 0.5f, drag = false; if (open != was) app.host->sound("tick"); }
        else if (abs(dx) <= 10 && abs(dy) <= 10 && !early && app.page() == WORDS_PAGE) tap(x0, y0);
    }

    // ------------------------------------------------------------ every picture
    void tick(float dt) override
    {
        hand(dt);
        if (asks > 0 && (asks -= dt) <= 0) label();
        const Heaven h = {w().stars - (w().done && state != STAR), w().moon};
        const float was = t;
        if (state != REST || since < 0) here();
        if (state == DAWN) {
            t += dt * (hurry ? 2.6f : 0.85f);
            if (was < 2.1f && t >= 2.1f) app.life.act(YAWNING, hurry ? 0.5f : 1.5f);
            if (was < 3.7f && t >= 3.7f) app.life.act(HAPPY, 2.5f);
            if (t >= RISEN) state = REST, since = 0, app.head(true);
        } else if (state == STAR) {
            t += dt, gone += gone > 0 ? dt : 0;
            if (was < LANDED && t >= LANDED) app.host->sound("pop");
            if (gone <= 0 && t > 11) gone = 0.01f;
            if (gone > CLEAR) state = REST, open = true, up = peek = 0, app.head(true), app.life.act(PROUD, 1.6f), label();
        }
        if (state == DAWN) sky.draw(app.look().back, [&](Scene& s) { sunrise(s, app.life, h, floorf(t * 15) / 15); });
        else if (state == STAR) sky.draw(app.look().back, [&](Scene& s) { starlight(s, app.look(), h, floorf(t * 15) / 15, floorf(gone * 15) / 15); });
        else sky.draw(app.look().back, [&](Scene& s) { day_sky(s, app.look()); });
        star_words();
        if (state == REST) appear(dt);
        move(dt);
    }

    void here() { app.stay(), app.life.wake(); }                                // it does not go home, and does not fall asleep in the dark, while somebody looks

    void appear(float dt)                                                       // line by line, at the pace of somebody who reads it slowly
    {
        since += dt;
        show(things, true);
        if (!w().on || since > 60) return;
        float at = 0.15f;
        clear_to(why, part(since, 0, 0.4f));
        for (int i = 0; i < verse.n; i++) {
            clear_to(line[i], part(since, at, at + 0.5f));
            at += aloud ? 0.25f + strlen(verse.row[i]) * 0.055f : 0.42f;
        }
        clear_to(by, part(since, at, at + 0.4f));
        if (note) clear_to(note, part(since, at + 0.2f, at + 0.6f));
        if (since < at + 1) { here(); return; }
        if (turns && (reads += dt) > 2.5f + strlen(w().say) * (aloud ? 0.03f : 0.045f)) turns = false, open = true;            // time to read it once more, then the goal comes
        if (turns) here();
    }

    void move(float dt)                                                         // the card with the goal
    {
        if (!sheet) return;
        const bool in = state == REST && since > 0.15f + verse.n * 0.42f + 0.8f;
        peek = toward(peek, in ? 1 : 0, dt * 3);
        if (!drag) { const float want = open && state == REST ? 1 : 0, way = want - up; up = toward(up, want, fabsf(way) * (1 - expf(-dt * 11)) + dt * 1.5f); }         // 1.5: the last points at a steady pace, 250 a second
        const int y = AWAY - int((AWAY - PEEK) * ease(peek) + 0.5f) - int((PEEK - OPEN_Y) * up + 0.5f);
        if (y != lv_obj_get_style_y(sheet, LV_PART_MAIN)) lv_obj_set_y(sheet, y);
        set(arrow, up > 0.5f ? ICON_DOWN : ICON_UP);
        for (int i = 0; i < verse.n + 2; i++) if (lv_obj_t* o = i < verse.n ? line[i] : i == verse.n ? by : note) show(o, y > OPEN_Y);            // nobody sees what is under the open card
    }

    void star_words()                                                           // under the new star
    {
        const bool on = state == STAR && t > LANDED + 0.35f && gone <= 0;
        if (on && !big) {
            char text[40];
            snprintf(text, sizeof text, w().stars == 1 ? "Your first star" : "Star number %d", w().stars);
            big = words(root, 92, 166, 222, verse_28, 0xFFF0DD, text), small = words(root, 92, 201, 222, boop_16, 0xB9C3DC, "One for every goal you lived.");
        }
        if (big && on) clear_to(big, part(t, LANDED + 0.35f, LANDED + 0.8f)), clear_to(small, part(t, LANDED + 0.7f, LANDED + 1.2f));
        if (big && !on) lv_obj_delete(big), lv_obj_delete(small), big = small = nullptr;
    }
};
}  // namespace

Page* make_words(Boop& app) { return new WordsPage(app); }

}  // namespace boop
