// sleep.cpp - see sleep.h
#include "sleep.h"

#include "stage.h"

namespace boop {

const char* const Sleep::NAMES[DREAMS] = {"train", "sheep", "duck", "pizza", "space"};

namespace {
constexpr float LEAD = 1.7f, STORY = 13.5f, LOOK_AROUND = 2.1f;                 // seconds: until the cloud is open, one dream, one eye open
constexpr float PAUSE[] = {5, 9, 16, 30, 60, 120, 240};                         // seconds until the next dream; the last one stays
constexpr Ink BLANKET = 0x1D2850, HEM = 0x34437F, STITCH = 0x2B3870, CLOUD = 0x2E3B72;


// ---------------------------------------------------------------- the dreams: each one draws the moment t, in seconds
void train(const Stage& c, float t)                                             // three sheep take the train, and the fourth one is late
{
    const float in = ease(part(t, 0, 3.4f)), out = part(t, 8.3f, 12.4f), x = 8 - 160 * (1 - in) + 190 * out * out, land = hop(part(t, 7.0f, 7.4f));
    c.at(0, 0), c.line({{-90, 33}, {90, 33}}, 2.4f, 0x7F8CC4);
    c.at(x, 5 + land * 2 + (in < 1 || out > 0 ? 0.5f * sinf(t * 25) : 0));
    c.box(0, 1, 116, 37, 10, 0xE58A34), c.box(0, 13.5f, 116, 4, 0, 0xFFF0DD), c.oval(56, 9, 6, 8, 0xFFE9A8);
    for (int i = 0; i < 3; i++) {
        c.box(-37 + i * 32.f, -5, 26, 19, 5, 0xFFE3A3);
        sheep_head(c, -37 + i * 32.f, -3, in < 1 ? 1.2f : t < 7 ? -1.4f : 1.2f);
    }
    c.shape({{18, -15}, {20, -19}, {34, -19}, {39, -14}}, 1.5f, 0x2F4FA8);      // the driver has a cap
    for (int i = 0; i < 4; i++) {
        const float wx = -42 + i * 28.f, a = x / 5.5f + i;
        c.oval(wx, 21, 12, 12, DARK), c.oval(wx + 2.6f * cosf(a), 21 + 2.6f * sinf(a), 3.4f, 3.4f, 0xB9C3DC);
    }
    const float run = part(t, 4.0f, 6.2f), up = part(t, 6.2f, 7.1f), sx = up < 1 ? -110 + 60 * run + 28 * up : x - 30;
    sheep(c, sx, up < 1 ? 21 - 44 * up - 16 * hop(up) : -23 + land * 2, 0.85f, up < 1 ? -0.5f * hop(up) : -0.3f * out, run < 1 ? t * 16 : 0, false);
}

void counting(const Stage& c, float t)                                          // one, two, ... the third sheep falls asleep before it jumps
{
    static constexpr Point ONE[] = {{-3, -6}, {1.5f, -10}, {1.5f, 10}}, TWO[] = {{-6, -6}, {-2, -10}, {3, -9.5f}, {6, -5}, {4, 0}, {-6, 10}, {7, 10}},
                           THREE[] = {{-6, -8}, {0, -10.5f}, {5, -7}, {4, -2}, {-1, 0}, {5, 2}, {5.5f, 7}, {0, 10.5f}, {-6, 8}};
    c.at(0, 0), c.oval(0, 66, 250, 84, 0x3D7A66);
    const float tip = part(t, 10.2f, 10.9f), n = t < 2.3f ? 0 : t < 5.4f ? 1 : t < 8.4f ? 2 : 3, pop = n ? hop(part(t, n * 3.05f - 0.75f, n * 3.05f - 0.35f)) : 0;
    c.at(48 - 8 * tip, -19 + 34 * tip * tip, 1 + 0.35f * pop, tip * tip * 1.45f);
    if (n == 1) c.s.line(ONE, 3, 4.6f, 0xFFD76E, c.in); else if (n == 2) c.s.line(TWO, 7, 4.6f, 0xFFD76E, c.in); else if (n == 3) c.s.line(THREE, 9, 4.6f, 0xFFD76E, c.in); else c.s.skip(1);
    for (int i = 0; i < 2; i++) {
        const float u = t - i * 3.05f, x = -108 + 33 * u, p = part(x, -26, 38);
        sheep(c, x, 14 - 27 * hop(p), 1, p > 0 && p < 1 ? -0.4f * cosf(PI * p) : 0, u * 13, false);
    }
    const float x3 = hold(-108 + 33 * (t - 6.1f), -108, -34), sit = part(t, 9.6f, 10.0f);
    sheep(c, x3, 14 + 6 * sit, 1, 0, x3 < -34 ? t * 13 : 0, sit > 0);
    c.at(0, 0);
    c.line({{-2, 6}, {-2, 28}}, 4, 0xC79A6B), c.line({{16, 6}, {16, 28}}, 4, 0xC79A6B), c.line({{-9, 12}, {23, 12}}, 3.2f, 0xDDB384), c.line({{-9, 20}, {23, 20}}, 3.2f, 0xDDB384);
    for (int i = 0; i < 2; i++) {                                               // z z
        const float u = t - 10.6f - i * 0.8f, v = fmodf(u, 1.6f), k = 2.6f + v * 1.6f, zx = -14 + v * 8, zy = -4 - v * 13;
        if (u > 0) c.s.fade(hold((1.6f - v) * 2, 0, 1)), c.line({{zx - k, zy - k}, {zx + k, zy - k}, {zx - k, zy + k}, {zx + k, zy + k}}, 1.9f, WHITE), c.s.fade(1);
        else c.s.skip(1);
    }
}

float sea(float x, float t) { return 6 * sinf(x * 0.05f + t * 2.1f) + 2.4f * sinf(x * 0.12f - t * 1.5f); }

void duck(const Stage& c, float t)                                              // a rubber duck with sunglasses surfs, and it can do a loop
{
    c.at(0, 0), c.oval(50, -17, 22, 22, 0xFFC56B);
    constexpr int N = 20;
    Point p[N + 2];
    for (int far = 1; far >= 0; far--) {
        for (int i = 0; i < N; i++) {
            const float x = -86 + i * 9.f;
            p[i] = {x, far ? 12 + 0.7f * sea(x + 50, t * 0.8f) : 21 + sea(x, t)};
        }
        p[N] = {86, 60}, p[N + 1] = {-86, 60};
        c.s.shape(p, N + 2, 0.5f, far ? 0x3E63B4 : 0x5A8BE3, c.in);
    }
    const float jump = t > 8 ? part(t, 9.4f, 10.9f) : part(t, 4.3f, 5.8f), x = -4 + 20 * sinf(t * 0.7f), y = 21 + sea(x, t) - 12, lean = (sea(x + 8, t) - sea(x - 8, t)) / 16;
    c.at(x, y - 27 * hop(jump), 1, lean * 0.9f - 2 * PI * ease(jump));
    c.line({{-26, 12}, {22, 12}, {30, 8}}, 4.8f, 0xFF6F91);
    c.shape({{-15, 2}, {-24, -7}, {-9, -5}}, 2, 0xFFD23F), c.oval(-2, 3, 35, 19, 0xFFD23F), c.oval(-5, 3, 16, 9, 0xF0AE1E), c.oval(11, -11, 21, 20, 0xFFD23F), c.oval(24, -7, 12, 6.5f, 0xFF8A3C);
    c.line({{2, -14}, {21, -14}}, 2.2f, DARK), c.box(15.5f, -12, 14, 7.5f, 3, DARK), c.line({{12, -13.5f}, {15, -10}}, 1.3f, SHINE);
    const float since = t > 10.8f ? t - 10.8f : t - 5.7f;                       // the splash when it is back in the water
    c.at(x, 18);
    for (int i = 0; i < 4; i++) {
        const float v = i - 1.5f;
        if (since > 0 && since < 0.8f) c.oval(v * 13 + v * 26 * since, -34 * since * (1.1f - fabsf(v) * 0.2f) + 62 * since * since, 6 - since * 5, 7 - since * 5, 0xBFE0FF); else c.s.skip(1);
    }
}

void pizza(const Stage& c, float t)                                             // a pizza with wings. It is always a little faster, but it is kind
{
    c.at(0, 0), c.line({{-90, 34}, {90, 34}}, 2.4f, 0x7F8CC4);
    const float in = 1 - ease(part(t, 0, 2.2f)), drop = part(t, 8.8f, 9.8f), done = t > 9.8f, snap = hop(t > 5 ? part(t, 6.1f, 6.9f) : part(t, 3.3f, 4.1f));
    for (int i = 0; i < 3; i++) {                                               // how fast they are
        const float x = 95 - fmodf(t * 85 + i * 66, 190), y = -22 + i * 17.f;
        if (done) c.s.skip(1); else c.line({{x, y}, {x + 13, y}}, 2, 0x5C6BA8);
    }
    const float bx = -34 - 110 * in + 14 * snap, by = 8 - 15 * snap, away = part(t, 9.9f, 12.2f);
    const float px = 24 - 110 * in + 5 * sinf(t * 1.7f) + 110 * away * away, py = -8 + 4 * sinf(t * 2.6f) - 12 * snap - 34 * away, flap = sinf(t * 17);
    const float eats = done ? 0.35f + 0.35f * sinf(t * 11) : drop > 0 ? 1 : snap > 0 ? 1 - hop(snap) * 0.4f : 0.25f;
    small_boop(c, bx, done ? 8 : by - 1.6f * fabsf(sinf(t * 9)), 1.05f, -0.25f * snap, done ? 0 : t * 18, t > 12 ? 0 : eats, done);
    c.at(px, py, 1, 0.12f * sinf(t * 2.6f));
    for (int i = -1; i <= 1; i += 2) c.shape({{i * 12.f, -8}, {i * 31.f, -13 - 9 * flap}, {i * 28.f, -4 - 6 * flap}, {i * 21.f, 0 - 3 * flap}}, 2, WOOL);
    c.shape({{-16, -9}, {16, -9}, {0, 21}}, 3, 0xFFCF5C), c.line({{-17, -11}, {0, -13}, {17, -11}}, 7.5f, 0xC9853F);
    c.oval(-6, -2, 8, 8, 0xD9483B), c.oval(3, 9, 7, 7, 0xD9483B);
    if (drop <= 0) c.oval(7, -3, 7.5f, 7.5f, 0xD9483B), c.s.skip(1);
    else {                                                                      // one slice of salami falls right into Boop's mouth
        c.s.skip(1), c.at(px + (bx - px) * drop + 7 * (1 - drop), py - 3 + (13 - py + 3) * drop - 16 * hop(drop), 1);
        if (drop < 1) c.oval(0, 0, 7.5f, 7.5f, 0xD9483B); else c.s.skip(1);
    }
    const float love = part(t, 10.2f, 12.8f);
    c.at(bx + 14, -8 - 20 * love);
    if (love > 0 && love < 1) c.s.fade(hold((1 - love) * 3, 0, 1)), c.s.heart(3 * sinf(t * 4), 0, 13 * hold(love * 5, 0, 1), 0, 0xFF6F91, c.in), c.s.fade(1); else c.s.skip(1);
}

void space(const Stage& c, float t)                                             // Boop floats around the moon and greets a sheep in a flying saucer
{
    c.at(0, 0);
    static constexpr float STARS[][3] = {{-62, -6, 7}, {-46, 24, 9}, {-14, -26, 8}, {18, -16, 6}, {2, 28, 6}};
    for (int i = 0; i < 5; i++) c.s.spark(STARS[i][0], STARS[i][1], STARS[i][2] * (1 + 0.25f * sinf(t * 2 + i * 2)), 0.22f, 0, 0xFFE7A6);
    c.oval(46, 17, 44, 44, 0xE9E3C6), c.oval(37, 10, 10, 9, 0xCFC7A2), c.oval(53, 21, 13, 11, 0xCFC7A2), c.oval(42, 29, 8, 7, 0xCFC7A2);
    const float a = t * 0.52f - 0.4f, x = -26 + 22 * sinf(a), y = 4 + 9 * cosf(a * 1.3f), turn = -0.5f + 0.9f * sinf(a * 0.8f);
    const float greet = part(t, 5.2f, 6.0f) - part(t, 9.6f, 10.4f);
    c.at(x, y, 0.9f, turn);
    c.box(-9, 19, 10, 13, 3.5f, 0x7F8CC4);                                      // the backpack; one arm hangs down, the other one waves
    c.line({{-4, 17}, {-17, 19 + 2 * sinf(t * 3)}}, 4.4f, 0xD5DCEE), c.line({{4, 17}, {17, 19 - 6 * greet}, {20 + greet * 6 * sinf(t * 10), 19 - 22 * greet}}, 4.4f, 0xD5DCEE);
    c.line({{-4, 24}, {-7 + 2 * sinf(t * 2), 33}}, 4.8f, 0xB9C3DC), c.line({{4, 24}, {8 - 2 * sinf(t * 2), 33}}, 4.8f, 0xB9C3DC);
    c.box(0, 20, 16, 14, 5, 0xD5DCEE);
    c.oval(0, 0, 41, 38, 0x47589C);                                             // the helmet
    c.box(0, 0, 30, 23, 8, WHITE), c.box(0, 0.5f, 25, 17, 5.5f, DAY.back), c.oval(-5, -1.5f, 4.6f, 6, DAY.line), c.oval(6, -1.5f, 4.6f, 6, DAY.line);
    if (greet > 0.1f) c.oval(0.5f, 4.6f, 5.5f, 1.5f + 4 * greet, 0xC03A5C); else c.line({{-2, 4}, {0.5f, 5}, {3, 4}}, 1.6f, DAY.line);
    c.s.fade(0.9f), c.s.ring(0, 0, 19.8f, 1.8f, 0, 1, SHINE), c.s.fade(1);
    const float ux = 104 - 23 * (t - 3.6f), uy = -22 + 3 * sinf(t * 3);
    c.at(ux, uy, 0.85f, 0.1f * sinf(t * 3));
    if (ux > 100) c.s.skip(13);
    else {
        sheep_head(c, 0, -4, -1.6f);
        c.s.fade(0.35f), c.oval(0, -3, 31, 29, SHINE), c.s.fade(1);
        c.oval(0, 8, 56, 15, 0xB48CFF), c.oval(0, 5.5f, 36, 6, 0xD5C0FF);
        for (int i = 0; i < 4; i++) c.oval(-18 + i * 12.f, 10, 4.6f, 4.6f, (int(t * 4) + i) % 4 ? 0x7C5CD6 : 0xFFE58A);
    }
}
}  // namespace

// ---------------------------------------------------------------- when
void Sleep::dream(Dream d)
{
    act_ = DREAMS_NOW, now_ = d, t_ = 0, had_ |= uint8_t(1 << d);
    if (count_ < 200) count_++;
    news_ = NAMES[d];
}

void Sleep::step(float dt, bool asleep, float air, float luck)
{
    air_ = air;
    cover_ = toward(cover_, asleep ? 1 : 0, dt * (asleep ? 0.9f : 2.5f));
    if (!asleep) act_ = REST, t_ = 0, count_ = 0;
    t_ += dt;
    const int last = int(sizeof PAUSE / sizeof PAUSE[0]) - 1;
    if (act_ == REST && asleep && t_ > PAUSE[count_ < last ? count_ : last]) {
        if (had_ == (1 << DREAMS) - 1) had_ = uint8_t(1 << now_);               // all were there once: again from the start, but not the same one twice
        int n = int(luck * float(DREAMS)) % DREAMS;
        while (had_ >> n & 1) n = (n + 1) % DREAMS;
        dream(Dream(n));
    } else if (act_ == DREAMS_NOW && t_ > LEAD + STORY) act_ = BURST, t_ = 0;
    else if (act_ == BURST && t_ > LOOK_AROUND) act_ = REST, t_ = 0;
    aside_ = toward(aside_, act_ == REST ? 0 : 1, dt * (asleep ? 0.8f : 2.5f));
    cloud_ = act_ == DREAMS_NOW ? part(t_, LEAD - 0.55f, LEAD) : 0;
    // the bubble: a small one while it rests, a big one while it dreams
    const float grown = act_ == DREAMS_NOW ? part(t_, 0, LEAD + STORY) : 0;
    size_ = !asleep || act_ == BURST || cover_ < 1 ? 0 : act_ == REST ? hold(t_ - 1, 0, 1) * (2.6f + 1.9f * air) : 4.5f + 13.5f * powf(grown, 0.75f) + (1 + 1.6f * grown) * air;
    size_ = floorf(size_ * 2 + 0.5f) * 0.5f;
}

float Sleep::aside() const { return ease(aside_); }
float Sleep::below() const { return 62 * (1 - ease(cover_)); }

// ---------------------------------------------------------------- drawing. These shapes are the last ones in the list, so it does not matter for the others when they are gone
void Sleep::draw(Scene& s, const Look& l, float x, float y, float scale) const
{
    if (cover_ <= 0) return;
    // the blanket. Only its upper part goes up and down with the breath, so the rest needs no repainting; the clock stands on it
    const float down = below();
    s.place(0, down, 1), s.box(160, 236, 340, 60, 0, BLANKET);
    static constexpr float STARS[][3] = {{24, 218, 15}, {62, 231, 10}, {92, 213, 9}, {222, 214, 9}, {240, 234, 8}, {312, 232, 11}};
    for (const auto& q : STARS) s.spark(q[0], q[1], q[2], 0.26f, 0.2f, STITCH);
    static constexpr Point TOP[] = {{-14, 196}, {34, 189}, {96, 192}, {160, 188}, {224, 192}, {286, 189}, {334, 196}, {334, 209}, {-14, 209}};
    s.place(0, down - floorf(air_ * 2 + 0.5f) * 0.5f, 1), s.shape(TOP, 9, 0.5f, BLANKET), s.line(TOP, 7, 9, HEM);

    // the bubble at its mouth, and the moment when it bursts
    s.place(x, y, scale);
    const float r = size_ / scale, bx = 12 + r * 0.75f, by = MOUTH_Y - 4 - r * 0.45f;
    if (r > 0.8f) {
        s.fade(0.16f), s.oval(bx, by, r * 2, r * 2, SHINE), s.fade(0.85f);
        s.ring(bx, by, r, 1.9f, 0, 1, SHINE), s.ring(bx, by, r * 0.66f, 2.2f, -0.2f, -0.06f, WHITE), s.fade(1);
    } else s.skip(3);
    if (act_ == BURST && t_ < 0.3f) {
        const float was = 18.5f / scale, cx = 12 + was * 0.75f, cy = MOUTH_Y - 4 - was * 0.45f, a = was * (0.8f + t_ * 1.6f), b = a + 8 * (1 - t_ * 2.4f);
        s.fade(1 - t_ * 2.6f);
        for (int i = 0; i < 7; i++) {
            const float w = i * 2 * PI / 7 + 0.3f;
            const Point q[] = {{cx + a * cosf(w), cy + a * sinf(w)}, {cx + b * cosf(w), cy + b * sinf(w)}};
            s.line(q, 2, 2.6f, SHINE);
        }
        s.fade(1);
    } else s.skip(7);
    if (act_ != DREAMS_NOW) return;

    const float k = 0.94f * ease(cloud_) * (1 + 0.12f * sinf(cloud_ * PI)), cx = 236, cy = 51;       // the cloud opens a bit too far, and back
    s.place(cx, cy, k);
    const Stage c = {s, cx, cy, k, cloud_ > 0 ? s.box(0, -6, 156, 88, 44, l.back) : (s.skip(1), -1)};         // nobody sees this one: it cuts off the dream where the cloud ends

    // three small bubbles lead to the cloud
    s.place(0, 0, 1);
    static constexpr float WAY[][3] = {{181, 113, 5}, {189, 104, 8}, {201, 97, 11}};
    for (int i = 0; i < 3; i++) {
        const float b = WAY[i][2] * ease(part(t_, 0.75f + i * 0.17f, 1.0f + i * 0.17f));
        s.oval(WAY[i][0], WAY[i][1], b, b, CLOUD);
    }
    if (cloud_ <= 0) return;
    s.place(cx, cy, k);
    static constexpr float PUFFS[][4] = {{-42, -34, 54, 28}, {4, -38, 64, 30}, {46, -32, 48, 28}, {-44, 33, 52, 26}, {2, 37, 62, 24}, {44, 34, 52, 26}, {-72, -3, 28, 46}, {72, 2, 28, 48}};
    s.box(0, 0, 152, 76, 36, CLOUD);
    for (const auto& q : PUFFS) s.oval(q[0], q[1], q[2], q[3], CLOUD);
    const float t = floorf(hold(t_ - LEAD, 0, STORY) * 12) / 12;                // twelve pictures a second, like an old cartoon: that looks right, and Boop's cable has little to do
    switch (now_) {
        case TRAIN: train(c, t); break;
        case SHEEP: counting(c, t); break;
        case DUCK: duck(c, t); break;
        case PIZZA: pizza(c, t); break;
        default: space(c, t); break;
    }
    s.place(cx, cy, k);                                                         // the ends of the cloud are in front, so things come out of it and go into it
    for (int i = 6; i < 8; i++) s.oval(PUFFS[i][0] * 1.03f, PUFFS[i][1], PUFFS[i][2] * 0.6f, PUFFS[i][3], CLOUD);
}

}  // namespace boop
