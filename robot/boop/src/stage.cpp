// stage.cpp - see stage.h
#include "stage.h"

namespace boop {

// ---------------------------------------------------------------- sheep and a small Boop
void sheep(const Stage& c, float x, float y, float size, float turn, float walk, bool sleeps)                      // 7 shapes, it looks to the right
{
    c.at(x, y, size, turn);
    const float a = 3.4f * sinf(walk);
    if (sleeps) c.s.skip(2);
    else c.line({{-7, 4}, {-7 + a, 14}}, 3.4f, SKIN), c.line({{6, 4}, {6 - a, 14}}, 3.4f, SKIN);
    c.line({{-11, 0}, {-8, -7}, {-2, -5}, {2, -9}, {8, -6}, {11, 1}, {4, 3}, {-3, 4}, {-10, 4}}, 10.5f, WOOL);
    c.line({{10, -10}, {5, -7}}, 4.4f, SKIN);
    c.oval(15, -5, 12, 14, SKIN);
    if (sleeps) c.line({{14.5f, -5}, {17, -4}, {19.5f, -5}}, 1.6f, WHITE), c.s.skip(1);
    else c.oval(17, -7, 5, 5.6f, WHITE), c.oval(18.2f, -6.6f, 2.4f, 3, DARK);
}

void sheep_head(const Stage& c, float x, float y, float look)                   // 6 shapes: from the front, in a window
{
    c.oval(x, y - 3, 20, 14, WOOL), c.line({{x - 9, y + 1}, {x, y - 1}, {x + 9, y + 1}}, 4, SKIN), c.oval(x, y + 3, 13, 13, SKIN);
    c.oval(x - 3 + look, y + 1.5f, 4, 4.8f, WHITE), c.oval(x + 3 + look, y + 1.5f, 4, 4.8f, WHITE);
    c.oval(x, y - 5.5f, 12, 7, WOOL);
}

void small_boop(const Stage& c, float x, float y, float size, float turn, float run, float mouth, bool happy)              // 9 shapes
{
    c.at(x, y, size, turn);
    const float a = 4 * sinf(run);
    c.line({{-3.5f, 15}, {-3.5f + a, 22}}, 3.6f, 0x8D98B8), c.line({{3.5f, 15}, {3.5f - a, 22}}, 3.6f, 0x8D98B8);
    c.box(0, 13, 15, 10, 4, 0xB9C3DC);
    c.box(0, 0, 30, 23, 8, WHITE), c.box(0, 0.5f, 25, 17, 5.5f, DAY.back);
    if (happy) c.line({{-8, 0}, {-5.5f, -2.6f}, {-3, 0}}, 1.9f, DAY.line), c.line({{3, 0}, {5.5f, -2.6f}, {8, 0}}, 1.9f, DAY.line);
    else c.oval(-5, -1.5f, 4.6f, 6, DAY.line), c.oval(6, -1.5f, 4.6f, 6, DAY.line);
    if (mouth > 0.08f) c.oval(0.5f, 4.6f, 4 + 3 * mouth, 1.5f + 6 * mouth, 0xC03A5C); else c.line({{-2, 4}, {0.5f, 5}, {3, 4}}, 1.6f, DAY.line);
    c.s.skip(1);
}

// ---------------------------------------------------------------- Boop, big enough for a poster
void play(const Stage& c, const Actor& a)
{
    constexpr Ink BODY = 0xDCE3F5, LEG = 0xAFBADB, FRAME = 0x1B2036, INK = 0x232845;
    c.at(a.x, a.y, a.size, a.turn);
    if (a.legs) {
        const float w = 6 * sinf(a.step);
        c.line({{-8, 44}, {-8 + w, 57 - fabsf(w) * 0.3f}}, 8, LEG), c.line({{8, 44}, {8 - w, 57 - fabsf(w) * 0.3f}}, 8, LEG);
    }
    c.box(0, 36, 36, 25, 10, BODY);
    for (int i = -1; i <= 1; i++) c.oval(i * 7.f, 40, 4.2f, 4.2f, a.light);
    c.line({{-15, 32}, a.left}, 7.5f, BODY), c.line({{15, 32}, a.right}, 7.5f, BODY);
    c.box(0, 0, 70, 53, 17, WHITE), c.box(0, 0.5f, 61, 43, 13, FRAME), c.box(0, 0.5f, 56, 38, 10.5f, DAY.back);
    c.oval(-20.5f, 9, 9, 5.5f, 0xFFA6B4), c.oval(20.5f, 9, 9, 5.5f, 0xFFA6B4);
    const float lx = a.look_x * 2.6f, ly = a.look_y * 2.2f;
    for (int i = -1; i <= 1; i += 2) {
        const float x = i * 12.5f, y = -3.5f;
        switch (a.eyes) {
            case OPEN_EYES: c.oval(x, y, 18, 20.5f, INK), c.oval(x, y + 0.4f, 14.6f, 17, WHITE), c.oval(x + lx, y + 0.8f + ly, 10.6f, 13, INK), c.oval(x + lx + 1.6f, y - 2.4f + ly, 4.4f, 4.8f, WHITE); break;
            case HAPPY_EYES: c.line({{x - 6, y + 3}, {x, y - 3.5f}, {x + 6, y + 3}}, 4, INK), c.s.skip(3); break;
            case SHUT_EYES: c.line({{x - 6.5f, y - 1}, {x, y + 3}, {x + 6.5f, y - 1}}, 3.6f, INK), c.s.skip(3); break;
            case STAR_EYES: c.s.spark(x, y, 25, 0.42f, 0, 0xFFA51E), c.s.spark(x, y, 14, 0.42f, 0, 0xFFE27A), c.s.skip(2); break;
            case HEART_EYES: c.s.heart(x, y, 18, 0, 0xFF4F81, c.in), c.oval(x - 3, y - 3, 3.6f, 3.6f, 0xFFC4D6), c.s.skip(2); break;
            case SUNGLASSES: c.box(x, y - 0.5f, 23, 15, 6, DARK), c.line({{x - 5, y - 3.5f}, {x - 1, y + 2.5f}}, 2.4f, 0x5C6BA8), c.s.skip(2); break;
        }
    }
    if (a.eyes == SUNGLASSES) c.line({{-24, -8}, {24, -8}}, 3.4f, DARK); else c.s.skip(1);
    if (a.mouth > 0.06f) c.oval(0.5f, 11.5f, 7 + 3 * a.mouth, 2.5f + 10 * a.mouth, 0xB92E52); else c.line({{-4, 10}, {0, 12.6f}, {4, 10}}, 2.8f, INK);
}

}  // namespace boop
