// posters.h - Boop goes out: one scene for every kind of evening. weekend.cpp shows the one of the restaurant large and moving, and of the others a small still picture beside each idea.
#pragma once
#include "look.h"
#include "scene.h"

namespace boop {

constexpr int POSTER_W = 320, POSTER_H = 140;

enum Show : uint8_t { PARTY_SHOW, MUSIC_SHOW, COMEDY_SHOW, MARKET_SHOW, DRINKS_SHOW, QUIZ_SHOW, MOVIE_SHOW, THEATER_SHOW, ART_SHOW, SPORTS_SHOW, FIREWORKS_SHOW, KARAOKE_SHOW, SPOT_SHOW, SHOWS };
enum Dish : uint8_t { NOODLES, DUMPLINGS, PIZZA_DISH, SANDWICH, TACO, SEAFOOD, SUSHI, STEW, GRILL, DISHES };

extern const char* const SHOW_NAMES[SHOWS];                                     // the brain calls them by name
extern const char* const DISH_NAMES[DISHES];
Show show_named(const char* name);
Dish dish_named(const char* name);
bool neon_on(float t);                                                          // the sign over the restaurant: it flickers when somebody switches it on
Ink show_ink(Show s);                                                           // the color behind the picture
void draw_poster(Scene& s, const Look& l, Show show, Dish dish, float t);       // the moment t, in seconds, on a Scene of 320 x 140 with show_ink() behind it
void draw_stamp(Scene& s, const Look& l, int w, int h, Show show);              // the middle of it as a small still picture with round corners, w x h
void draw_calm(Scene& s, const Look& l, float x, float y, float breath);         // Boop sits there with closed eyes in a circle of light, and both breathe: 0 is out, 1 is in

}  // namespace boop
