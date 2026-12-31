// eyes_sight.cpp - boop/firmware/robot/sight.h against the slow and simple way to say the same. Built and run by test_eyes.py.
#include "sight.h"

#include <chrono>
#include <cstdio>
#include <vector>

using boop_robot::Sight;
static int bad = 0;
static void check(const char* name, bool ok, int a = 0, int b = 0) { bad += !ok, printf("%s%s%s\n", ok ? "ok    " : "WRONG ", name, ok ? "" : (" (" + std::to_string(a) + ", " + std::to_string(b) + ")").c_str()); }

struct Camera {                                             // a picture as the camera sends it: how blue, light, how red, light
    std::vector<uint8_t> px = std::vector<uint8_t>(Sight::WHOLE);
    uint32_t dice = 7;
    uint8_t& light(int x, int y) { return px[size_t(y * Sight::ROW + x * 2 + 1)]; }
    void room(int bright, int noise)                        // a wall that gets darker to the right
    {
        for (int y = 0; y < Sight::H; y++) for (int x = 0; x < Sight::W; x++) {
            dice ^= dice << 13, dice ^= dice >> 17, dice ^= dice << 5;
            const int v = bright - x * bright / 640 + (noise ? int(dice % uint32_t(2 * noise + 1)) - noise : 0);
            light(x, y) = uint8_t(v < 0 ? 0 : v > 255 ? 255 : v), px[size_t(y * Sight::ROW + x * 2)] = uint8_t(100 + (x / 2 * 3 + y) % 50);
        }
    }
    void block(int x0, int y0, int w, int h, int v) { for (int y = y0; y < y0 + h; y++) for (int x = x0; x < x0 + w; x++) light(x, y) = uint8_t(v); }
    int show(Sight& s, size_t piece = Sight::ROW * 12) { int taken = 0; for (size_t at = 0; at < px.size(); at += piece) taken += s.strip(px.data() + at, at, piece); return taken; }
};

int main()
{
    Camera c;
    Sight s;
    c.room(160, 9);
    check("nobody has asked: every strip goes where it always goes", c.show(s) == 0 && !s.ready());
    for (int how = 0; how < Sight::HOWS; how++) for (const size_t piece : {size_t(Sight::ROW * 12), size_t(Sight::ROW * 24), size_t(Sight::ROW * 2)}) {
        const auto h = Sight::How(how);
        std::vector<uint8_t> out(Sight::bytes(h) + 8, 77);
        s.ask(h, out.data(), 61, 200);                      // a corner that is not allowed: 60 and 120 are
        const int taken = c.show(s, piece);
        int wrong = 0;
        for (int y = 0; y < Sight::high(h); y++) for (int x = 0; x < Sight::wide(h); x++) {
            if (h == Sight::COLOR) { wrong += memcmp(&out[size_t(y * Sight::ROW + x * 2)], &c.px[size_t(y * Sight::ROW + x * 2)], 2) != 0; continue; }
            const int left = 60, top = h == Sight::TALL ? 80 : 120;                  // the lowest corner that is allowed
            const int want = h == Sight::WIDE ? (c.light(2 * x, 2 * y) + c.light(2 * x + 1, 2 * y) + c.light(2 * x, 2 * y + 1) + c.light(2 * x + 1, 2 * y + 1)) / 4 : Sight::window(h) ? c.light(left + x, top + y) : c.light(x, y);
            wrong += out[size_t(y * Sight::wide(h) + x)] != want;
        }
        bool over = false;
        for (size_t i = Sight::bytes(h); i < out.size(); i++) over |= out[i] != 77;
        char name[90];
        snprintf(name, sizeof name, "%s in strips of %d rows: every point is right", (const char*[]){"wide", "sharp", "full", "color", "tall"}[how], int(piece / Sight::ROW));
        check(name, taken == int(Sight::WHOLE / piece) && s.ready() && !wrong && !over, wrong, over);
        check("and it is taken once: the next picture is for somebody else", c.show(s) == 0 && s.ready());
    }

    std::vector<uint8_t> out(Sight::bytes(Sight::WIDE));
    const auto look = [&] { s.ask(Sight::WIDE, out.data()), c.show(s); };
    look(), s.sent();
    check("how bright it is", abs(s.light() - 120) < 4, s.light());
    c.room(160, 9), look();
    check("the same room again: only the noise is different", s.change() < 6, s.change());
    c.room(190, 9), look();
    check("a lamp goes on: that is no movement", s.change() < 9 && !s.covered(), s.change());
    c.room(160, 9), c.block(200, 100, 24, 40, 230), look();
    check("a hand comes up", s.change() > 30, s.change());
    s.sent(), look();
    check("and once he has sent that, a hand that stays there is no news", s.change() < 4, s.change());
    c.room(12, 4), look();
    check("a hand on his eyes, or a dark room", s.covered(), s.light());
    c.room(25, 4), c.block(140, 60, 60, 60, 90), look();
    check("a dark room with a screen in it is not covered", !s.covered());

    s.ask(Sight::WIDE, out.data());
    for (size_t at = 0; at < Sight::WHOLE / 2; at += Sight::ROW * 12) s.strip(c.px.data() + at, at, Sight::ROW * 12);
    c.room(100, 0);
    check("a picture that broke off begins again from the top", c.show(s) == 20 && s.ready() && out[0] == (c.light(0, 0) + c.light(1, 0) + c.light(0, 1) + c.light(1, 1)) / 4);
    s.ask(Sight::WIDE, out.data());
    check("strips of another camera are not for him", !s.strip(c.px.data(), 0, 1000) && !s.ready());
    s.ask(Sight::WIDE, out.data()), s.strip(c.px.data(), 0, Sight::ROW * 12), s.forget();
    check("he can change his mind in the middle", !s.strip(c.px.data(), Sight::ROW * 12, Sight::ROW * 12));

    const auto t = std::chrono::steady_clock::now();
    for (int i = 0; i < 200; i++) look();
    printf("a picture takes %.2f ms on this Mac\n", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count() / 200);
    return bad != 0;
}
