// voice_room.cpp - does he notice that somebody is there (room.h), does his neck stay quiet (neck.h), and do the cloud and the detector of voices get a sound without the hum of the room (clean.h, hum.h)?
// No microphone and no recording: the sounds in here are made of numbers.
#include <cstdio>
#include <random>
#include <string>
#include <utility>
#include <vector>
#include "clean.h"
#include "hum.h"
#include "neck.h"
#include "room.h"
using namespace boop_robot;

int bad = 0;
void check(const char* what, bool ok, double seen = 0) { bad += !ok; printf("%s %s  %.2f\n", ok ? "ok   " : "WRONG", what, seen); }

constexpr int RATE = 16000, PIECE = RATE / 100;
using Sound = std::vector<float>;
std::mt19937 dice{7};
float size(float db) { return 32768 * std::pow(10.f, db / 20); }                // 0 dB is the loudest there is
Sound hiss(float seconds, float db)                                             // of every pitch
{
    std::normal_distribution<float> n{0, size(db)};
    Sound s(size_t(seconds * RATE));
    for (float& x : s) x = n(dice);
    return s;
}
void add(Sound& to, const Sound& s, float at) { for (size_t i = 0, k = size_t(at * RATE); i < s.size() && k + i < to.size(); i++) to[k + i] += s[i]; }
Sound tones(float seconds, float db, std::vector<float> hz, float shakes = 0)   // shakes: so many times a second it gets loud and soft, as syllables do
{
    Sound s(size_t(seconds * RATE));
    const float a = size(db) * std::sqrt(2.f / float(hz.size()));
    for (size_t i = 0; i < s.size(); i++) {
        const float t = float(i) / RATE;
        for (const float f : hz) s[i] += a * std::sin(6.2831853f * f * t + f);
        if (shakes > 0) s[i] *= std::fabs(std::sin(3.14159265f * shakes * t));
    }
    return s;
}
Sound home(float seconds)                                                       // the silence as he hears it at home: soft hiss, and 20 dB louder than that a deep hum
{
    Sound s = hiss(seconds, -80);
    add(s, tones(seconds, -61, {60, 85, 120, 180}), 0);
    return s;
}
struct Heard { int pieces = 0; float first = -1, last = -1; };                  // seconds
Heard listen(const Sound& s, float from = 0, int step = 1, float other = 0)     // other: what lies on the second channel
{
    Room room;
    Heard h;
    std::vector<int16_t> piece(size_t(PIECE * step));
    for (size_t i = 0; i + PIECE <= s.size(); i += PIECE) {
        for (size_t k = 0; k < PIECE; k++) {
            piece[k * size_t(step)] = int16_t(std::lround(std::clamp(s[i + k], -32768.f, 32767.f)));
            for (int c = 1; c < step; c++) piece[k * size_t(step) + size_t(c)] = int16_t(k % 20 < 10 ? other : -other);
        }
        const float t = float(i + PIECE) / RATE;
        if (!room.hears(piece.data(), int(piece.size()), step) || t < from) continue;
        if (!h.pieces++) h.first = t;
        h.last = t;
    }
    return h;
}

int main()
{
    // ---------------------------------------------------------------- somebody is there
    Heard h = listen(home(300), 1);
    check("five minutes of silence with a hum: nobody is there", !h.pieces, h.pieces);
    for (const float db : {-45.f, -55.f, -62.f}) {
        Sound s = home(20);
        add(s, tones(2, db, {150, 300, 450, 600, 750, 1500, 2400}, 4), 10);
        h = listen(s, 1);
        char what[120];
        snprintf(what, sizeof what, "a voice at %.0f dB is noticed within a fifth of a second, and it is over when it is over", double(db));
        check(what, h.first > 10 && h.first < 10.2f && h.last < 12.1f, h.first - 10);
    }
    Sound s = home(20);
    for (int i = 0; i < 160; i++) add(s, {size(-12)}, 5 + float(i) * .05f);
    h = listen(s, 1);
    check("single clicks are nobody", !h.pieces, h.pieces);
    s = home(20);
    for (int i = 0; i < 6; i++) add(s, tones(.08f, -50, {420, 910, 1700}), 5 + float(i) * .6f);       // six steps on a wooden floor
    h = listen(s, 1);
    check("but steps are somebody", h.first > 5 && h.first < 5.2f && h.last > 8, h.pieces);

    for (const float db : {-86.f, -79.f, -66.f}) {                               // the same in a room as silent as a grave
        s = hiss(20, -96);
        add(s, tones(2, db, {420, 600, 750}, 4), 10);
        h = listen(s, 1);
        if (db < -80) check("a neighbor behind the wall is nobody", !h.pieces, h.pieces);
        else if (db < -70) check("  not even one who is louder", !h.pieces, h.pieces);
        else check("  and a voice from the far end of the room is somebody", h.first > 10 && h.first < 10.2f, h.first - 10);
    }

    // ---------------------------------------------------------------- what always hums
    s = home(60);
    add(s, hiss(55, -60), 5);
    h = listen(s, 1);
    check("a fan begins to turn: that is something new, and after half a minute it is a part of the silence", h.first > 5 && h.first < 5.5f && h.last < 35, h.last);
    add(s, tones(1, -45, {300, 450, 600, 750}, 4), 50);
    h = listen(s, 40);
    check("and he hears a voice beside it", h.first > 50 && h.first < 50.3f, h.first);
    s = home(20);
    Sound jerks = tones(2, -48, {2300, 3100, 4700, 6100});                       // 50 a second, loud above 2000 Hz
    for (size_t k = 0; k < jerks.size(); k++) jerks[k] *= .4f + 1.6f * std::exp(-float(k % 320) / 80);
    add(s, jerks, 10);
    h = listen(s, 1);
    check("his own neck is nobody", !h.pieces, h.pieces);
    h = listen(home(20), 1, 2, 20000);
    check("only the first channel is the microphone", !h.pieces, h.pieces);
    h = listen(Sound(RATE * 5));
    check("a dead microphone is nobody", !h.pieces, h.pieces);

    // ---------------------------------------------------------------- what the detector of voices gets
    struct Detector {                                                           // it only keeps what it gets
        std::vector<int16_t> all;
        float last = -99;
        int forgot = 0;
        Clean clean{nullptr, nullptr};                                          // only the deep notes go. What Espressif's filter does beyond that the simulated chip hears (./simulate.sh ear)
        Hum hum{[](void* it, int16_t* piece) {
                    auto& me = *static_cast<Detector*>(it);
                    if (!piece) return me.forgot++, false;
                    me.all.insert(me.all.end(), piece, piece + Hum::PIECE);
                    return (me.last = loudness(me.all, me.all.size() - Hum::PIECE, me.all.size())) > -35;
                }, this};
        static float loudness(const std::vector<int16_t>& s, size_t from, size_t to)
        {
            double sum = 0.1;
            to = std::min(to, s.size());                                        // the last few numbers still wait for the rest of their piece
            for (size_t i = from; i < to; i++) sum += double(s[i]) * s[i];
            return float(10 * std::log10(sum / double(to - from) / 32768 / 32768));
        }
        float at(float from, float to) const { return loudness(all, size_t(from * RATE), size_t(to * RATE)); }       // dB, from second to second
        std::vector<bool> said;                                                 // after each piece from the microphone
        Detector& gets(const Sound& s, size_t piece = 512)
        {
            std::vector<int16_t> p(piece);
            for (size_t i = 0; i + piece <= s.size(); i += piece) {
                for (size_t k = 0; k < piece; k++) p[k] = int16_t(std::lround(std::clamp(s[i + k], -32768.f, 32767.f)));
                clean.takes(p.data(), int(piece));
                said.push_back(hum.speaks(p.data(), int(piece)));
            }
            return *this;
        }
    };
    const auto voice = [](float seconds, float db) { return tones(seconds, db, {300, 450, 600, 750, 1500, 2400}, 4); };                // its syllables make it 3 dB softer on the average
    {
        Sound quiet = hiss(30, -56), fridge = hiss(30, -38);                    // as loud as it is behind the microphone in a quiet room and in one that hums
        add(fridge, tones(30, -30, {50, 60, 100, 120}), 0);
        add(quiet, voice(2, -22), 20), add(fridge, voice(2, -22), 20);
        Detector a, b;
        a.gets(quiet), b.gets(fridge);
        check("where nothing hums the detector gets the silence as it is", a.at(15, 20) > -57 && a.at(15, 20) < -56, a.at(15, 20));
        check("  and a voice, too", a.at(20, 22) > -26 && a.at(20, 22) < -24.5f, a.at(20, 22));
        check("where a fridge hums, its silence is no louder than 46 dB below the loudest", b.at(5, 20) < -45 && b.at(5, 20) > -48, b.at(5, 20));
        check("  and a voice is as much louder than that as it was, 13 dB", std::fabs(b.at(20, 22) - b.at(15, 20) - 13) < 1.5f, b.at(20, 22) - b.at(15, 20));
        const auto when = [](const Detector& d) { std::pair<float, float> t{-1, -1}; for (size_t i = 0; i < d.said.size(); i++) if (d.said[i]) t.second = float(i + 1) * .032f, t.first = t.first < 0 ? t.second : t.first; return t; };
        const auto [from, to] = when(b);
        check("  what the detector says comes back at once", from > 20 && from < 20.1f && to > 21.8f && to < 22.1f, from);
    }
    {
        Detector d;
        d.gets(tones(5, -20, {50}));
        check("the power line alone: nothing of it is left", d.at(1, 5) < -65, d.at(1, 5));
    }
    {
        Sound s = hiss(40, -45);
        add(s, hiss(30, -38), 10);                                              // the engine of the fridge begins
        Detector d;
        d.gets(s);
        check("the hum gets 8 dB louder: for ten seconds the detector notices, and then it is silence again", d.at(10.1f, 11) > -41 && d.at(20, 40) < -45, d.at(20, 40));
    }
    {
        Sound s = hiss(40, -45);
        add(s, voice(25, -22), 10);
        Detector d;
        d.gets(s);
        check("somebody speaks for 25 seconds with hardly a pause: that is no silence, and they do not get much softer", d.at(34, 35) - d.at(10, 11) > -5, d.at(34, 35) - d.at(10, 11));
    }
    {
        Sound s = hiss(3, -30);
        add(s, tones(3, -20, {440, 1000}), 0);
        Detector a, b, c;
        a.gets(s, 480), b.gets(s, 512), c.gets(s, 7);
        const size_t n = std::min({a.all.size(), b.all.size(), c.all.size()});
        check("pieces of any length: not a number gets lost or comes twice", n > 47000 && std::equal(a.all.begin(), a.all.begin() + long(n), b.all.begin()) && std::equal(a.all.begin(), a.all.begin() + long(n), c.all.begin()), double(n));
    }
    {
        Sound s = hiss(3, -60);
        for (size_t i = 2 * RATE; i < s.size(); i++) s[i] = i / 40 % 2 ? 32767.f : -32768.f;            // as loud as it goes, and the filter makes its edges louder still
        Detector d;
        d.gets(s);
        int jumps = 0;
        for (size_t i = 2 * RATE; i < d.all.size(); i++) jumps += std::abs(d.all[i] - d.all[i - 1]) > 30000 && i % 40 != 0;
        check("somebody shouts: what is too loud stays at the end of the numbers", !jumps && d.at(2.1f, 2.9f) > -6, jumps);
        Detector dead;
        dead.gets(Sound(RATE));
        check("  and a dead microphone does no harm", !dead.said.back() && dead.at(0, .9f) < -90, dead.at(0, .9f));
    }
    {                                                                           // he begins to listen anew: a new talk, or he has answered
        Sound s = hiss(10, -38);
        add(s, voice(1, -22), 9);
        Detector d;
        d.gets(s);
        const bool spoke = d.said.back();
        const size_t before = d.all.size();
        d.hum.begins();
        check("he begins to listen: nobody has spoken yet, and the detector gets to know it", spoke && d.forgot == 1 && !d.hum.speaks(nullptr, 0), d.forgot);
        d.gets(tones(.5f, -22, {440, 1000}));                                   // in the middle of a word: he may begin there
        const float first = Detector::loudness(d.all, before + 1600, before + 6400);
        check("  but he still knows how loud the silence of the room is, also when they speak at once", first > -34 && first < -26, first);
    }

    // ---------------------------------------------------------------- what the cloud gets
    struct Filter {                                                             // it only keeps what it gets, and makes it half as loud
        std::vector<int16_t> all;
        static void takes(void* it, int16_t* in, int16_t* out)
        {
            auto& me = *static_cast<Filter*>(it);
            me.all.insert(me.all.end(), in, in + Clean::PART);
            for (int i = 0; i < Clean::PART; i++) out[i] = int16_t(in[i] / 2);
        }
    };
    {
        Filter filter;
        Clean both(Filter::takes, &filter), without(Filter::takes, nullptr);
        std::vector<int16_t> in(RATE * 2 / 960 * 960), a, b;
        const Sound s = tones(2, -20, {440, 1000});
        for (size_t i = 0; i < in.size(); i++) in[i] = int16_t(s[i]);
        a = b = in;
        for (size_t i = 0; i < in.size(); i += 960) both.takes(&a[i], 960);     // 60 ms: so much goes to the cloud at a time
        const size_t asked = filter.all.size();
        for (size_t i = 0; i < in.size(); i += 960) without.takes(&b[i], 960);
        bool same = asked == in.size();
        for (size_t i = 0; i < in.size(); i++) same = same && filter.all[i] == b[i] && a[i] == b[i] / 2;
        check("every 10 ms go through the noise filter once, in their order, and what comes out of it goes to the cloud", same, double(asked) / in.size());
        check("  and when there was no memory for it, the rest goes on as always", filter.all.size() == asked);
        const float loud = Detector::loudness(b, 8000, in.size());
        check("  a voice stays as loud as it was", std::fabs(loud + 20) < 1, loud);
    }

    // ---------------------------------------------------------------- his neck: how fast
    float fastest = 0, slowest = 0, swings = 0;
    for (float way = 1; way <= 27; way += .5f) {                                // as M5Stack's software does it
        const Spring k = Neck::spring(way);
        float x = 0, v = 0, t = 0;
        while (t < 20 && (std::fabs(way - x) > .5f || std::fabs(v) > .5f)) v += (k.stiffness * (way - x) - k.damping * v) * .002f, x += v * .002f, t += .002f, fastest = std::max(fastest, v), swings = std::max(swings, x - way);
        slowest = std::max(slowest, t);
    }
    check("he never turns his head faster than 12 degrees a second", fastest > 10 && fastest < 12.3f, fastest);
    check("it does not swing over", swings < .05f, swings);
    check("and every turn of his own is done after five seconds", slowest > 1 && slowest < 5, slowest);
    check("from far away he comes back a bit faster, to both sides", Neck::spring(-60).stiffness == Neck::spring(120).stiffness && Neck::spring(-60).stiffness > 1.4f && Neck::spring(-60).stiffness < 1.5f, Neck::spring(-60).stiffness);

    // ---------------------------------------------------------------- and when
    struct Head {                                                               // 50 steps a second, as on him
        Neck neck;
        int64_t now = 1000000000;
        float yaw = 0, pitch = 0, home_yaw = 0, home_pitch = 0;
        Neck::When when = Neck::FREE;
        bool hand = false, often = true, loud = false;
        std::vector<std::pair<char, float>> did;                                // T or S, and when: seconds since the start of this wait
        std::string wait(float seconds)
        {
            did.clear();
            std::string all;
            for (int i = 0; i < int(seconds * 50); i++) {
                now += 20000;
                if (loud) neck.hears(now);
                const auto does = neck.step(now, yaw, pitch, when, hand, hand ? 1000000 : 5000000, often, home_yaw, home_pitch);
                if (does != Neck::NOTHING) all += does == Neck::TURNS ? 'T' : 'S', did.push_back({all.back(), float(i + 1) * .02f});
            }
            return all;
        }
    };
    {
        Head h;
        const std::string first = h.wait(6);
        h.yaw = 3, h.pitch = 2;
        const std::string small = h.wait(20);
        h.yaw = 7;
        const std::string far = h.wait(20);
        check("his head follows a long look and not a short one", first == "T" && small.empty() && far == "T" && h.did[0].second < .3f, h.did.empty() ? -1 : h.did[0].second);
        h.yaw = -7, h.wait(.1f), h.yaw = 7;
        check("and no look that is over at once", h.wait(20).empty());
        int turns = 0;
        for (int i = 0; i < 60; i++) h.yaw = -h.yaw, turns += int(h.wait(1).size());
        check("five seconds from one turn to the next", turns >= 10 && turns <= 12, turns);
    }
    {
        Head h;
        h.wait(20), h.yaw = 7, h.wait(1);
        h.loud = true;                                                          // somebody says something, just when he turns his head
        const std::string said = h.wait(3);
        const float stopped = h.did.empty() ? -1 : h.did[0].second;
        h.loud = false;
        const std::string after = h.wait(10);
        check("somebody says something while he turns his head: it holds still at once", said == "S" && stopped < .05f, stopped);
        check("  and when it has been quiet for two seconds he turns it all the same", after == "T" && h.did[0].second > 1.9f && h.did[0].second < 2.3f, h.did.empty() ? -1 : h.did[0].second);
        h.wait(10), h.loud = true;
        check("a head that stands still has nothing to stop", h.wait(1).empty());
        h.yaw = -7;
        const std::string talk = h.wait(8);
        check("nobody turns his head while somebody speaks", talk.empty());
        const std::string music = h.wait(12);
        check("  but with music all day he does, after ten seconds, and it does not stop him", music == "T" && h.did[0].second < 2.5f, h.did.empty() ? -1 : h.did[0].second);
    }
    {
        Head h;
        h.wait(20), h.loud = true, h.yaw = 7;
        const std::string first = h.wait(1);                                    // it waits for silence, and then somebody calls him
        h.when = Neck::BUSY, h.loud = false;
        const std::string busy = first + h.wait(30);
        h.when = Neck::FREE, h.loud = true, h.wait(.1f), h.loud = false;
        h.wait(5);
        check("he has something else to do: his head stays, and afterwards it waits for silence, too", busy.empty() && h.did.size() == 1 && h.did[0].second > 1.8f, h.did.empty() ? -1 : h.did[0].second);
        h.yaw = -7, h.wait(5.5f), h.when = Neck::BUSY, h.loud = true;                 // it turns, and then he hears his name
        check("a turn that has begun stops for his name, too", h.wait(1) == "S");
    }
    {
        Head h;
        h.wait(20), h.hand = h.loud = true, h.pitch = 4;
        const std::string pet = h.wait(3);
        check("a hand on his head is loud, and he leans against it all the same", pet == "T" && h.did[0].second < .3f, h.did.empty() ? -1 : h.did[0].second);
        h.loud = false, h.wait(3), h.pitch = -4, h.wait(.4f), h.loud = true;
        check("  and what it does there does not stop him", h.wait(1).empty());
    }
    {                                                                           // a long look around
        Head h;
        h.wait(20), h.yaw = 6, h.wait(2.5f), h.yaw = -13;
        const std::string there = h.wait(1);
        check("a long look around: his head does not rest first, or the look would be over", there == "T" && h.did[0].second < .3f, h.did.empty() ? -1 : h.did[0].second);
        h.wait(4), h.yaw = 0;
        check("  and it comes back at once, too", h.wait(1) == "T" && h.did[0].second < .3f, h.did.empty() ? -1 : h.did[0].second);
        h.wait(10), h.pitch = 8, h.wait(1), h.loud = true;
        const std::string heard = h.wait(1);
        h.loud = false, h.pitch = 0;
        check("  somebody makes a noise: it holds still, and after two quiet seconds he looks to the front", heard == "S" && h.wait(3) == "T" && h.did[0].second > 1.9f && h.did[0].second < 2.2f, h.did.empty() ? -1 : h.did[0].second);
        h.wait(3), h.yaw = 5, h.wait(.5f);
        check("  a glance after that waits its five seconds again", h.did.empty() && h.wait(3) == "T");
    }

    // ---------------------------------------------------------------- in a talk
    {
        Head h;
        h.wait(20), h.when = Neck::LISTENS, h.loud = true, h.yaw = 7, h.pitch = 5;
        const std::string asks = h.wait(3);
        h.loud = false;
        const std::string pauses = h.wait(1);
        check("somebody talks to him, and then they pause: his head stands still", asks.empty() && pauses.empty());
        h.when = Neck::THINKS;                                                  // the cloud has the words
        const std::string thinks = h.wait(1);
        check("he thinks: his head goes with his face at once, whenever it turned last", thinks == "T" && h.did[0].second < .2f, h.did.empty() ? -1 : h.did[0].second);
        h.when = Neck::SPEAKS, h.loud = true, h.yaw = 0, h.pitch = 0;
        const std::string speaks = h.wait(3);
        check("he speaks: it comes back, and his own voice neither keeps it nor stops it", speaks == "T" && h.did[0].second < .3f, h.did.empty() ? -1 : h.did[0].second);
        h.pitch = -7;
        check("  and a sad answer lets it sink", h.wait(3) == "T");
        h.pitch = 1.5f - 7;
        check("  but it does not follow every little thing", h.wait(3).empty());
        h.when = Neck::LISTENS, h.loud = false, h.pitch = 0;
        const std::string home = h.wait(1);
        check("he has finished and listens again: it comes home as soon as nobody says anything", home == "T" && h.did[0].second < .35f && h.neck.pitch() == 0, h.did.empty() ? -1 : h.did[0].second);
        h.pitch = 5;
        check("  and then it stands still, however long nobody says anything", h.wait(30).empty());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::SPEAKS, h.loud = true, h.pitch = -7, h.wait(3);
        h.when = Neck::LISTENS, h.pitch = 0, h.wait(.3f);                       // the last bit of his own voice
        h.loud = false;
        const std::string home = h.wait(.4f);
        h.loud = true;                                                          // and somebody answers him while it comes home
        check("the first word that somebody says stops it on its way home", home == "T" && h.wait(1) == "S" && h.did[0].second < .1f, h.did.empty() ? -1 : h.did[0].second);
        check("  and it does not try again", h.wait(20).empty());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::SPEAKS, h.loud = true, h.pitch = -7, h.wait(.5f);
        h.when = Neck::LISTENS, h.pitch = -7;                                   // his name in the middle of an answer: he falls silent, and they go on talking
        check("somebody calls him while he speaks and moves: his head holds still within half a second", h.wait(2) == "S" && h.did[0].second < .5f, h.did.empty() ? -1 : h.did[0].second);
    }
    {
        Head h;
        h.wait(20), h.when = Neck::SPEAKS, h.loud = true, h.pitch = -7, h.wait(6);
        h.when = Neck::LISTENS, h.pitch = 0;                                    // the same, and now his face looks at them at once
        check("  and nobody who talks on hears it turn, not even home", h.wait(3).empty());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::SPEAKS, h.loud = true, h.yaw = 5, h.pitch = -7, h.wait(1);
        h.pitch = -3, h.wait(.06f);                                             // the next gesture has not begun yet when his answer is over, and his face learns that a moment later
        h.when = Neck::LISTENS, h.loud = false, h.wait(.2f);
        h.yaw = h.pitch = 0;
        check("his answer ends just before a gesture: his head comes home, and does not make it first", h.wait(1) == "T" && h.neck.yaw() == 0 && h.neck.pitch() == 0 && h.wait(5).empty(), h.neck.pitch());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::SPEAKS, h.loud = true, h.yaw = .8f, h.pitch = -3.5f;
        const std::string down = h.wait(.8f);
        const bool alone = h.neck.up() && !h.neck.side();
        h.pitch = 0;
        check("a nod while he speaks: down and up again", down == "T" && h.wait(1) == "T" && h.neck.pitch() == 0);
        check("  and the other motor, which would turn by less than a degree, has nothing to do", alone && h.neck.up() && !h.neck.side());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::THINKS, h.hand = h.loud = true, h.yaw = 7, h.pitch = 9;
        check("somebody strokes him and talks while he thinks: his head stays where it is", h.wait(3).empty());
    }
    {
        Head h;
        h.wait(20), h.when = Neck::THINKS, h.yaw = 7, h.wait(.5f), h.loud = true;
        check("somebody has more to say while he thinks: it holds still at once", h.wait(.3f) == "S" && h.did[0].second < .05f, h.did.empty() ? -1 : h.did[0].second);
        check("  and waits until they are done", h.wait(5).empty());
        h.loud = false;
        check("  which is half a second of silence", h.wait(2) == "T" && h.did[0].second < .6f, h.did.empty() ? -1 : h.did[0].second);
    }
    {
        Head h;
        h.often = false, h.wait(20), h.yaw = 7, h.when = Neck::THINKS;
        const std::string thinks = h.wait(5);
        h.when = Neck::SPEAKS, h.pitch = -7;
        check("switched off: no gestures either", (thinks + h.wait(5)).empty());
    }
    {
        Head h;
        h.often = false;
        const std::string first = h.wait(20);
        h.yaw = 7;
        const std::string never = h.wait(60);
        h.neck.lost();
        check("switched off in his settings: it only comes home, after the start and when somebody else has moved it", first == "T" && never.empty() && h.wait(10) == "T" && h.neck.yaw() == 0);
        h.neck.lost(), h.pitch = 5, h.when = Neck::THINKS;
        check("  also when he thinks just then", h.wait(10) == "T" && h.neck.yaw() == 0 && h.neck.pitch() == 0);
    }
    // ---------------------------------------------------------------- somebody is there, and he knows where (eyes.h)
    {
        Head h;
        h.wait(20), h.home_yaw = h.yaw = 20, h.home_pitch = h.pitch = 8;
        check("somebody sits beside him: his head turns there in one go", h.wait(8) == "T" && h.neck.yaw() == 20 && h.neck.pitch() == 8, h.neck.yaw());
        h.home_yaw = h.yaw = 22, h.home_pitch = h.pitch = 9;
        check("  and when they only lean over, his eyes are enough", h.wait(20).empty());
        h.when = Neck::SPEAKS, h.loud = true, h.pitch = 1, h.wait(1);
        h.when = Neck::LISTENS, h.loud = false, h.yaw = 0, h.pitch = 0;
        check("he listens: he comes back to them, and not to the front", h.wait(2) == "T" && std::fabs(h.neck.yaw() - 22) < 4 && h.neck.pitch() == 9, h.neck.pitch());
        h.when = Neck::FREE, h.yaw = 22, h.pitch = 9, h.wait(10), h.yaw = 29;
        h.wait(1), h.yaw = 22;
        check("a glance beside them is not a long look: he rests as long as always", h.wait(3).empty() && h.wait(4) == "T");
    }
    {
        Head h;
        h.wait(20), h.home_yaw = h.yaw = 40, h.wait(12);
        h.home_yaw = h.yaw = -40;                                               // somebody else, on the other side of the table
        const std::string all = h.wait(20);
        const float rest = h.did.size() > 1 ? h.did[1].second - h.did[0].second : 0;
        check("from one side to the other he goes in steps of 27 degrees at the most, with a rest between them", all == "TTT" && h.neck.yaw() == -40 && rest > 1.9f, rest);
    }
    return bad != 0;
}
