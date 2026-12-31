// dance.h - Boop dances: two dances that people made up on TikTok, as well as somebody can do them who has a neck, twelve lights and a screen.
//
// A dance is a list of poses (steps.h), and every pose has its count of the music: at that moment he has to be in it. On the way there he does what dancers do: he waits, and then he goes quickly.
// Who made up the steps stands on the screen, as people do it on TikTok ("dc:"). The songs come from the Spotify app on the Mac: see ../../dance.py, which also tells him at which second they are.
// As with the dreams all of it is a function of the time: any moment can be drawn at once, and a test can look at every one of them.
#pragma once
#include "look.h"
#include "scene.h"

namespace boop {

enum Dance : uint8_t { NO_DANCE, RENEGADE, CORVETTE, DANCES };

struct Stance {                                                                 // what the real robot does at a moment
    float yaw = 0, pitch = 0;                                                   // where his head goes to, in degrees: to the right of who looks at him, and up
    Ink left = 0, right = 0;                                                    // the lights on his body, as somebody sees them who looks at him
};

Dance dance_named(const char* name);
const char* dance_credit(Dance d);                                              // who made it up, for the lower edge of the screen
float dance_ends(Dance d);                                                      // so many seconds after it he is back
Ink dance_ink(Dance d, float t);                                                // the color of the stage
void draw_dance(Scene& s, Dance d, float t);                                    // the moment t: seconds since the first count, on a Scene of 320 x 240 with dance_ink() behind it
Stance dance_stance(Dance d, float t);

}  // namespace boop
