// waves.cpp - for test_waves.py. It is built three times: with -Dboop=usual (his face with the library's sine and floor), with -Dboop=quick (the same with those from
// boop/firmware/components/boop/quick_math.h, as on the chip), and alone. That last part compares the two, point by point.
#include <cstdint>

#ifdef boop
#include <cmath>
#include <cstring>
#include <initializer_list>
#define private public                                                          // nobody but a test turns his clock
#include "life.h"

namespace boop {

static Life life, late, early;
static Scene scene;
static uint16_t glass[320 * 240];

float sine(float a) { return sinf(a); }
float cosine(float a) { return cosf(a); }
float down(float v) { return floorf(v); }
float up(float v) { return ceilf(v); }

static const uint16_t* paint(const Life& l)
{
    scene.begin(320, 240, l.face.look->back);
    l.draw(scene, 160, 122, 1), l.draw_bed(scene, 160, 122, 1), l.draw_ears(scene, 160, 225);
    Picture p{glass, false, 320, {0, 0, 320, 240}};
    scene.paint(p, p.part);
    return glass;
}

void born(unsigned seed) { life = Life(), life.begin(seed); }

const uint16_t* live(int n, bool look)                                          // a twentieth of a second more. Every half minute something else happens to him, by the number of the step alone
{
    if (n % 600 == 0) {
        const int k = n / 600;
        life.wake(), life.dark(k % 7 >= 5), life.music(Life::Tune(k % 5 == 3 ? 2 : k % 11 == 4)), life.mode(Life::Mode(k % 3 ? 0 : k / 3 % 4)), life.pet(k % 13 == 6);
        if (k % 7 == 6) life.dream(k / 7 % Sleep::DREAMS);
        else life.feel(Feeling(k % FEELINGS));
    }
    if (n % 600 == 300) n % 4200 == 300 ? life.shake() : n % 4200 == 1500 ? life.lift() : void();
    life.step(0.05f);
    return look ? paint(life) : nullptr;
}

const uint16_t* lap(int f, int n, bool over)                                    // half a second before his clock begins anew, and what it would be if it had never been so late: picture n of both
{
    if (n == 0 && over) {
        born(5), life.feel(Feeling(f)), life.mode(Life::Mode(f % 4));
        if (f == ASLEEP) life.dream(0);
        for (int i = 0; i < 60; i++) life.act(Feeling(f), 9), life.step(0.05f);
        late = early = life;
        late.time_ = late.face.time_ = LAP - 0.5f, early.time_ = early.face.time_ = -0.5f;
    }
    Life& l = over ? late : early;
    l.step(0.05f);
    return paint(l);
}

float clock(bool over) { return (over ? late : early).time_; }

}  // namespace boop

#else
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#define ONE(name) namespace name { \
    float sine(float); float cosine(float); float down(float); float up(float); \
    void born(unsigned); const uint16_t* live(int, bool); const uint16_t* lap(int, int, bool); float clock(bool); }
ONE(usual) ONE(quick)

struct Seen { int pictures = 0, other = 0, points = 0, most = 0, far = 0; };    // pictures, how many are not the same, their points, the most in one picture, and how far a color is off, of 255
static void compare(Seen& s, const uint16_t* a, const uint16_t* b)
{
    int n = 0;
    for (int i = 0; i < 320 * 240; i++) if (a[i] != b[i]) {
        n++;
        s.far = std::max({s.far, abs((a[i] >> 11) - (b[i] >> 11)) * 255 / 31, abs((a[i] >> 5 & 63) - (b[i] >> 5 & 63)) * 255 / 63, abs((a[i] & 31) - (b[i] & 31)) * 255 / 31});
    }
    s.pictures++, s.other += n > 0, s.points += n, s.most = std::max(s.most, n);
}
static void say(const char* what, const Seen& s) { printf("%s %d %d %d %d %d\n", what, s.pictures, s.other, s.points, s.most, s.far); }

int main()
{
    // 1. every angle that comes out of his clock: 52 minutes in small steps, times the numbers that stand in our files, forward and backward
    double exact = 0, other = 0;
    for (float f : {0.25f, 0.7f, 0.8f, 1.3f, 1.5f, 1.9f, 2.f, 3.4f, 4.f, 5.f, 6.f, 11.f, 34.f, 38.f})
        for (int i = 0; i <= 1256638; i++) for (float t : {i * 0.0025f, i * -0.0025f}) {
            const float a = t * f, s = quick::sine(a), c = quick::cosine(a);
            exact = std::max({exact, std::fabs(s - std::sin(double(a))), std::fabs(c - std::cos(double(a)))});
            other = std::max({other, std::fabs(double(s) - usual::sine(a)), std::fabs(double(c) - usual::cosine(a))});
        }
    printf("sine %.9f %.9f\n", exact, other);
    int wrong = 0;
    for (int i = -2000000; i <= 2000000; i++) for (float v : {i * 0.0131f, i * 0.125f, std::nextafterf(float(i), 1e9f), std::nextafterf(float(i), -1e9f)})
        wrong += quick::down(v) != usual::down(v) || quick::up(v) != usual::up(v);
    printf("floor %d\n", wrong);

    // 2. he lives through one lap of his clock and a bit, once with each kind
    Seen life, late[2];
    usual::born(7), quick::born(7);
    std::vector<uint16_t> keep(320 * 240);
    for (int n = 0; n < 64000; n++) {
        const bool look = n % 32 == 0;
        const uint16_t *a = usual::live(n, look), *b = quick::live(n, look);
        if (look) compare(life, a, b);
    }
    say("life", life);

    // 3. the moment in which his clock begins anew, with every feeling: is it as if nothing had happened?
    float before = 0, after = 0;
    for (int f = 0; f < 29; f++) for (int n = 0; n < 20; n++) for (int k = 0; k < 2; k++) {
        auto* lap = k ? quick::lap : usual::lap;
        memcpy(keep.data(), lap(f, n, true), keep.size() * 2);
        compare(late[k], keep.data(), lap(f, n, false));
        const float t = quick::clock(true);
        if (n == 0) before = t;
        if (n == 19) after = t;
    }
    say("lap-usual", late[0]), say("lap-quick", late[1]), printf("clock %.2f %.2f\n", before, after);
}
#endif
