// scene.h - smooth shapes on a small screen.
//
// A Scene is a list of shapes for one picture. Drawing works in three steps, sixty lines of idea in total:
//   1. the face (or an icon) puts its shapes into the list, every time anew
//   2. changed() compares the list with the one before and names the few rectangles that look different now
//   3. paint() draws only those rectangles. Boop's screen cable is slow, so this is what makes the face quick
// Every shape is a "signed distance": a function that tells how far a point is from the edge. That gives soft edges,
// and long rows of pixels inside or outside of a shape can be filled or skipped in one go. Boop's chip has no fast way
// to divide or to find a root, so scene.cpp asks as rarely as it can.
// The same code runs in the preview on the Mac and on Boop. No LVGL in here.
#pragma once
#include <cstdint>

namespace boop {

constexpr float LAP = 3141.5927f;                           // 1000 pi seconds, 52 minutes: here every wave like sin(t * 1.3) is back at its beginning. So a clock can start again, and nobody sees it

using Ink = uint32_t;                                   // a color, 0xRRGGBB
Ink mix(Ink a, Ink b, float t);                         // t = 0 gives a, t = 1 gives b

struct Point { float x, y; };

struct Area {                                           // x1 and y1 are just outside
    int x0 = 0, y0 = 0, x1 = 0, y1 = 0;
    int late = 0;                                       // for so many pictures something in it has been waiting
    bool empty() const { return x0 >= x1 || y0 >= y1; }
    int size() const { return empty() ? 0 : (x1 - x0) * (y1 - y0); }
    Area with(const Area& o) const;                     // the smallest area around both
    Area cut(const Area& o) const;                      // what both share
};

struct Picture {                                        // where to paint. 16 bit colors
    uint16_t* px = nullptr;                             // a piece of memory
    bool turned = false;                                // the upper half of a color comes first, the way the display wants it
    int wide = 0;                                       // from one row to the next, in pixels
    Area part;                                          // and which part of the scene it has room for
    uint16_t* row(int y) const { return px + (y - part.y0) * wide - part.x0; }
};

class Scene {
public:
    static constexpr int SHAPES = 200, POINTS = 900, AREAS = 10;
    static constexpr int EACH = 1000;                                   // an area costs so much more than its points, whatever is in it

    void begin(int w, int h, Ink back);
    void place(float x, float y, float scale = 1, float turn = 0);      // where the next shapes go: (0, 0) of the shapes, their size, turned (radians)
    void fade(float alpha) { fade_ = alpha; }                           // how solid the next shapes are

    // All sizes are full widths and heights around the middle (x, y). "inside" is the number of a shape that cuts this one off:
    // an eye, a box or a shape with corners.
    int box(float x, float y, float w, float h, float round, Ink ink, int inside = -1);
    int oval(float x, float y, float w, float h, Ink ink, int inside = -1);
    int cloud(float x, float y, float w, float h, Ink ink, int inside = -1);                    // an oval with a very soft edge: cheeks, glow
    int ring(float x, float y, float r, float width, float from, float to, Ink ink);            // a part of a circle, 0 is at the top, 1 all the way round
    int heart(float x, float y, float size, float turn, Ink ink, int inside = -1);
    int drop(float x, float y, float size, float turn, Ink ink);
    int spark(float x, float y, float size, float thin, float turn, Ink ink);                   // a star with four points
    int moon(float x, float y, float size, Ink ink);
    int line(const Point* p, int n, float width, Ink ink, int inside = -1);                     // round ends
    int shape(const Point* p, int n, float round, Ink ink, int inside = -1);                    // filled, with rounded corners
    int edge(const Point* p, int n, float width, Ink ink);                                      // only the outline of such a shape
    int under(const Point* p, int n, float width, Ink ink);                                     // what lies inside of an outline of this width. Its own border is never seen, and so it costs next to nothing
    struct Eye { float x, y, w, h, round, bend, top, slope, low; };
    int eye(const Eye& e, Ink ink, Ink below, Ink rim, float width);                            // see face.cpp. The rim goes around it, a little thicker at the top
    int text(float x, float y, const char* mark, float size, Ink ink, int inside = -1);         // only the marks ? ! Z and note
    void skip(int n = 1);                                                                       // keep places in the list, so that later shapes keep their numbers

    int changed(const Scene& before, Area* out, int most);              // at most AREAS rectangles. When they get bigger than "most" points together, what has moved by a pixel at the most waits: see scene.cpp
    int paint(Picture& pic, Area only) const;                           // gives the number of points it had to measure: a rough idea of the work
    int shapes() const { return n_; }
    int full() const { const int a = n_ * 100 / SHAPES, b = np_ * 100 / POINTS; return a > b ? a : b; }       // in percent. What does not fit is left out

private:
    // A scene lies in the slow outer memory. Most of its places are empty, and a strip of the screen shows few of the others. So what every strip asks of every
    // shape stands close together: its kind, and the pixels that it can touch
    struct Reach { int16_t x0, y0, x1, y1; };
    struct Shape {
        int16_t alpha, inside;
        Ink ink, ink2, ink3;
        float ox, oy, s, sn, cs;                        // where it is
        float a[11];
        uint32_t sum;                                   // of its points
        int16_t count;
        int16_t first;                                  // its points in the list. From here on nothing is compared
        int16_t late;                                   // for so many pictures it has been waiting where it is, although it should have moved
    };
    uint8_t kind_[SHAPES];                              // 0: this place is empty
    Reach reach_[SHAPES];
    Shape list_[SHAPES];
    Point points_[POINTS];
    int n_ = 0, np_ = 0, w_ = 0, h_ = 0;
    Ink back_ = 0;
    float ox_ = 0, oy_ = 0, s_ = 1, sn_ = 0, cs_ = 1, fade_ = 1;
    bool near(int i, const Scene& before) const;
    void stay(int i, const Scene& before);
    int add(uint8_t kind, Ink ink, int inside, float l, float t, float r, float b, const float* a, int na, const Point* p = nullptr, int n = 0);
    template <class D> int run(Picture& pic, const Shape& s, Area a, D& at, float soft) const;
    int eyeball(Picture& pic, const Shape& s, const Reach& all, Area a) const;
    int block(Picture& pic, const Shape& s, Area a) const;
    template <class D> int cutout(Picture& pic, const Shape& s, Area a, const Area& strip, D& shape, float soft) const;
};

}  // namespace boop
