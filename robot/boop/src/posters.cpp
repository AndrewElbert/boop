// posters.cpp - see posters.h
#include "posters.h"

#include <cstring>

#include "stage.h"

namespace boop {

const char* const SHOW_NAMES[SHOWS] = {"party", "music", "comedy", "market", "drinks", "quiz", "movie", "theater", "art", "sports", "fireworks", "karaoke", "spot"};
const char* const DISH_NAMES[DISHES] = {"noodles", "dumplings", "pizza", "sandwich", "taco", "seafood", "sushi", "stew", "grill"};

namespace {
constexpr Ink LAMPS[] = {0xFF6FA8, 0xFFC94D, 0x3FD9B0, 0x5AA9FF, 0xA58BFF}, WOOD = 0x8A4B2E, GOLD = 0xFFC94D;
constexpr Ink BACKS[SHOWS] = {0x4A2AB8, 0xE8488A, 0xC9532F, 0x149C82, 0xF0832B, 0x2B9A4B, 0x1D2344, 0x9E1B38, 0x3F86EE, 0x7FC4FA, 0x161B45, 0x8A35CC, 0x43183F};

// ---------------------------------------------------------------- small things that several posters use. The middle of the picture is (0, 0), the ground about 62
void confetti(const Stage& c, float t, int n)
{
    for (int i = 0; i < n; i++) c.at(fmodf(i * 61.f + 12 * sinf(t * 1.3f + i), 330) - 162, fmodf(t * (34 + i % 5 * 9) + i * 29, 160) - 80, 1, t * (2 + i % 3) + i), c.box(0, 0, 7, 4, 1, LAMPS[i % 5]);
}

void snow(const Stage& c, float t, int n)
{
    c.at(0, 0);
    for (int i = 0; i < n; i++) c.oval(fmodf(i * 73.f + 10 * sinf(t * 0.7f + i) + 20, 330) - 165, fmodf(t * (14 + i % 4 * 5) + i * 37, 152) - 76, 3.f + i % 3, 3.f + i % 3, WHITE);
}

void crowd(const Stage& c, float t, float speed, Ink ink)                       // the people in front of us: sheep, of course
{
    c.at(0, 0);
    for (int i = 0; i < 7; i++) {
        const float x = -144 + i * 48.f, y = 72 - 6 * hop(fmodf(t * speed + i * 0.37f, 1));
        c.oval(x, y, 38, 34, ink), c.line({{x - 23, y - 2}, {x + 23, y - 2}}, 8, ink);
    }
    c.box(0, 75, 340, 16, 0, ink);
}

void beam(const Stage& c, float x0, float y0, float x1, float y1, float wide, float alpha, Ink ink)                // light from a lamp
{
    c.at(0, 0), c.s.fade(alpha), c.shape({{x0 - 3, y0}, {x0 + 3, y0}, {x1 + wide, y1}, {x1 - wide, y1}}, 0, ink), c.s.fade(1);
}

void notes(const Stage& c, float x, float y, float t, int n)
{
    c.at(0, 0);
    for (int i = 0; i < n; i++) {
        const float u = fmodf(t * 0.45f + float(i) / n, 1), side = i % 2 ? 1 : -1;
        c.s.fade(hold((1 - u) * 3, 0, 1)), c.s.text(x + side * (24 + 62 * u) + 6 * sinf(t * 3 + i), y - 74 * u, "note", 19 + 7 * u, i % 3 ? WHITE : GOLD, c.in), c.s.fade(1);
    }
}

void microphone(const Stage& c, float x, float y, float turn)                   // in a hand
{
    c.at(x, y, 1, turn), c.line({{0, 4}, {0, 19}}, 6, DARK), c.oval(0, 0, 13, 14, 0xC9D4FF), c.line({{-5, 5}, {5, 5}}, 2.4f, 0x7F8CC4);
}

void party_hat(const Stage& c, float x, float y, float size, float turn, Ink ink)
{
    c.at(x, y, size, turn), c.shape({{-9, 0}, {9, 0}, {0, -21}}, 2, ink), c.line({{-5, -7}, {5, -9}}, 2.6f, WHITE), c.oval(0, -22, 7, 7, WHITE);
}

void ha(const Stage& c, float x, float y, float size, float turn, Ink ink)      // HA, in big letters
{
    c.at(x, y, size, turn);
    c.line({{-13, -8}, {-13, 8}}, 4.4f, ink), c.line({{-4, -8}, {-4, 8}}, 4.4f, ink), c.line({{-13, 0}, {-4, 0}}, 4.4f, ink);
    c.line({{2, 8}, {8.5f, -8}, {15, 8}}, 4.4f, ink), c.line({{5, 3}, {12, 3}}, 4, ink);
}

void town(const Stage& c, float t, Ink far, Ink near, float lit, bool train)    // Boston, more or less: Back Bay on the left, then the gold dome, the clock tower and the bridge
{
    c.at(0, 0);
    c.shape({{-78, 72}, {-78, -14}, {-54, -21}, {-54, 72}}, 0.6f, far), c.box(-114, 36, 34, 84, 2, far), c.line({{-114, -4}, {-114, -19}}, 2.4f, far);
    c.oval(-114, -20, 4.5f, 4.5f, fmodf(t, 1.4f) < 0.7f ? 0xFF5C5C : 0x8C2F4F);
    c.box(-147, 42, 24, 68, 2, far), c.s.ring(-147, 9, 9, 3, -0.25f, 0.25f, far);
    c.box(-151, 58, 30, 30, 1, near), c.box(-96, 61, 34, 26, 1, near), c.box(-66, 54, 20, 40, 1, near), c.box(-8, 57, 22, 34, 1, near), c.box(52, 60, 22, 28, 1, near);
    c.oval(-36, 41, 22, 20, 0xE8B23A), c.box(-36, 30, 3, 7, 1, 0xE8B23A), c.box(-36, 58, 34, 32, 1, near);
    c.box(22, 42, 17, 66, 1, near), c.shape({{12, 11}, {32, 11}, {22, -11}}, 1, near), c.oval(22, 20, 10, 10, 0xFFE9B8);
    c.line({{22, 20}, {22, 16.5f}}, 1.4f, near), c.line({{22, 20}, {24.4f, 21}}, 1.4f, near);
    static constexpr int16_t ROOMS[][2] = {{-120, 8}, {-108, 14}, {-120, 26}, {-108, 32}, {-72, 0}, {-62, 6}, {-72, 18}, {-62, 26}, {-72, 34}, {-150, 26}, {-142, 34}, {-153, 52}, {-143, 58}, {-104, 56}, {-92, 56}, {-68, 42}, {-68, 54}, {-44, 50}, {-34, 50}, {-24, 50}, {-12, 48}, {-3, 48}, {18, 34}, {26, 34}, {18, 46}, {26, 46}, {48, 54}, {57, 54}};
    int i = 0;
    for (const auto& r : ROOMS) {                                               // one window after the other, from the right to the left
        const bool on = r[0] > 62 - lit * 222 && (i % 9 || fmodf(t + i, 6) > 1.2f);
        c.box(r[0], r[1], 4, 5, 0.6f, on ? 0xFFD98A : i < 11 ? near : far), i++;
    }
    for (int k = 0; k < 2; k++) {                                               // the bridge
        const float x = k ? 138 : 92;
        for (int j = 1; j <= 3; j++) c.line({{x - j * 9.f, 52}, {x, 31 + j * 2.f}, {x + j * 9.f, 52}}, 1.1f, 0x8E86D8);
        c.line({{x - 8, 72}, {x - 6, 51}, {x, 38}, {x + 6, 51}, {x + 8, 72}}, 3.4f, 0xC9C3F2), c.line({{x, 39}, {x, 27}}, 3.4f, 0xC9C3F2);
    }
    c.box(118, 53, 110, 4, 0, 0xC9C3F2);
    if (!train) return;
    const float x = fmodf(t * 62 + 40, 520) - 230;                              // the train, along the water
    c.box(0, 71, 340, 8, 0, near);
    for (int k = 0; k < 3; k++) {
        c.box(x - k * 37, 61, 35, 13, 3.5f, 0xF08A24);
        for (int j = 0; j < 3; j++) c.box(x - k * 37 - 10 + j * 10, 59, 7, 5.5f, 1.2f, 0xFFE9B8);
    }
}

// ---------------------------------------------------------------- the shows
void party(const Stage& c, float t)                                             // under the mirror ball, with two sheep that can really dance
{
    const float beat = t * 2, b = hop(fmodf(beat, 1));
    const int n = int(beat);
    for (int i = 0; i < 3; i++) beam(c, 0, -46, 120 * sinf(n / 2 * 0.9f + i * 2.1f), 66, 36, 0.22f, LAMPS[(i + n / 2) % 5]);       // the lights jump with the beat, as on a real stage. That also saves work: a beam that moves all the time repaints the whole picture
    for (int i = 0; i < 16; i++) c.box(-150 + i % 8 * 43.f, i < 8 ? 57 : 68, 40, 9, 2, LAMPS[(i * 3 + i / 8 + n) % 5]);
    c.line({{0, -72}, {0, -62}}, 2, 0xC9D4FF), c.oval(0, -48, 34, 34, 0xC9D4FF);
    for (int i = 0; i < 4; i++) { const float x = -17 * cosf(fmodf(t * 0.25f + i * 0.25f, 1) * PI); c.line({{x * 0.6f, -61}, {x, -48}, {x * 0.6f, -35}}, 1.4f, 0x8292D6); }
    for (int i = -1; i <= 1; i++) c.line({{-17 + 3.f * i * i, -48 + i * 9.f}, {17 - 3.f * i * i, -48 + i * 9.f}}, 1.4f, 0x8292D6);
    c.s.spark(-7, -55, 13 + 9 * sinf(t * 5), 0.2f, 0, WHITE), c.s.spark(9, -42, 11 - 8 * sinf(t * 5), 0.2f, 0, WHITE);
    c.s.fade(0.5f);
    for (int i = 0; i < 9; i++) c.oval(fmodf(i * 47 + t * 34, 340) - 170, -52 + i * 29 % 84, 8, 8, i % 2 ? WHITE : LAMPS[i % 5]);
    c.s.fade(1);
    for (int i = 0; i < 2; i++) {
        const float x = i ? 104 : -112, y = 38 - 9 * hop(fmodf(beat + 0.5f * i, 1)), turn = 0.16f * sinf(beat * PI + i);
        sheep(c, x, y, 1.55f, turn, t * 9 + i), party_hat(c, x + 24, y - 17, 0.9f, 0.25f + turn, i ? 0x3FD9B0 : 0xFFC94D);
    }
    const bool up = n % 2;
    play(c, {.x = 0, .y = 6 - 7 * b, .turn = 0.1f * sinf(beat * PI), .eyes = SUNGLASSES, .mouth = 0.45f, .left = up ? Point{-40, 4} : Point{-30, 46}, .right = up ? Point{30, 46} : Point{40, 4}, .step = t * 6.3f, .light = LAMPS[n % 5]});
}

void music(const Stage& c, float t)                                             // a guitar solo
{
    const float beat = t * 2.2f, b = hop(fmodf(beat, 1)), lean = 0.12f * sinf(beat * PI * 0.5f), y = 0 - 3 * b;
    const int bar = int(beat) / 2;
    beam(c, -150, -70, -10 + 46 * sinf(bar * 1.7f), 62, 44, 0.22f, 0xFFF0DD), beam(c, 150, -70, 10 - 46 * sinf(bar * 2.3f), 62, 44, 0.22f, 0xFFF0DD);
    c.box(0, 68, 340, 18, 0, 0x8E2355);
    for (int i = -1; i <= 1; i += 2) {
        c.box(i * 114.f, 24, 66, 76, 7, 0x232845), c.box(i * 114.f, 24, 58, 68, 5, 0x343B66);
        c.oval(i * 114.f, 5, 26 + 3 * b, 26 + 3 * b, DARK), c.oval(i * 114.f, 5, 10, 10, 0x7F8CC4), c.oval(i * 114.f, 38, 38 + 4 * b, 38 + 4 * b, DARK), c.oval(i * 114.f, 38, 14, 14, 0x7F8CC4);
    }
    notes(c, 8, 22, t, 5);
    play(c, {.x = 0, .y = y, .turn = lean, .eyes = fmodf(t, 6) > 3.4f ? SHUT_EYES : HAPPY_EYES, .mouth = 0.35f + 0.3f * b, .left = {-26, 40}, .right = {30, 28}, .legs = true, .light = LAMPS[int(beat) % 5]});
    c.at(0, y + 38, 1, lean - 0.32f);
    c.line({{8, 0}, {56, -1}}, 6, WOOD), c.box(62, -1, 14, 10, 3, DARK), c.oval(-14, 1, 33, 31, 0xFFC94D), c.oval(5, 0, 25, 23, 0xFFC94D), c.oval(-5, 0, 12, 12, 0x5A3020);
    for (int i = -1; i <= 1; i++) c.line({{-20, i * 2.6f}, {54, i * 1.6f - 1}}, 0.9f, 0xFFF0DD);
    c.oval(-6 + 3 * sinf(t * 15), 5 * sinf(t * 15), 11, 11, 0xDCE3F5), c.oval(34 + 8 * sinf(t * 2), -1, 11, 11, 0xDCE3F5);
    crowd(c, t, 2.2f, 0x5C1440);
}

void comedy(const Stage& c, float t)                                            // the joke, the pause, the laugh
{
    static constexpr int16_t BRICKS[][2] = {{-140, -56}, {-96, -36}, {-148, -18}, {-112, 8}, {-62, -58}, {128, -54}, {146, -30}, {104, -14}, {142, 6}, {84, -60}, {-150, 34}, {150, 38}};
    c.at(0, 0);
    for (const auto& b : BRICKS) c.box(b[0], b[1], 32, 12, 2, 0xB34526);
    c.s.fade(0.85f), c.oval(6, 0, 190, 168, 0xF6A557), c.s.fade(1), c.box(0, 69, 340, 16, 0, 0x7E2F1C);
    static constexpr float HA[][2] = {{102, -12}, {-106, -8}, {126, -44}, {-128, 22}};      // not in the corner with the small face
    const float u = fmodf(t, 6.4f), laugh = part(u, 3.5f, 3.8f) - part(u, 6.0f, 6.4f), shaking = laugh > 0 ? sinf(t * 26) * 2 * laugh : 0, talks = 1 - ease(part(u, 2.6f, 2.85f)) + ease(part(u, 6.1f, 6.4f));
    c.line({{-34, 62}, {-34, 14}}, 3.6f, DARK), c.line({{-46, 63}, {-22, 63}}, 4, DARK);
    play(c, {.x = 24, .y = 4 - laugh * 4 + shaking * 0.5f, .turn = laugh > 0 ? 0.06f * sinf(t * 13) : 0.05f * sinf(t * 2), .eyes = laugh > 0.5f ? HAPPY_EYES : OPEN_EYES, .look_x = u < 1.4f ? -0.8f : u < 2.6f ? 0.8f : 0,
              .mouth = laugh > 0 ? 0.9f : u < 2.7f ? 0.15f + 0.5f * fabsf(sinf(t * 9)) : 0, .left = {-38, 26}, .right = {32 + 6 * talks, 46 - (22 - 8 * sinf(t * 5)) * talks}});
    microphone(c, -34, 8, -0.25f);
    for (int i = 0; i < 4; i++) {
        const float v = part(u, 3.6f + i * 0.3f, 4.1f + i * 0.3f), side = i % 2 ? 1 : -1;
        if (v > 0 && laugh > 0.05f) ha(c, HA[i][0], HA[i][1] - 4 * sinf(t * 8 + i), 1.05f * spring(v) * laugh, side * 0.18f, i > 1 ? WHITE : 0xFFE27A); else c.s.skip(5);
    }
    crowd(c, t, laugh > 0.3f ? 4 : 0.5f, 0x4E1A12);
}

void market(const Stage& c, float t)                                            // a stall under little lights, and it snows
{
    c.at(0, 0), c.box(0, 70, 340, 18, 0, 0xEAF6F2);
    Point wire[25];
    for (int i = 0; i < 25; i++) wire[i] = {-165 + i * 13.75f, -58 + 16 * hop(fmodf(i * 0.125f, 1))};
    c.s.line(wire, 25, 1.8f, 0x0A5546);
    for (int i = 0; i < 12; i++) c.oval(-151 + i * 27.5f, -50 + 15 * hop(fmodf(i * 0.25f + 0.125f, 1)), 9, 11, (int(t * 2) + i) % 4 ? LAMPS[i % 5] : 0xFFF6D8);
    snow(c, t, 16);
    for (float x : {-58.f, 74.f}) c.line({{x, -18}, {x, 62}}, 5, WOOD);
    play(c, {.x = 8, .y = 12, .turn = 0.04f * sinf(t * 2), .eyes = fmodf(t, 5) > 3 ? HAPPY_EYES : OPEN_EYES, .look_x = -0.7f, .mouth = 0.25f, .left = {-34, 34}, .right = {38, 10 + 7 * sinf(t * 6)}, .legs = false});
    c.at(0, 0), c.line({{-12, 36}, {8, 39}, {28, 36}}, 9, 0xE8443A), c.line({{20, 38}, {24, 50}}, 8, 0xE8443A);                      // a scarf
    c.box(8, 57, 146, 26, 4, 0xB5713F), c.box(8, 46, 154, 6, 2, 0xD9945C);
    for (int i = 0; i < 6; i++) c.box(-57 + i * 26.f, -20, 26.6f, 25, 0, i % 2 ? WHITE : 0xE8443A), c.oval(-57 + i * 26.f, -8, 26.6f, 15, i % 2 ? WHITE : 0xE8443A);
    for (int i = 0; i < 3; i++) c.oval(-48 + i * 13.f, 38, 14, 14, 0xFF9A2E);
    c.oval(-41, 28, 14, 14, 0xFFAE4A);
    c.box(66, 34, 24, 20, 3, 0x5AA9FF), c.box(66, 34, 5, 20, 0, WHITE), c.line({{59, 21}, {66, 25}, {73, 21}}, 3.4f, WHITE);
    const float x = hold(-190 + 40 * t, -190, -110);
    sheep(c, x, 46, 1.35f, 0, x < -110 ? t * 11 : 0), c.at(x + 22, 34 + 2 * sinf(t * 2)), c.line({{0, 0}, {5, -34}}, 1.4f, WHITE), c.oval(6, -46, 23, 27, 0xFF6FA8), c.oval(1, -51, 6, 8, 0xFFC4D6);
}

void drinks(const Stage& c, float t)                                            // cheers
{
    c.at(0, 0);
    for (int r = 0; r < 2; r++) {
        c.box(0, -28 + r * 40.f, 300, 4, 0, WOOD);
        for (int i = 0; i < 9; i++) { const float x = -134 + i * 33.f + r * 9; if (r && fabsf(x) < 100) { c.s.skip(2); continue; } c.box(x, -41 + r * 40.f, 11, 22, 3, LAMPS[(i * 2 + r) % 5]), c.box(x, -55 + r * 40.f, 4.6f, 10, 1, LAMPS[(i * 2 + r) % 5]); }
    }
    const float u = fmodf(t, 2.6f), meet = ease(part(u, 0.4f, 0.95f)) - ease(part(u, 1.3f, 1.9f)), clink = part(u, 0.95f, 1.5f);
    play(c, {.x = -58, .y = 0 - 3 * hop(clink), .turn = 0.1f * meet, .eyes = meet > 0.4f ? HAPPY_EYES : OPEN_EYES, .look_x = 0.9f, .mouth = 0.3f + 0.3f * meet, .left = {-26, 42}, .right = {34 + 10 * meet, 24 - 8 * meet}, .legs = false});
    c.at(64, 6 - 3 * hop(clink), 2.1f, -0.1f * meet), sheep_head(c, 0, 0, -1.4f), c.at(64, 40), c.box(0, 6, 44, 34, 14, WOOL), c.line({{-18, 2}, {-32 - 12 * meet, -8 - 8 * meet}}, 9, SKIN);
    for (int i = 0; i < 2; i++) {
        const float side = i ? 1 : -1, x = side * (20 - 9.5f * meet) + 2, y = 22 - 8 * meet;
        c.at(x, y, 1, side * 0.16f * meet);
        c.s.ring(side * 10, 1, 6.5f, 3, 0, 1, WHITE), c.box(0, 0, 18, 25, 4, 0xFFC94D), c.box(0, 3, 12, 14, 2, 0xF5A623), c.oval(-4, -13, 11, 9, WHITE), c.oval(4, -14, 12, 10, WHITE);
    }
    c.at(2, -8);
    for (int i = 0; i < 5; i++) {
        const float w = -PI / 2 + (i - 2) * 0.55f, r = 12 + 24 * clink;
        if (clink > 0 && clink < 1) c.s.fade(1 - clink), c.line({{r * cosf(w), r * sinf(w)}, {(r + 9) * cosf(w), (r + 9) * sinf(w)}}, 3.4f, WHITE), c.s.fade(1); else c.s.skip(1);
    }
    c.at(0, 0), c.box(0, 63, 340, 26, 0, WOOD), c.box(0, 51, 340, 6, 0, 0xB5713F);
}

void quiz(const Stage& c, float t)                                              // it knows the answer
{
    const float u = fmodf(t, 6), press = part(u, 2.6f, 2.8f) - part(u, 5.4f, 5.8f);
    c.at(0, 0);
    for (int i = 0; i < 10; i++) { const float a = i * PI / 5 + floorf(t * 1.5f) * 0.1f; c.s.fade(0.16f), c.shape({{0, 6}, {240 * cosf(a), 6 + 240 * sinf(a)}, {240 * cosf(a + 0.31f), 6 + 240 * sinf(a + 0.31f)}}, 0, WHITE), c.s.fade(1); }
    for (int i = 0; i < 4; i++) {
        static constexpr float AT[][2] = {{-128, 14}, {-80, -8}, {78, 14}, {126, -26}};    // the corner on the left belongs to the small face
        const float x = AT[i][0], y = AT[i][1] + 5 * sinf(t * 2 + i * 1.7f);
        c.at(x, y, 1, 0.2f * sinf(t * 1.5f + i)), c.s.text(0, 0, press > 0.3f ? "!" : "?", 36 + i % 2 * 10, press > 0.3f ? 0xFFE27A : i % 2 ? 0xBFF0C8 : WHITE, c.in);
    }
    play(c, {.x = 0, .y = 0 - 5 * press * hop(fmodf(t * 3, 1)), .turn = press > 0 ? 0.05f * sinf(t * 12) : 0, .eyes = press > 0.3f ? STAR_EYES : OPEN_EYES, .look_x = 0.7f * sinf(t * 1.6f), .look_y = -0.8f, .mouth = press > 0.3f ? 0.8f : 0,
              .left = press > 0.3f ? Point{-40, 2} : Point{-12, 22}, .right = u > 2.2f ? Point{24, 46} : Point{34, 34}, .legs = false, .light = press > 0.3f ? GOLD : 0x7CC8FF});
    c.at(0, 0), c.box(0, 66, 108, 28, 6, 0x1E5FC2), c.box(0, 53, 118, 7, 3, 0x5AA9FF), c.oval(26, 50 + 3 * press, 28, 13 - 4 * press, 0xE8443A), c.box(26, 52, 34, 5, 2, 0xC9D4FF);
    for (int i = 0; i < 5; i++) c.oval(-40 + i * 20.f, 65, 6, 6, (int(t * 5) + i) % 5 == 0 || press > 0.3f ? 0xFFE27A : 0x174C9C);
    if (press > 0.3f) confetti(c, t * 1.6f, 22); else c.s.skip(22);
}

void movie(const Stage& c, float t)                                             // popcorn, and glasses with two colors
{
    beam(c, 150, -66, -40, 74, 120, int(t * 7) * 37 % 11 ? 0.13f : 0.09f, 0xFFF3C4);
    c.at(0, 0), c.box(0, -61, 340, 20, 0, DARK);
    for (int i = 0; i < 15; i++) c.box(fmodf(i * 24 + t * 26, 360) - 180, -61, 12, 9, 2.5f, 0xE6EBFB);
    c.at(148, -40, 1, -0.5f), c.box(0, 0, 40, 22, 4, 0x39427A), c.oval(-22, 2, 12, 14, 0xFFF3C4), c.s.ring(-4, -20, 10, 4, 0, 1, 0x39427A), c.s.ring(14, -20, 10, 4, 0, 1, 0x39427A);
    c.at(0, 0);
    for (int i = 0; i < 4; i++) c.box(-126 + i * 84.f, 56, 74, 44, 14, 0x7A1F33);
    const float u = fmodf(t, 1.5f);
    play(c, {.x = 0, .y = -2, .turn = 0.03f * sinf(t * 1.4f), .eyes = OPEN_EYES, .look_x = 0.6f * sinf(t * 0.8f), .look_y = -0.5f, .mouth = u < 0.8f ? 0.9f : 0.25f + 0.25f * sinf(t * 16), .left = {-22, 40}, .right = {20, 44}, .legs = false});
    c.at(0, -2, 1, 0.03f * sinf(t * 1.4f)), c.s.fade(0.72f), c.box(-12.5f, -3.5f, 23, 18, 4, 0xE8443A), c.box(12.5f, -3.5f, 23, 18, 4, 0x2F7BE8), c.s.fade(1);
    for (int i = -1; i <= 1; i += 2) c.at(i * 12.5f, -5.5f), c.edge_box(24, 19, WHITE);
    c.at(0, 0), c.line({{-2, -6}, {2, -6}}, 3, WHITE);
    c.shape({{-24, 40}, {24, 40}, {18, 74}, {-18, 74}}, 3, WHITE), c.shape({{-14, 40}, {-5, 40}, {-4, 74}, {-11, 74}}, 0, 0xE8443A), c.shape({{5, 40}, {14, 40}, {11, 74}, {4, 74}}, 0, 0xE8443A);
    for (int i = 0; i < 7; i++) c.oval(-21 + i * 7.f, 38 - (i % 2) * 4, 11, 10, i % 3 ? 0xFFE9A8 : 0xFFD76E);
    if (u < 0.8f) { const float v = u / 0.8f; c.oval(12 - 12 * v, 32 - 21 * v - 30 * hop(v), 9, 8, 0xFFE9A8); } else c.s.skip(1);
    crowd(c, t, 0.15f, 0x0C0F20);
}

void theater(const Stage& c, float t)                                           // the curtain opens, and it takes a bow
{
    const float open = ease(part(t, 0.3f, 2.2f)), bow = hop(part(fmodf(t, 7), 3.4f, 4.8f));
    c.at(0, 0), c.box(0, 0, 340, 150, 0, 0x2A1030), beam(c, 0, -74, 0, 66, 92, 0.25f, 0xFFF0C8), c.box(0, 70, 340, 22, 0, 0xB5713F), c.s.fade(0.35f), c.oval(0, 63, 150, 16, 0xFFF0C8), c.s.fade(1);
    play(c, {.x = 0, .y = 2 + 7 * bow, .turn = 0.38f * bow, .eyes = bow > 0.3f ? SHUT_EYES : HAPPY_EYES, .mouth = 0, .left = {-24 - 8 * bow, 40}, .right = {36, 34 - 26 * bow}});
    c.at(-26 * bow * 0.2f + 4 * bow, -25 + 9 * bow, 1, 0.38f * bow), c.box(0, 0, 50, 6, 3, DARK), c.box(0, -14, 32, 26, 3, DARK), c.box(0, -5, 32, 6, 0, 0xE8443A);
    for (int i = 0; i < 4; i++) {                                               // roses for the actor
        const float u = part(fmodf(t, 7), 4.4f + i * 0.4f, 5.3f + i * 0.4f), x = (i % 2 ? 1 : -1) * (150 - (96 - i * 12) * u), y = 20 + 40 * u - 60 * hop(u);
        if (u <= 0) { c.s.skip(3); continue; }
        c.at(x, y, 1, (i % 2 ? -1 : 1) * (1.45f + 5 * (1 - u))), c.line({{0, 0}, {0, 16}}, 2.4f, 0x3FB565), c.oval(0, -3, 11, 11, 0xFF4F6E), c.oval(0, -4, 5, 5, 0xB92E52);
    }
    c.at(0, 0);
    for (int side = -1; side <= 1; side += 2) for (int i = 0; i < 5; i++) {
        const float wide = 34 - 16 * open, x = side * (165 - (i + 0.5f) * wide + 2 * sinf(t * 1.6f + i));
        c.box(x, -4, wide + 5, 150, wide * 0.42f, i % 2 ? 0xC22B49 : 0xA01E3B);          // wide enough to have no slit between two folds, however they swing
    }
    for (int i = 0; i < 8; i++) c.oval(-147 + i * 42.f, -64, 44, 30, i % 2 ? 0xC22B49 : 0xD63A58);
    c.box(0, -70, 340, 8, 0, GOLD);
}

void art(const Stage& c, float t)                                               // a self-portrait
{
    const float u = fmodf(t, 9);
    c.at(0, 0), c.box(0, 68, 340, 18, 0, 0x2A62B8);
    c.box(-112, -14, 62, 70, 3, GOLD), c.box(-112, -14, 50, 58, 1, 0xBFE6FF), c.at(-112, -8, 1.7f), sheep_head(c, 0, 0, 0.8f * sinf(t));
    c.at(0, 0), c.line({{70, 34}, {58, 64}}, 4.6f, WOOD), c.line({{100, 34}, {112, 64}}, 4.6f, WOOD), c.box(85, -8, 78, 82, 2, WHITE), c.box(85, 36, 88, 5, 1, WOOD);
    const float a = part(u, 0.6f, 2.0f), b = part(u, 2.2f, 3.0f), d = part(u, 3.2f, 4.0f), e = part(u, 4.2f, 5.0f);
    c.at(85, -8);
    if (a > 0) c.box(0, 0, 56 * ease(a), 42 * ease(a), 12 * a, DAY.back), c.s.ring(0, 0, 0, 0, 0, 0, DARK); else c.s.skip(2);
    if (b > 0) c.oval(-11, -3, 14 * b, 17 * b, DARK), c.oval(-9.5f, -6, 5 * b, 5 * b, WHITE); else c.s.skip(2);
    if (d > 0) c.oval(11, -3, 14 * d, 17 * d, DARK), c.oval(12.5f, -6, 5 * d, 5 * d, WHITE); else c.s.skip(2);
    if (e > 0) c.line({{-6, 10}, {-6 + 6 * e, 10 + 4 * e}, {-6 + 12 * e, 10 + 4 * e * (1 - e) * 2}}, 3, DARK); else c.s.skip(1);
    const Point tip = u < 2 ? Point{58 + 50 * sinf(t * 7) * 0.4f, -26 + 30 * a} : u < 3 ? Point{72, -10 + 4 * sinf(t * 12)} : u < 4 ? Point{94, -10 + 4 * sinf(t * 12)} : u < 5 ? Point{76 + 14 * e, 4} : Point{52, 26};
    play(c, {.x = -8, .y = 6, .turn = 0.04f * sinf(t * 2), .eyes = u > 5.4f ? HAPPY_EYES : OPEN_EYES, .look_x = 1, .look_y = -0.2f, .mouth = u > 5.4f ? 0.5f : 0, .left = {-24, 44}, .right = {tip.x * 0.62f + 6, tip.y * 0.7f + 6}});
    const Point hand = {-8 + tip.x * 0.62f + 6, 6 + tip.y * 0.7f + 6};
    c.at(0, 0), c.line({hand, tip}, 3.6f, 0xD9945C), c.oval(tip.x, tip.y, 8, 8, 0xE8443A);
    c.at(-14, -22, 1, -0.22f), c.oval(0, 0, 50, 18, 0xE8443A), c.line({{2, -8}, {4, -13}}, 3.4f, 0xE8443A);                        // a beret
    c.at(-38, 52, 1, -0.2f), c.oval(0, 0, 34, 22, 0xD9945C);
    for (int i = 0; i < 4; i++) c.oval(-10 + i * 7.f, -3 + i % 2 * 5, 6, 6, LAMPS[i]);
}

void sports(const Stage& c, float t)                                            // on the ice, and that is a pirouette
{
    c.at(0, 0);
    c.oval(-110, 40, 220, 92, 0xE8F5FF), c.oval(60, 44, 280, 86, 0xD3EBFF);
    for (int i = 0; i < 5; i++) { const float x = -138 + i * 70.f; c.shape({{x - 14, 24}, {x + 14, 24}, {x, -16.f - i % 2 * 9}}, 3, 0x2F8F6B), c.shape({{x - 11, 8}, {x + 11, 8}, {x, -26.f - i % 2 * 9}}, 3, 0x3FA97F), c.oval(x, -20 - i % 2 * 9, 10, 8, WHITE); }
    c.box(0, 52, 340, 56, 0, WHITE);
    const float u = fmodf(t, 8), turnt = part(u, 2.6f, 5.6f), a = turnt * PI * 6 * (2 - turnt), face = cosf(a), arms = ease(part(u, 2.3f, 2.6f)) - ease(part(u, 5.6f, 5.9f));
    const float in = 1 - part(u, 0, 2.6f), out = part(u, 5.6f, 8), x = 205 * out * out - (t < 8 ? 112 : 205) * in * in;            // it glides to a stop, and softly away again. The first time it is there from the beginning: nobody wants to look at an empty rink
    c.at(0, 0), c.line({{-165, 63}, {hold(x - 8, -165, 0), 63}}, 2, 0xBFDDF5), c.s.ring(2, 63, 0, 0, 0, 0, WHITE), c.oval(2, 64, 60 * turnt, 9 * turnt, 0xDDEEFB);
    const bool front = turnt <= 0 || turnt >= 1 || face > -0.15f;
    if (front) {
        const float spin = turnt > 0 && turnt < 1 ? sinf(a) : 0;
        play(c, {.x = x, .y = 0, .turn = turnt > 0 && turnt < 1 ? 0 : 0.1f, .eyes = turnt > 0 && turnt < 1 ? HAPPY_EYES : OPEN_EYES, .look_x = 1, .mouth = 0.3f, .left = {-42 + (30 - 20 * face) * arms, 22 - 56 * arms}, .right = {40 - (28 - 20 * face) * arms, 18 - 52 * arms + 4 * sinf(t * 3) * (1 - arms)}, .step = turnt > 0 && turnt < 1 ? 0 : t * 3});
        c.at(x, 0), c.line({{-14, 27}, {0, 30}, {14, 27}}, 8, 0xE8443A), c.line({{-12, 28}, {-30 - 8 * (turnt > 0 && turnt < 1 ? spin : 1), 30 + 5 * sinf(t * 9)}}, 7, 0xE8443A);
    } else {                                                                    // from behind there is no face
        c.at(x, 0), c.line({{-8, 44}, {-8, 57}}, 8, 0xAFBADB), c.line({{8, 44}, {8, 57}}, 8, 0xAFBADB), c.box(0, 36, 36, 25, 10, 0xDCE3F5), c.line({{-15, 32}, {-10, -34}}, 7.5f, 0xDCE3F5), c.line({{15, 32}, {10, -34}}, 7.5f, 0xDCE3F5);
        c.box(0, 0, 70, 53, 17, WHITE), c.box(0, 4, 34, 20, 5, 0xE6EBFB), c.line({{-14, 27}, {0, 30}, {14, 27}}, 8, 0xE8443A);
    }
    c.at(x, 0), c.line({{-16, 61}, {0, 61}}, 2.4f, 0x7F8CC4), c.line({{2, 61}, {18, 61}}, 2.4f, 0x7F8CC4);
    snow(c, t, 14);
}

void rocket(const Stage& c, float x, float y, float r, float t, Ink ink)        // one firework: it goes up, opens, and falls
{
    const float up = part(t, 0, 0.7f), open = part(t, 0.7f, 1.5f), fall = part(t, 1.5f, 2.4f);
    c.at(x, y);
    if (up < 1) { c.line({{0, 90 * (1 - up)}, {0, 90 * (1 - up) + 12}}, 2.6f, 0xFFE9B8), c.s.skip(10); return; }
    c.s.fade(1 - fall);
    const float a = r * ease(open), b = a * (0.45f + 0.5f * fall);
    for (int i = 0; i < 11; i++) { const float w = i * 2 * PI / 11, dy = 14 * fall * fall; c.line({{b * cosf(w), b * sinf(w) + dy}, {a * cosf(w), a * sinf(w) + dy * 1.4f}}, 3.2f, i % 2 ? ink : 0xFFF0C8); }
    c.s.fade(1);
}

void fireworks(const Stage& c, float t)                                         // over the town
{
    static constexpr float AT[][4] = {{-96, -22, 40, 0}, {6, -32, 34, 0.9f}, {104, -24, 42, 1.7f}, {-40, -40, 26, 2.3f}};
    for (int i = 0; i < 4; i++) rocket(c, AT[i][0], AT[i][1], AT[i][2], fmodf(t + 3.2f - AT[i][3], 3.2f), LAMPS[(i + int((t + 3.2f - AT[i][3]) / 3.2f)) % 5]);
    town(c, t, 0x2A2F66, 0x202452, 1, false);
    c.at(0, 0), c.box(-6, 74, 200, 16, 3, 0x0D1130);
    play(c, {.x = -32, .y = 30, .size = 0.72f, .turn = -0.08f, .eyes = OPEN_EYES, .look_x = 0.8f * sinf(t * 1.2f), .look_y = -1, .mouth = 0.55f, .left = {-38, 6}, .right = {30, 40}});
    party_hat(c, -28, 11, 0.95f, 0.05f, 0xFF6FA8);
    sheep(c, 36, 51, 1.25f, -0.12f, 0), party_hat(c, 56, 35, 0.75f, 0.2f, 0x3FD9B0);
    c.at(-59, 30);
    for (int i = 0; i < 6; i++) { const float w = i * PI / 3 + t * 5, r = 7 + 4 * sinf(t * 23 + i * 2); c.line({{3 * cosf(w), 3 * sinf(w)}, {r * cosf(w), r * sinf(w)}}, 2, 0xFFE27A); }
}

void karaoke(const Stage& c, float t)                                           // it hits every note, more or less
{
    c.at(0, 0);
    for (int i = 0; i < 5; i++) c.s.fade(0.25f), c.oval(-128 + i * 64.f, -44, 40 + 8 * sinf(t * 4 + i), 40 + 8 * sinf(t * 4 + i), LAMPS[(i + int(t * 2)) % 5]), c.s.fade(1);
    c.box(82, -14, 118, 66, 6, DARK), c.box(82, -14, 108, 56, 3, 0x2F4FA8);
    const float u = fmodf(t, 4), word = u * 1.5f;                               // the words on the TV, and the ball that jumps from one to the next
    for (int i = 0; i < 6; i++) { const float x = 45 + i % 3 * 36.f + (i > 2 ? 4 : 0); c.box(x, i < 3 ? -16 : 2, i % 2 ? 22 : 29, 8, 4, i <= word ? 0xFFE27A : 0xC9D4FF); }
    const int w = int(word) % 6;
    const float f = fmodf(word, 1), x0 = 45 + w % 3 * 36.f, x1 = w % 3 == 2 ? 45 : x0 + 36, y0 = w < 3 ? -27 : -9, y1 = w == 2 ? -9 : w == 5 ? -27 : y0;
    c.oval(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f - 11 * hop(f), 8, 8, 0xFF6FA8);
    c.box(0, 69, 340, 18, 0, 0x4E1C78);
    const float sing = 0.45f + 0.5f * fabsf(sinf(t * 3.1f)), lean = 0.1f * sinf(t * 2.2f);
    notes(c, -66, 6, t, 5);
    play(c, {.x = -62, .y = 4, .turn = lean, .eyes = fmodf(t, 5) > 1.2f ? SHUT_EYES : HAPPY_EYES, .mouth = sing, .left = {-42, 12 + 8 * sinf(t * 2.2f)}, .right = {21, 26}, .light = LAMPS[int(t * 2) % 5]});
    microphone(c, -62 + 15, 4 + 21, 0.5f + lean);
    for (int i = 0; i < 2; i++) { const float x = 58 + i * 54.f; sheep(c, x, 48 - 5 * hop(fmodf(t * 1.6f + i * 0.5f, 1)), 1.2f, 0.12f * sinf(t * 3 + i), 0); c.at(x + 14, 30, 1, 0.5f * sinf(t * 3.2f + i)), c.line({{0, 0}, {0, -22}}, 4.6f, i ? 0x3FD9B0 : 0xFFE27A); }
}

// ---------------------------------------------------------------- the must-try restaurant: a dark street, a neon sign, and under the lid is something very good
void dish(const Stage& c, Dish d, float x, float y, float t)                    // about 80 wide, it stands on (x, y)
{
    c.at(x, y);
    const float tall = ease(part(t, 2.15f, 2.45f));                             // what is taller than the lid waits until it is gone
    const auto plate = [&c] { c.oval(0, -4, 84, 15, 0xC9D4FF), c.oval(0, -6, 80, 12, WHITE); };
    const auto bowl = [&c](Ink body, Ink foot, Ink rim, Ink soup) { c.box(0, -2, 34, 6, 2, foot), c.shape({{-42, -28}, {42, -28}, {25, -3}, {-25, -3}}, 7, body), c.oval(0, -28, 86, 22, rim), c.oval(0, -28, 76, 16, soup); };
    switch (d) {
        case NOODLES: {
            const float lift = 8 + 7 * sinf(t * 2.2f);
            bowl(0xE8443A, 0xB92E3A, 0xFFF0DD, 0xF2B640), c.oval(-20, -29, 19, 11, WHITE), c.oval(-19, -29, 9, 6, 0xFF9A2E), c.oval(25, -30, 8, 4.5f, 0x3FB565), c.oval(17, -25, 7, 4, 0x3FB565), c.line({{-6, -33}, {2, -36}}, 3.4f, 0x2F6B4F);
            if (t > 2.3f) for (int i = 0; i < 4; i++) c.line({{4 + i * 4.f, -26}, {3 + i * 4.f + 2 * sinf(t * 5 + i), -34 - lift * 0.5f}, {6 + i * 3.f, -40 - lift}}, 2.8f, 0xFFE08A);
            else c.s.skip(4);
            if (t > 2.3f) c.line({{-4, -44 - lift}, {52, -58 - lift}}, 3, 0xD9945C), c.line({{-2, -39 - lift}, {52, -51 - lift}}, 3, 0xD9945C); else c.s.skip(2);
            break;
        }
        case DUMPLINGS:
            c.box(0, -11, 86, 22, 5, 0xD9A566), c.line({{-41, -13}, {41, -13}}, 2.4f, 0xB5814A), c.line({{-41, -6}, {41, -6}}, 2.4f, 0xB5814A);
            for (int i = 0; i < 3; i++) { const float dx = -26 + i * 26.f, up = 2 * hop(fmodf(t * 0.8f + i * 0.33f, 1)); c.oval(dx, -27 - up, 27, 21, 0xFFF6E6), c.line({{dx - 6, -33 - up}, {dx, -39 - up}, {dx + 6, -33 - up}}, 2, 0xE3CFAE), c.oval(dx, -38 - up, 6, 6, 0xFFF6E6); }
            break;
        case PIZZA_DISH:
            plate(), c.shape({{-38, -12}, {36, -34}, {40, -10}}, 4, 0xFFCF5C), c.line({{37, -36}, {42, -10}}, 9, 0xC9853F);
            c.oval(16, -20, 11, 8, 0xD9483B), c.oval(-4, -16, 10, 7, 0xD9483B), c.oval(26, -13, 9, 6, 0xD9483B), c.line({{-20, -11}, {-20, -5 + 2 * sinf(t * 3)}}, 4, 0xFFCF5C), c.line({{2, -10}, {2, -3 - 2 * sinf(t * 3)}}, 4, 0xFFCF5C);
            break;
        case SANDWICH:
            plate(), c.box(0, -13, 80, 14, 7, 0xD9945C), c.line({{-36, -20}, {-24, -17}, {-12, -21}, {0, -17}, {12, -21}, {24, -17}, {36, -20}}, 5.5f, 0x5DBB4B), c.box(0, -24, 72, 7, 3, 0xE8644A), c.line({{-32, -27}, {32, -27}}, 3.6f, 0xFFF0DD), c.box(0, -35, 80, 18, 9, 0xE8A865);
            for (int i = 0; i < 3; i++) c.line({{-24 + i * 22.f, -40}, {-14 + i * 22.f, -36}}, 2.4f, 0xC47A3C);
            break;
        case TACO:
            plate();
            for (int i = 0; i < 2; i++) { const float dx = -20 + i * 38.f; c.oval(dx, -20, 40, 34, 0xF0B041), c.line({{dx - 15, -26}, {dx - 7, -33}, {dx, -28}, {dx + 7, -34}, {dx + 15, -27}}, 7, 0x5DBB4B), c.oval(dx - 6, -30, 8, 8, 0xE8443A), c.oval(dx + 8, -30, 8, 8, 0xE8443A), c.oval(dx + 3, -15, 42, 26, 0xFFC95A); }
            break;
        case SEAFOOD:                                                           // a crab, and it waves as soon as it is found
            plate();
            for (int i = -1; i <= 1; i += 2) {
                const float x = i * (24 + 10 * tall), y = -24 - (19 + 3 * sinf(t * 6 + i)) * tall;
                c.line({{i * 20.f, -20}, {x, -24 - 2 * tall}, {x, y + 5 * tall}}, 5, 0xE8443A), c.oval(x, y, 17, 14, 0xE8443A), c.line({{x, y - 1}, {x, y - 6}}, 3, 0x8C1F22), c.line({{i * 14.f, -12}, {i * 32.f, -9}}, 4, 0xC9302E);
            }
            c.oval(0, -19, 50, 28, 0xE8443A), c.oval(-7, -33, 10, 10, WHITE), c.oval(7, -33, 10, 10, WHITE), c.oval(-6, -33, 5, 5, DARK), c.oval(8, -33, 5, 5, DARK), c.line({{-6, -17}, {0, -14}, {6, -17}}, 2.4f, 0x8C1F22);
            break;
        case SUSHI: {                                                           // two rolls and one with salmon, and that one is happy
            c.line({{-28, -4}, {-28, -1}}, 7, 0x7A3F26), c.line({{28, -4}, {28, -1}}, 7, 0x7A3F26), c.box(0, -9, 92, 9, 3, 0xC27A45);
            for (int i = 0; i < 2; i++) {
                const float dx = -32 + i * 25.f, up = 4 * hop(fmodf(t * 0.8f + i * 0.33f, 1));
                c.oval(dx, -25 - up, 25, 25, 0x17352F), c.oval(dx, -25 - up, 18, 18, 0xFFF6E6), c.oval(dx, -25 - up, 9, 9, i ? 0x5DBB4B : 0xFF7A4A);
            }
            const float up = 4 * hop(fmodf(t * 0.8f + 0.66f, 1)) * tall;
            c.box(25, -21 - up, 40, 17, 8, 0xFFF6E6), c.line({{10, -32 - up}, {25, -35 - up}, {41, -31 - up}}, 11, 0xFF8A4C);
            for (int i = 0; i < 3; i++) c.line({{15 + i * 9.f, -37 - up}, {13 + i * 9.f, -30 - up}}, 2.2f, 0xFFD0AE);
            c.oval(19, -21 - up, 3.6f, 4.6f, DARK), c.oval(31, -21 - up, 3.6f, 4.6f, DARK), c.line({{22, -18 - up}, {25, -16 - up}, {28, -18 - up}}, 2, DARK);
            break;
        }
        case STEW:
            bowl(0x2F7BE8, 0x1E57B5, 0x8FC5FF, 0xB5541F);
            for (int i = 0; i < 5; i++) c.oval(-25 + i * 11.f, -29 + i % 2 * 4, 12, 7, i % 3 == 0 ? 0xFFC95A : i % 3 == 1 ? 0x5DBB4B : 0xF2E3C4);
            c.line({{24, -28}, {24 + 20 * tall, -28 - 28 * tall}}, 4.4f, 0xC9D4FF);
            break;
        default:
            plate(), c.oval(-22, -16, 32, 20, WHITE), c.line({{-2, -14}, {30, -18}}, 13, 0x9C4A22), c.line({{0, -24}, {28, -28}}, 11, 0xB5622E), c.oval(-24, -20, 12, 6, 0x5DBB4B), c.line({{2, -27}, {26, -30}}, 2.4f, 0xE8A865), c.oval(36, -10, 10, 8, 0xE8443A);
    }
}

void spot(const Stage& c, Dish d, float t)
{
    static constexpr int16_t BRICKS[][2] = {{-30, -58}, {8, -44}, {-14, -16}, {44, -60}, {142, -52}, {118, -30}, {146, -4}, {24, -14}, {-150, 2}};
    c.at(0, 0);
    for (const auto& b : BRICKS) c.box(b[0], b[1], 28, 11, 2, 0x562250);
    const bool bright = neon_on(t);
    c.s.fade(bright ? 0.5f : 0.08f), c.s.cloud(-24, -45, 200, 82, 0xFF4F9A), c.s.fade(1);
    static constexpr Point SIGN[] = {{-92, -64}, {44, -64}, {44, -26}, {-92, -26}};
    c.s.edge(SIGN, 4, 3.4f, bright ? 0xFF7FB9 : 0x7A3460);
    const float lift = ease(part(t, 1.9f, 2.6f)), wow = part(t, 2.4f, 2.8f), burst = part(t, 2.2f, 2.9f);
    c.at(0, 0), c.s.fade(0.6f * lift), c.s.cloud(-60, 24, 200, 120, 0xFF9A3D), c.s.fade(1);                     // as if the light came out of the food
    for (int i = 0; i < 9; i++) {
        const float w = PI * (i + 0.5f) / 9, r = 44 + 30 * ease(burst), l = 16 * hop(burst);
        if (burst > 0 && burst < 1) c.s.fade(1 - burst * burst), c.line({{-60 - r * cosf(w), 42 - r * sinf(w)}, {-60 - (r + l) * cosf(w), 42 - (r + l) * sinf(w)}}, 3.4f, i % 2 ? GOLD : 0xFFF0C8), c.s.fade(1); else c.s.skip(1);
    }
    c.at(0, 0), c.box(0, 66, 340, 24, 0, 0x2A0F28), c.box(0, 57, 340, 9, 0, 0xB5713F), c.box(0, 63, 340, 5, 0, WOOD);
    const float bite = t < 4.6f ? 3 : fmodf(t - 4.6f, 3.4f), chew = ease(part(bite, 0, 0.25f)) - ease(part(bite, 1.6f, 1.85f)), take = ease(part(t, 1.85f, 2.1f));       // the fork goes to the mouth and back
    const Point fork = {-22 - 20 * take + 26 * chew, 16 + 20 * take - 3 * chew};
    dish(c, d, -60, 54, t);
    for (int i = 0; i < 3; i++) {                                               // it smells wonderful (sushi is cold)
        const float u = fmodf(t * 0.5f + i * 0.33f, 1), x = -80 + i * 20.f;
        if (lift > 0.9f && d != SUSHI) c.at(0, 0), c.s.fade(0.55f * hop(u)), c.line({{x, 13 - 26 * u}, {x + 3.4f, 8 - 26 * u}, {x + 3.4f, 4 - 26 * u}, {x - 1.4f, -1 - 26 * u}, {x - 1.4f, -5 - 26 * u}, {x + 2, -10 - 26 * u}}, 4.2f, WHITE), c.s.fade(1); else c.s.skip(1);
    }
    if (lift < 1) {
        c.at(-60 - 20 * lift, 54 - 96 * lift, 1, -0.5f * lift), c.s.fade(1 - part(lift, 0.7f, 1));
        c.oval(0, -62, 12, 12, 0x9FB0E6), c.shape({{-48, -4}, {-48, -14}, {-45, -27}, {-37, -41}, {-26, -51}, {-13, -57}, {0, -59}, {13, -57}, {26, -51}, {37, -41}, {45, -27}, {48, -14}, {48, -4}}, 6, 0xC9D4FF), c.shape({{-34, -14}, {-32, -28}, {-24, -40}, {-15, -46}, {-20, -30}, {-24, -14}}, 3, 0xF3F6FF), c.box(0, -3, 106, 8, 3.5f, 0x9FB0E6), c.s.fade(1);
    } else c.s.skip(4);
    const float look = t < 0.9f ? -1 : t < 1.7f ? 1 : -0.9f;                    // psst! Nobody else should hear it
    play(c, {.x = 82, .y = 8 - 6 * hop(wow) - 1.5f * chew * fabsf(sinf(t * 9)), .turn = -0.05f + 0.03f * sinf(t * 2), .eyes = t < 2.3f ? OPEN_EYES : chew > 0.5f ? HAPPY_EYES : fmodf(t, 6.8f) < 4 ? STAR_EYES : HEART_EYES, .look_x = look,
              .mouth = t < 1.8f ? 0 : chew > 0.9f ? 0.25f + 0.2f * sinf(t * 14) : 0.6f, .left = fork, .right = {26, 42}, .legs = false, .light = 0xFF7FB9});
    if (take > 0) { c.at(82 + fork.x, 6 + fork.y, 1, 0.5f - take + chew), c.line({{0, 6}, {0, -14}}, 3.4f, 0xC9D4FF), c.line({{-5, -24}, {-5, -16}, {0, -13}, {5, -16}, {5, -24}}, 2.6f, 0xC9D4FF), c.line({{0, -24}, {0, -14}}, 2.6f, 0xC9D4FF); } else c.s.skip(3);
}
}  // namespace

// ----------------------------------------------------------------
template <class T, int N> static T named(const char* const (&names)[N], const char* name, T other)
{
    for (int i = 0; i < N; i++) if (!strcmp(names[i], name)) return T(i);
    return other;
}
Show show_named(const char* name) { return named(SHOW_NAMES, name, PARTY_SHOW); }
Dish dish_named(const char* name) { return named(DISH_NAMES, name, GRILL); }
Ink show_ink(Show s) { return BACKS[s]; }
bool neon_on(float t)
{
    return (t > 0.9f || (t > 0.25f && t < 0.34f) || (t > 0.5f && t < 0.62f)) && fmodf(t, 5.3f) > 0.12f;
}

static void act(const Stage& c, Show show, Dish d, float t)
{
    switch (show) {
        case PARTY_SHOW: party(c, t); break;
        case MUSIC_SHOW: music(c, t); break;
        case COMEDY_SHOW: comedy(c, t); break;
        case MARKET_SHOW: market(c, t); break;
        case DRINKS_SHOW: drinks(c, t); break;
        case QUIZ_SHOW: quiz(c, t); break;
        case MOVIE_SHOW: movie(c, t); break;
        case THEATER_SHOW: theater(c, t); break;
        case ART_SHOW: art(c, t); break;
        case SPORTS_SHOW: sports(c, t); break;
        case FIREWORKS_SHOW: fireworks(c, t); break;
        case KARAOKE_SHOW: karaoke(c, t); break;
        default: spot(c, d, t);
    }
}

static void at_night(Scene& s, const Look& l, float w, float h)                // somebody woke up in the dark
{
    if (!l.light) s.place(0, 0), s.fade(0.5f), s.box(w / 2, h / 2, w + 4, h + 4, 0, l.back), s.fade(1);
}

void draw_poster(Scene& s, const Look& l, Show show, Dish d, float t)
{
    act({s, POSTER_W / 2, POSTER_H / 2, 1}, show, d, floorf(t * 15) / 15);      // fifteen pictures a second are enough for a cartoon
    at_night(s, l, POSTER_W, POSTER_H);
}

void draw_stamp(Scene& s, const Look& l, int w, int h, Show show)
{
    struct Cut { float x, y, size, t; };                                        // what of the scene is in the middle, how big, and the best moment of it
    static constexpr Cut CUTS[SHOWS] = {{0, 12, 0.56f, 1.6f}, {12, 14, 0.56f, 1.6f}, {8, 14, 0.56f, 4.6f}, {0, 6, 0.56f, 1.6f}, {-40, 12, 0.56f, 1.6f}, {0, 10, 0.56f, 1.6f}, {0, 10, 0.56f, 1.6f},
                                        {0, 6, 0.56f, 3}, {24, 10, 0.44f, 5.6f}, {0, 16, 0.56f, 2.5f}, {-36, 10, 0.56f, 2}, {-52, 10, 0.56f, 1.6f}, {10, 6, 0.4f, 5}};
    const Cut& u = CUTS[show];
    s.place(0, 0);
    const int in = s.box(w / 2.f, h / 2.f, float(w), float(h), 12, show_ink(show));
    act({s, w / 2 - u.x * u.size, h / 2 - u.y * u.size, u.size, in}, show, NOODLES, u.t);
    if (!l.light) s.place(0, 0), s.fade(0.5f), s.box(w / 2.f, h / 2.f, float(w), float(h), 12, l.card), s.fade(1);
}

void draw_calm(Scene& s, const Look& l, float x, float y, float breath)
{
    constexpr Ink LEG = 0xAFBADB;
    const float r = 100 + 34 * breath, up = -4 * breath;
    s.place(x, y);
    s.oval(0, 0, r + 26, r + 26, mix(l.back, tint::ORANGE, l.light ? 0.12f : 0.07f)), s.oval(0, 0, r, r, mix(l.back, tint::ORANGE, l.light ? 0.26f : 0.14f));
    const Stage c = {s, x, y - 14 + up, 1};
    c.at(0, 0), c.line({{-31, 50}, {-8, 57}, {20, 53}}, 10, LEG), c.line({{31, 50}, {8, 57}, {-20, 53}}, 10, LEG);
    play(c, {.eyes = SHUT_EYES, .left = {-30, 44}, .right = {30, 44}, .legs = false, .light = 0xFFC94D});
    if (!l.light) s.place(0, 0), s.fade(0.45f), s.box(x, y, 190, 190, 0, l.back), s.fade(1);
}

}  // namespace boop
