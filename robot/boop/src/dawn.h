// dawn.h - the sky behind the words for the day. In the morning the sun rises (it is Boop), and a goal that somebody lived becomes a star.
//
// Both pieces are functions of the time t, like the dreams and the posters. How bright the sky is, is one number: 0 is night, 1 is day.
#pragma once
#include "life.h"
#include "stage.h"

namespace boop {

constexpr int SKY_STARS = 60;                                                   // so many stars are drawn. When there are more, the first ones get bigger
constexpr float RISEN = 5.8f, LANDED = 1.75f;                                   // seconds: from then on the sun is the small face in the corner; the new star is in its place
constexpr float CLEAR = 0.8f;                                                   // so long the stars need to go away again

struct Heaven { int stars, moon; };                                             // goals lived so far; and how far the moon is: 0 is a new moon, 90 half of it, 180 a full one

void day_sky(Scene& s, const Look& l);                                          // how it is after the sunrise: the paper for the words
void sunrise(Scene& s, Life& life, const Heaven& h, float t);
void starlight(Scene& s, const Look& l, const Heaven& h, float t, float gone);  // the last of the stars is the new one. gone: since when the day comes back, 0 for not yet
Point star_at(int n);                                                           // every star has its own place, for ever
Ink dawn_glow(float t);                                                         // the lights on Boop's body rise with it

}  // namespace boop
