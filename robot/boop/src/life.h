// life.h - what makes Boop feel alive: it blinks, looks around, listens, talks, and reacts to hands.
//
// Everything that happens to Boop comes in here (a feeling from the AI, a finger, a stroke over the head, a shake) and
// leaves as one thing: which feeling the face shows now. The order matters: a reaction beats petting, petting beats the
// feeling from the AI, and that beats being sleepy.
#pragma once
#include "face.h"
#include "sleep.h"
#include <initializer_list>

namespace boop {

class Life {
public:
    enum Mode : uint8_t { IDLE, HEARING, THINKS, TALKING };
    enum Spot : uint8_t { NOWHERE, NOSE, LEFT_EYE, RIGHT_EYE, CHEEK };

    Face face;

    void begin(uint32_t seed);
    void step(float seconds);
    void draw(Scene& s, float x, float y, float scale, bool small = false) const;
    void draw_ears(Scene& s, float x, float y) const;       // x, y: the middle of the bars that show that it listens
    void draw_bed(Scene& s, float x, float y, float scale) const;       // while it sleeps: the blanket, the bubble and the dream, on the full screen

    void feel(Feeling f);                       // the AI sent a feeling, or something nice happened
    void mode(Mode m);
    Mode mode() const { return mode_; }
    void loud(float v) { loud_ = v; }           // 0 to 1: its own voice while it talks, the room while it listens; below 0: nobody knows
    void watch(float x, float y);               // a finger on the glass, in pixels from the middle of the face
    void let_go();
    bool wiggled() const { return turns_ > 0; } // the finger went back and forth: a tickle, not a swipe
    Spot tap(float x, float y);                 // NOWHERE: it hit no part of the face
    void pet(bool on);
    void shake();
    int pick(int n) { return int(any(0, float(n) - 0.001f)); }                   // one of n, by chance
    void lift();
    void dark(bool on);                         // lights off: it falls asleep after a while
    void hears();                               // something is to be heard in the room, so somebody may be there. Once a second at the most
    void wake();
    enum Tune : uint8_t { SILENT, SOFT, BEAT };                                  // soft: headphones, but nothing to nod to
    void music(Tune t);
    void wear(Hat h);                           // NO_HAT takes it off
    void act(Feeling f, float seconds);         // show this for a while, then go on

    // What his camera sees, by way of the Mac (robot/eyes.py). Directions are degrees of his neck: 0 is straight ahead, right and up are more
    void sees(int people, float yaw, float pitch);          // so many people, and there is the one he looks at. Nobody: there they usually are
    void blind() { people_ = 0, home_x_ = home_y_ = 0; }    // he may not look any more, or the Mac is gone
    void sign(const char* name);                            // a hand or a mouth said something: hello, smile, wave, up, ...
    void body(float yaw, float pitch, bool looks, bool covered);                 // his head turns to there; his camera is on; somebody holds a hand before it
    bool there() const { return people_ > 0 && seen_ < 25; }                     // the Mac hears of them every ten seconds at least
    bool looks() const { return looks_; }
    bool open() const { return shows_ != ASLEEP && (!naps() || peek_ > 0); }     // his eyes are open, or one of them is
    void home(float& yaw, float& pitch) const { yaw = home_x_, pitch = home_y_; }

    Feeling shows() const { return shows_; }
    void dream(int n);                          // falls asleep and has this dream
    Sleep sleep;
    bool asleep() const { return shows_ == ASLEEP; }
    bool dreamy() const { return drowsy_ > 0; }
    bool naps() const { return quiet_ > NAP; }  // by day, when nobody has been there for ten minutes: its eyes are shut and its head stands still. A sound in the room is enough to wake it
    Ink glow() const;                           // a color for the lights on the body, 0 is off
    void head(float& yaw, float& pitch) const;  // where the head would like to turn, in degrees

private:
    static constexpr float NAP = 600;           // seconds
    struct Act { Feeling f; float seconds; };
    Act acts_[5];
    int act_n_ = 0;
    Mode mode_ = IDLE;
    Feeling feeling_ = NEUTRAL, shows_ = NEUTRAL, before_ = NEUTRAL;
    Hat hat_ = NO_HAT, own_hat_ = NO_HAT;
    float time_ = 0, feeling_left_ = 0, since_ = 0, mode_since_ = 0, breath_ = 0;                // breath_: where in his breath he is
    float blink_in_ = 2, blink_t_ = -1; int blinks_ = 0;
    float gaze_in_ = 1, gaze_x_ = 0, gaze_y_ = 0;
    float idle_in_ = 20, toss_in_ = 0;
    float far_in_ = 30, far_t_ = 0, far_long_ = 0, far_x_ = 0, far_y_ = 0;       // a long look: so long until the next one, for how long still and in all, and where to, in degrees of the head
    float still_ = 0, nod_t_ = 0, nod_ = 0, nod_in_ = 0;                                         // his voice has been silent for so long; a nod: for how long still, how deep, and so long until the next one
    float loud_ = -1, voice_ = 0, vowel_ = 0, syllable_in_ = 0, syllable_ = 0, bars_[5] = {};
    bool finger_ = false, petted_ = false, dark_ = false;
    Tune music_ = SILENT;
    float finger_x_ = 0, finger_y_ = 0, finger_t_ = 0, pet_t_ = 0, turn_x_ = 0, tune_ = 0;
    int people_ = 0;
    float seen_ = 0, home_x_ = 0, home_y_ = 0;                                   // since the Mac spoke of people; where they are
    float head_x_ = 0, head_y_ = 0, to_x_ = 0, to_y_ = 0;                        // where his head is, and where it turns to
    float ahead_x_ = 0, ahead_y_ = 0;                                            // so much of where his eyes look is no business of his neck
    float smiled_ = 0;                                                           // he has just smiled back: not again and again
    bool body_ = false, looks_ = false, covered_ = false, aside_ = false;        // body_: there is a neck that says where it is, so nobody has to guess. aside_: his eyes rest from somebody's face
    int turns_ = 0, way_ = 0, pokes_ = 0, boops_ = 0, hurt_ = 0;
    float turns_t_ = 0, poke_t_ = 0, drowsy_ = 0, awake_ = 0, quiet_ = 0, peek_ = 0;             // quiet_: nobody has wanted anything for so long, and nothing was to be heard
    uint32_t seed_ = 1;

    float any(float a, float b);
    void play(std::initializer_list<Act> list);
    Feeling choose();
    void greet(Feeling f);                      // what flies around when a feeling starts
    void toss_more(float seconds);
    void look_far(float seconds);
    void glance();
    void look_back();
};

}  // namespace boop
