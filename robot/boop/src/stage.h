// stage.h - a tiny theater for cartoons. Boop's dreams (sleep.cpp) and the posters for the weekend (posters.cpp) are played on it.
//
// Every piece is a function of the time t: no memory, no state. So any moment can be drawn at once, and a test can look at all of them.
#pragma once
#include <cmath>
#include <initializer_list>
#include "look.h"
#include "scene.h"

namespace boop {

constexpr float PI = 3.14159265f;
constexpr Ink WHITE = 0xFFFFFF, WOOL = 0xE6EBFB, SKIN = 0x3A4263, DARK = 0x141A2C, SHINE = 0xA9CBFF;

inline float hold(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
inline float ease(float t) { t = hold(t, 0, 1); return t * t * (3 - 2 * t); }
inline float part(float t, float from, float to) { return hold((t - from) / (to - from), 0, 1); }                  // how far it is between two moments
inline float hop(float t) { return t <= 0 || t >= 1 ? 0 : 4 * t * (1 - t); }                                       // up and down again
inline float spring(float t) { return t <= 0 ? 0 : t >= 1 ? 1 : 1 - cosf(t * 9.4f) * expf(-t * 5) * (1 - t); }     // arrives a bit too far, and back
inline float toward(float now, float want, float step) { return now < want ? (now + step > want ? want : now + step) : now - step < want ? want : now - step; }

struct Stage {
    Scene& s;
    float x, y, k;                                                              // where (0, 0) of the stage is, and its size
    int in = -1;                                                                // a shape that cuts off what leaves the stage
    void at(float px, float py, float size = 1, float turn = 0) const { s.place(x + px * k, y + py * k, k * size, turn); }
    void oval(float px, float py, float w, float h, Ink c) const { s.oval(px, py, w, h, c, in); }
    void box(float px, float py, float w, float h, float round, Ink c) const { s.box(px, py, w, h, round, c, in); }
    void line(std::initializer_list<Point> p, float w, Ink c) const { s.line(p.begin(), int(p.size()), w, c, in); }
    void shape(std::initializer_list<Point> p, float round, Ink c) const { s.shape(p.begin(), int(p.size()), round, c, in); }
    void edge_box(float w, float h, Ink c) const { const Point p[] = {{-w / 2, -h / 2}, {w / 2, -h / 2}, {w / 2, h / 2}, {-w / 2, h / 2}}; s.edge(p, 4, 2.6f, c); }      // a frame around (0, 0)
};

// ---------------------------------------------------------------- who plays
void sheep(const Stage& c, float x, float y, float size, float turn, float walk, bool sleeps = false);             // from the side, it looks to the right
void sheep_head(const Stage& c, float x, float y, float look);                                                     // from the front, at the place where the last at() was
void small_boop(const Stage& c, float x, float y, float size, float turn, float run, float mouth, bool happy);

enum Eyes : uint8_t { OPEN_EYES, HAPPY_EYES, SHUT_EYES, STAR_EYES, HEART_EYES, SUNGLASSES };
struct Actor {                                                                  // Boop with arms and legs, about 68 wide and 86 high; (0, 0) is the middle of its head
    float x = 0, y = 0, size = 1, turn = 0;
    Eyes eyes = OPEN_EYES;
    float look_x = 0, look_y = 0;                                               // -1 to 1
    float mouth = 0;                                                            // 0 smiles, 1 wide open
    Point left = {-27, 44}, right = {27, 44};                                   // its hands
    float step = 0;                                                             // the legs walk
    bool legs = true;
    Ink light = 0x7CC8FF;                                                       // the little lamps on its body
};
void play(const Stage& c, const Actor& a);

}  // namespace boop
