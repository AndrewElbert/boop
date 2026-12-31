// neck.h - his eyes are quick, and his head comes after them
//
// When, and how fast?
//
// The motors in his neck sit beside his microphone. M5Stack's software moves them like a spring, fast at first and then ever slower, and the longer the way, the faster: up to 33 degrees a second. That was nearly as
// loud in his ear as somebody who calls him from across the room. Tried aloud on December 29, 2026: when they worked during his name he heard 1 call of 8, and 22 of 32 when they did not.
// Measured in his own ear, above the silence between 2000 and 8000 Hz, where they are loudest:
//      15 degrees a second: nothing    24: 8 dB    46: 10 dB    a motor that goes the whole way by itself, as fast as it can: 18 dB
// So he turns his head slowly, however long the way is. He begins when it is quiet, and when somebody says something he holds still, as people do. In a room that is never quiet he waits for a while and turns it anyway.
//
// And in a talk? Until 2026-12-30 his head stood still from his name to the last word, and that looked stiff. Now it goes with his face, but never while somebody may be talking to him:
//      he thinks    only when the cloud has the words. That somebody pauses for 0.6 seconds is not enough: after every fourth or fifth of those pauses they went on (239 times in 1025 answers)
//      he speaks    then his own voice is far louder in his ear than his neck, so no sound stops him
//      he listens   he only comes home from where he was when he spoke: as soon as nobody says anything, or not at all, and the first word stops him
//
// Home is straight ahead, or where somebody is: his camera finds that out (eyes.h). So when he listens he looks at whoever talks to him, and he was turned to them before they said anything.
//
// Nothing in here knows the chip, so tests/test_voice.py tries it on the Mac.
#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>

namespace boop_robot {

struct Spring { float stiffness, damping; };

class Neck {
public:
    static constexpr int64_t SECOND = 1000000;
    static constexpr float TOP = 12;                        // degrees a second
    static constexpr float SIDE = 4, UP = 3;                // for less than that, in degrees, only the eyes move
    static constexpr float NOD = 2;                         // while he speaks: a nod is smaller than a look around
    static constexpr int64_t GESTURE = SECOND * 9 / 10;     // from one turn to the next in a talk
    static constexpr int64_t TAIL = SECOND * 4 / 10;        // so long after his last word what he hears is still himself
    static constexpr float STRIDE = 27;                     // no way is longer than that. Whoever sits on the other side of the table gets two, with a rest between them
    static bool far(float yaw, float pitch) { return std::fabs(yaw) > 9 || std::fabs(pitch) > 6; }           // a long look around (src/life.cpp): farther than any glance. Counted from home
    static constexpr int64_t FAR = 2 * SECOND;              // for the way there and back he does not rest longer than that, or the look is over before his head has followed
    enum Does { NOTHING, TURNS, STOPS };
    enum When { FREE, THINKS, SPEAKS, LISTENS, BUSY };      // free: nobody wants anything from him; busy: the line opens, or he does not even run yet

    static Spring spring(float way)                         // one that does not swing, for a way of so many degrees
    {
        // It has its top speed of way * w / e after 1 / w seconds, and after 7 / w it is there. More than 27 degrees are a way that the cloud has sent him: back from there he may be heard
        const float w = std::clamp(TOP * 2.71828f / std::max(std::fabs(way), 1.f), 1.2f, 5.f);
        return {w * w, 2 * w};
    }

    void hears(int64_t now)                                 // something is to be heard in the room (room.h). This one comes from another task
    {
        if (now - heard_ > SECOND / 2) began_ = now;
        heard_ = now;
    }
    void lost() { known_ = turning_ = false; }              // somebody else moves it. Afterwards it comes back

    float yaw() const { return yaw_; }                      // there it turns to, in degrees
    float pitch() const { return pitch_; }
    bool side() const { return side_; }                     // has the one motor anything to do for that, and the other? Nobody sees less than a degree, and on its way a motor gets a new order 50 times a second
    bool up() const { return up_; }

    // 50 times a second: where the eyes look, in degrees. hand: somebody pets him, and he leans against it, however loud that is; rest: from one turn to the next, while he is free.
    // often false: he only comes home, and only when nobody knows where his head is
    Does step(int64_t now, float yaw, float pitch, When when, bool hand, int64_t rest, bool often = true, float home_yaw = 0, float home_pitch = 0)
    {
        if (!often || when == LISTENS) yaw = home_yaw, pitch = home_pitch;          // to whoever is there, whatever his face does: it learns a moment later than this neck that he listens
        const bool speaks = when == SPEAKS, deaf = speaks || (hand && when == FREE), talks = speaks || when == THINKS || when == LISTENS;
        if (speaks) spoke_ = now;
        turning_ = turning_ && now - moved_ < 5 * SECOND;
        const bool somebody = spoke_ && moved_ <= spoke_ + SECOND ? heard_ > std::max(moved_, spoke_ + TAIL) : began_ > moved_;            // right after his own voice there is no silence in which another one could begin
        if (turning_ && !deaf && somebody) { lost(); return STOPS; }
        if (known_ && std::fabs(yaw - yaw_) < SIDE && std::fabs(pitch - pitch_) < (speaks ? NOD : UP)) { differs_ = 0; return NOTHING; }
        if (when == BUSY || (when == LISTENS && (moved_ > spoke_ || now - heard_ < SECOND / 5 || now - spoke_ > SECOND))) { differs_ = 0; return NOTHING; }
        if (!differs_) differs_ = now;
        const int64_t wants = now - differs_;
        if ((known_ && !often) || wants < (talks ? SECOND / 10 : SECOND / 4) || (moved_ && now - moved_ < (talks ? GESTURE : far(yaw - home_yaw, pitch - home_pitch) || far(yaw_ - home_yaw, pitch_ - home_pitch) ? std::min(rest, FAR) : rest))) return NOTHING;
        if (!deaf && when != LISTENS && heard_ && now - heard_ < (when == THINKS ? SECOND / 2 : 2 * SECOND) && wants < 10 * SECOND) return NOTHING;
        if (known_) yaw = std::clamp(yaw, yaw_ - STRIDE, yaw_ + STRIDE), pitch = std::clamp(pitch, pitch_ - STRIDE, pitch_ + STRIDE);
        side_ = !known_ || std::fabs(yaw - yaw_) >= 1, up_ = !known_ || std::fabs(pitch - pitch_) >= 1;
        if (side_) yaw_ = yaw;
        if (up_) pitch_ = pitch;
        moved_ = now, differs_ = 0, known_ = turning_ = true;
        return TURNS;
    }

private:
    std::atomic<int64_t> heard_{0}, began_{0};              // the last sound, and when that began after a silence
    int64_t moved_ = 0, differs_ = 0, spoke_ = 0;           // the last turn; since when the eyes have looked elsewhere; and when he spoke last
    float yaw_ = 0, pitch_ = 0;                             // there it has turned to
    bool side_ = false, up_ = false, known_ = false, turning_ = false;
};

}  // namespace boop_robot
