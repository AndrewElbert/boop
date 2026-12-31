// dance.cpp - see dance.h. The steps themselves are in steps.h
#include "dance.h"

#include <cstring>

#include "steps.h"

namespace boop {
namespace {

// ---------------------------------------------------------------- from one pose to the next
struct Bass {                                                                   // what hits in the song: one bit for every half count, eight counts in a round. After eight rounds it begins again
    uint16_t round[8];
    float rings;                                                                // so many counts later nothing of it is left
};
constexpr uint16_t hits(std::initializer_list<float> counts) { unsigned all = 0; for (const float c : counts) all |= 1u << int((c - 1) * 2); return uint16_t(all); }
constexpr Bass always(std::initializer_list<float> counts) { const uint16_t r = hits(counts); return {{r, r, r, r, r, r, r, r}, 1}; }
struct Steps {
    const char* credit;
    float beat;                                                                 // seconds from one count to the next
    const Key* keys; int n;
    const Part* parts; int m;
    float ends;                                                                 // the last pose is held until this count
    float knees;                                                                // so deep he goes into his knees with every beat
    float swing;                                                                // so much he swings from side to side before the first pose
    Bass bass;
    Ink glove, cap;                                                             // cap: 0 is none
};
template <int N, int M> constexpr Steps steps(const char* credit, float bpm, const Key (&k)[N], const Part (&p)[M], float ends, float knees, float swing, Bass bass, Ink glove, Ink cap)
{
    return {credit, 60 / bpm, k, N, p, M, ends, knees, swing, bass, glove, cap};
}
constexpr Steps STEPS[DANCES - 1] = {
    steps("Renegade   dc: Jalaiah Harmon", 149, RENEGADE_KEYS, RENEGADE_PARTS, 40, 1.6f, 1, always({1, 6}), 0xFF5C8A, 0),                    // the bass also hits on 4 and 5, but softer, and that many flashes are not good for everybody
    steps("Corvette Corvette   dc: @yvnggprince", 141, CORVETTE_KEYS, CORVETTE_PARTS, 38, 2, 0.15f, always({1, 2.5f, 4, 5, 6.5f, 8}), 0xFFC233, 0xE23B3B),
    steps("Crank That   dc: Soulja Boy", 140, CRANK_KEYS.k, CRANK_PARTS, 68.5f, 2, 0,
        {{hits({3, 5}), hits({1.5f, 3, 6, 8}), hits({1.5f, 3, 6, 8}), hits({3, 6, 8}), hits({1.5f, 3, 5}), hits({1, 5}), hits({1, 3, 5}), hits({1, 5})}, 1.6f}, 0xF2503F, 0),       // the bass goes away in the second half. Then it is the finger snap on 1 and 5 that one hears
};
const Steps& of(Dance d) { return STEPS[d > NO_DANCE && d < DANCES ? d - 1 : 0]; }
float count_at(const Steps& s, float t) { return 1 + t / s.beat; }              // the first count is 1

struct Pose {
    Hand a, b;
    Stand stand;
    Feet feet;
    float yaw = 0, pitch = 0, mouth = 0, lift_a = 0, lift_b = 0, air = 0;       // air: all of him is so high above the floor
    Eyes eyes = OPEN_EYES;
    int extra = PLAIN;
};

float mixed(float a, float b, float u) { return a + (b - a) * u; }
float snap(float u) { u *= sqrtf(u), u -= 1; return 1 + 2.3f * u * u * u + 1.3f * u * u; }             // very quick, a bit too far, and back: three or four pictures in all
void blend(Hand& h, const Hand& to, float u, float raw)
{
    h.x = mixed(h.x, to.x, u), h.y = mixed(h.y, to.y, u), h.bend = mixed(h.bend, to.bend, hold(u, 0, 1)), h.turn = mixed(h.turn, to.turn, u), h.near = mixed(h.near, to.near, u);
    if (raw > 0.4f) h.glove = to.glove, h.behind = to.behind;
}

int come(const Steps& s, float count)                                           // the last pose whose count has come. Half of the list, half of that ...: a pose that he does not need costs a look into the slow flash
{
    int i = 0;
    for (int far = s.n; far - i > 1;) { const int m = (i + far) / 2; (s.keys[m].at <= count ? i : far) = m; }
    return i;
}
float begins(const Key& k) { return k.at - k.takes * (k.way == HIT ? 0.6f : 1); }                            // a hit is there on its count, and what comes after it is only the swing back

Pose pose_at(const Steps& s, float count)
{
    const Key* const k = s.keys;
    int i = come(s, count) - 3;
    if (i < 0) i = 0;
    while (i + 1 < s.n && count >= begins(k[i + 1]) + k[i + 1].takes) i++;      // the last pose that he has reached
    Pose p{k[i].a, k[i].b, k[i].stand, k[i].feet, k[i].yaw, k[i].pitch, k[i].mouth, 0, 0, 0, k[i].eyes, k[i].extra};
    if (k[i].shakes) {                                                          // it ends with the way to the next pose
        const float on = ease((count - k[i].at) * 5) * (i + 1 < s.n ? 1 - ease((count - begins(k[i + 1])) * 5) : 1), w = (count - k[i].at) * k[i].shakes * 2 * PI;
        p.b.x += on * k[i].shake_x * cosf(w), p.b.y += on * k[i].shake_y * sinf(w);
        if (!(k[i].extra & DICE)) p.a.x -= on * k[i].shake_x * cosf(w), p.a.y -= on * k[i].shake_y * sinf(w);             // both hands: he rubs them
    }
    for (i++; i < s.n && count > begins(k[i]); i++) {
        const Key& to = k[i];
        const float raw = hold((count - begins(to)) / to.takes, 0, 1), u = to.feet.jump > 0 ? raw : to.way == HIT ? snap(raw) : ease(raw), v = hold(u, 0, 1);                       // in the air nobody gets faster or slower
        blend(p.a, to.a, u, raw), blend(p.b, to.b, u, raw);
        Stand& o = p.stand;
        o.x = mixed(o.x, to.stand.x, u), o.down = mixed(o.down, to.stand.down, u), o.lean = mixed(o.lean, to.stand.lean, u), o.tilt = mixed(o.tilt, to.stand.tilt, u), o.turn = mixed(o.turn, to.stand.turn, v), o.bow = mixed(o.bow, to.stand.bow, u);
        const float step_a = to.feet.a - p.feet.a, step_b = to.feet.b - p.feet.b;
        if (fabsf(step_a) > 1) p.lift_a = fmaxf(p.lift_a, 5 * hop(raw));         // the step before may not be over yet: that foot stays up
        if (fabsf(step_b) > 1) p.lift_b = fmaxf(p.lift_b, 5 * hop(raw));
        p.feet.a += step_a * ease(raw), p.feet.b += step_b * ease(raw), p.feet.up = mixed(p.feet.up, to.feet.up, ease(raw)), p.feet.up_a = mixed(p.feet.up_a, to.feet.up_a, ease(raw)), p.feet.front = to.feet.front;
        if (to.feet.jump > 0) p.air = to.feet.jump * hop(raw), p.lift_a = p.lift_b = p.air * 0.3f;                     // in the air his knees come up a little
        p.yaw = mixed(p.yaw, to.yaw, v), p.pitch = mixed(p.pitch, to.pitch, v), p.mouth = mixed(p.mouth, to.mouth, v);
        if (raw > 0.3f) p.eyes = to.eyes, p.extra = to.extra;
    }
    return p;
}

const Part& part_at(const Steps& s, float count) { int i = 0; while (i + 1 < s.m && s.parts[i + 1].at <= count) i++; return s.parts[i]; }
float beats(const Steps& s, float count)                                        // so much the beat moves him right now. Where a new part of the song begins it changes softly
{
    const Part* now = &part_at(s, count);
    return now == s.parts ? now->bounce : mixed(now[-1].bounce, now->bounce, ease((count - now->at) * 4));
}
float bounce(float count) { return 1 - fabsf(sinf((count - 0.2f) * PI)); }      // he drops onto every beat, and is lowest just after it. Between two he is tall
float thump(const Steps& s, float count)                                        // 1 when the bass hits, and then less and less until it has rung out. While a call climbs in the song it grows
{
    const Part& now = part_at(s, count);
    const float half = (count - 1) * 2, up = count < now.at + now.climbs ? (count - now.at) / now.climbs : 0;
    float hit = 0;
    for (int i = int(floorf(half)), n = 0; n < 4 && hit == 0; n++, i--) if (s.bass.round[i >> 4 & 7] >> (i & 15) & 1) hit = hold(1 - (half - i) / 2 / s.bass.rings, 0, 1);
    return fmaxf(now.bounce * hit, up * up * 0.8f);
}
float waiting(const Steps& s, float count) { const float from = begins(s.keys[1]); return 1 - ease(part(count, from - 1, from)); }       // 1 as long as the first pose has not begun
float swing(const Steps& s, float count) { return s.swing * waiting(s, count) * sinf(count * PI / 2); }                                              // and until then he goes from one foot to the other

Pose moment(const Steps& s, float count)
{
    Pose p = pose_at(s, count);
    const float w = swing(s, count);
    p.stand.x += 7 * w, p.stand.lean -= 5 * w, p.stand.tilt -= 4 * w, p.a.x += 7 * w, p.b.x += 7 * w, p.a.y -= 5 * w, p.b.y += 5 * w, p.yaw += 8 * w;
    p.stand.down += s.knees * beats(s, count) * bounce(count);
    return p;
}

const Key* latest(const Steps& s, float count, int extra, float lasts)          // the last pose with something extra, as long as one can see it
{
    for (int i = come(s, count); i >= 0 && count >= s.keys[i].at && count - s.keys[i].at < lasts; i--) if (s.keys[i].extra & extra) return &s.keys[i];
    return nullptr;
}

// ---------------------------------------------------------------- the dancer
constexpr Ink BODY = 0xE4EAF9, EDGE = 0x5F6B99, LEG = 0xAFBADB, FRAME = 0x1B2036, INK = 0x232845, SPARK = 0xFFE27A, CLOTH = 0xE8364A;
constexpr float ARM = 19, LEGS = 13.2f, FLOOR = 30, NECK = -27, SHOULDER_X = 15.5f, SHOULDER_Y = -21;

Point joint(Point from, Point to, float bone, float bend)                       // the elbow or the knee between two ends, for two bones of the same length. bend: how much of it, and to which side
{
    const float dx = to.x - from.x, dy = to.y - from.y, d2 = dx * dx + dy * dy, d = sqrtf(d2) + 0.001f, h2 = bone * bone - d2 / 4, h = h2 > 0 ? sqrtf(h2) * bend : 0;
    return {(from.x + to.x) / 2 - dy / d * h, (from.y + to.y) / 2 + dx / d * h};
}

void arm(const Stage& c, const Hand& h, float side, float turn, Ink glove)      // 5 shapes. side: -1 the one on the left of the screen
{
    const Point s = {side * SHOULDER_X * (1 - 0.45f * fabsf(turn)), SHOULDER_Y}, w = {h.x, h.y + SHOULDER_Y};
    const float dx = w.x - s.x, dy = w.y - s.y, d = sqrtf(dx * dx + dy * dy) + 0.001f;
    const float out = hold(2.5f * (0.82f * side * dy - 0.57f * dx) / d, -1, 1);                                      // an elbow goes outside and down. From a hanging arm to a raised one it changes its side, and on the way it points at us
    const Point e = joint(s, w, d * 0.53f > ARM ? d * 0.53f : ARM, -out * h.bend);                                    // an arm that is too short gets longer. He is made of rubber
    c.line({s, e, w}, 10, EDGE), c.line({s, e, w}, 6.8f, BODY);
    const float far = h.glove == PAW ? PI / 2 : atan2f(w.y - e.y, w.x - e.x) + h.turn * PI / 180, cs = cosf(far) * h.near, sn = sinf(far) * h.near, k = h.near;
    const auto at = [&](float x, float y) { return Point{w.x + cs * x - sn * y, w.y + sn * x + cs * y}; };           // x: along the arm. y: to its side
    const Point palm = at(3.5f, 0);
    const float big = (h.glove == FIST ? 13 : 11.5f) * k, thumb = side * (w.x * side < s.x * side ? 1 : -1);         // it is on the side of his head
    c.oval(palm.x, palm.y, big, big, glove);
    switch (h.glove) {
        case FIST: c.line({at(1, 4.5f * thumb), at(6, 5.5f * thumb)}, 4 * k, glove), c.line({at(7, -2.5f), at(7, 2.5f)}, 1.2f * k, mix(glove, DARK, 0.35f)); break;
        case OPEN: c.line({at(5, 0), at(12, -6), at(5, 0), at(14, 0), at(5, 0), at(12, 6)}, 4 * k, glove), c.line({at(2, 0), at(5, 9 * thumb)}, 4 * k, glove); break;
        case FLAT: c.line({at(3, 0), at(12, 0)}, 7.5f * k, glove), c.line({at(2, 0), at(6, 7 * thumb)}, 3.6f * k, glove); break;
        case PEACE: c.line({at(16, -5.5f), at(5, 0), at(16, 5.5f)}, 4, glove), c.line({at(2, 4), at(6, 3 * thumb)}, 3.6f, glove); break;
        case BEAK: c.line({at(3, -3), at(12, 0), at(3, 3)}, 6, glove), c.line({at(6, 0), at(13, 0)}, 1.2f, mix(glove, DARK, 0.45f)); break;
        case PAW: c.line({at(3, -2.5f), at(10, -3)}, 5, glove), c.line({at(3, 2.5f), at(10, 3)}, 5, glove); break;
    }
}

void eye(const Stage& c, Eyes kind, float face, float x, float y, float wide, float lx, float ly)        // 4 shapes. face: where its middle is
{
    if (kind == SHADES) {                                                       // glasses with his name on them: BO on one side, OP on the other
        const float b = x < face ? 1 : -1, l = x - b * 3.6f * wide, k = wide;
        c.box(x, y - 0.5f, 22.5f * k, 16.5f, 6, WHITE), c.box(x, y - 0.5f, 18.5f * k, 12.5f, 4, 0x2B3150), c.s.ring(x + b * 3.8f * k, y - 0.4f, 2.7f * k, 1.7f, 0, 1, WHITE);
        if (b > 0) c.line({{l - 2.4f * k, y + 3}, {l - 2.4f * k, y - 4}, {l + 1.9f * k, y - 2.6f}, {l - 2 * k, y - 0.7f}, {l + 2.4f * k, y + 1.3f}, {l - 2.4f * k, y + 3}}, 1.6f, WHITE);
        else c.line({{l - 1.8f * k, y + 3}, {l - 1.8f * k, y - 4}, {l + 2.4f * k, y - 2.3f}, {l - 1.6f * k, y - 0.3f}}, 1.6f, WHITE);
        return;
    }
    switch (kind) {
        case HAPPY_EYES: c.line({{x - 5.5f * wide, y + 2.6f}, {x, y - 3}, {x + 5.5f * wide, y + 2.6f}}, 3.6f, INK), c.s.skip(3); break;
        case SHUT_EYES: c.line({{x - 5.8f * wide, y - 1}, {x, y + 2.6f}, {x + 5.8f * wide, y - 1}}, 3.2f, INK), c.s.skip(3); break;
        case SUNGLASSES: c.box(x, y - 0.5f, 20 * wide, 13, 5, DARK), c.line({{x - 4, y - 3}, {x - 1, y + 2}}, 2.2f, 0x5C6BA8), c.s.skip(2); break;
        default: c.oval(x, y, 15.5f * wide, 17.5f, INK), c.oval(x, y + 0.3f, 12.6f * wide, 14.6f, WHITE), c.oval(x + lx, y + 0.7f + ly, 9 * wide, 11, INK), c.oval(x + lx + 1.4f, y - 2 + ly, 3.8f * wide, 4.2f, WHITE); break;
    }
}

void lines(const Stage& c, float x, float y, float age)                         // 5 shapes: they fly away from a hand that has just arrived
{
    for (int i = 0; i < 5; i++) {
        const float w = (i * 72 - 90) * PI / 180, from = 11 + 9 * ease(age), to = from + 7 * (1 - age);
        c.line({{x + cosf(w) * from, y + sinf(w) * from}, {x + cosf(w) * to, y + sinf(w) * to}}, 3 * (1 - age), SPARK);
    }
}

void die(const Stage& c, float x, float y, float turn)                          // 4 shapes
{
    const float cs = cosf(turn), sn = sinf(turn);
    c.at(x, y, 1, turn), c.box(0, 0, 11, 11, 3, WHITE);
    c.at(x, y);
    for (int i = -1; i <= 1; i++) c.oval((cs - sn) * i * 2.8f, (sn + cs) * i * 2.8f, 2.6f, 2.6f, INK);
}

void cape(const Stage& c, float lean, float count)                              // 1 shape: the wind takes it as he leans forward, and it flies behind him in waves
{
    const float way = lean < 0 ? -1 : 1, far = hold((fabsf(lean) - 6) / 24, 0.15f, 1), t = count * 2.2f * PI;
    const auto at = [&](float x, float y, float late) { return Point{way * x * far, -25 + (y + 3.5f * sinf(t - late) * (late > 0)) * far}; };
    c.shape({at(3, 0, 0), at(-16, 0, 0), at(-34, 4, 1.2f), at(-54, 11, 2.6f), at(-47, 24, 2.9f), at(-50, 38, 3.2f), at(-26, 31, 1.6f), at(-6, 22, 0)}, 2.5f, CLOTH);
}

void dancer(const Stage& c, const Steps& k, const Pose& p, float count, Ink lamps)
{
    const Stand& s = p.stand;
    const float lean = s.lean * PI / 180, tilt = s.tilt * PI / 180 + lean * 0.6f, side = fabsf(s.turn);
    const Ink glove = k.glove;
    c.at(s.x, s.down, 1, lean);
    if (p.extra & CAPE) cape(c, s.lean, count); else c.s.skip(1);
    c.at(0, 0);
    for (int i = -p.feet.front, n = 0; n < 2; n++, i = -i) {                    // legs: the feet stay where they are, whatever the hips do. If he stands sideways both knees go forward
        const Point hip = {s.x + i * (8.f - 4 * side), s.down + 5}, foot = {i < 0 ? p.feet.a : p.feet.b, FLOOR - (i < 0 ? p.lift_a + p.feet.up_a : p.lift_b + p.feet.up)}, knee = joint(hip, foot, LEGS, mixed(i * -0.9f, s.turn * -0.9f, side));
        c.line({hip, knee, {foot.x, foot.y - 2}}, 9, LEG), c.box(foot.x + mixed(i * 2.f, s.turn * 4, side), foot.y, 15, 8, 4, k.cap ? k.cap : glove);
    }
    c.at(s.x, s.down, 1, lean);
    if (p.a.behind) arm(c, p.a, -1, s.turn, glove); else c.s.skip(5);
    if (p.b.behind) arm(c, p.b, 1, s.turn, glove); else c.s.skip(5);
    if (side > 0.2f) c.oval(s.turn * -8 * side, 0, 21 * side, 21 * side, EDGE); else c.s.skip(1);                       // from the side one sees that he has a behind
    c.box(0, -10, 35 - 8 * side, 33, 11, EDGE), c.box(0, -10, 32 - 8 * side, 30, 9.5f, BODY);
    if (side > 0.2f) c.oval(s.turn * -8 * side, 0, 18 * side, 18 * side, BODY); else c.s.skip(1);
    const float bass = thump(k, count), lamp = 4.4f + 2.2f * bass;
    for (int i = -1; i <= 1; i++) c.oval(i * 7.f * (1 - side * 0.4f) + s.turn * 6, -4, lamp, lamp, mix(lamps, DARK, 0.3f * bass));
    c.at(s.x - NECK * sinf(lean), s.down + NECK * cosf(lean) + 11 * s.bow, 1 + 0.14f * s.bow, tilt);        // the head, on its neck. It turns and nods as the real one does
    const float f = hold(p.yaw / 26, -1, 1), up = p.pitch * -0.35f, y = -21;
    c.box(-f * 3.5f, y, 59, 46, 15, 0xB3BEDD), c.box(f * 1.5f, y, 59 - fabsf(f) * 4, 46, 15, WHITE), c.box(f * 3, y, 51 - fabsf(f) * 5, 38, 11.5f, FRAME), c.box(f * 3, y, 47 - fabsf(f) * 5, 34, 9.5f, DAY.back);
    c.oval(f * 6.5f - 17, y + 8 + up, 8 - f * 1.5f, 5, 0xFFA6B4), c.oval(f * 6.5f + 17, y + 8 + up, 8 + f * 1.5f, 5, 0xFFA6B4);
    for (int i = -1; i <= 1; i += 2) eye(c, p.eyes != WINK ? p.eyes : i < 0 ? OPEN_EYES : HAPPY_EYES, f * 6, f * 6 + i * 10.8f, y - 3 + up, 1 - (i * f < 0 ? 0 : fabsf(f) * 0.22f), f * 2.2f, up * 0.4f);
    if (p.eyes == SUNGLASSES || p.eyes == SHADES) c.line({{f * 6 - 21, y - 7 + up}, {f * 6 + 21, y - 7 + up}}, 3, p.eyes == SHADES ? WHITE : DARK); else c.s.skip(1);
    if (p.mouth > 0.06f) c.oval(f * 6.5f, y + 10.5f + up, 6 + 3 * p.mouth, 2 + 8 * p.mouth, 0xB92E52); else c.line({{f * 6.5f - 3.6f, y + 9 + up}, {f * 6.5f, y + 11.4f + up}, {f * 6.5f + 3.6f, y + 9 + up}}, 2.5f, INK);
    if (k.cap) c.box(f * 2, -45, 47, 19, 9.5f, k.cap), c.oval(f * 2, -54, 6, 4.5f, mix(k.cap, DARK, 0.35f)), c.box(f * 7, -38 + up * 0.6f, 57 - fabsf(f) * 6, 7.5f, 3.7f, mix(k.cap, DARK, 0.4f)); else c.s.skip(3);

    c.at(s.x, s.down, 1, lean);
    const Point m = {(p.a.x + p.b.x) / 2, (p.a.y + p.b.y) / 2 + SHOULDER_Y};
    if (p.extra & WHEEL) {                                                      // it turns with his hands
        const float dx = (p.b.x - p.a.x) / 2, dy = (p.b.y - p.a.y) / 2, r = sqrtf(dx * dx + dy * dy);
        c.s.ring(m.x, m.y, r, 5, 0, 1, DARK), c.line({{m.x - dx, m.y - dy}, {m.x + dx, m.y + dy}}, 4, DARK), c.line({m, {m.x - dy, m.y + dx}}, 4, DARK), c.oval(m.x, m.y, 11, 11, 0x5C6BA8);
    } else c.s.skip(4);
    if (!p.a.behind) arm(c, p.a, -1, s.turn, glove); else c.s.skip(5);
    if (!p.b.behind) arm(c, p.b, 1, s.turn, glove); else c.s.skip(5);

    if (const Key* hit = latest(k, count, LEFT | CLAP, 0.55f)) lines(c, hit->extra & CLAP ? (hit->a.x + hit->b.x) / 2 : hit->a.x, (hit->extra & CLAP ? (hit->a.y + hit->b.y) / 2 : hit->a.y) + SHOULDER_Y, (count - hit->at) / 0.55f); else c.s.skip(5);
    if (const Key* hit = latest(k, count, RIGHT, 0.55f)) lines(c, hit->b.x, hit->b.y + SHOULDER_Y, (count - hit->at) / 0.55f); else c.s.skip(5);
    if (const Key* blown = latest(k, count, BLOW_LEFT | BLOW_RIGHT, 1.3f)) {                      // three stars leave his palm, each one at its own speed
        const float age = (count - blown->at) / 1.3f, way = blown->extra & BLOW_LEFT ? -1 : 1, x = way < 0 ? blown->a.x : blown->b.x, y0 = (way < 0 ? blown->a.y : blown->b.y) + SHOULDER_Y - 4;
        for (int i = 0; i < 3; i++) c.s.spark(x + way * (6 + (16 + 11 * i) * ease(age)), y0 - (26 - 13 * i) * age + 3 * sinf(age * 7 + i * 2), (15 - 3 * i) * (1 - age * age), 0.42f, age * 2 + i, i == 1 ? WHITE : SPARK);
    } else c.s.skip(3);
    c.at(0, 0);
    if (const Key* thrown = latest(k, count, THROW, 2.2f)) {                    // both dice fly off in a curve, jump once more, and lie there
        for (int i = 0; i < 2; i++) {
            const float t = (count - thrown->at) / (0.8f + 0.15f * i), fly = hold(t, 0, 1), jump = hop(t - 1), x0 = thrown->b.x + 6, y0 = thrown->b.y + SHOULDER_Y;
            die(c, mixed(x0, 62 + 13 * i, fly) + 4 * hold(t - 1, 0, 1), mixed(y0, FLOOR, fly * fly) - 14 * hop(fly) - 7 * jump, (fly + 0.25f * hold(t - 1, 0, 1)) * (5.6f + i * 0.7f));
        }
    } else if (p.extra & DICE) {
        for (int i = 0; i < 2; i++) { const float w = count * 2 * PI + i * 2; die(c, s.x + p.b.x + 4 + i * 10, s.down + p.b.y + SHOULDER_Y - 13 - 5 * fabsf(sinf(w)), 0.3f * sinf(w * 2)); }
    } else c.s.skip(8);
}

void stage(const Stage& c, const Part& now, const Pose& p, float count)         // 16 shapes
{
    const Ink back = now.stage;
    c.at(0, 0), c.oval(0, -14, 108, 108, mix(back, WHITE, 0.07f)), c.s.ring(0, -14, 56, 4, 0, 1, mix(back, now.light, 0.6f));             // a ring light, as people have it who dance in front of their phone
    c.box(0, 47, 184, 34, 0, mix(back, DARK, 0.35f)), c.oval(0, 32, 92, 15, mix(back, WHITE, 0.22f));
    const int beat = int(floorf(count));
    for (int i = 0; i < 6; i++) { const float x = (52 + i / 2 * 14) * (i % 2 ? 1.f : -1.f); c.oval(x, 33, 7, 4.5f, mix(back, now.light, (i / 2 + beat) % 3 ? 0.25f : 0.95f)); }                  // lamps on the floor: with every beat the light goes on by one
    for (int i = 0; i < 6; i++) {                                               // while he drives, the wind flies past
        const float go = fmodf(count * 1.4f + i * 0.37f, 1), x = (i % 2 ? 1 : -1) * (54 + 34 * go);
        if (p.extra & WHEEL) c.line({{x, -46.f + i * 11}, {x + (i % 2 ? 1 : -1) * 12 * hop(go), -46.f + i * 11}}, 2.6f * hop(go) + 0.4f, mix(back, WHITE, 0.6f)); else c.s.skip(1);
    }
}
}  // namespace

Dance dance_named(const char* name) { return !strcmp(name, "renegade") ? RENEGADE : !strcmp(name, "corvette") ? CORVETTE : !strcmp(name, "crank") ? CRANK : NO_DANCE; }
const char* dance_credit(Dance d) { return of(d).credit; }
float dance_ends(Dance d) { return (of(d).ends - 1) * of(d).beat; }
Ink dance_ink(Dance d, float t) { return part_at(of(d), count_at(of(d), t)).stage; }

void draw_dance(Scene& s, Dance d, float t)
{
    const Steps& k = of(d);
    const float count = count_at(k, t);
    const Stage c{s, 160, 151, 1.78f};
    const Part& now = part_at(k, count);
    const Pose p = moment(k, count);
    stage(c, now, p, count), dancer({s, c.x, c.y - p.air * c.k, c.k}, k, p, count, now.light);
}

// His motors move like springs: a quarter of a second after an order the head has done four fifths of the way. So it gets its order that much before the count.
// Every order makes a motor begin again from speed zero. So there is one for each pose and one for each end of his swaying, and the spring makes the soft way between them. A stream of small ones would only slow him down.
Stance dance_stance(Dance d, float t)
{
    const Steps& k = of(d);
    const float count = count_at(k, t), soon = count_at(k, t + 0.25f);
    const Key* const to = &k.keys[come(k, soon)];
    Stance s;
    s.yaw = to->yaw + (sinf(soon * PI / 2) < 0 ? -8 : 8) * k.swing * waiting(k, soon), s.pitch = hold(to->pitch + part_at(k, soon).bounce * (soon - floorf(soon) < 0.5f ? -2 : 1), -8, 14);          // and a small nod with every beat, where the body bounces, too
    const Pose p = moment(k, count);
    const float side = hold((p.a.x + p.b.x) / 50, -1, 1), dark = 1 - 0.8f * thump(k, count);                 // the light goes where his hands go, and with the bass it is bright on both sides
    const Ink light = part_at(k, count).light;
    s.left = mix(light, 0, dark * (0.6f + 0.25f * side)), s.right = mix(light, 0, dark * (0.6f - 0.25f * side));
    return s;
}

}  // namespace boop
