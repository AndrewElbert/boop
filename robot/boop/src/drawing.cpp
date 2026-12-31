// drawing.cpp - see drawing.h
#include "drawing.h"

#include "stage.h"

namespace boop {
namespace {
constexpr int WIDE = 320, HIGH = 240;
constexpr float WIDTH[] = {3.4f, 3, 1.9f, 1.5f, 0, 2.6f, 0};                    // of each pen, in pixels
constexpr float QUICK[] = {330, 210, 230, 1200, 0, 170, 0};                     // and so many pixels a second
constexpr float SHORT = 5, LONG = 9;                                            // seconds for all of it: nobody waits longer, and in less nobody sees how he does it
float way(float x0, float y0, float x1, float y1) { return sqrtf((x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0)); }
}  // namespace

void Drawing::forget()                                                          // nothing of it stays in his memory. (Not as "*this = Drawing()": that is 2.4 kB on a small stack)
{
    for (Spot& p : p_) p = {};
    n_ = lines_ = 0, t_ = ends_ = 0;
}

bool Drawing::read(const char* text)
{
    forget();
    uint8_t pen = PENS;
    for (const char* c = text; *c && n_ < POINTS;) {
        if (*c >= 'a' && *c < 'a' + PENS) { pen = uint8_t(*c++ - 'a'); continue; }
        int v = 0;
        for (int i = 0; i < 3; i++, c++) { if (*c < 35 || *c > 91) { forget(); return false; } v = v * 57 + *c - 35; }             // the three signs of a point (portrait.pack)
        if (pen == PENS || v >= WIDE * HIGH || (pen != MORE && ++lines_ > LINES)) { forget(); return false; }
        p_[n_++] = {int16_t(v % WIDE), uint8_t(v / WIDE), pen}, pen = MORE;
    }
    // first how long everything takes at his own speed, then so much quicker or slower that all of it fits
    float t = 0, x = WIDE / 2, y = HIGH / 2;
    for (int a = 0, line = 0, b; a < n_; a = b, line++) {
        b = after(a);
        float far = 0;
        for (int i = a + 1; i < b; i++) far += way(p_[i - 1].x, p_[i - 1].y, p_[i].x, p_[i].y);
        const uint8_t k = p_[a].pen;
        begin_[line] = t += (k == SHADE ? 0.004f : 0.05f) + way(x, y, p_[a].x, p_[a].y) / 1400;
        end_[line] = t += QUICK[k] > 0 ? 0.01f + far / QUICK[k] : 0.2f;
        x = p_[b - 1].x, y = p_[b - 1].y;
    }
    const float k = t > 0 ? hold(t, SHORT, LONG) / t : 1;
    for (int i = 0; i < lines_; i++) begin_[i] = WAITS + begin_[i] * k, end_[i] = WAITS + end_[i] * k;
    ends_ = WAITS + t * k;
    return on();
}

bool Drawing::looks_up() const { return !draws() || fmodf(t_ + 0.7f, 4.6f) < 2; }                    // two seconds is what his neck needs to be quiet about it (robot/neck.h)

int Drawing::drawn() const
{
    int n = 0;
    while (n < lines_ && end_[n] <= t_) n++;
    return n;
}

void Drawing::paint(Scene& s, const Look& l) const
{
    const Ink back = paper(l), inks[] = {l.line, l.line, mix(l.line, back, 0.3f), mix(l.line, back, 0.52f), l.line, mix(l.cheek, l.line, 0.12f), l.cheek};
    Point tip = {WIDE / 2, HIGH / 2}, last = tip;                               // of the pencil
    s.place(0, 0);
    for (int a = 0, line = 0, b; a < n_; a = b, line++) {
        b = after(a);
        const Spot* p = p_ + a;
        const int n = b - a;
        const float k = part(t_, begin_[line], end_[line]), width = WIDTH[p->pen];
        const bool now = t_ > (line ? end_[line - 1] : 0) && t_ <= end_[line];
        if (now) { const float g = ease(part(t_, line ? end_[line - 1] : WAITS, begin_[line])); tip = {last.x + (p->x - last.x) * g, last.y + (p->y - last.y) * g}; }
        last = {float(p[n - 1].x), float(p[n - 1].y)};
        if (p->pen == DOT || p->pen == BLUSH) {                                 // its middle, and a point on its edge
            const float r = (n > 1 ? way(p->x, p->y, p[1].x, p[1].y) : 3) * ease(k);
            if (p->pen == DOT) s.oval(p->x, p->y, 2 * r, 2.3f * r, inks[DOT]), s.oval(p->x - r * 0.3f, p->y - r * 0.42f, 0.75f * r, 0.75f * r, back);
            else s.fade(0.42f), s.cloud(p->x, p->y, 3.2f * r, 2.7f * r, inks[BLUSH]), s.fade(1);
            last = {float(p->x), float(p->y)};
            continue;
        }
        float left = 1e9f;                                                      // so many pixels of it are there
        if (k < 1) {
            left = 0;
            for (int i = 1; i < n; i++) left += way(p[i - 1].x, p[i - 1].y, p[i].x, p[i].y);
            left *= k;
        }
        for (int i = 0; i == 0 || i < n - 1; i += PIECE - 1) {
            Point q[PIECE];
            int m = 0;
            for (int j = i; j < n && m < PIECE && left > 0; j++) {
                q[m] = {float(p[j].x), float(p[j].y)};
                if (m && k < 1) {
                    const float far = way(q[m - 1].x, q[m - 1].y, q[m].x, q[m].y);
                    if (far >= left) q[m] = {q[m - 1].x + (q[m].x - q[m - 1].x) * left / far, q[m - 1].y + (q[m].y - q[m - 1].y) * left / far};
                    if (left -= far; left <= 0 && now) tip = q[m];
                }
                m++;
            }
            if (m > 1) s.line(q, m, width, inks[p->pen]); else s.skip();        // its place stays free, so all the others keep their numbers
        }
    }
    if (draws()) {                                                              // the pencil, a bit restless
        s.place(tip.x, tip.y, 1, 0.09f * sinf(t_ * 13));
        const Point wood[] = {{1.5f, -2.5f}, {8, -13}}, body[] = {{9.5f, -15.5f}, {25, -41}}, band[] = {{25, -41}, {27, -44}}, end[] = {{27.5f, -45}, {29.5f, -48}};
        s.line(wood, 2, 5, 0xE9BE8C), s.line(body, 2, 10, 0xFFB21E), s.line(band, 2, 10, 0xB9C3DC), s.line(end, 2, 9, 0xFF7F9A), s.oval(1, -1.6f, 3.4f, 3.4f, l.light ? 0x232845 : 0x5C6180);
    } else {                                                                    // and at the end somebody is proud of it
        const float g = part(t_, ends_, ends_ + SIGNS);
        small_boop({s, 0, 0, 1}, 292, 262 - 47 * spring(g), 1.15f, 0.1f * sinf(g * 12) * (1 - g), 0, 0, true);
    }
    s.place(0, 0);
}

}  // namespace boop
