// look.h - Boop's look: big sparkling eyes on warm cream, drawn with night-blue ink. While Boop sleeps in a dark room the same face
// wears night colors, so that it does not light up the bedroom. There is only this one look; to change it, change the two lines in look.cpp.
#pragma once
#include "scene.h"

namespace boop {

// the proportions of the face, in pixels around its middle; the eyes are APART from middle to middle
constexpr float EYE_W = 84, EYE_H = 96, EYE_ROUND = 42, APART = 116, EYE_Y = -14, MOUTH_Y = 58, RIM = 4.6f;
constexpr float EYE_TOP = EYE_Y - EYE_H * 0.5f, EYE_OUT = (APART + EYE_W) * 0.5f;                   // the upper edge of the eyes, and their outer one

struct Look {
    bool light;
    // the face. line: the mouth, the brows and the outline of the eyes; wool: the brim of the nightcap; spark: stars and glitter
    Ink back, eye, eye_low, line, cheek, wool, spark, puff, tear;
    // the screens
    Ink card, card2, text, quiet;
    Ink tone(Ink c) const;                                                      // the same color, but dark (or light) enough to read letters in it
    Ink wash(Ink c, float much) const { return mix(card, c, much); }            // a card with a touch of that color
};

extern const Look DAY, NIGHT;

float contrast(Ink a, Ink b);                                                   // 1 (the same) to 21 (black on white). Small letters need 4.5, big ones and icons 3

// one color for every job, the same as in the document "Everything Boop can do"
namespace tint {
constexpr Ink BLUE = 0x5AA9FF, ORANGE = 0xFF9A52, TEAL = 0x3FD9B0, VIOLET = 0xA58BFF, PINK = 0xFF7FB2, GREEN = 0x62D66E, YELLOW = 0xFFD257, RED = 0xFF6666, PLAIN = 0xD5DDF0;
constexpr Ink SUN = 0xFFC94D, MOON = 0xC9D4FF, CLOUD = 0xB4C0D4, SNOW = 0xDDEBFF;
}

}  // namespace boop
