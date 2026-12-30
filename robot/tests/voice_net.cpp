// voice_net.cpp - his voice over nets of every kind, without a net, a chip or a sound. Built and judged by test_voice.py.
//
// It plays what the audio service on the chip does, millisecond by millisecond: pieces of 60 ms arrive, one task unpacks them, another hands them to a
// loudspeaker with a memory of 80 ms. Once as M5Stack wrote it, and once with voice.h. The holes are counted here a second time, by a loudspeaker that
// knows nothing of voice.h, so the numbers that the Mac gets are checked, too.
#include <cstdio>
#include <cstring>
#include <deque>
#include <random>
#include <string>
#include <vector>

#include "voice.h"

using boop_robot::Answer;
using boop_robot::Voice;

namespace {
constexpr int PIECE = 60, RING = 80, LATE = 20;                                 // ms. LATE: the chip only counts in steps of 10 ms, so who sleeps wakes up so much later at the worst

struct Piece { double at; bool opens, quiet; int missing; };                    // comes at this moment (ms after the answer began), begins a sentence, says nothing, so many before it got lost
using Net = std::vector<Piece>;

// ---------------------------------------------------------------- what the cloud sends: sentences of two to four seconds, with a breath in the middle and at the end
struct Cloud {
    std::mt19937 dice;
    double dice01() { return std::uniform_real_distribution<>(0, 1)(dice); }

    Net speak(int sentences, double ahead, double pace, double think)           // the first pieces of a sentence come at once, the others at this pace (1: as fast as he speaks). think: before every other sentence
    {
        Net n;
        double t = 0;
        for (int s = 0; s < sentences; s++) {
            const int count = 34 + int(dice01() * 33), breath = count / 2;
            if (s) t += think;
            for (int i = 0; i < count; i++) {
                n.push_back({t + (i < ahead ? i : 0), i == 0, (i >= breath && i < breath + 3) || i >= count - 5, 0});
                if (i >= ahead) t += PIECE * pace;
            }
            t += ahead * PIECE * pace;                                          // the cloud waits until he is through with what it sent at once
        }
        return n;
    }
};

void jitter(Cloud& c, Net& n, double most) { double last = 0; for (Piece& p : n) p.at = last = std::max(last, p.at + c.dice01() * most); }
void stalls(Cloud& c, Net& n, double every, double least, double most)          // one packet got lost, and TCP keeps all the later ones back until it is there
{
    double next = every * (.4 + c.dice01() * .6), until = 0;
    for (Piece& p : n) {
        if (p.at > next) until = p.at + least + c.dice01() * (most - least), next = p.at + every * (.5 + c.dice01());
        p.at = std::max(p.at, until);
    }
}
void lose(Cloud& c, Net& n, double part)                                        // UDP: gone is gone
{
    Net kept;
    int gone = 0;
    for (Piece p : n) {
        if (c.dice01() < part && !kept.empty()) { gone++; continue; }
        p.missing = gone, gone = 0, kept.push_back(p);
    }
    n = kept;
}

// ---------------------------------------------------------------- the robot
struct Heard { int holes = 0, silent = 0, longest = 0; double first = -1, end = 0; bool same = true; Answer a; };

Heard robot(const Net& net, Voice* v, int room)                                 // v: with voice.h, nullptr: as M5Stack wrote it. room: so many pieces may wait packed
{
    struct Task { bool opens, quiet, twice; int gone; };
    std::deque<Piece> packed;
    std::deque<Task> open;
    Heard h;
    size_t next = 0;
    double busy = 0, writing = 0, dry = 0;                                      // until then: the decoder unpacks, the other task waits for room in the loudspeaker, the loudspeaker has something to say
    Task inside{};
    bool unpacking = false, over = false, twice = false, still = false;
    const auto us = [](double ms) { return int64_t(ms * 1000) + 1000000; };
    if (v) v->begins();
    const auto write = [&](double t, int ms, bool opens, bool bridge, bool quiet) {
        const double hole = dry && t > dry ? t - dry : 0;
        if (!dry) h.first = t;
        else if (!opens && !still && hole >= 10) h.holes++, h.silent += int(hole), h.longest = std::max(h.longest, int(hole));             // when he is silent anyway, nobody hears one
        dry = std::max(dry, t) + ms, writing = std::max(t, dry - RING), h.end = dry, still = quiet;
        if (v) v->plays(us(t), ms, opens, bridge, quiet);
    };
    for (double t = 0; t < 600000; t++) {
        while (next < net.size() && net[next].at <= t && int(packed.size()) < room) {          // no room: TCP waits
            Piece p = net[next++];
            p.missing = v ? v->came(us(t), PIECE, p.missing, p.opens) : 0;              // from here on: so many milliseconds are to be bridged
            packed.push_back(p);
        }
        if (next == net.size() && !over) { over = true; if (v) v->ends(); }
        if (unpacking && t >= busy) {
            unpacking = false;
            if (v && v->stretch(us(t), int(packed.size() + open.size()) * PIECE, inside.quiet)) inside.twice = true;
            open.push_back(inside);
        }
        if (!unpacking && open.size() < 2 && !packed.empty()) {
            const Piece& p = packed.front();
            inside = {p.opens, p.quiet, false, p.missing}, packed.pop_front();
            unpacking = true, busy = t + 9;                                     // it takes the chip about so long
        }
        if (t < writing) continue;
        if (twice) { twice = false; write(t, PIECE, false, false, true); continue; }
        if (open.empty()) {
            if (v) if (const int64_t at = v->hide_at(); at && us(t) >= at + LATE * 1000) write(t, Voice::STEP, false, true, false);
            if (over && packed.empty() && !unpacking) break;
            continue;
        }
        if (v && v->rests(us(t)) && !v->enough(int(packed.size() + open.size() + unpacking) * PIECE) && us(t) < v->latest()) continue;
        const Task k = open.front();
        open.pop_front(), twice = k.twice;
        const int owes = v ? v->owes(k.gone) : 0;
        if (owes) write(t, owes, k.opens, true, false);
        write(t, PIECE, k.opens && !owes, false, k.quiet);
    }
    if (v) h.a = v->done(), h.same = h.a.holes == h.holes && std::abs(h.a.silent - h.silent) <= h.holes + 1;
    return h;
}

Net make(const std::string& kind, Cloud& c)
{
    if (kind == "clean") { Net n = c.speak(5, 5, 1, 0); jitter(c, n, 12); return n; }
    if (kind == "just in time") { Net n = c.speak(5, 1, 1, 0); jitter(c, n, 25); return n; }                 // nothing comes early
    if (kind == "ahead") { Net n = c.speak(5, 5, .5, 0); jitter(c, n, 20); stalls(c, n, 6000, 300, 700); return n; }          // the cloud sends faster than he speaks
    if (kind == "one stall") { Net n = c.speak(5, 5, 1, 0); jitter(c, n, 12); stalls(c, n, 9000, 350, 450); return n; }          // a lost packet on the way over the ocean: 0.4 s
    if (kind == "tight stall") { Net n = c.speak(5, 1, 1, 0); jitter(c, n, 25); stalls(c, n, 5000, 250, 450); return n; }          // the same, and nothing comes early
    if (kind == "bad Wi-Fi") { Net n = c.speak(5, 3, 1, 0); jitter(c, n, 60); stalls(c, n, 2500, 80, 260); return n; }
    if (kind == "slow cloud") { Net n = c.speak(5, 5, 1, 900); jitter(c, n, 12); return n; }                  // it thinks before every sentence
    if (kind == "slow clock") { Net n = c.speak(5, 5, 1.02, 0); jitter(c, n, 12); return n; }                 // its second is a bit longer than ours
    if (kind == "UDP") { Net n = c.speak(5, 5, 1, 0); jitter(c, n, 25); lose(c, n, .06); return n; }
    Net n = c.speak(5, 5, 1, 0);                                                // "half lost": what M5Stack has seen on this robot
    jitter(c, n, 25), lose(c, n, .45);
    return n;
}
}  // namespace

int main()
{
    for (const char* kind : {"clean", "just in time", "ahead", "one stall", "tight stall", "bad Wi-Fi", "slow cloud", "slow clock", "UDP", "half lost"}) {
        for (int talk = 0; talk < 40; talk++) {                                 // forty talks of eight answers each: what he learned goes from answer to answer
            Cloud c{std::mt19937(unsigned(talk * 7919 + 17))};
            Voice v;
            for (int i = 0; i < 8; i++) {
                const Net n = make(kind, c);
                const Heard was = robot(n, nullptr, 20), is = robot(n, &v, 50);
                printf("{\"net\":\"%s\",\"talk\":%d,\"answer\":%d,\"was\":[%d,%d,%d,%.0f,%.0f],\"is\":[%d,%d,%d,%.0f,%.0f],\"held\":%d,\"hidden\":%d,\"stretched\":%d,\"waited\":%d,\"late\":%d,\"pieces\":%d,\"missing\":%d,\"spoke\":%d,\"same\":%s}\n", kind, talk, i,
                       was.holes, was.silent, was.longest, was.first, was.end, is.holes, is.silent, is.longest, is.first, is.end, is.a.held, is.a.hidden, is.a.stretched, is.a.waited, is.a.late, is.a.pieces, is.a.missing, is.a.spoke, is.same ? "true" : "false");
            }
        }
    }
    return 0;
}
