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
    enum Does { NOTHING, TURNS, STOPS };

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

    // 50 times a second: where the eyes look, in degrees. may: he has nothing else to do; hand: somebody pets him, and he leans against it, however loud that is; rest: from one turn to the next.
    // often false: he turns only when nobody knows where his head is
    Does step(int64_t now, float yaw, float pitch, bool may, bool hand, int64_t rest, bool often = true)
    {
        turning_ = turning_ && now - moved_ < 5 * SECOND;
        if (turning_ && !hand && began_ > moved_) { lost(); return STOPS; }
        if (known_ && std::fabs(yaw - yaw_) < SIDE && std::fabs(pitch - pitch_) < UP) { differs_ = 0; return NOTHING; }
        if (!may) { differs_ = 0; return NOTHING; }
        if (!differs_) differs_ = now;
        const int64_t wants = now - differs_;
        if ((known_ && !often) || wants < SECOND / 4 || (moved_ && now - moved_ < rest)) return NOTHING;
        if (!hand && heard_ && now - heard_ < 2 * SECOND && wants < 10 * SECOND) return NOTHING;
        yaw_ = yaw, pitch_ = pitch, moved_ = now, differs_ = 0, known_ = turning_ = true;
        return TURNS;
    }

private:
    std::atomic<int64_t> heard_{0}, began_{0};              // the last sound, and when that began after a silence
    int64_t moved_ = 0, differs_ = 0;                       // the last turn; and since when the eyes have looked elsewhere
    float yaw_ = 0, pitch_ = 0;                             // there it has turned to
    bool known_ = false, turning_ = false;
};

}  // namespace boop_robot
