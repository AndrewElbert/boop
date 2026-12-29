// dawn.cpp - see dawn.h
#include "dawn.h"

namespace boop {
namespace {

constexpr float W = 320, H = 240;
constexpr int BANDS = 24, BAND = 10;                                            // the sky is made of flat stripes, like cut paper
constexpr float SEA = 170;                                                      // where the water begins
constexpr Point MOON = {262, 46};
constexpr Ink SUN_INK = 0xFFC94D, GOLD = 0xFFDC7A, HILL = 0x101736;

Ink air(const Look& l, float day, float y)                                      // the color of the sky at this height
{
    struct Tone { Ink top, low; };                                              // above, and just over the water: night, first light, dawn, sunrise, day
    static constexpr Tone BRIGHT[] = {{0x0B1026, 0x1D2654}, {0x1C2052, 0x7E4683}, {0x5A4A92, 0xFF8F62}, {0xF6B4A8, 0xFFD18A}, {0xFFF0DD, 0xFFE3C2}};
    static constexpr Tone DIM[] = {{0x0B1026, 0x1D2654}, {0x14173C, 0x4C2E5E}, {0x201F4C, 0x8C4C50}, {0x161631, 0x58364C}, {0x0B0E16, 0x291B30}};           // in a dark bedroom the sun only comes a little way
    const Tone* t = l.light ? BRIGHT : DIM;
    const float u = hold(day, 0, 1) * 4, v = hold((y - 45) / (SEA - 45), 0, 1);
    const int i = u >= 4 ? 3 : int(u);
    return mix(mix(t[i].top, t[i + 1].top, u - i), mix(t[i].low, t[i + 1].low, u - i), v * v);
}

Ink water(const Look& l, float day, float deep) { return mix(air(l, day, SEA - deep * 1.6f), mix(0x0C1838, l.light ? 0x4FA6D8 : 0x0C1838, day * day), 0.5f - deep * 0.001f); }          // the sky once more, upside down, and with the color of water

float falls(float t, float y) { return ease(part(t, 0.05f + y * 0.0013f, 0.4f + y * 0.0013f)); }          // night comes from above
float light_at(float t, float y) { return t < 1 ? 1 - falls(t, y) : ease(part(t, 1.4f, 5.3f)); }

// A new color for the whole sky is a whole picture on the slow cable. So a third of it gets its color in every picture, and a third the next time.
struct Turns {
    int k;
    explicit Turns(float t) : k(int(t * 15 + 0.01f)) {}
    float then(int band) const { const int n = k - (k + band * 3 / BANDS) % 3; return n < 0 ? 0 : float(n) / 15; }
};

void moon(Scene& s, float x, float y, float r, int angle, Ink ink, Ink spot, Ink dark)          // as it really stood in that night
{
    constexpr int N = 11;
    const bool grows = angle < 180;                                             // then the right side shines
    const float side = grows ? 1.f : -1.f, k = cosf((grows ? angle : 360 - angle) * PI / 180);
    Point p[2 * N];
    for (int i = 0; i < N; i++) {
        const float a = -PI / 2 + PI * i / (N - 1);
        p[i] = {side * r * cosf(a), r * sinf(a)};
        p[2 * N - 1 - i] = {side * r * k * cosf(a), r * sinf(a)};
    }
    s.place(x, y, 1, -0.35f);
    s.oval(0, 0, 2 * r, 2 * r, dark);                                           // the part in the shadow: the light of the earth shines on it a little
    if (k > 0.96f) { s.skip(4); return; }                                       // a new moon
    const int lit = s.shape(p, 2 * N, 0.4f, ink);
    s.oval(-r * 0.3f, -r * 0.25f, r * 0.5f, r * 0.45f, spot, lit), s.oval(r * 0.32f, r * 0.2f, r * 0.62f, r * 0.55f, spot, lit), s.oval(-r * 0.2f, r * 0.5f, r * 0.35f, r * 0.3f, spot, lit);
}

float some(int i) { const float v = i * 0.618034f; return v - floorf(v); }      // 0 to 1, every star has its own

float star_size(int i, int stars) { return 9 + 5 * some(i + 3) + 4.f * float((stars - 1 - i) / SKY_STARS); }

void far_stars(Scene& s, const Look& l, float t, float off)                     // the ones that were always there. They come one after the other, and leave like that
{
    for (int i = 0; i < 16; i++) {
        const Point p = star_at(200 + i * 3);
        const float on = part(t, 0.3f + some(i) * 0.7f, 0.4f + some(i) * 0.7f), size = (2.2f + 1.2f * some(i + 7)) * (t < off + some(i * 5) * 0.9f ? on : 0);
        s.oval(p.x, p.y, size, size, mix(air(l, 0, p.y), WHITE, 0.45f));
    }
}

void sun(Scene& s, Life& life, float x, float y, float k, float melt, float turn)      // Boop is the sun. melt: on its way to the corner the gold becomes the color of the sky
{
    const Look& l = *life.face.look;
    const Ink gold = mix(SUN_INK, l.back, melt);
    s.place(x, y, k);
    for (int i = 0; i < 12; i++) {
        const float a = i * PI / 6 + turn, far = (i % 2 ? 73 : 81) - 22 * melt;
        const Point p[] = {{64 * cosf(a) * (1 - melt * 0.2f), 64 * sinf(a) * (1 - melt * 0.2f)}, {far * cosf(a), far * sinf(a)}};
        if (melt < 1) s.line(p, 2, 6.5f, gold); else s.skip(1);
    }
    s.oval(0, 0, 112, 112, gold);
    Look shines = l.light || melt < 0.5f ? DAY : l;
    shines.back = gold;                                                         // its eyelids are made of gold, too
    life.face.look = &shines, life.draw(s, x, y, 0.42f * k, true), life.face.look = &l;
}
}  // namespace

Point star_at(int n)                                                            // spread evenly, and never two in one place: the plastic numbers of Martin Roberts
{
    float x = 0.31f + (n % 997) * 0.7548777f, y = 0.62f + (n % 997) * 0.5698403f;
    x = 14 + 292 * (x - floorf(x)), y = 14 + 134 * (y - floorf(y));
    if ((x - MOON.x) * (x - MOON.x) + (y - MOON.y) * (y - MOON.y) < 27 * 27) y += 60;              // not on the moon
    return {x, y};
}

void day_sky(Scene& s, const Look& l)
{
    s.place(0, 0);
    for (int i = 0; i < BANDS; i++) s.box(160, i * BAND + 5.f, W, BAND, 0, air(l, 1, i * BAND + 5.f));
}

Ink dawn_glow(float t) { return t < 1.4f || t > RISEN + 3 ? 0 : mix(air(DAY, light_at(t, 160), 160), 0, part(t, RISEN, RISEN + 3)); }

void sunrise(Scene& s, Life& life, const Heaven& h, float t)
{
    const Look& l = *life.face.look;
    const Turns turns(t);
    s.place(0, 0);
    for (int i = 0; i < BANDS; i++) { const float y = i * BAND + 5.f; s.box(160, y, W, BAND, 0, air(l, light_at(turns.then(i), y), y)); }
    const float up = ease(part(t, 1.9f, 4.7f)), away = ease(part(t, 4.85f, RISEN)), day = light_at(turns.then(4), 45);
    // the moon stays until the sky is brighter than it
    const float in = spring(part(t, 0.5f, 1)), pale = hold(day * 1.5f, 0, 1);
    if (const Ink sky = air(l, day, 45); t < 4.4f) moon(s, MOON.x, MOON.y, 17 * in + 0.01f, h.moon, mix(0xF6EBC6, sky, pale), mix(0xDDCFA2, sky, pale), mix(sky, 0x8E9AC8, 0.22f * (1 - pale))); else s.skip(5);
    if (up > 0 && away < 1) sun(s, life, 160 - 127 * away, 252 - 148 * up - 82 * away, 1 - 0.5f * away, away, t * 0.3f);
    // the water, and the sun in it
    const float sea = floorf(SEA + 72 * ease(part(t, 4.3f, 5.5f)));
    s.place(0, 0);
    if (sea < H) {
        for (int j = 0; j < 7; j++) s.box(160, sea + j * BAND + 5, W, BAND, 0, water(l, light_at(turns.then(17 + j), SEA), j * BAND + 5.f));
        for (int j = 0; j < 5; j++) {
            const float w = (88 - j * 13) * hold(up * 1.6f - 0.25f - j * 0.06f, 0, 1) * (1 + 0.14f * sinf(t * 3.1f + j * 1.9f)) * (1 - away);
            s.box(160 + 3 * sinf(t * 2.2f + j * 1.3f), sea + 9 + j * 12, w > 3 ? w : 0, 4, 2, mix(SUN_INK, water(l, day, j * 12.f + 9), 0.25f + j * 0.08f));
        }
    }
    if (t < 4) {                                                                // last in the list: when they are gone, nothing else changes its number
        far_stars(s, l, t, 2.1f);
        const int n = h.stars < SKY_STARS ? h.stars : SKY_STARS;
        for (int i = 0; i < n; i++) {                                           // one after the other they come, and one after the other they go
            const Point p = star_at(i);
            const float from = 0.45f + 0.9f * i / n, till = 2.2f + 1.3f * some(i * 3 + 1);
            s.spark(p.x, p.y, star_size(i, h.stars) * spring(part(t, from, from + 0.35f)) * (1 - part(t, till, till + 0.25f)), 0.3f, 0, GOLD);
        }
    }
}

void starlight(Scene& s, const Look& l, const Heaven& h, float t, float gone)
{
    const Turns turns(t), back(gone);
    s.place(0, 0);
    for (int i = 0; i < BANDS; i++) {
        const float y = i * BAND + 5.f, dark = falls(turns.then(i), y) * (1 - (gone > 0 ? ease(part(back.then(i), 0.05f, 0.65f)) : 0));
        s.box(160, y, W, BAND, 0, air(l, 1 - dark, y));
    }
    const float hill = ease(part(t, 0.1f, 0.6f)) * (1 - ease(part(gone, 0, 0.4f)));
    s.oval(160, 346 - 62 * hill, 560, 130, HILL);
    const int stars = h.stars < 1 ? 1 : h.stars, n = stars < SKY_STARS ? stars : SKY_STARS;
    const Point to = star_at((stars - 1) % SKY_STARS), from = {101, 214};        // it starts where the button was
    const bool there = t >= LANDED;
    // Boop stands on the hill and looks after it
    const auto fly = [&](float v) { const float e = ease(v); return Point{from.x + (to.x - from.x) * e, from.y + (to.y - from.y) * e - 46 * hop(e)}; };
    const Point star = fly(part(t, 0.35f, LANDED));
    Actor a;
    const float joy = hop(part(t, LANDED, LANDED + 0.45f)) + 0.6f * hop(part(t, LANDED + 0.5f, LANDED + 0.85f)), wave = there ? 5 * sinf(t * 7) * (1 - part(t, LANDED + 1.6f, LANDED + 2.4f)) : 0, lift = ease(part(t, LANDED - 0.15f, LANDED + 0.1f)) * (1 - 0.75f * ease(part(t, LANDED + 1.8f, LANDED + 2.6f)));
    a.x = 46, a.y = 248 - 62 * hill - 16 * joy, a.size = 0.66f, a.look_x = hold((star.x - a.x) / 90, -1, 1), a.look_y = hold((star.y - a.y) / 60, -1, 1), a.light = 0xFFD257;
    a.eyes = there && t < LANDED + 1.9f ? HAPPY_EYES : OPEN_EYES, a.mouth = there ? 0.7f * (1 - part(t, LANDED + 1.2f, LANDED + 1.9f)) : 0;
    a.left = {-27 - 7 * lift, 44 - 40 * lift + wave}, a.right = {27 + 7 * lift, 44 - 40 * lift - wave};
    play({s, 0, 0, 1}, a);
    // all the stars
    s.place(0, 0);
    const float off = gone > 0 ? 1 - part(gone, 0, 0.3f) : 1;
    far_stars(s, l, gone > 0 ? 0 : t, 1e6f);
    const Ink sky = air(l, 0, 45);
    moon(s, MOON.x, MOON.y, 17 * spring(part(t, 0.5f, 1)) * off + 0.01f, h.moon, 0xF6EBC6, 0xDDCFA2, mix(sky, 0x8E9AC8, 0.22f));
    s.place(0, 0);
    for (int i = 0; i < n; i++) {
        if (i == (stars - 1) % SKY_STARS && stars <= SKY_STARS) { s.skip(1); continue; }           // that is the new one
        const Point p = star_at(i);
        const float on = 0.45f + 0.8f * i / n, shine = i % 7 == 2 && t > 2 ? 1 + 0.28f * sinf(floorf(t * 15) / 15 * 2.3f + i) : 1;           // some of them twinkle
        s.spark(p.x, p.y, star_size(i, stars) * spring(part(t, on, on + 0.35f)) * shine * off, 0.3f, 0, GOLD);
    }
    for (int j = 5; j > 0; j--) {                                               // its tail
        const float v = part(t, 0.35f, LANDED) - j * 0.045f;
        const Point p = fly(hold(v, 0, 1));
        const float w = v > 0 && !there ? 8 - j * 1.2f : 0;
        s.oval(p.x, p.y, w, w, mix(0xFFF3C4, 0xFF9A52, j * 0.18f));
    }
    const float grow = spring(part(t, 0.15f, 0.6f)), flash = hop(part(t, LANDED - 0.1f, LANDED + 0.5f)), big = there ? star_size((stars - 1) % SKY_STARS, stars) + 7 : 26;
    const float wide = part(t, LANDED, LANDED + 0.6f);
    s.fade(1 - wide), s.ring(star.x, star.y, 8 + 34 * wide, there && wide < 1 ? 3 : 0, 0, there && wide < 1 ? 1 : 0, 0xFFF3C4), s.fade(1);
    s.spark(star.x, star.y, (big + 20 * flash) * grow * off, 0.34f, there ? 0 : 5 * (1 - part(t, 0.35f, LANDED)), 0xFFE9A0);
}

}  // namespace boop
