// drawing.h - Boop draws you, with a pencil
//
// The Mac has looked at one picture of whoever sits in front of him and made lines out of it (../../portrait.py), and here he draws them, one after the other.
//
// The lines come as one short text with three signs for a point. As a list of numbers they would need thirty times the memory while somebody reads them.
// A drawing is only here, and only as long as it is on the screen: when he closes it, it is gone.
#pragma once
#include "look.h"
#include "scene.h"

namespace boop {

class Drawing {
public:
    bool read(const char* text);                            // false: there is no drawing in it
    void forget();
    bool on() const { return n_ > 0; }
    void step(float dt) { t_ += dt; }
    bool draws() const { return on() && t_ < ends_; }
    bool rests() const { return t_ > ends_ + SIGNS; }       // nothing moves any more
    bool looks_up() const;                                  // at the one he draws, and then at his paper again, as people do
    int drawn() const;                                      // so many of his lines are there
    void paint(Scene& s, const Look& l) const;              // on a Scene of 320 x 240 with paper() behind it
    static Ink paper(const Look& l) { return l.light ? 0xFFFDF6 : l.card; }

private:
    enum Pen : uint8_t { EDGE, FACE, FINE, SHADE, DOT, LIPS, BLUSH, PENS, MORE };           // as in portrait.py. MORE: the line goes on
    static constexpr int POINTS = 400, LINES = 100, PIECE = 6;                              // a long line is made of short pieces, because a shape on the screen costs what the box around it is large
    static constexpr float WAITS = 0.6f, SIGNS = 1.2f;      // seconds: an empty paper at first, and at the end a small Boop comes up beside his work
    struct Spot { int16_t x; uint8_t y, pen; };
    Spot p_[POINTS] = {};
    float begin_[LINES] = {}, end_[LINES] = {};             // when each line begins and ends. Before that the pencil is on its way to it
    int n_ = 0, lines_ = 0;
    float t_ = 0, ends_ = 0;
    int after(int i) const { while (++i < n_ && p_[i].pen == MORE) {} return i; }
};

}  // namespace boop
