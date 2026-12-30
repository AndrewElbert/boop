// voice_bridge.cpp - when a piece of his voice is missing, bridge.h goes on with the sound from before. Does that sound right? Nobody has to listen: the
// voices here are made of numbers, so it is known what would have come. Built and judged by test_voice.py.
#include <cmath>
#include <cstdio>
#include <functional>
#include <random>
#include <string>

#include "bridge.h"

using boop_robot::Bridge;
using Sound = std::vector<int16_t>;

namespace {
constexpr int RATE = 24000, MS = RATE / 1000, PIECE = 60 * MS;
std::mt19937 dice(7);
double dice01() { return std::uniform_real_distribution<>(0, 1)(dice); }

// ---------------------------------------------------------------- voices: a tone that glides up and down like in a sentence, with overtones like in an "a"
double glide(double tone, int i) { return tone * (1 + .12 * std::sin(2 * M_PI * 2.5 * i / RATE)); }
Sound vowel(double tone, double loud, int n)
{
    Sound s(static_cast<size_t>(n));
    double turn = 0;
    for (int i = 0; i < n; i++) {
        const double t = double(i) / RATE, f = glide(tone, i);
        turn += f / RATE;
        double v = 0;
        for (int k = 1; k * f < 5000; k++) v += std::sin(2 * M_PI * k * turn + k * k) * (std::exp(-std::pow((k * f - 700) / 350, 2)) + .6 * std::exp(-std::pow((k * f - 1200) / 300, 2)) + .15 / k);
        s[size_t(i)] = int16_t(std::clamp(v * loud * (1 + .25 * std::sin(2 * M_PI * 3.7 * t)), -32768., 32767.));
    }
    return s;
}
Sound hiss(double loud, int n)
{
    Sound s(static_cast<size_t>(n));
    double before = 0;
    for (int16_t& v : s) { const double x = (dice01() - .5) * loud; v = int16_t(x - before), before = x * .9; }
    return s;
}

double loudness(const Sound& s, int a, int n) { double e = 0; for (int i = a; i < a + n; i++) e += double(s[size_t(i)]) * s[size_t(i)]; return std::sqrt(e / n); }
std::vector<double> color(const Sound& s, int a)                                // how much of every height is in 20 ms from here on, in dB
{
    std::vector<double> c;
    for (double f = 150, wide; f < 6000; f += wide) {
        double e = 1e4;
        wide = std::max(200., f * .3);
        for (double h = f; h < f + wide; h += 50) {
            double x = 0, y = 0;
            for (int i = 0; i < 20 * MS; i++) { const double v = s[size_t(a + i)] * (1 - std::cos(2 * M_PI * i / (20 * MS))); x += v * std::cos(2 * M_PI * h * i / RATE), y += v * std::sin(2 * M_PI * h * i / RATE); }
            e += (x * x + y * y) / (20 * MS);
        }
        c.push_back(10 * std::log10(e));
    }
    return c;
}
double same(const Sound& s, int a, int n, double period)                        // how much it repeats itself after so many samples: 1: exactly
{
    double best = 0;
    for (int k = int(period * .97); k <= int(period * 1.03 + 1); k++) {
        double both = 0, x = 1, y = 1;
        for (int i = a; i < a + n - k; i++) both += double(s[size_t(i)]) * s[size_t(i + k)], x += double(s[size_t(i)]) * s[size_t(i)], y += double(s[size_t(i + k)]) * s[size_t(i + k)];
        best = std::max(best, both / std::sqrt(x * y));
    }
    return best;
}
int step(const Sound& s, int a, int b) { int most = 0; for (int i = std::max(a, 1); i < b; i++) most = std::max(most, std::abs(s[size_t(i)] - s[size_t(i - 1)])); return most; }
Sound cut(const Sound& s, int a, int n) { return Sound(s.begin() + a, s.begin() + a + n); }
void append(Sound& to, const Sound& more) { to.insert(to.end(), more.begin(), more.end()); }

int bad = 0;
void check(const std::string& what, bool ok, const char* note, double a = 0, double b = 0)
{
    char t[200];
    snprintf(t, sizeof t, note, a, b);
    bad += !ok;
    std::printf("%s%s  %s\n", ok ? "ok    " : "WRONG ", what.c_str(), t);
}

void judge(const std::string& who, const Sound& voice, double tone)              // tone 0: it has none
{
    double click = 0, off = 0, tuned = 1, louder = 0, quieter = 1e9, longest = 0;
    int places = 0;
    bool whole = true, silent = true;
    for (int at = 4 * PIECE; at + 3 * PIECE < int(voice.size()); at += 977) {
        for (const int late : {20, 40, 60, 100, 160}) {                         // so many milliseconds the next piece is too late
            Bridge b;
            b.begin(RATE);
            Sound out = cut(voice, at - 2 * PIECE, PIECE), last = cut(voice, at - PIECE, PIECE);
            b.next(out), b.next(last), append(out, last);
            const int joint = int(out.size());
            for (int ms = 0; ms < late; ms += 20) append(out, b.make(20 * MS));
            const int end = int(out.size());
            const Sound right = cut(voice, at, PIECE);
            Sound next = right;
            b.next(next), append(out, next);
            const int more = int(next.size()) - PIECE;
            // a click is a step from one sample to the next that is bigger than all the steps of the voice around it
            const int normal = std::max(step(voice, at - 20 * MS, at + 20 * MS), 60);
            click = std::max({click, double(step(out, joint - 1, joint + 8 * MS)) / normal, double(step(out, end - 1, end + 8 * MS)) / normal});
            whole = whole && std::equal(right.begin() + 5 * MS, right.end(), next.begin() + more + 5 * MS), longest = std::max(longest, double(more) / MS);
            const double before = loudness(out, joint - 20 * MS, 20 * MS), first = loudness(out, joint, 20 * MS) / before;
            louder = std::max(louder, first), quieter = std::min(quieter, first), places++;
            if (late == 40) {                                                   // what would have come if nothing had been late?
                const auto a = color(out, joint), b = color(voice, at);
                for (size_t i = 0; i < a.size(); i++) off += std::abs(a[i] - b[i]) / double(a.size());
                if (tone > 0) tuned = std::min(tuned, same(out, joint, 40 * MS, RATE / glide(tone, at)));
            }
            if (late > 120) silent = silent && loudness(out, end - 20 * MS, 20 * MS) == 0;
        }
    }
    check(who + ": it begins and ends without a click", click < 2, "the biggest step is %.1f times as big as in the voice itself (%.0f places)", click, places);
    check(who + ": it is as loud as he was", louder < 1.7 && quieter > .55, "between %.2f and %.2f times", quieter, louder);
    check(who + ": it has the color of what he would have said", off * 5 / places < 5, "%.1f dB beside it", off * 5 / places);
    if (tone > 0) check(who + ": and his tone", tuned > .85, "%.2f of 1", tuned);
    check(who + ": the piece that came too late is heard whole", whole && longest < 15, "after %.1f ms more of the bridge at the most", longest);
    check(who + ": a long bridge gets quiet instead of humming", silent, "");
}
}  // namespace

int main()
{
    judge("a man", vowel(95, 7000, RATE * 2), 95);
    judge("a woman", vowel(210, 7000, RATE * 2), 210);
    judge("a child", vowel(360, 7000, RATE * 2), 360);
    judge("very loud", vowel(210, 40000, RATE * 2), 210);
    judge("a hiss", hiss(9000, RATE * 2), 0);

    const Sound a = vowel(210, 7000, 4 * PIECE);
    Bridge b;
    b.begin(RATE);
    Sound one = cut(a, 0, PIECE), two = cut(a, PIECE, PIECE);
    b.next(one), b.next(two);
    check("nothing is missing: nothing is changed", one == cut(a, 0, PIECE) && two == cut(a, PIECE, PIECE), "");
    check("while he speaks he is not silent", !b.quiet(), "");
    Sound breath(size_t(PIECE), 0);
    std::copy_n(a.begin(), PIECE - 16 * MS, breath.begin());
    b.next(breath);
    check("  and after a breath of a hundredth of a second he is", b.quiet(), "");
    b.begin(RATE);
    check("a new answer begins with silence", b.quiet() && loudness(b.make(PIECE), 0, PIECE) == 0, "");

    for (int i = 0; i < 3000; i++) {                                            // sounds that no voice makes, in pieces of any length: it may sound like anything, but it may never read or write where nothing is
        Sound s(size_t(dice() % 3000));
        const int kind = int(dice() % 5);
        for (int16_t& v : s) v = int16_t(kind == 0 ? 32767 : kind == 1 ? -32768 : kind == 2 ? (dice() % 2 ? 32767 : -32768) : kind == 3 ? int(dice() % 65536) - 32768 : int(dice() % 3) - 1);
        if (dice() % 20 == 0) b.begin(dice() % 2 ? 24000 : 16000);
        b.next(s);
        for (unsigned k = dice() % 4; k; k--) b.make(int(dice() % 3000));
        b.quiet();
    }
    check("no sound can make it stumble", true, "");
    return bad != 0;
}
