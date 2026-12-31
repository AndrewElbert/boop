// face.h - Boop's face: how it looks, and how it gets from one feeling to the next.
//
// The whole face is a row of numbers (how open the left eye is, how wide the smile is, ...). A feeling is one set of
// such numbers. Nothing jumps: every number hangs on a spring that pulls it to where it should be, with a little bounce.
// What Boop does with its face (blinking, looking around, being petted) is in life.cpp.
#pragma once
#include "look.h"
#include "scene.h"

namespace boop {

enum Part {                                                 // all numbers of the face; L is the eye on the left of the screen
    OPEN_L, OPEN_R,                                         // 1 open, 0 shut
    TOP_L, TOP_R,                                           // how far the upper lid covers the eye, 0 to 1
    TILT_L, TILT_R,                                         // the upper lid leans: + angry, - sad
    LOW_L, LOW_R,                                           // the lower lid is pushed up by a smile
    BEND_L, BEND_R,                                         // a shut eye: + like a hill (happy), - like a bowl (asleep)
    SIZE_L, SIZE_R, PUPIL, CROSS,
    LOOK_X, LOOK_Y,                                         // -1 to 1: where it looks
    BROWS, BROW_Y_L, BROW_Y_R, BROW_T_L, BROW_T_R,          // how visible, how high, how much they lean
    WIDE, SMILE, OPEN, CAT, SKEW, WAVE, TONGUE,             // the mouth
    BLUSH, ROLL, SHIFT_X, SHIFT_Y,
    HEARTS, DIZZY, GLASSES, DOTS, ANGER, SWEAT, WEAR,
    PARTS
};

enum Feeling : uint8_t {                                    // the first 21 are the ones the AI sends
    NEUTRAL, HAPPY, LAUGHING, FUNNY, SAD, ANGRY, CRYING, LOVING, EMBARRASSED, SURPRISED, SHOCKED, THINKING, WINKING, COOL, RELAXED,
    DELICIOUS, KISSY, CONFIDENT, SLEEPY, SILLY, CONFUSED,
    LISTENING, ASLEEP, BLISS, OUCH, BOOPED, WOOZY, YAWNING, PROUD,
    FEELINGS
};
extern const char* const FEELING_NAMES[FEELINGS];
Feeling feeling(const char* name);                          // NEUTRAL when it is unknown

enum Bit : uint8_t { NO_BIT, HEART_BIT, TEAR, ZED, NOTE, SPARK_BIT, WHAT, WOW, PUFF, STAR, WAVING, THUMB };       // little things that fly around the face. The last two are his own hand
enum Hat : uint8_t { NO_HAT, PARTY, NIGHTCAP, HEADPHONES, SCARF, UMBRELLA, SHADES };

class Face {
public:
    const Look* look = &DAY;
    Hat hat = NO_HAT;
    float now[PARTS], want[PARTS];
    float blink = 1;                                        // multiplies how open the eyes are, without a spring
    float talk = 0;                                         // how far the voice opens the mouth right now
    float breath = 0;                                       // up and down, in pixels

    Face();
    void pose(Feeling f);                                   // fills want[]
    void snap();                                            // be there at once
    void kick(Part p, float speed) { speed_[p] += speed; }  // a push, for bounces
    void step(float seconds);
    void toss(Bit kind, float x, float y, float vx, float vy, float size, float seconds = 1.6f);
    void sweep() { for (auto& b : bits_) b.kind = NO_BIT; }
    void draw(Scene& s, float x, float y, float scale, bool small = false) const;      // (x, y) is the middle of the face

private:
    struct Flying { Bit kind = NO_BIT; float x, y, vx, vy, size, age, life, turn; };
    float speed_[PARTS] = {};
    float time_ = 0;
    Flying bits_[14];
    void eye(Scene& s, int side) const;
    void mouth(Scene& s) const;
    void hat_back(Scene& s) const;
    void hat_front(Scene& s) const;
};

}  // namespace boop
