// face.cpp - see face.h. All places are measured from the middle of the face, in pixels of the big screen.
#include "face.h"

#include <cmath>
#include <cstring>

namespace boop {
namespace {
constexpr float PI = 3.1415927f;
inline float hold(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
inline float ease(float t) { t = hold(t, 0, 1); return t * t * (3 - 2 * t); }
constexpr Ink HEART_INK = 0xFF5C8A, PUPIL_INK = 0x141A2C, GLOW_INK = 0x5468D8, MOUTH_INK = 0xD8476B, TONGUE_INK = 0xFF9DB0;
}  // namespace

const char* const FEELING_NAMES[FEELINGS] = {
    "neutral", "happy", "laughing", "funny", "sad", "angry", "crying", "loving", "embarrassed", "surprised", "shocked", "thinking", "winking", "cool", "relaxed",
    "delicious", "kissy", "confident", "sleepy", "silly", "confused",
    "listening", "asleep", "bliss", "ouch", "booped", "woozy", "yawning", "proud"};

Feeling feeling(const char* name)
{
    for (int i = 0; i < FEELINGS; i++) if (!strcmp(name, FEELING_NAMES[i])) return Feeling(i);
    return NEUTRAL;
}

Face::Face()
{
    pose(NEUTRAL);
    snap();
}

void Face::snap()
{
    memcpy(now, want, sizeof now);
    memset(speed_, 0, sizeof speed_);
}

// ---------------------------------------------------------------- the feelings
void Face::pose(Feeling f)
{
    float* p = want;
    for (int i = 0; i < PARTS; i++) p[i] = 0;
    p[OPEN_L] = p[OPEN_R] = p[SIZE_L] = p[SIZE_R] = p[PUPIL] = p[WIDE] = 1;
    p[SMILE] = 0.65f, p[BLUSH] = 0.42f;
    auto both = [p](Part left, float v) { p[left] = p[left + 1] = v; };
    switch (f) {
        case HAPPY: both(LOW_L, 0.36f), p[SMILE] = 1.1f, p[WIDE] = 1.3f, p[BLUSH] = 0.75f; break;
        case LAUGHING: case FUNNY:
            both(OPEN_L, 0.1f), both(BEND_L, 1), p[OPEN] = 0.85f, p[WIDE] = 1.5f, p[SMILE] = 0.9f, p[BLUSH] = 0.85f;
            if (f == FUNNY) p[ROLL] = 0.09f;
            break;
        case SAD: both(TOP_L, 0.2f), both(TILT_L, -0.38f), both(BROW_T_L, -0.36f), p[BROWS] = 1, p[LOOK_Y] = 0.45f, p[SMILE] = -0.8f, p[WIDE] = 0.85f, p[BLUSH] = 0.15f, p[PUPIL] = 1.06f, p[SHIFT_Y] = 5; break;
        case ANGRY: both(TOP_L, 0.28f), both(TILT_L, 0.42f), both(BROW_T_L, 0.42f), both(BROW_Y_L, 0.5f), p[BROWS] = 1, p[SMILE] = -0.7f, p[WIDE] = 0.8f, p[BLUSH] = 0.55f, p[ANGER] = 1; break;
        case CRYING: both(TOP_L, 0.16f), both(TILT_L, -0.42f), both(LOW_L, 0.12f), both(BROW_T_L, -0.42f), p[BROWS] = 1, p[PUPIL] = 1.12f, p[SMILE] = -0.8f, p[WAVE] = 0.5f, p[OPEN] = 0.4f, p[WIDE] = 1, p[BLUSH] = 0.6f; break;
        case LOVING: p[HEARTS] = 1, p[SMILE] = 1.1f, p[WIDE] = 1.3f, p[OPEN] = 0.35f, p[BLUSH] = 1; break;
        case EMBARRASSED: p[LOOK_X] = 0.65f, p[LOOK_Y] = 0.5f, both(TOP_L, 0.12f), both(TILT_L, -0.15f), p[WAVE] = 0.9f, p[SMILE] = 0.1f, p[WIDE] = 0.85f, p[BLUSH] = 1.2f, p[SWEAT] = 1, p[ROLL] = 0.05f; break;
        case SURPRISED: both(SIZE_L, 1.08f), p[PUPIL] = 0.88f, p[WIDE] = 0.5f, p[OPEN] = 0.5f, p[SMILE] = 0, p[BROWS] = 1, both(BROW_Y_L, -0.7f); break;
        case SHOCKED: both(SIZE_L, 1.14f), p[PUPIL] = 0.5f, p[WIDE] = 0.95f, p[OPEN] = 1.05f, p[SMILE] = -0.1f, p[BROWS] = 1, both(BROW_Y_L, -1), p[BLUSH] = 0; break;
        case THINKING: p[LOOK_X] = 0.7f, p[LOOK_Y] = -0.8f, p[TOP_L] = 0.14f, p[SMILE] = 0.1f, p[SKEW] = 0.7f, p[WIDE] = 0.62f, p[DOTS] = 1, p[BLUSH] = 0.2f, p[ROLL] = 0.05f; break;
        case WINKING: p[OPEN_R] = 0.1f, p[BEND_R] = 1, p[LOW_L] = 0.2f, p[SMILE] = 1.1f, p[SKEW] = 0.35f, p[WIDE] = 1.2f, p[BLUSH] = 0.8f, p[ROLL] = 0.07f; break;
        case COOL: p[GLASSES] = 1, both(SIZE_L, 0.62f), p[SMILE] = 0.6f, p[SKEW] = 0.8f, p[WIDE] = 1.05f, p[BLUSH] = 0.2f; break;
        case RELAXED: both(OPEN_L, 0.1f), both(BEND_L, -0.8f), p[SMILE] = 0.8f, p[BLUSH] = 0.55f; break;
        case DELICIOUS: both(LOW_L, 0.36f), p[SMILE] = 1.1f, p[WIDE] = 1.3f, p[TONGUE] = 1, p[BLUSH] = 0.9f; break;
        case KISSY: p[OPEN_R] = 0.1f, p[BEND_R] = 1, p[WIDE] = 0.34f, p[OPEN] = 0.26f, p[SMILE] = 0, p[BLUSH] = 1, p[ROLL] = 0.06f; break;
        case CONFIDENT: both(TOP_L, 0.3f), both(TILT_L, 0.1f), p[SKEW] = 1, p[SMILE] = 0.7f, p[WIDE] = 1.05f, p[BROWS] = 1, p[BROW_Y_R] = -0.8f, p[BROW_Y_L] = 0.4f; break;
        case SLEEPY: both(TOP_L, 0.5f), both(TILT_L, -0.12f), p[LOOK_Y] = 0.35f, p[SMILE] = 0.2f, p[WIDE] = 0.6f, p[BLUSH] = 0.35f, p[SHIFT_Y] = 4; break;
        case SILLY: p[SIZE_L] = 1.12f, p[SIZE_R] = 0.8f, p[TONGUE] = 1, p[SMILE] = 1, p[WIDE] = 1.25f, p[ROLL] = -0.09f, p[BLUSH] = 0.7f, p[CROSS] = 0.35f; break;
        case CONFUSED: p[TOP_L] = 0.28f, p[SIZE_R] = 1.06f, p[BROWS] = 1, p[BROW_Y_R] = -0.9f, p[BROW_T_L] = 0.2f, p[WAVE] = 0.8f, p[SMILE] = -0.1f, p[WIDE] = 0.9f, p[ROLL] = 0.1f; break;
        case LISTENING: both(SIZE_L, 1.05f), p[PUPIL] = 1.06f, p[SMILE] = 0.5f, p[WIDE] = 0.8f, p[BROWS] = 0.9f, both(BROW_Y_L, -0.3f); break;
        case ASLEEP: both(OPEN_L, 0.09f), both(BEND_L, -0.9f), p[SMILE] = 0.35f, p[WIDE] = 0.5f, p[BLUSH] = 0.4f, p[SHIFT_Y] = 6; break;
        case BLISS: both(OPEN_L, 0.1f), both(BEND_L, 1), p[CAT] = 1, p[SMILE] = 0.2f, p[WIDE] = 1.1f, p[BLUSH] = 1.15f; break;
        case OUCH: both(TOP_L, 0.1f), p[SMILE] = -0.2f, p[WIDE] = 0.5f, p[OPEN] = 0.25f, p[BLUSH] = 0.4f; break;
        case BOOPED: p[CROSS] = 1, p[LOOK_Y] = 0.25f, p[WIDE] = 0.4f, p[OPEN] = 0.34f, p[SMILE] = 0, p[BLUSH] = 0.9f, both(SIZE_L, 1.04f); break;
        case WOOZY: p[DIZZY] = 1, p[WAVE] = 1, p[SMILE] = -0.1f, p[WIDE] = 1, p[BLUSH] = 0.2f; break;
        case YAWNING: both(OPEN_L, 0.12f), both(BEND_L, 0.3f), p[WIDE] = 0.75f, p[OPEN] = 1.15f, p[SMILE] = 0, p[SHIFT_Y] = -4; break;
        case PROUD: both(OPEN_L, 0.1f), both(BEND_L, 0.8f), p[SMILE] = 1.1f, p[WIDE] = 1.15f, p[BLUSH] = 0.7f, p[SHIFT_Y] = -7, p[BROWS] = 0.8f, both(BROW_Y_L, -0.5f); break;
        default: break;
    }
}

void Face::toss(Bit kind, float x, float y, float vx, float vy, float size, float seconds)
{
    Flying* free = &bits_[0];
    for (auto& b : bits_) {
        if (b.kind == NO_BIT) { free = &b; break; }
        if (b.age / b.life > free->age / free->life) free = &b;
    }
    *free = {kind, x, y, vx, vy, size, 0, seconds, 0};
}

void Face::step(float seconds)
{
    time_ = fmodf(time_ + seconds, LAP);
    seconds = hold(seconds, 0, 0.1f);
    for (int i = 0; i < PARTS; i++) {
        if (now[i] == want[i] && speed_[i] == 0) continue;                      // most of them rest
        float k = 170, c = 18;                                                  // the usual spring: quick, with a small bounce
        if (i <= OPEN_R || i == LOOK_X || i == LOOK_Y || i == CROSS) k = 420, c = 34;
        else if (i == OPEN) k = 520, c = 40;
        else if (i == HEARTS || i == GLASSES || i == WEAR || i == DIZZY) k = 210, c = 16;
        else if (i == BLUSH || i == DOTS || i == ANGER || i == SWEAT || i == BROWS) k = 80, c = 18;
        for (float left = seconds; left > 0; left -= 0.008f) {
            const float dt = left < 0.008f ? left : 0.008f;
            speed_[i] += ((want[i] - now[i]) * k - speed_[i] * c) * dt;
            now[i] += speed_[i] * dt;
        }
        const float seen = i == SHIFT_X || i == SHIFT_Y ? 0.04f : 0.003f;       // a spring never quite arrives; nobody sees the rest, but it would repaint the eyes for two more seconds
        if (fabsf(now[i] - want[i]) < seen && fabsf(speed_[i]) < seen * 12) now[i] = want[i], speed_[i] = 0;
    }
    for (auto& b : bits_) {
        if (b.kind == NO_BIT) continue;
        b.age += seconds;
        if (b.age >= b.life) { b.kind = NO_BIT; continue; }
        if (b.kind == TEAR) b.vy += 260 * seconds;
        if (b.kind == HEART_BIT || b.kind == NOTE || b.kind == ZED) b.turn = sinf(b.age * 3.2f + b.x) * 0.22f;
        if (b.kind == STAR) b.turn += seconds * 1.5f;
        if (b.kind == WAVING) b.turn = b.life > 1 ? sinf(b.age * 13) * 0.36f * hold(b.age * 4, 0, 1) : 0;         // the short one is a hand against yours, and holds still
        b.x += (b.vx + (b.kind == HEART_BIT || b.kind == NOTE || b.kind == ZED ? sinf(b.age * 4 + b.size) * 9 : 0)) * seconds;
        b.y += b.vy * seconds;
    }
}

// ---------------------------------------------------------------- drawing
static void hand(Scene& s, float x, float y, float size, float turn, bool thumb, Ink edge, Ink glove)            // his own, 2 shapes: every finger is a thick line that begins in the palm. It turns around the wrist
{
    static const Point OPEN[] = {{-6, 10}, {6, 10}, {6, 4}, {13, -13}, {4, 3}, {6, -20}, {0, 3}, {-3, -21}, {-4, 3}, {-11, -17}, {-6, 5}, {-17, -1}, {-6, 9}}, UP[] = {{8, 11}, {-7, 11}, {-7, 5}, {8, 5}, {8, -1}, {-5, -1}, {-5, -15}};
    const Point* from = thumb ? UP : OPEN;
    const int n = thumb ? int(sizeof UP / sizeof *UP) : int(sizeof OPEN / sizeof *OPEN);
    const float c = cosf(turn) * size, d = sinf(turn) * size;
    Point p[sizeof OPEN / sizeof *OPEN];
    for (int i = 0; i < n; i++) p[i] = {x + from[i].x * c - (from[i].y - 16) * d, y + 16 * size + from[i].x * d + (from[i].y - 16) * c};
    s.line(p, n, 12.5f * size, edge), s.line(p, n, 7.5f * size, glove);
}

void Face::draw(Scene& s, float x, float y, float scale, bool small) const
{
    const Look& l = *look;
    const float lx = now[LOOK_X], ly = now[LOOK_Y];
    s.place(x + now[SHIFT_X] * scale, y + (now[SHIFT_Y] + breath) * scale, scale, now[ROLL]);
    if (hat != NO_HAT) hat_back(s); else s.skip(8);

    for (int side = -1; side <= 1; side += 2) {                                 // the cheeks sit below the outer half of the eyes
        const float out = side * (APART * 0.5f + EYE_W * 0.36f);
        s.fade(hold(now[BLUSH], 0, 1.2f) * (l.light ? 0.82f : 0.72f));
        s.cloud(out + lx * 6, EYE_Y + EYE_H * 0.5f + 17 + ly * 5 - (now[SMILE] > 0 ? now[SMILE] * 3 : 0), 58, 34, l.cheek);
        s.fade(hold(now[BLUSH] - 1, 0, 0.2f) * 4);                              // little lines when it blushes a lot
        for (int i = -1; i <= 1; i += 2) {
            Point p[] = {{out + lx * 6 + i * 6 + 2, EYE_Y + EYE_H * 0.5f + 10}, {out + lx * 6 + i * 6 - 2, EYE_Y + EYE_H * 0.5f + 20}};
            s.line(p, 2, 2.6f, mix(l.cheek, 0xD8305C, 0.45f));
        }
        s.fade(1);
    }
    eye(s, -1), eye(s, 1);
    mouth(s);
    if (now[GLASSES] > 0.02f) {                                                 // they drop in from above
        const float gx = lx * 13, gy = EYE_Y + ly * 9 - 6 - (1 - now[GLASSES]) * 150, half = APART * 0.5f, w = EYE_W + 14;
        const Ink dark = l.light ? 0x2A3056 : 0x20293F, rim = l.light ? l.line : 0x8FA6D6;
        Point bar[] = {{gx - half - w * 0.5f, gy - 22}, {gx + half + w * 0.5f, gy - 22}};
        s.line(bar, 2, 9, rim);
        for (int side = -1; side <= 1; side += 2) {
            const float cx = gx + side * half;
            Point p[] = {{cx - w * 0.39f, gy - 18}, {cx + w * 0.39f, gy - 18}, {cx + w * 0.31f, gy + 25}, {cx - w * 0.31f, gy + 25}};
            s.shape(p, 4, 9, rim);
            const int glass = s.shape(p, 4, 6, dark);
            Point g[] = {{cx - w * 0.24f, gy + 32}, {cx + w * 0.08f, gy - 28}};
            s.fade(0.5f), s.line(g, 2, 7, 0xBFD2FF, glass);
            Point h[] = {{cx - w * 0.03f, gy + 32}, {cx + w * 0.24f, gy - 20}};
            s.line(h, 2, 3, 0xBFD2FF, glass), s.fade(1);
        }
    } else s.skip(9);
    if (hat != NO_HAT) hat_front(s); else s.skip(8);

    if (now[DOTS] < 0.01f) s.skip(3);
    else for (int i = 0; i < 3; i++) {                                          // three dots while it thinks
        const float wave = sinf(time_ * 5 - i * 0.9f) * 0.5f + 0.5f, k = hold(now[DOTS] * 1.6f - i * 0.3f, 0, 1);
        s.fade(k * (0.45f + 0.55f * wave));
        s.oval(EYE_OUT - 6 + i * 17, EYE_TOP + 2 - i * 8 - wave * 4, (7 + i * 2.4f) * k, (7 + i * 2.4f) * k, l.line);
    }
    s.fade(hold(now[ANGER], 0, 1));
    if (now[ANGER] > 0.03f) {                                                   // the four little hooks from the comics
        const float k = 1 + 0.12f * sinf(time_ * 11), ax = EYE_OUT + 8, ay = EYE_TOP - 14;
        for (int i = 0; i < 4; i++) {
            const float a = i * PI / 2 + PI / 4, ca = cosf(a), sa = sinf(a);
            Point p[3];
            const float u[3][2] = {{4, 13}, {5, 5}, {13, 4}};
            for (int j = 0; j < 3; j++) p[j] = {ax + (u[j][0] * ca - u[j][1] * sa) * k, ay + (u[j][0] * sa + u[j][1] * ca) * k};
            s.line(p, 3, 4.6f, 0xFF5252);
        }
    } else s.skip(4);
    s.fade(1);
    if (now[SWEAT] > 0.03f) s.drop(EYE_OUT + 2, EYE_TOP + 12 + 6 * sinf(time_ * 2), 26 * hold(now[SWEAT], 0, 1.2f), 0.12f, l.tear); else s.skip(1);

    if (small) return;
    s.place(x, y, scale);                                                       // what flies does not turn with the head
    for (auto& b : bits_) {
        if (b.kind == NO_BIT) { s.skip(3); continue; }
        const float t = b.age / b.life, in = hold(b.age * 7, 0, 1), out = hold((1 - t) * 3, 0, 1), k = b.size * (0.4f + 0.6f * ease(in));
        s.fade(b.kind == TEAR ? hold(out * 1.6f, 0, 1) : out);
        const int first = s.shapes();
        switch (b.kind) {
            case HEART_BIT: s.heart(b.x, b.y, k, b.turn, HEART_INK); break;
            case TEAR: s.drop(b.x, b.y, k, 0, l.tear); break;
            case ZED: s.text(b.x, b.y, "Z", k, l.quiet); break;
            case NOTE: s.text(b.x, b.y, "note", k, l.tone(tint::VIOLET)); break;
            case SPARK_BIT: s.spark(b.x, b.y, k * (0.7f + 0.3f * sinf(b.age * 9)), 0.2f, b.turn, l.spark); break;
            case STAR: s.spark(b.x, b.y, k, 0.26f, b.turn, l.spark); break;
            case WHAT: s.text(b.x, b.y, "?", k, l.tone(tint::BLUE)); break;
            case WOW: s.text(b.x, b.y, "!", k, l.tone(tint::ORANGE)); break;
            case WAVING: case THUMB: hand(s, b.x, b.y + (1 - in) * 26, k, b.turn, b.kind == THUMB, l.line, l.eye); break;
            case PUFF: s.fade(out * 0.7f), s.cloud(b.x, b.y, k * (1 + t), k * (0.8f + 0.6f * t), l.puff); break;
            default: break;
        }
        s.skip(3 - (s.shapes() - first));
    }
    s.fade(1);
}

void Face::eye(Scene& s, int side) const
{
    const Look& l = *look;
    const int i = side < 0 ? 0 : 1;
    const float lx = now[LOOK_X], ly = now[LOOK_Y];
    const float shut = hold(now[HEARTS] + now[DIZZY] + (now[GLASSES] - 0.8f) * 5 * (now[GLASSES] > 0.8f), 0, 1), open = hold(now[OPEN_L + i], 0, 1.2f) * blink, narrow = hold(1 - open, 0, 1);
    const float size = now[SIZE_L + i] * (1 - shut);
    float w = EYE_W * size * (1 + 0.1f * narrow) * (1 - 0.05f * side * lx), h = EYE_H * size * open;
    const float thin = 9 * (1 - shut);
    if (h < thin) h = thin;
    const float x = side * APART * 0.5f + lx * 15, y = EYE_Y + ly * 11 + narrow * EYE_H * 0.09f;
    const float bend = now[BEND_L + i] * narrow * EYE_H * 0.24f, lid = now[TOP_L + i];
    Scene::Eye e = {x, y, w, h, EYE_ROUND, bend, lid > 0.01f ? -h * 0.5f + lid * h : -400, -side * now[TILT_L + i], now[LOW_L + i] > 0.02f ? h * 0.5f + 5 - now[LOW_L + i] * h * 1.05f : 400};
    if (size < 0.06f) e.w = 0;                                                  // hearts, spirals and sunglasses take its place
    // White, with an outline around it that also draws the lids. A closed eye is only a line, so the white goes away with the last bit
    const float light = hold((h - thin) / 16, 0, 1);
    const int white = e.w ? s.eye(e, mix(l.line, l.eye, light), mix(l.line, l.eye_low, light), l.line, RIM * light * hold(size * 1.4f, 0, 1)) : (s.skip(1), -1);

    // the pupil with a blue glow at the bottom and two lights in it
    if (white >= 0 && open > 0.2f) {
        const float pw = EYE_W * 0.74f * now[PUPIL] * size, ph = EYE_H * 0.76f * now[PUPIL] * size, px = x + lx * 13 - side * now[CROSS] * 13, py = y + ly * 11;
        s.oval(px, py, pw, ph, PUPIL_INK, white);
        s.fade(0.75f), s.cloud(px, py + ph * 0.3f, pw * 0.94f, ph * 0.56f, GLOW_INK, white), s.fade(1);
        s.oval(px - pw * 0.17f - lx * 2, py - ph * 0.21f - ly * 2, pw * 0.34f, ph * 0.31f, 0xFFFFFF, white);
        s.fade(0.85f), s.oval(px + pw * 0.2f - lx, py + ph * 0.19f - ly, pw * 0.16f, ph * 0.145f, 0xFFFFFF, white), s.fade(1);
    } else s.skip(4);

    if (now[HEARTS] > 0.03f) s.heart(x, y + 2 * sinf(time_ * 6), 84 * now[HEARTS] * (1 + 0.06f * sinf(time_ * 6)), 0, HEART_INK); else s.skip(1);
    if (now[DIZZY] > 0.05f) {                                                   // a turning spiral
        Point p[22];
        const float k = hold(now[DIZZY], 0, 1.1f);
        for (int j = 0; j < 22; j++) {
            const float a = j * 0.62f - side * time_ * 5, r = (3 + j * 1.5f) * k;
            p[j] = {x + cosf(a) * r * side, y + sinf(a) * r};
        }
        s.line(p, 22, 5, l.line);
    } else s.skip(1);

    s.fade(hold(now[BROWS], 0, 1));
    const float by = EYE_TOP - 14 + now[BROW_Y_L + i] * 11 + ly * 7, a = -side * now[BROW_T_L + i], reach = 18;
    Point p[] = {{x - reach, by - a * reach + 3}, {x, by}, {x + reach, by + a * reach + 3}};
    s.line(p, 3, 6.5f, l.line);
    s.fade(1);
}

void Face::mouth(Scene& s) const
{
    const Look& l = *look;
    const float x = now[LOOK_X] * 8, y = MOUTH_Y + now[LOOK_Y] * 6, half = 17 * hold(now[WIDE], 0.2f, 2), smile = now[SMILE];
    const float open = hold(now[OPEN] > talk ? now[OPEN] : talk, 0, 1.3f), deep = 6 + half * 0.42f;
    const float cat = now[CAT] * 7, wave = now[WAVE] * 3.4f, sway = wave != 0 ? sinf(time_ * 5) : 0;          // a sine costs the chip up to 1500 steps, so only for those who see it
    constexpr int N = 13;
    Point up[N * 2];
    for (int i = 0; i < N; i++) {
        const float t = sinf((i / float(N - 1) - 0.5f) * PI), arch = 1 - t * t;
        const float line = smile * deep * (arch - 0.5f) + (cat != 0 ? cat * (fabsf(sinf(t * PI)) - 0.4f) : 0) + (wave != 0 ? wave * sinf(t * PI * 2.5f + sway) : 0) - now[SKEW] * t * 6;
        const float gap = open * 34 * sqrtf(arch);
        up[i] = {x + t * half, y + line - gap * 0.25f};
        up[N * 2 - 1 - i] = {x + t * half, y + line + gap * 0.75f};
    }
    const float width = 6.5f;
    if (now[TONGUE] > 0.05f) {                                                  // it hangs out at one side
        const float k = hold(now[TONGUE], 0, 1.1f), tx = x + half * 0.36f, ty = up[N / 2 + 1].y + 9 * k;
        s.box(tx, ty, 17, 22 * k, 8.5f, TONGUE_INK);
        Point p[] = {{tx, ty - 6 * k}, {tx, ty + 3 * k}};
        s.fade(0.35f), s.line(p, 2, 2.4f, 0xA02848), s.fade(1);
    } else s.skip(2);
    if (open > 0.05f) {
        const int in = s.under(up, N * 2, width - 1, MOUTH_INK);
        const float gap = open * 34;
        if (gap > 9) s.oval(x, y + smile * deep * 0.5f + gap * 0.78f, half * 1.25f, gap * 0.7f, TONGUE_INK, in); else s.skip(1);
        s.edge(up, N * 2, width - 1, l.line);
    } else {
        s.skip(2);
        s.line(up, N, width, l.line);
    }
}

// ---------------------------------------------------------------- things to wear
void Face::hat_back(Scene& s) const
{
    const Look& l = *look;
    const float k = hold(now[WEAR], 0, 1.15f), t = EYE_TOP;
    const int first = s.shapes();
    if (k > 0.03f && hat == HEADPHONES) {                                       // the band goes behind the eyes
        s.ring(0, -3, 110 * k, 9, -0.27f, 0.27f, tint::VIOLET);
    } else if (k > 0.03f && hat == PARTY) {
        const float x = 46, y = t - 6 * k;
        Point p[] = {{x - 25 * k, y + 2}, {x + 27 * k, y + 13 * k}, {x + 13 * k, y - 44 * k}};
        const int cone = s.shape(p, 3, 4 * k, tint::VIOLET);
        for (int i = 0; i < 3; i++) {
            const float yy = y - 2 - i * 15 * k;
            Point q[] = {{x - 34 * k, yy - 5 * k}, {x + 38 * k, yy + 11 * k}};
            s.line(q, 2, 5 * k, i & 1 ? tint::PINK : tint::YELLOW, cone);
        }
        s.oval(x + 13 * k, y - 48 * k, 17 * k, 17 * k, l.spark);
    }
    s.skip(8 - (s.shapes() - first));
}

void Face::hat_front(Scene& s) const
{
    const Look& l = *look;
    const float k = hold(now[WEAR], 0, 1.15f), t = EYE_TOP, out = EYE_OUT;
    const int first = s.shapes();
    if (k <= 0.03f) { s.skip(8); return; }
    if (hat == HEADPHONES) {
        const float beat = 1 + fabsf(now[ROLL]);                                // they thump with every nod, and rest when the head rests
        for (int side = -1; side <= 1; side += 2) {
            s.box(side * (out + 15), EYE_Y + 8, 22 * k * beat, 52 * k * beat, 10, tint::VIOLET);
            s.box(side * (out + 6), EYE_Y + 8, 9 * k, 40 * k, 4, 0x6E55C8);
        }
    } else if (hat == NIGHTCAP) {
        const float sway = breath * -1.25f;                                     // with the breath, when all of the face is painted anyway. In a rhythm of its own its tip alone cost a third of the night's work
        Point p[] = {{-52 * k, t + 4}, {46 * k, t - 2}, {74 * k, t - 24 * k}, {104 * k + sway, t + 12 * k}, {60 * k, t - 44 * k}, {4 * k, t - 46 * k}};
        s.shape(p, 6, 5 * k, 0x5B6FD8);
        Point q[] = {{-54 * k, t + 5}, {0, t + 1}, {50 * k, t - 3}};
        s.line(q, 3, 14 * k, l.wool);
        s.oval(106 * k + sway, t + 17 * k, 19 * k, 19 * k, l.wool);
    } else if (hat == SCARF) {
        const float y = 104;
        Point p[] = {{-118 * k, y - 6}, {-60 * k, y + 6}, {0, y + 9}, {60 * k, y + 6}, {118 * k, y - 6}};
        s.line(p, 5, 26 * k, tint::RED);
        Point q[] = {{62 * k, y + 4}, {72 * k, y + 30 * k}};
        s.line(q, 2, 24 * k, 0xE04F55);
        for (int i = 0; i < 3; i++) {
            const float x = (-84 + i * 62) * k;
            Point r[] = {{x - 3, y - 8}, {x + 3, y + 16}};
            s.line(r, 2, 6, 0xFFE3D8);
        }
    } else if (hat == UMBRELLA) {
        const float x = 0, y = t - 12;
        Point pole[] = {{x, y - 30 * k}, {x, y + 6 * k}};
        s.line(pole, 2, 5, l.quiet);
        Point p[12];
        for (int i = 0; i < 12; i++) {
            const float a = PI + PI * i / 11.f;
            p[i] = {x + cosf(a) * 116 * k, y + sinf(a) * 34 * k};
        }
        s.shape(p, 12, 3, tint::BLUE);
        for (int i = -1; i <= 1; i += 2) {
            Point r[] = {{x + i * 40 * k, y}, {x + i * 22 * k, y - 28 * k}, {x, y - 35 * k}};
            s.line(r, 3, 3, 0x2F78C8);
        }
        s.oval(x, y - 37 * k, 8, 8, 0x2F78C8);
    }
    s.skip(8 - (s.shapes() - first));
}

}  // namespace boop
