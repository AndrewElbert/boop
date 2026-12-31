// boxes.cpp - are the boxes in his pictures where they belong? His painter reckons for every row where a box begins and where it is full, and asks only the points between them.
// Here every point is asked, one by one and the slow way: how far is it from the edge of the box, and what color does it get for that? Both pictures must be the same.
// test_boxes.py builds and runs it.   boxes HOW_MANY SEED [wrong]      with "wrong" the slow way has a box that is a quarter of a pixel wider, and that must be found
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

#include "scene.h"
using namespace boop;

namespace {
constexpr int W = 160, H = 120;
std::mt19937 dice;
float any(float a, float b) { return a + (b - a) * float(dice() % 100001) / 100000; }
bool luck(int percent) { return int(dice() % 100) < percent; }
float eighth(float v) { return std::round(v * 8) / 8; }                         // places and half sizes go in steps of an eighth of a pixel, so that slow things are not painted anew all the time
int part(Ink c, int k) { return int(c >> (16 - 8 * k) & 255); }                 // red, green, blue
}  // namespace

int main(int argc, char** argv)
{
    const int how_many = argc > 1 ? atoi(argv[1]) : 1000;
    dice.seed(argc > 2 ? unsigned(atoi(argv[2])) : 1u);
    const float mistake = argc > 3 && !strcmp(argv[3], "wrong") ? 0.25f : 0;
    static Scene s;
    std::vector<uint16_t> px(W * H), again;
    long points = 0, edges = 0, wrong = 0, other = 0;
    for (int n = 0; n < how_many; n++) {
        const float x = eighth(any(-20, W + 20)), y = eighth(any(-20, H + 20)), scale = luck(30) ? 1 : any(0.3f, 2.2f), turn = luck(30) ? 0 : luck(60) ? any(-0.35f, 0.35f) : any(-7, 7), alpha = luck(25) ? any(0.05f, 1) : 1;
        const float bx = eighth(any(-15, 15)), by = eighth(any(-15, 15)), top = luck(40) ? 8 : luck(20) ? 200 : 60, hw = eighth(any(0.25f, top)), hh = eighth(any(0.25f, top)), least = std::min(hw, hh);
        const float round = std::min(luck(20) ? any(0, 0.6f) : luck(30) ? least : any(0, least), least);                                     // sharp corners, round ends, and all between them
        const Ink back = dice() & 0xFFFFFF, ink = dice() & 0xFFFFFF;
        s.begin(W, H, back), s.place(x, y, scale, turn), s.fade(alpha), s.box(bx, by, hw * 2, hh * 2, round, ink);
        const int high = 1 + int(dice() % 25);                                  // strips of every height: a box looks the same however it is cut
        for (int from = 0; from < H; from += high) { const Area strip{0, from, W, std::min(from + high, H)}; Picture pic{px.data() + from * W, false, W, strip}; s.paint(pic, strip); }
        const float around = std::hypot(hw, hh) * scale;                        // it lies somewhere in here
        for (int k = 0; k < 12; k++) {                                          // and when only a piece of it is painted anew, as it happens all the time, every point must come out the same
            const Area all{0, 0, W, H}, piece = Area{int(x + any(-1, 1) * around), int(y - around), W, int(y + any(-0.5f, 1) * around)}.cut(all);
            if (piece.empty()) continue;
            again.assign(W * H, 0);
            Picture pic{again.data(), false, W, all}; s.paint(pic, piece);
            for (int j = piece.y0; j < piece.y1; j++) for (int i = piece.x0; i < piece.x1; i++) if (again[size_t(j * W + i)] != px[size_t(j * W + i)] && other++ < 5) printf("box %d, turned %.2f: point %d %d changes when only a piece is painted anew\n", n, double(turn), i, j);
        }

        const float cs = std::cos(turn), sn = std::sin(turn);
        for (int i = 0; i < W * H; i++) {
            const float dx = float(i % W) + 0.5f - x, dy = float(i / W) + 0.5f - y;
            const float u = std::fabs((dx * cs + dy * sn) / scale - bx) - hw - mistake + round, v = std::fabs((dy * cs - dx * sn) / scale - by) - hh + round;
            const float far = ((u > 0 && v > 0 ? std::hypot(u, v) : std::max(u, v)) - round) * scale;                       // from its edge, in pixels. Less than nothing: the point lies inside
            const float much = std::clamp(0.5f - far, 0.f, 1.f) * alpha;
            points++, edges += much > 0 && much < alpha;
            for (int k = 0; k < 3; k++) {                                       // red and blue have 32 steps on his glass, green has 64, and what lies between two of them goes to the lower one
                const float step = k == 1 ? 4 : 8, last = k == 1 ? 63 : 31, is = float(k == 0 ? px[size_t(i)] >> 11 : k == 1 ? px[size_t(i)] >> 5 & 63 : px[size_t(i)] & 31);
                const float under = std::floor(float(part(back, k)) / step) * 255 / last, should = (under + (float(part(ink, k)) - under) * much) / step - 0.5f;
                if (std::fabs(is - should) < 1.1f) continue;
                if (wrong++ < 5) printf("box %d, turned %.2f, %.2f x %.2f, round %.2f, times %.2f: point %d %d, color %d is %.0f and should be %.1f\n", n, double(turn), double(hw * 2), double(hh * 2), double(round), double(scale), i % W, i / W, k, double(is), double(should));
                break;
            }
        }
    }
    printf("%d boxes, %ld points, %ld of them on an edge, %ld wrong, %ld change when a piece is painted anew\n", how_many, points, edges, wrong, other);
    return wrong > 0 || other > 0;
}
