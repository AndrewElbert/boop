// read.cpp - what the brain sends, and what it does to Boop. One message is one JSON object with a subject in "t".
#include <cstring>

#include "boop.h"
#include "posters.h"
#include "cJSON.h"

namespace boop {
namespace {
const char* text(const cJSON* m, const char* name)
{
    const char* s = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(m, name));
    return s ? s : "";
}
double number(const cJSON* m, const char* name, double otherwise = 0)
{
    cJSON* v = cJSON_GetObjectItemCaseSensitive(m, name);
    return cJSON_IsNumber(v) ? v->valuedouble : cJSON_IsBool(v) ? double(cJSON_IsTrue(v)) : otherwise;
}
uint32_t color(const cJSON* m, const char* name, uint32_t otherwise) { return uint32_t(number(m, name, otherwise)) & 0xFFFFFF; }

size_t unpack(const char* from, uint8_t* to, size_t room)                       // base64: four letters are three bytes. Gives the number of bytes
{
    size_t n = 0;
    uint32_t bits = 0;
    int have = 0;
    for (; *from; from++) {
        const char c = *from;
        const int v = c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52 : c == '+' ? 62 : c == '/' ? 63 : -1;
        if (v < 0) break;
        bits = bits << 6 | uint32_t(v), have += 6;
        if (have >= 8) { if (n == room) return n + 1; to[n++] = uint8_t(bits >> (have -= 8)); }
    }
    return n;
}
}  // namespace

bool Boop::message(const char* json)
{
    cJSON* m = cJSON_Parse(json);
    const bool good = m && take(m);
    cJSON_Delete(m);
    return good;
}

bool Boop::take(const cJSON* m)
{
    if (camera(m)) return true;                                                   // several times a second, and no screen has to be made anew for it
    const bool good = read(m);
    if (good) stale_ = true;
    return good;
}

bool Boop::camera(const cJSON* m)                                               // what has to do with his camera
{
    const char* t = text(m, "t");
    if (!strcmp(t, "sees")) {
        if (cJSON_GetObjectItemCaseSensitive(m, "yaw")) life.sees(int(number(m, "n")), float(number(m, "yaw")), float(number(m, "pitch")));
        else { float yaw, pitch; life.home(yaw, pitch), life.sees(int(number(m, "n")), yaw, pitch); }          // it does not say where, so nobody has moved
    } else if (!strcmp(t, "sign")) life.sign(text(m, "name")), rest_ = life.mode() == Life::IDLE ? rest_ : 0;
    else if (!strcmp(t, "eyes")) { if (number(m, "on") <= 0) life.blind(); }
    else if (!strcmp(t, "body")) body(float(number(m, "yaw")), float(number(m, "pitch")), number(m, "looks") > 0, number(m, "covered") > 0);
    else return false;
    return true;
}

bool Boop::read(const cJSON* m)
{
    const char* t = text(m, "t");
    cJSON *rows = cJSON_GetObjectItemCaseSensitive(m, "rows"), *r;
    auto is = [t](const char* name) { return !strcmp(t, name); };
    if (is("hello")) {
        if (!know.online) came_ = time;
        if (!know.ring.on) tell_rung();
        know.online = know.zoned = true, know.zone = int(number(m, "zone"));
    }
    else if (is("bye")) know.online = false, life.blind();
    else if (is("sky")) {
        Sky& s = know.sky;
        s.known = true, s.night = number(m, "night") > 0, s.now = int(number(m, "now")), s.high = int(number(m, "high")), s.low = int(number(m, "low"));
        s.rain = int(number(m, "rain")), s.code = uint8_t(number(m, "code"));
        put(s.text, text(m, "text")), put(s.place, text(m, "place")), put(s.more, text(m, "more")), put(s.say, text(m, "say")), put(s.brief, text(m, "brief")), put(s.take, text(m, "take"));
        s.hours.n = 0;
        cJSON_ArrayForEach(r, rows) if (Hour* h = s.hours.add()) *h = {uint32_t(number(r, "at")), int(number(r, "temp")), int(number(r, "rain")), uint8_t(number(r, "code")), number(r, "night") > 0};
        know.seen[SKY]++;
    } else if (is("trains")) {
        know.trains.n = 0;
        put(know.no_trains, text(m, "none"));
        cJSON_ArrayForEach(r, rows) if (Train* x = know.trains.add()) {
            put(x->tag, text(r, "tag")), put(x->to, text(r, "to")), put(x->stop, text(r, "stop"));
            x->ink = color(r, "ink", 0x888888), x->walk = int(number(r, "walk", -1)), x->n = 0;
            cJSON* a;
            cJSON_ArrayForEach(a, cJSON_GetObjectItemCaseSensitive(r, "at")) if (x->n < 4) x->at[x->n++] = uint32_t(a->valuedouble);
        }
        know.seen[TRAINS]++;
    } else if (is("plans")) {
        know.plans.n = 0;
        cJSON_ArrayForEach(r, rows) if (Plan* p = know.plans.add()) p->rung = false, p->at = uint32_t(number(r, "at")), p->kind = text(r, "kind")[0], p->all_day = number(r, "all") > 0, put(p->what, text(r, "what"));
        know.seen[PLANS]++;
    } else if (is("timers")) {
        know.timers.n = 0;
        if (const char* c = text(m, "calm"); *c) put(know.calm, c);
        cJSON_ArrayForEach(r, rows) if (Timer* x = know.timers.add()) x->rung = false, x->at = uint32_t(number(r, "at")), x->made = uint32_t(number(r, "made")), x->alarm = text(r, "kind")[0] == 'a', put(x->id, text(r, "id")), put(x->what, text(r, "what"));
        know.seen[TIMERS]++;
    } else if (is("out")) {
        know.out.n = 0;
        put(know.out_title, text(m, "title"));
        cJSON_ArrayForEach(r, rows) if (Outing* x = know.out.add()) {
            x->at = uint32_t(number(r, "at")), x->map = number(r, "map") > 0, x->going = number(r, "going") > 0, x->show = show_named(text(r, "kind"));
            put(x->title, text(r, "title")), put(x->place, text(r, "place")), put(x->address, text(r, "address")), put(x->price, text(r, "price")), put(x->ages, text(r, "ages")), put(x->way, text(r, "way")), put(x->link, text(r, "link"));
        }
        cJSON* p = cJSON_GetObjectItem(m, "spot");
        Spot& s = know.spot;
        s.on = text(p, "name")[0] != 0, s.dish = dish_named(text(p, "dish"));
        put(s.name, text(p, "name")), put(s.area, text(p, "area")), put(s.food, text(p, "food")), put(s.price, text(p, "price")), put(s.order, text(p, "order")), put(s.when, text(p, "when")), put(s.way, text(p, "way")), put(s.link, text(p, "link"));
        know.seen[OUT]++;
    } else if (is("music")) {
        Music& x = know.music;
        const char k = text(m, "kind")[0];
        x.kind = k == 's' ? Music::SONG : k == 'c' ? Music::CALM : Music::NOTHING, x.playing = x.kind && number(m, "playing") > 0;
        put(x.name, text(m, "name")), put(x.by, text(m, "by")), put(x.cover, text(m, "cover")), put(x.hint, text(m, "hint"));
        x.began = uint32_t(number(m, "began")), x.at = int(number(m, "at")), x.length = int(number(m, "length")), x.volume = int(number(m, "volume", 50)), x.volume = x.volume < 0 ? 0 : x.volume > 100 ? 100 : x.volume;
        x.picks.n = 0;
        cJSON_ArrayForEach(r, cJSON_GetObjectItemCaseSensitive(m, "picks")) if (Pick* p = x.picks.add()) p->calm = number(r, "calm") > 0, put(p->say, text(r, "say")), put(p->name, text(r, "name"));
        hear_music();
        know.seen[MUSIC]++;
    } else if (is("cover")) {
        Cover& c = know.cover;
        const bool whole = unpack(text(m, "px"), reinterpret_cast<uint8_t*>(c.px), sizeof c.px) == sizeof c.px;
        put(c.id, whole ? text(m, "id") : "");
        know.seen[MUSIC]++;
    } else if (is("note")) {
        put(know.note, text(m, "text")), know.notes++;
    } else if (is("notices")) {
        for (const Notice& x : know.notices) known(x);                          // still there until now
        know.notices.n = 0;
        cJSON_ArrayForEach(r, rows) if (Notice* x = know.notices.add()) x->bad = number(r, "bad") > 0, x->trains = text(r, "kind")[0] == 't', put(x->title, text(r, "title")), put(x->text, text(r, "text"));
        know.seen[NOTICES]++;
        for (const Notice& x : know.notices) if (x.bad && !x.trains && !known(x)) { if (!note_due_) news_ = mark_of(x.title); note_due_ = true; }
    } else if (is("words")) {
        Words& x = know.words;
        x.on = text(m, "id")[0] != 0, x.done = number(m, "done") > 0, x.seen = number(m, "seen") > 0, x.good = text(m, "good")[0];
        x.stars = int(number(m, "stars")), x.moon = int(number(m, "moon", 180)), x.day = uint32_t(number(m, "day"));
        put(x.id, text(m, "id")), put(x.say, text(m, "say")), put(x.by, text(m, "by")), put(x.note, text(m, "note")), put(x.why, text(m, "why")), put(x.goal, text(m, "goal"));
        know.seen[WORDS]++;
    } else if (is("ring")) {
        const bool was = know.ring.on;
        if (was && !text(m, "id")[0] && !strcmp(know.ring.id, "robot")) return true;          // the brain has nothing that rings. This one is a reminder of the robot itself
        know.ring.on = text(m, "id")[0] != 0, know.ring.alarm = text(m, "kind")[0] == 'a';
        put(know.ring.id, text(m, "id")), put(know.ring.what, text(m, "what"));
        know.seen[RING]++;
        if (know.ring.on && (!was || pop_ != RINGING)) rang_ = know.now - 8, open(RINGING);
        if (!know.ring.on && pop_ == RINGING) close();
    } else if (is("mail")) {
        know.mail.on = text(m, "id")[0] != 0;
        put(know.mail.id, text(m, "id")), put(know.mail.to, text(m, "to")), put(know.mail.from, text(m, "from")), put(know.mail.text, text(m, "text"));
        know.seen[MAIL]++;
        if (!know.mail.on && pop_ == MAIL_POP) close();
    } else if (is("feel")) { if (const char* f = text(m, "name"); feeling(f) != NEUTRAL || !strcmp(f, "neutral")) life.feel(feeling(f)); }       // a name that nobody knows changes nothing
    else if (is("mode")) {
        const char k = text(m, "name")[0];                                      // listening, thinking, speaking, idle; or calling: somebody said the wake words, and the line to the cloud opens
        if (page_ == DANCE_PAGE && k == 'c') go(FACE, -1);                      // somebody says his name: he stops and listens
        if (k == 'c') { rest_ = 0, life.wake(), life.act(SURPRISED, 1); return true; }
        const Life::Mode mode = k == 'l' ? Life::HEARING : k == 't' ? Life::THINKS : k == 's' ? Life::TALKING : Life::IDLE;
        if (mode == Life::HEARING) says_[0] = queue_[0] = 0;
        if (mode == Life::HEARING && pop_ == PANEL) close();
        if (mode == Life::IDLE) says_t_ = says_t_ > 2.5f ? 2.5f : says_t_;
        life.mode(mode);
        rest_ = 0;
    } else if (is("heard")) say(text(m, "text"), true);
    else if (is("says")) say(text(m, "text"), false);
    else if (is("show")) {                                                      // the AI used a tool: show the screen that belongs to the answer
        for (int i = 0; i < PAGES; i++) if (!strcmp(text(m, "page"), ABOUT[i].name)) {
            if (pop_ == PANEL || pop_ == NOTE_POP || pop_ == DETAILS) close();
            if (page_ != i) go(PageId(i), 1);
            answered_ = i != FACE, answer_ = i == WORDS_PAGE ? 40 : 14;             // a goal wants to be read twice
            if (!strcmp(text(m, "to"), "aloud") && now_) now_->told();
        }
    } else if (is("dance")) dance(dance_named(text(m, "name")), float(number(m, "at")));
    else if (is("drawing")) {                                                   // of whoever sits there (drawing.h)
        if (pop_ == PANEL || pop_ == NOTE_POP || pop_ == DETAILS) close();
        if (page_ == DRAW_PAGE) go(FACE);                                       // the next one gets a new paper
        if (know.drawing.read(text(m, "lines"))) go(DRAW_PAGE, 1);
    } else if (is("wear")) {
        const char* h = text(m, "hat");
        life.wear(!strcmp(h, "party") ? PARTY : !strcmp(h, "scarf") ? SCARF : !strcmp(h, "umbrella") ? UMBRELLA : NO_HAT);
    } else if (is("self")) {
        Self& x = know.self;
        x.known = true, x.battery = int(number(m, "battery")), x.plugged = number(m, "plug") > 0, x.wifi = int(number(m, "wifi")), put(x.version, text(m, "version"));
    } else if (is("state")) {
        put(know.self.state, text(m, "text"));
    } else if (is("set")) {
        if (number(m, "light", -1) >= 0) set_light(int(number(m, "light")), false);
        if (number(m, "volume", -1) >= 0) set_volume(int(number(m, "volume")), false);
    } else return false;
    return true;
}

}  // namespace boop
