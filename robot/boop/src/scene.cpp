// scene.cpp - see scene.h
#include "scene.h"

#include <bit>
#include <climits>
#include <cmath>
#include <cstring>
#include <utility>

namespace boop {
namespace {

enum Kind : uint8_t { NOTHING, BOX, OVAL, CLOUD, RING, HEART, DROP, SPARK, MOON, LINE, SHAPE, EDGE, EYE, UNDER };

inline float low(float a, float b) { return a < b ? a : b; }
inline float high(float a, float b) { return a > b ? a : b; }
inline float hold(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
inline int least(int a, int b) { return a < b ? a : b; }

// The root of v, and 0.5 / that root. The chip can neither divide nor find a root (each of them is a call of fifty steps), and nearly every look at a
// shape needs some. So this makes a good guess straight from the bits of the number, and twice a better one: sixteen steps, right to five digits.
struct Root { float whole, half; };
inline Root find_root(float v)
{
    const float guess = std::bit_cast<float>(0x5F3759DF - (std::bit_cast<uint32_t>(v) >> 1));
    float r = v * guess, h = 0.5f * guess, off = 0.5f - r * h;
    r += r * off, h += h * off, off = 0.5f - r * h;
    return {r + r * off, h + h * off};
}
inline float root(float v) { return find_root(v).whole; }
inline float per_root(float v) { return 2 * find_root(v).half; }
inline float size(float x, float y) { return root(x * x + y * y); }
inline float steady(float v) { return floorf(v * 8 + 0.5f) * 0.125f; }          // to an eighth of a pixel: slow movements need fewer repaints
bool turned;                                                                    // of the picture that is painted now, see scene.h
inline uint16_t turn(uint32_t c) { return uint16_t(turned ? c << 8 | (c >> 8 & 255) : c); }
inline uint16_t pack(Ink c) { return turn((c >> 8 & 0xF800) | (c >> 5 & 0x07E0) | (c >> 3 & 0x1F)); }

inline uint16_t blend(uint16_t there, Ink over, uint32_t a)                     // a: 0 to 256. Red and blue go together through one multiplication
{
    const uint32_t under = turn(there);
    const uint32_t rb = ((under & 0xF800) << 5 | (under & 31)) * 33 >> 2 & 0xFF00FF, g = (under >> 5 & 63) * 65 >> 4;
    const uint32_t x = rb * (256 - a) + (over & 0xFF00FF) * a, y = g * (256 - a) + (over >> 8 & 255) * a;
    return turn((x >> 16 & 0xF800) | (y >> 5 & 0x07E0) | (x >> 11 & 31));
}

// n pixels in a row, all of them equally solid. Full ones go out in pairs. For the others a color is only mixed when there is another one beneath: under a cloud
// neighbors mostly look the same
typedef uint32_t __attribute__((may_alias)) Pair;
inline void fill(uint16_t* px, int n, Ink ink, int a)
{
    if (a < 256) {
        uint16_t under = *px, mixed = *px = blend(under, ink, a);
        while (--n > 0) {
            if (*++px != under) [[unlikely]] under = *px, mixed = blend(under, ink, a);
            *px = mixed;
        }
        return;
    }
    const uint16_t one = pack(ink);
    if (n > 0 && (uintptr_t(px) & 2)) *px++ = one, n--;
    for (const Pair two = one * 0x10001u; n > 1; n -= 2, px += 2) *reinterpret_cast<Pair*>(px) = two;
    if (n > 0) *px = one;
}

inline float box_at(float x, float y, float hw, float hh, float r)
{
    float qx = fabsf(x) - hw + r, qy = fabsf(y) - hh + r;
    if (qx > 0 && qy > 0) return size(qx, qy) - r;
    return high(qx, qy) - r;
}

// ---------------------------------------------------------------- shapes that only know how far a point is from their edge
// They know nothing of the glass: x and y are in their own measure. What they would have to divide by, they keep as 1 / that number.
struct Box {
    const float* a;
    explicit Box(const float* v) : a(v) {}
    float operator()(float x, float y) const { return box_at(x - a[0], y - a[1], a[2], a[3], a[4]); }
};

struct Heart {
    const float* a;
    explicit Heart(const float* v) : a(v) {}
    float operator()(float px, float py) const
    {
        px -= a[0], py -= a[1];
        const float x = fabsf(px * a[4] + py * a[3]) * a[2], y = 0.55f - (py * a[4] - px * a[3]) * a[2];                // now it is one unit high, with the tip at (0, 0), and y goes up
        if (x + y > 1) return (size(x - 0.25f, y - 0.75f) - 0.3535534f) * a[5];
        const float m = 0.5f * high(x + y, 0), d = root(low(x * x + (y - 1) * (y - 1), (x - m) * (x - m) + (y - m) * (y - m))) * a[5];
        return x > y ? d : -d;
    }
};

struct Drop {                                                            // a big circle below, a small one above it
    const float* a;
    explicit Drop(const float* v) : a(v) {}
    float operator()(float px, float py) const
    {
        px -= a[0], py -= a[1];
        const float x = fabsf(px * a[4] + py * a[3]), y = a[2] * 0.2f + px * a[3] - py * a[4], h = a[2] * 0.62f;        // y goes up
        const float b = 0.26f / 0.62f, c = sqrtf(1 - b * b), k = y * c - x * b;
        if (k < 0) return size(x, y) - a[2] * 0.3f;
        if (k > c * h) return size(x, y - h) - a[2] * 0.04f;
        return x * c + y * b - a[2] * 0.3f;
    }
};

struct Moon {
    const float* a;
    explicit Moon(const float* v) : a(v) {}
    float operator()(float x, float y) const { return high(size(x - a[0], y - a[1]) - a[2], a[2] * 0.86f - size(x - a[0] - a[2] * 0.52f, y - a[1] + a[2] * 0.3f)); }
};

struct Eyeball {                                                                // a box that may be bent, and two lids
    float x, y, hw, hh, round, bend, per, fit, top, slope, lid, cup, r;
    explicit Eyeball(const float* a) : x(a[0]), y(a[1]), hw(a[2]), hh(a[3]), round(a[4]), bend(a[5]), per(1 / (hw * hw)), fit(a[9]), top(a[6]), slope(a[7]), lid(1 - 0.3f * fabsf(slope)),
        cup(a[8] < 200 ? a[8] + hw * 1.25f : 0), r(hw * 1.25f) {}
    float operator()(float px, float py) const
    {
        const float u = px - x, v = py - y;
        const auto both = [](float a, float b) { return a > 0 && b > 0 ? size(a, b) : high(a, b); };       // inside of both. Outside it is round, so the rim has no sharp corners
        float d = box_at(u, bend == 0 ? v : v + bend * (0.5f - low(u * u * per, 2)), hw, hh, round) * fit;
        d = both(d, (top + u * slope - v) * lid);                               // the upper lid: a straight line, it may be tilted
        return cup == 0 ? d : both(d, r - size(u, v - cup));                    // the lower lid: a big circle that comes up
    }
};

// ---------------------------------------------------------------- shapes on the glass
// Now a point is the middle of a pixel. row() says which row comes next, and then the shape is asked from left to right: how far is it to the edge?
// Less than 0 is inside. So many pixels can be skipped or filled in one go, and the more a shape knows about its row, the fewer times it is asked.
constexpr float EDGE_PX = 0.5f, FAR = 1e6f;                                      // an edge is one pixel wide, half of it on each side

// A shape that knows nothing about its rows
template <class D> struct Any {
    D shape;
    float ox, oy, s, cs, sn, u = 0, v = 0;
    template <class S> explicit Any(const S& p) : shape(p.a), ox(p.ox), oy(p.oy), s(p.s), cs(p.cs / p.s), sn(p.sn / p.s) {}
    void row(float y) { u = sn * (y - oy) - cs * ox, v = cs * (y - oy) + sn * ox; }
    float operator()(float x) const { return shape(u + cs * x, v - sn * x) * s; }
    float look(float x) const { return (*this)(x); }
};

// Ovals and clouds. k is 0 in the middle and 1 on the edge, and its square is a simple curve along a row. So it is known where the row begins and
// ends, and where an oval is surely full.
template <bool CLOUD> struct Round {
    float ax, ay, px, py, w, h, thin, s, ox, oy, x0, y0, cs, sn, per, out, full, from = 0, to = 0, in = 0, off = 0;
    template <class S> explicit Round(const S& p) : w(1 / p.a[2]), h(1 / p.a[3]), thin(low(p.a[2], p.a[3]) * p.s), s(p.s), ox(p.ox), oy(p.oy), x0(p.a[0]), y0(p.a[1]), cs(p.cs / p.s), sn(p.sn / p.s)
    {
        px = cs * w, py = -sn * h, per = 1 / (px * px + py * py);
        const float edge = CLOUD ? 0 : EDGE_PX / thin, o = 1 + edge, i = high(1 - edge, 0);
        out = o * o, full = CLOUD ? 0 : i * i;
    }
    void row(float y)
    {
        ax = (sn * (y - oy) - cs * ox - x0) * w, ay = (cs * (y - oy) + sn * ox - y0) * h;               // at the left border of the glass
        const float mid = -(ax * px + ay * py) * per, bx = ax + px * mid, by = ay + py * mid, kk = bx * bx + by * by;
        const float a = kk < out ? root((out - kk) * per) : -FAR, b = kk < full ? root((full - kk) * per) : 0;
        from = mid - a, to = mid + a, in = mid - b, off = mid + b;
    }
    float operator()(float x) const
    {
        const float edge = CLOUD ? thin * 0.5f : EDGE_PX;
        if (x < from) return from - x + edge;
        if (x > to) return FAR;
        if (x > in && x < off) return x - off - edge;
        const float u = ax + px * x, v = ay + py * x, k = size(u, v);
        if (CLOUD) return (k - 0.5f) * thin;                                    // its edge is as wide as it is itself
        if (k < 0.02f) return -thin;
        const float gx = u * w, gy = v * h, d = k * (k - 1) * per_root(gx * gx + gy * gy) * s;          // close to the true distance, a little too careful inside
        return d < 0 ? high(d, (k - 1) * thin) : d;
    }
};

// A part of a ring: two circles, and a row knows where it meets them
struct Ring {
    float x, y, r, h, ax, ay, sn, cs, v = 0, from = 0, to = 0, in = 0, off = 0;                          // ax, ay: to the middle of the arc. sn, cs: half of its angle
    template <class S> explicit Ring(const S& p) : x(p.ox + (p.a[0] * p.cs - p.a[1] * p.sn) * p.s), y(p.oy + (p.a[0] * p.sn + p.a[1] * p.cs) * p.s), r(p.a[2] * p.s), h(p.a[3] * p.s),
        ax(p.a[4] * p.cs - p.a[5] * p.sn), ay(p.a[4] * p.sn + p.a[5] * p.cs), sn(p.a[6]), cs(p.a[7]) {}
    void row(float at)
    {
        v = at - y;
        const float o = r + h + EDGE_PX, i = high(r - h - EDGE_PX, 0), a = o * o - v * v, b = i * i - v * v, wide = a > 0 ? root(a) : -FAR, hole = b > 0 ? root(b) : 0;
        from = x - wide, to = x + wide, in = x - hole, off = x + hole;
    }
    float operator()(float px) const
    {
        if (px < from) return from - px + EDGE_PX;
        if (px > to) return FAR;
        if (px > in && px < off) return off - px + EDGE_PX;
        const float u = px - x, along = u * ax + v * ay, across = fabsf(u * ay - v * ax);               // turned so that the middle of the arc is straight ahead
        if (cs * across > sn * along) return size(across - sn * r, along - cs * r) - h;                 // beyond its end, which is round
        return fabsf(size(u, v) - r) - h;
    }
};

struct Side { float x, y, ex, ey, k, lean, slope, wide, foot; };                // one side of a shape on the glass, from its upper end to the lower one (at the height foot), and what is good to know about it

// Lines, and everything that has corners. On each row it is known from where to where every side can be seen, and where the shape is full.
struct Sides {
    static constexpr int MOST = 32;
    struct Reach { const Side* s; float from, to, in, off; };
    Side side[MOST];
    Reach now[MOST];                                                            // the sides that can be seen on this row
    float cross[MOST + 1], r = 0, y = 0;                                        // where the row goes into the shape and out again
    int n = 0, here = 0, passed = 0;
    bool full = false;

    template <class S> void make(const S& p, const Point* q, int count, bool closed, bool filled, float round, int y0, int y1)
    {
        n = 0, full = filled, r = round * p.s;
        const float above = float(y0) + 0.49f - r - EDGE_PX, below = float(y1) - 0.49f + r + EDGE_PX;
        const auto put = [&p](const Point& c) { return Point{p.ox + (c.x * p.cs - c.y * p.sn) * p.s, p.oy + (c.x * p.sn + c.y * p.cs) * p.s}; };
        const Point first = put(q[0]);
        Point here = first;
        for (int i = 1; i <= (closed ? count : count - 1) && n < MOST; i++) {
            Point a = here, b = here = i < count ? put(q[i]) : first;
            if (b.y < a.y) { const Point c = a; a = b, b = c; }
            if (b.y < above || a.y > below) continue;                           // none of the rows from y0 to y1 comes near it
            const float ex = b.x - a.x, ey = b.y - a.y, l = ex * ex + ey * ey, per = l > 1e-6f ? per_root(l) : 0, flat = ey > 1e-3f ? per_root(ey * ey) : 0;
            side[n++] = {a.x, a.y, ex, ey, per * per, per > 0 ? ex * per : 1, ex * flat, l * per * flat, b.y};
        }
    }
    static float square(const Side& s, float x, float y)                        // the square of the way to it
    {
        const float wx = x - s.x, wy = y - s.y, t = hold((wx * s.ex + wy * s.ey) * s.k, 0, 1), bx = wx - s.ex * t, by = wy - s.ey * t;
        return bx * bx + by * by;
    }
    // Where the row comes nearer to a side than p: on the left (hand = -1) or on the right (1). That is on one of the two round ends or along the straight part.
    static float bound(const Side& s, float above, float p, float hand)
    {
        const float lean = hand * p * s.lean, below = above - s.ey;
        if (above + lean < 0) return s.x + hand * root(high(p * p - above * above, 0));
        if (below + lean > 0) return s.x + s.ex + hand * root(high(p * p - below * below, 0));
        return s.x + above * s.slope + hand * p * s.wide;
    }
    void row(float to)
    {
        y = to, here = passed = 0;
        int crosses = 0;
        const float out = r + EDGE_PX, in = r - EDGE_PX;
        for (const Side *s = side, *end = side + n; s < end; s++) {
            const float above = y - s->y, below = above - s->ey;
            if (above <= -out || below >= out) continue;
            Reach& a = now[here++];
            a = {s, bound(*s, above, out, -1), bound(*s, above, out, 1), 0, 0};
            if (in > 0 && above > -in && below < in) a.in = bound(*s, above, in, -1), a.off = bound(*s, above, in, 1);
            if (!full || y < s->y || y >= s->foot) continue;                    // two sides that meet always agree on this, or the row would never end
            into(crosses++, s->x + above * s->slope);
        }
        cross[crosses] = FAR;
    }
    void meet(float to)                                                         // only the places where the row goes in and out
    {
        y = to, passed = 0;
        int crosses = 0;
        for (const Side *s = side, *end = side + n; s < end; s++) if (y >= s->y && y < s->foot) into(crosses++, s->x + (y - s->y) * s->slope);
        cross[crosses] = FAR;
    }
    void into(int i, float c)                                                   // from left to right
    {
        for (; i > 0 && cross[i - 1] > c; i--) cross[i] = cross[i - 1];
        cross[i] = c;
    }
    float operator()(float x)
    {
        float next = FAR, best = FAR;
        for (const Reach *a = now, *end = now + here; a < end; a++) {
            if (x < a->from) next = low(next, a->from);
            else if (x < a->to) {
                if (x > a->in && x < a->off) return x - a->off - EDGE_PX;
                best = low(best, square(*a->s, x, y));
            }
        }
        while (x > cross[passed]) passed++;
        const bool inside = passed & 1;
        if (best < FAR) return (inside ? -root(best) : root(best)) - r;
        return inside ? x - next - EDGE_PX : next - x + EDGE_PX;
    }
    float look(float x) const                                                   // the same without knowing anything about the row
    {
        float best = FAR;
        bool inside = false;
        for (const Side *s = side, *end = side + n; s < end; s++) {
            const float above = y - s->y;
            best = low(best, square(*s, x, y));
            if (y >= s->y && y < s->foot && s->x + above * s->slope < x) inside = !inside;
        }
        return (inside ? -root(best) : root(best)) - r;
    }
};

// A shape with corners whose border lies under a line: nobody sees where exactly it ends. So a row is inside from one side to the next, and that is all
struct Under {
    Sides& s;
    void row(float y) { s.meet(y); }
    float operator()(float x)
    {
        while (x > s.cross[s.passed]) s.passed++;
        return s.passed & 1 ? x - s.cross[s.passed] - EDGE_PX : s.cross[s.passed] - x + EDGE_PX;
    }
    float look(float x) { return (*this)(x); }
};

// A shape that another one cuts off. The way to that one changes by no more than one goes, so a look at it is good for many pixels.
template <class C> constexpr float LATER = 1;                                    // how much nearer its edge can be one row later
template <> constexpr float LATER<Under> = FAR;
template <class D, class C> struct Cut {
    D& shape;
    C& cutter;
    float more, x = 0, was = FAR;
    Cut(D& d, C& c, float m) : shape(d), cutter(c), more(m) {}
    void row(float y) { shape.row(y), cutter.row(y), was += LATER<C>; }
    float operator()(float px)
    {
        const float d = shape(px);
        if (was + fabsf(px - x) <= d) return d;
        x = px, was = cutter.look(x) + more;
        return high(d, was);
    }
};

template <class S> const Point* corners(const S& s, Point* p)                    // of a box: the middles of its four round ones
{
    const float *v = s.a, w = v[2] - v[4], h = v[3] - v[4];
    return p[0] = {v[0] - w, v[1] - h}, p[1] = {v[0] + w, v[1] - h}, p[2] = {v[0] + w, v[1] + h}, p[3] = {v[0] - w, v[1] + h}, p;
}

// A box as it lies on the glass. It looks the same from above and from below, so what is on the left of its middle up there is on the right down here
struct Block {
    struct Line {                                                               // around a box without round corners, so far away from it everywhere
        float tx, ty, lx, ly, r, up, along, at, down, across, there;            // its highest corner and the one on the left, from its middle. To the left the side between them ends in the row up, and the next one in the row down
        float arc(float x, float y) const { const float w = r * r - y * y; return w > 0 ? root(w) - x : -FAR; }
        float reach(float y) const                                              // how far that row goes to the left
        {
            if (y < up) return y < ty + (up - ly) ? arc(tx, y - ty) : at + y * along;
            return y < ly + (down + ty) ? arc(lx, y - ly) : y < down ? there + y * across : arc(-tx, y + ty);
        }
    } line[2];                                                                  // half a point outside of the box its edge begins, half a point inside it is full
    float mx, my, w, h, r, cs, sn, full;
    Ink ink;

    template <class S> explicit Block(const S& s) : mx(s.ox + (s.a[0] * s.cs - s.a[1] * s.sn) * s.s), my(s.oy + (s.a[0] * s.sn + s.a[1] * s.cs) * s.s), w(s.a[2] * s.s), h(s.a[3] * s.s), r(s.a[4] * s.s), cs(s.cs), sn(s.sn), full(float(s.alpha + (s.alpha >> 7))), ink(s.ink)
    {
        if (fabsf(sn) > fabsf(cs)) { const float c = cs; cs = -sn, sn = c, std::swap(w, h); }                // it stands more than it lies: the same box with another side below
        if (cs < 0) cs = -cs, sn = -sn;
        if (fabsf(sn) < 0.0003f) sn = 0, cs = 1;
        const float steep = per_root(cs * cs), level = sn == 0 ? 0 : per_root(sn * sn), way = sn < 0 ? -1 : 1;                   // of the two sides on the left one is steep and one nearly level
        for (int i = 0; i < 2; i++) {
            Line& o = line[i];
            const float in = i ? high(r, EDGE_PX) : r, a = w - in, b = h - in;
            o.r = i ? in - EDGE_PX : r + EDGE_PX;
            if (a < 0 || b < 0) { o = {}, o.up = FAR; continue; }        // too thin to be full anywhere
            o.tx = -way * a * cs + b * sn, o.ty = -way * a * sn - b * cs, o.lx = -a * cs - way * b * sn, o.ly = -a * sn + way * b * cs;
            const float n = way > 0 ? -sn : -cs, m = way > 0 ? cs : -sn, k = way > 0 ? steep : level, q = way > 0 ? level : steep;        // how much the two sides look up and down, and how much a row goes along them
            o.up = o.ly + o.r * n, o.along = -n * k, o.at = (o.r + o.ty * n) * k - o.tx;
            o.down = -o.ty + o.r * m, o.across = -m * q, o.there = (o.r + o.ly * m) * q - o.lx;
        }
    }
    [[gnu::noinline]] void rim(uint16_t* row, int x, int to, float down) const  // the points on its edge: how much of each lies in it
    {
        const float u = down * sn, v = down * cs;
        for (float at = float(x) + 0.5f; x < to; x++, at++) {                   // each one for itself, never from the one before it: a point has to look the same when only a part of him is painted anew
            const float px = at - mx, d = box_at(u + px * cs, v - px * sn, w, h, r);
            if (d < EDGE_PX) row[x] = blend(row[x], ink, uint32_t(low((EDGE_PX - d) * full, full)));
        }
    }
};

Sides sides, cutter;                                                            // the shape that is painted now, and the one that cuts it off. Too big for the stack
int cuts;                                                                       // the number of that one: mostly it cuts off more than one, and is made only once for a strip

}  // namespace

Ink mix(Ink a, Ink b, float t)
{
    int k = int(hold(t, 0, 1) * 256), r = 0;
    for (int s = 0; s <= 16; s += 8) r |= ((int(a >> s & 255) * (256 - k) + int(b >> s & 255) * k) >> 8) << s;
    return Ink(r);
}

Area Area::with(const Area& o) const
{
    if (empty()) return o;
    if (o.empty()) return *this;
    return {x0 < o.x0 ? x0 : o.x0, y0 < o.y0 ? y0 : o.y0, x1 > o.x1 ? x1 : o.x1, y1 > o.y1 ? y1 : o.y1, late > o.late ? late : o.late};
}

Area Area::cut(const Area& o) const { return {x0 > o.x0 ? x0 : o.x0, y0 > o.y0 ? y0 : o.y0, x1 < o.x1 ? x1 : o.x1, y1 < o.y1 ? y1 : o.y1}; }

// ---------------------------------------------------------------- the list
void Scene::begin(int w, int h, Ink back)
{
    n_ = np_ = 0, w_ = w, h_ = h, back_ = back;
    place(0, 0), fade(1);
}

void Scene::place(float x, float y, float scale, float turn) { ox_ = steady(x), oy_ = steady(y), s_ = scale, sn_ = sinf(turn), cs_ = cosf(turn); }

void Scene::skip(int n)
{
    for (; n > 0 && n_ < SHAPES; n--) kind_[n_++] = NOTHING;
}

int Scene::add(uint8_t kind, Ink ink, int inside, float l, float t, float r, float b, const float* a, int na, const Point* p, int n)
{
    if (n_ >= SHAPES || np_ + n > POINTS) return -1;
    kind_[n_] = NOTHING;
    int alpha = int(fade_ * 256 + 0.5f);
    if (alpha <= 2 || r <= l || b <= t || !(s_ > 0.001f)) return n_++;          // nothing to see, but it keeps its number
    Shape& s = list_[n_];
    memset(&s, 0, sizeof s);
    s.inside = int16_t(inside), s.alpha = int16_t(alpha > 255 ? 255 : alpha), s.ink = s.ink2 = ink;
    s.ox = ox_, s.oy = oy_, s.s = s_, s.sn = sn_, s.cs = cs_;
    for (int i = 0; i < na; i++) s.a[i] = a[i];
    s.first = int16_t(np_), s.count = int16_t(n);
    uint32_t sum = 2166136261u;
    for (int i = 0; i < n; i++) {
        Point q = {steady(p[i].x), steady(p[i].y)};
        points_[np_++] = q;
        uint32_t v[2];
        memcpy(v, &q, 8);
        sum = ((sum ^ v[0]) * 16777619u ^ v[1]) * 16777619u;
    }
    s.sum = sum;
    float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f;                         // the four corners, turned and scaled
    for (int i = 0; i < 4; i++) {
        float x = i & 1 ? r : l, y = i & 2 ? b : t, u = ox_ + (x * cs_ - y * sn_) * s_, v = oy_ + (x * sn_ + y * cs_) * s_;
        x0 = low(x0, u), x1 = high(x1, u), y0 = low(y0, v), y1 = high(y1, v);
    }
    Area area = Area{int(floorf(x0 - 1)), int(floorf(y0 - 1)), int(ceilf(x1 + 1)), int(ceilf(y1 + 1))}.cut({0, 0, w_, h_});
    if (inside >= 0 && inside < n_) area = area.cut(kind_[inside] ? Area{reach_[inside].x0, reach_[inside].y0, reach_[inside].x1, reach_[inside].y1} : Area{});
    if (area.empty()) area = {};
    kind_[n_] = kind, reach_[n_] = {int16_t(area.x0), int16_t(area.y0), int16_t(area.x1), int16_t(area.y1)};
    return n_++;
}

int Scene::box(float x, float y, float w, float h, float round, Ink ink, int inside)
{
    const float hw = steady(w * 0.5f), hh = steady(h * 0.5f), a[] = {steady(x), steady(y), hw, hh, low(round, low(hw, hh))};
    return add(BOX, ink, inside, x - w / 2, y - h / 2, x + w / 2, y + h / 2, a, 5);
}

int Scene::oval(float x, float y, float w, float h, Ink ink, int inside)
{
    float a[] = {steady(x), steady(y), steady(w * 0.5f), steady(h * 0.5f)};
    return w < 0.6f || h < 0.6f ? add(OVAL, ink, inside, 0, 0, 0, 0, a, 0) : add(OVAL, ink, inside, x - w / 2, y - h / 2, x + w / 2, y + h / 2, a, 4);
}

int Scene::cloud(float x, float y, float w, float h, Ink ink, int inside)
{
    float a[] = {steady(x), steady(y), steady(w * 0.5f), steady(h * 0.5f)};
    return w < 2 || h < 2 ? add(CLOUD, ink, inside, 0, 0, 0, 0, a, 0) : add(CLOUD, ink, inside, x - w / 2, y - h / 2, x + w / 2, y + h / 2, a, 4);
}

int Scene::ring(float x, float y, float r, float width, float from, float to, Ink ink)
{
    const float mid = (from + to) * 3.1415927f, half = hold((to - from) * 3.1415927f, 0, 3.1415927f), h = width * 0.5f;
    const float a[] = {steady(x), steady(y), r, h, sinf(mid), -cosf(mid), sinf(half), cosf(half)};
    if (half < 0.002f) return add(RING, ink, -1, 0, 0, 0, 0, a, 0);
    float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f;                         // only the part that is drawn: its two ends, and the outermost points of the circle between them
    const auto reach = [&](float turn) {
        const float u = x + r * sinf(turn * 6.2831853f), v = y - r * cosf(turn * 6.2831853f);
        x0 = low(x0, u), x1 = high(x1, u), y0 = low(y0, v), y1 = high(y1, v);
    };
    reach(from), reach(to);
    for (float q = ceilf(from * 4) * 0.25f; q < to; q += 0.25f) reach(q);
    return add(RING, ink, -1, x0 - h, y0 - h, x1 + h, y1 + h, a, 8);
}

int Scene::heart(float x, float y, float size, float turn, Ink ink, int inside)
{
    float a[] = {steady(x), steady(y), 1 / high(size, 0.1f), sinf(turn), cosf(turn), size}, r = size * 0.78f;
    return size < 1 ? add(HEART, ink, inside, 0, 0, 0, 0, a, 0) : add(HEART, ink, inside, x - r, y - r, x + r, y + r, a, 6);
}

int Scene::drop(float x, float y, float size, float turn, Ink ink)
{
    float a[] = {steady(x), steady(y), size, sinf(turn), cosf(turn)}, r = size * 0.75f;
    return size < 1 ? add(DROP, ink, -1, 0, 0, 0, 0, a, 0) : add(DROP, ink, -1, x - r, y - r, x + r, y + r, a, 5);
}

int Scene::spark(float x, float y, float size, float thin, float turn, Ink ink)
{
    float a[] = {steady(x), steady(y), size * 0.5f, thin, sinf(turn), cosf(turn)}, r = size * 0.72f;
    return size < 1 ? add(SPARK, ink, -1, 0, 0, 0, 0, a, 0) : add(SPARK, ink, -1, x - r, y - r, x + r, y + r, a, 6);
}

int Scene::moon(float x, float y, float size, Ink ink)
{
    float a[] = {steady(x), steady(y), size * 0.5f}, r = size * 0.5f;
    return add(MOON, ink, -1, x - r, y - r, x + r, y + r, a, 3);
}

int Scene::line(const Point* p, int n, float width, Ink ink, int inside)
{
    float l = 1e9f, t = 1e9f, r = -1e9f, b = -1e9f, h = width * 0.5f;
    for (int i = 0; i < n; i++) l = low(l, p[i].x), r = high(r, p[i].x), t = low(t, p[i].y), b = high(b, p[i].y);
    return width < 0.3f ? add(LINE, ink, inside, 0, 0, 0, 0, &h, 0) : add(LINE, ink, inside, l - h, t - h, r + h, b + h, &h, 1, p, n);
}

int Scene::shape(const Point* p, int n, float round, Ink ink, int inside)
{
    float l = 1e9f, t = 1e9f, r = -1e9f, b = -1e9f;
    for (int i = 0; i < n; i++) l = low(l, p[i].x), r = high(r, p[i].x), t = low(t, p[i].y), b = high(b, p[i].y);
    return add(SHAPE, ink, inside, l - round, t - round, r + round, b + round, &round, 1, p, n);
}

int Scene::edge(const Point* p, int n, float width, Ink ink)
{
    int i = line(p, n, width, ink);
    if (i >= 0 && kind_[i]) kind_[i] = EDGE;
    return i;
}

int Scene::under(const Point* p, int n, float width, Ink ink)
{
    const int i = shape(p, n, 1, ink);
    if (i >= 0 && kind_[i] && fade_ >= 1 && (width * 0.5f - 1) * s_ > 2 * EDGE_PX) kind_[i] = UNDER;          // a small line would not cover it
    return i;
}

int Scene::eye(const Eye& e, Ink ink, Ink below, Ink rim, float width)
{
    float hw = e.w * 0.5f, hh = e.h * 0.5f, b = fabsf(e.bend), steep = 2 * b / hw;
    float a[] = {steady(e.x), steady(e.y), steady(hw), steady(hh), low(e.round, low(hw, hh)), steady(e.bend), steady(e.top), e.slope, steady(e.low), 1 / root(1 + steep * steep), steady(width)};
    const float out = width * 1.25f;
    int i = add(EYE, ink, -1, e.x - hw - out, e.y - hh - b * 0.5f - out, e.x + hw + out, e.y + hh + b * 0.5f + out, a, 11);
    if (i >= 0 && kind_[i]) list_[i].ink2 = below, list_[i].ink3 = rim;
    return i;
}

int Scene::text(float x, float y, const char* mark, float size, Ink ink, int inside)
{
    float w = size * 0.17f, k = size * 0.5f;
    if (mark[0] == 'Z') {
        Point p[] = {{x - k * 0.7f, y - k * 0.8f}, {x + k * 0.7f, y - k * 0.8f}, {x - k * 0.7f, y + k * 0.8f}, {x + k * 0.7f, y + k * 0.8f}};
        return line(p, 4, w, ink, inside);
    }
    if (mark[0] == '!') {
        Point p[] = {{x, y - k}, {x, y + k * 0.25f}};
        line(p, 2, w * 1.15f, ink, inside);
        return oval(x, y + k * 0.85f, w * 1.35f, w * 1.35f, ink, inside);
    }
    if (mark[0] == '?') {
        Point p[9];
        for (int i = 0; i < 7; i++) {
            float t = -2.9f + i * 0.62f;
            p[i] = {x + cosf(t) * k * 0.55f, y - k * 0.45f + sinf(t) * k * 0.55f};
        }
        p[7] = {x + k * 0.06f, y + k * 0.18f}, p[8] = {x, y + k * 0.36f};
        line(p, 9, w, ink, inside);
        return oval(x, y + k * 0.88f, w * 1.3f, w * 1.3f, ink, inside);
    }
    Point p[] = {{x + k * 0.35f, y + k * 0.55f}, {x + k * 0.35f, y - k * 0.75f}, {x + k * 0.85f, y - k * 0.35f}};      // a note
    line(p, 3, w * 0.75f, ink, inside);
    return oval(x + k * 0.05f, y + k * 0.6f, k * 0.85f, k * 0.62f, ink, inside);
}

// ---------------------------------------------------------------- what is different now
static int join(Area* list, int n, const Area& a, int least)                     // the one that becomes one with this area where that is not much more to paint, or -1
{
    int best = -1;
    for (int i = 0; i < n; i++) {
        const int more = a.with(list[i]).size() - a.size() - list[i].size();
        if (more < least) least = more, best = i;
    }
    return best;
}

static void put(Area* list, int& n, Area a)
{
    if (a.empty()) return;
    for (int i; (i = join(list, n, a, n < Scene::AREAS ? 400 : INT_MAX)) >= 0;) a = a.with(list[i]), list[i] = list[--n];
    list[n++] = a;
}

// The same thing as before, and no part of it further away than about a pixel? A ring, a heart, a drop and a star have sines among their numbers, not only places: so
// they never count as near. Two numbers of an eye are no places either, they tell how steep its lids are. What waits already may not fall behind any more
bool Scene::near(int i, const Scene& before) const
{
    const Shape &a = list_[i], &b = before.list_[i];
    const uint8_t kind = kind_[i];
    const float pixel = b.late ? 0.51f : 1.01f;
    const auto far = [pixel](float u, float v, float most = 0) { return fabsf(u - v) > (most > 0 ? most : pixel); };
    if (kind != before.kind_[i] || kind == RING || kind == HEART || kind == DROP || kind == SPARK) return false;
    if (a.ink != b.ink || a.ink2 != b.ink2 || a.ink3 != b.ink3 || a.inside != b.inside || a.count != b.count || abs(a.alpha - b.alpha) > 16) return false;
    if (far(a.ox, b.ox) || far(a.oy, b.oy) || far(a.s, b.s, 0.005f) || far(a.sn, b.sn, 0.005f)) return false;
    for (int j = 0; j < 11; j++) if (far(a.a[j], b.a[j], kind == EYE && (j == 7 || j == 9) ? 0.02f : 0)) return false;
    const Point *p = points_ + a.first, *q = before.points_ + b.first;
    for (int j = 0; j < a.count; j++) if (far(p[j].x, q[j].x) || far(p[j].y, q[j].y)) return false;
    return true;
}

void Scene::stay(int i, const Scene& before)
{
    const int16_t first = list_[i].first;
    list_[i] = before.list_[i], reach_[i] = before.reach_[i];
    memcpy(points_ + first, before.points_ + list_[i].first, size_t(list_[i].count) * sizeof(Point));
    list_[i].first = first, list_[i].late++;
}

// All that moves in one picture can be too much for it: the face breathes, by half a pixel, and with it the blanket and the bubble. A chip that paints for 100 ms shows
// no blink and answers no finger. So what has moved by no more than a pixel waits for its turn when there is much to do. Nobody sees which half of a face was half a pixel
// ahead for 50 ms. But an eye with a cut in it, half of it at its new place already because its cheek was painted, that can be seen. So who waits stays in the list where it
// was, and whatever is painted in the meantime shows it there. What lies in each other goes together: an eye, its pupil and the light in it
int Scene::changed(const Scene& before, Area* out, int most)
{
    constexpr int PATIENCE = 8;                                                 // in pictures, about half a second
    if (before.back_ != back_ || before.w_ != w_ || before.h_ != h_ || !before.n_) return out[0] = {0, 0, w_, h_}, 1;
    Area soon[AREAS];                                                           // the places of those that may wait
    uint8_t who[SHAPES];
    int m = 0, waits = 0, all = 0;
    const int n = n_ > before.n_ ? n_ : before.n_;
    for (int i = 0; i < n; i++) {
        const uint8_t is = i < n_ ? kind_[i] : 0, was = i < before.n_ ? before.kind_[i] : 0;
        const Reach &a = reach_[i], &b = before.reach_[i];
        if (is == was && (!is || (!memcmp(&a, &b, sizeof a) && !memcmp(&list_[i], &before.list_[i], offsetof(Shape, first))))) continue;
        const Area here = is ? Area{a.x0, a.y0, a.x1, a.y1} : Area{}, there = was ? Area{b.x0, b.y0, b.x1, b.y1} : Area{};
        if (!is || !was || !near(i, before)) { put(out, m, here), put(out, m, there); continue; }
        Area both = here.with(there);
        both.late = before.list_[i].late, put(soon, waits, both), who[all++] = uint8_t(i);
    }
    for (int i = 0; i < waits;) {                                               // it lies where something is painted anyway
        const Area a = soon[i];
        if (join(out, m, a, 400) < 0) i++; else soon[i] = soon[--waits], put(out, m, a);
    }
    int work = 0;
    for (int i = 0; i < m; i++) work += out[i].size() + EACH;
    for (int i = 1; i < waits; i++) if (soon[i].late > soon[0].late) std::swap(soon[0], soon[i]);
    for (int i = 0; i < waits; i++) {                                           // who waits longest comes first. It goes when nothing else does, however big it is, and when its patience is over
        const int more = soon[i].size() + EACH;
        if (work + more <= most || (!i && (!work || soon[i].late >= PATIENCE))) work += more, put(out, m, soon[i]);
    }
    for (int k = 0; k < all; k++) {
        const int i = who[k];
        const Reach &a = reach_[i], &b = before.reach_[i];
        const Area both = Area{a.x0, a.y0, a.x1, a.y1}.with({b.x0, b.y0, b.x1, b.y1});
        bool goes = both.empty();
        for (int j = 0; j < m && !goes; j++) goes = out[j].with(both).size() == out[j].size();              // all of it lies in there
        if (!goes) stay(i, before);
    }
    return m;
}

// ---------------------------------------------------------------- painting
template <class D> [[gnu::noinline]] int Scene::run(Picture& pic, const Shape& s, Area a, D& at, float soft) const
{
    const int full = s.alpha + (s.alpha >> 7);
    const float edge = 0.5f * soft, per = float(full) / soft;
    // A cloud changes so slowly that one look is good for 2 or 4 pixels. Always the same ones, or it would shimmer when something moves in front of it
    const int step = soft > 48 ? 4 : soft > 16 ? 2 : 1;
    int looked = 0;
    for (int y = a.y0; y < a.y1; y++) {
        uint16_t* row = pic.row(y);
        at.row(float(y) + 0.5f);
        for (int x = a.x0; x < a.x1;) {
            const int first = x & -step;
            const float d = at(float(first) + 0.5f * float(step));
            looked++;
            if (d >= edge) { x += int(d - edge) + 1; continue; }
            const int n = least(d > -edge ? first + step - x : int(-d - edge) + 1, a.x1 - x);
            fill(row + x, n, s.ink, d > -edge ? int((edge - d) * per) : full), x += n;
        }
    }
    return looked;
}

// An eye: the white, lighter or darker from top to bottom, and an outline around it that is a little thicker at the top
int Scene::eyeball(Picture& pic, const Shape& s, const Reach& all, Area a) const
{
    Any<Eyeball> at(s);
    const Eyeball& e = at.shape;
    const int full = s.alpha + (s.alpha >> 7);
    const float per = float(full), thick = (s.a[10] > 0.2f ? s.a[10] : 0) * s.s, middle = s.a[1], half = 0.25f / s.a[3], down = 1 / float(all.y1 - all.y0), air = EDGE_PX / s.s;
    at.row(0);
    const float under = e.top + high((at.u + at.cs * float(a.x0) - e.x) * e.slope, (at.u + at.cs * float(a.x1) - e.x) * e.slope);          // the lower end of the upper lid
    const bool upright = s.sn == 0 && e.bend == 0 && e.round > air;
    int looked = 0, left = a.x0, right = a.x0, wider = 0;                       // where the row above began, and where its white was over; how much farther to the left that was than in the row before
    for (int y = a.y0; y < a.y1; y++) {
        uint16_t* row = pic.row(y);
        const Ink white = mix(s.ink, s.ink2, float(y - all.y0) * down);
        at.row(float(y) + 0.5f);
        const float lid = s.a[5] == 0 ? middle + s.a[8] - high(at.v - at.sn * float(a.x0), at.v - at.sn * float(a.x1)) : -FAR;
        const bool plain = lid > 0, solid = lid > air;                          // plain: no dent on this row, it is not bent and above the lower lid. solid: and no gap in the white
        const float v = at.v - e.y;
        if (upright && solid && (under - v) * e.lid < -air) {
            // No lid touches this row, and it is not turned. That is how most of them are. Then a few roots say how far from its middle the outline and the white begin, and
            // where they are solid: only the points between are left to ask
            const float corner = fabsf(v) - e.hh + e.round, rim = thick * (1 - hold(v * half, -0.25f, 0.25f)), mid = (e.x - at.u) * s.s, flat = (e.hw - e.round) * s.s;
            const auto wide = [&](float d) {
                const float r = e.round + d / s.s;
                return corner <= 0 ? flat + r * s.s : r > corner ? flat + root(r * r - corner * corner) * s.s : -FAR;
            };
            const float begins = wide(rim + EDGE_PX) + 0.01f, dark = wide(rim - EDGE_PX) - 0.01f, ends = wide(EDGE_PX) + 0.01f, light = wide(-EDGE_PX) - 0.01f;
            for (int x = int(high(ceilf(mid - begins - 0.5f), float(a.x0))); x < a.x1;) {
                const float px = float(x) + 0.5f, off = px - mid, far = fabsf(off);
                if (off > begins) break;
                const float same = far < light ? light : far > ends && far < dark ? off < 0 && ends > 0 ? -ends : dark : far < flat ? flat : off;         // up to here the row looks like this
                const int n = least(int(same - off) + 1, a.x1 - x);
                if (far < light) fill(row + x, n, white, full);
                else if (far > ends && far < dark) fill(row + x, n, s.ink3, full);
                else {
                    const float qx = fabsf(at.u + at.cs * px - e.x) - e.hw + e.round, d = ((qx > 0 && corner > 0 ? size(qx, corner) : high(qx, corner)) - e.round) * e.fit * s.s, out = d - rim;
                    if (thick > 0 && d > -EDGE_PX && out < EDGE_PX) fill(row + x, n, s.ink3, out > -EDGE_PX ? int((EDGE_PX - out) * per) : full);
                    if (d < EDGE_PX) fill(row + x, n, white, d > -EDGE_PX ? int((EDGE_PX - d) * per) : full);
                    looked++;
                }
                x += n;
            }
            left = right = a.x0, wider = 0;
            continue;
        }
        // A plain row begins and ends nearly where the one above did. So the first look is just beside that place: if the eye is not there yet, it is not farther to the left either
        const int beside = left - 3 - wider;
        bool guess = plain && beside > a.x0;
        int first = a.x1;
        float was = FAR;
        for (int x = guess ? beside : a.x0; x < a.x1;) {
            const float px = float(x) + 0.5f, d = at(px), out = d - thick * (1 - hold((at.v - at.sn * px - middle) * half, -0.25f, 0.25f));       // to the edge of the white, and of the outline
            looked++;
            if (guess && (out < EDGE_PX || out > was + 0.01f)) {                // the guess was wrong
                if (was == FAR || out > was + 0.01f) { guess = false, was = FAR, x = a.x0; continue; }
                guess = false;
            }
            if (out >= EDGE_PX) {
                if (plain && out > was + 0.01f) break;                          // it gets farther away again: nothing more comes
                x += int(out - EDGE_PX) + 1, was = out;
                continue;
            }
            if (x < first) first = x;
            was = out;
            if (d <= -EDGE_PX) {                                                // surely white
                int n = int(-d - EDGE_PX) + 1;
                if (solid) for (int q = right - 1; q >= x + n;) {               // and so is everything up to the last place that is
                    const float there = at(float(q) + 0.5f);
                    looked++;
                    if (there <= -EDGE_PX) n = q - x + int(-there - EDGE_PX) + 1; else q -= int(there + EDGE_PX) + 1;
                }
                n = least(n, a.x1 - x), fill(row + x, n, white, full), x += n, right = x;
            } else if (d >= EDGE_PX && out <= -EDGE_PX) {                       // surely outline
                const int n = least(int(low(d, -out) - EDGE_PX) + 1, a.x1 - x);
                fill(row + x, n, s.ink3, full), x += n;
            } else {
                if (thick > 0) row[x] = blend(row[x], s.ink3, out > -EDGE_PX ? int((EDGE_PX - out) * per) : full);
                if (d < EDGE_PX) row[x] = blend(row[x], white, int((EDGE_PX - d) * per));
                x++;
            }
        }
        wider = first < left ? left - first : 0, left = first < a.x1 ? first : a.x0;
    }
    return looked;
}

// A box: his head, a card, a button. How far each of its rows goes to the left and to the right can be reckoned: with its edge, and where it is full. So nobody has to look
// for it, and only the points on its edge are left to ask
int Scene::block(Picture& pic, const Shape& s, Area a) const
{
    const Block b(s);
    const int full = s.alpha + (s.alpha >> 7);
    int looked = 0;
    for (int y = a.y0; y < a.y1; y++) {
        const float down = float(y) + 0.5f - b.my;
        float far[2][2];                                                        // with its edge, where it is full; to the left, to the right
        for (int i = 0; i < 4; i++) far[i >> 1][i & 1] = b.line[i >> 1].reach(i & 1 ? -down : down);
        const int from = int(high(ceilf(b.mx - far[0][0] - 0.51f), float(a.x0))), to = int(low(floorf(b.mx + far[0][1] + 0.51f), float(a.x1)));
        if (from >= to) continue;
        int begins = to, ends = to;
        if (far[1][0] + far[1][1] > 0) begins = int(hold(floorf(b.mx - far[1][0] + 0.51f), float(from), float(to))), ends = int(hold(ceilf(b.mx + far[1][1] - 0.51f), float(begins), float(to)));
        uint16_t* row = pic.row(y);
        if (from < begins) b.rim(row, from, begins, down);
        if (begins < ends) fill(row + begins, ends - begins, s.ink, full);
        if (ends < to) b.rim(row, ends, to, down);
        looked += begins - from + to - ends;
    }
    return looked;
}

template <class D> int Scene::cutout(Picture& pic, const Shape& s, Area a, const Area& strip, D& shape, float soft) const
{
    if (s.inside < 0) return run(pic, s, a, shape, soft);
    const Shape& e = list_[s.inside];
    const uint8_t kind = kind_[s.inside];
    // where a shape is cut off by another one: a cloud has to be gone there, and a pupil reaches a bit under the rim, or a light seam stays
    const float more = soft > 1 ? soft * 0.5f : kind == EYE && e.a[10] > 0 ? -0.6f : 0;
    if (kind == EYE) { Any<Eyeball> c(e); Cut<D, Any<Eyeball>> both(shape, c, more); return run(pic, s, a, both, soft); }
    if (kind == BOX) { Any<Box> c(e); Cut<D, Any<Box>> both(shape, c, more); return run(pic, s, a, both, soft); }
    if (kind != SHAPE && kind != UNDER) return 0;
    if (cuts != s.inside) cuts = s.inside, cutter.make(e, points_ + e.first, e.count, true, true, e.a[0], strip.y0, strip.y1);
    if constexpr (requires { shape.thin; }) if (kind == UNDER) { Under u{cutter}; Cut<D, Under> both(shape, u, more); return run(pic, s, a, both, soft); }
    Cut<D, Sides> both(shape, cutter, more);
    return run(pic, s, a, both, soft);
}

int Scene::paint(Picture& pic, Area only) const
{
    only = only.cut(pic.part).cut({0, 0, w_, h_});
    if (only.empty()) return 0;
    turned = pic.turned, cuts = -1;
    for (int y = only.y0; y < only.y1; y++) fill(pic.row(y) + only.x0, only.x1 - only.x0, back_, 256);
    int looked = 0;
    for (int i = 0; i < n_; i++) {
        if (!kind_[i]) continue;
        const Reach& r = reach_[i];
        if (r.y0 >= only.y1 || r.y1 <= only.y0 || r.x0 >= only.x1 || r.x1 <= only.x0) continue;
        const Area a = Area{r.x0, r.y0, r.x1, r.y1}.cut(only);
        const Shape& s = list_[i];
        const float* v = s.a;
        const auto lines = [&](const Point* p, int n, bool closed, bool full, float round) { sides.make(s, p, n, closed, full, round, a.y0, a.y1), looked += cutout(pic, s, a, only, sides, 1); };
        const auto any = [&](auto shape) { looked += run(pic, s, a, shape, 1); };
        switch (kind_[i]) {
            case BOX: {
                Point p[4];
                if (s.inside < 0) looked += block(pic, s, a); else lines(corners(s, p), 4, true, true, v[4]);
                break;
            }
            case SPARK: {
                Point p[8];
                for (int j = 0; j < 8; j++) {
                    static constexpr int8_t TURN[] = {1, 1, 0, -1, -1, -1, 0, 1};
                    const float k = j & 1 ? v[2] * v[3] : v[2], x = k * TURN[j], y = k * TURN[(j + 6) % 8];
                    p[j] = {v[0] + x * v[5] - y * v[4], v[1] + x * v[4] + y * v[5]};
                }
                lines(p, 8, true, true, 0.6f);
                break;
            }
            case LINE: lines(points_ + s.first, s.count, false, false, v[0]); break;
            case EDGE: lines(points_ + s.first, s.count, true, false, v[0]); break;
            case SHAPE: lines(points_ + s.first, s.count, true, true, v[0]); break;
            case UNDER: {
                cuts = i, cutter.make(s, points_ + s.first, s.count, true, true, 0, only.y0, only.y1);
                Under u{cutter};
                looked += run(pic, s, a, u, 1);
                break;
            }
            case OVAL: { Round<false> o(s); looked += cutout(pic, s, a, only, o, 1); break; }
            case CLOUD: { Round<true> o(s); looked += cutout(pic, s, a, only, o, o.thin); break; }
            case HEART: { Any<Heart> h(s); looked += cutout(pic, s, a, only, h, 1); break; }
            case RING: any(Ring(s)); break;
            case DROP: any(Any<Drop>(s)); break;
            case MOON: any(Any<Moon>(s)); break;
            case EYE: looked += eyeball(pic, s, r, a); break;
            default: break;
        }
    }
    return looked;
}

}  // namespace boop
