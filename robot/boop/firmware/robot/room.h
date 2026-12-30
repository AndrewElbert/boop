// room.h - is something to be heard in the room?
//
// By day he takes a nap when it has been quiet for ten minutes (src/life.cpp). A voice, a door or a cup on the table says that somebody is there: then he stays awake, or wakes up.
// Every room has its own silence, and what does not count is what always hums: a fan, a fridge and the power line lie below 300 Hz, and the motors in his neck are loud above 1000 Hz. So he weighs only
// what lies between, where most of a voice is, too.
//
// No sound is kept in here, only how loud it was. Nothing in here knows the chip, so tests/test_voice.py tries it on the Mac.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace boop_robot {

struct TwoPoles {                                            // takes away what lies below so many Hz (high) or above. At 16,000 numbers a second
    float b0, b1, b2, a1, a2, s1 = 0, s2 = 0;
    TwoPoles(float hz, bool high)
    {
        const float w = std::tan(3.14159265f * hz / 16000), d = 1 + 1.41421356f * w + w * w;
        b0 = (high ? 1 : w * w) / d, b1 = high ? -2 * b0 : 2 * b0, b2 = b0, a1 = 2 * (w * w - 1) / d, a2 = (1 - 1.41421356f * w + w * w) / d;
    }
    float takes(float x)
    {
        const float y = b0 * x + s1;
        s1 = b1 * x - a1 * y + s2, s2 = b2 * x - a2 * y;    // so it has to remember two numbers and not four
        return y;
    }
};

class Room {
public:
    static constexpr float OVER = 12;                       // so many dB above the silence
    static constexpr float FAINT = 15;                      // and in a silent room no less than that: 75 dB below the loudest there is. A voice from the far end of a room has 65
    static constexpr int ROW = 3;                           // and for so many pieces of 10 ms: a single one may be a click

    bool hears(const int16_t* pcm, int n, int step)         // 10 ms from the microphone. Every step-th number belongs to it
    {
        float sum = 0;
        int count = 0;
        for (int i = 0; i < n; i += step, count++) {
            const float x = low_[1].takes(low_[0].takes(high_[1].takes(high_[0].takes(pcm[i]))));
            sum += x * x;
        }
        if (!count) return false;
        const float db = 10 * std::log10(sum / float(count) + 0.1f);
        if (!known_) silence_ = db, known_ = true;
        silence_ += db < silence_ ? (db - silence_) * 0.1f : 0.005f;                       // it is learned quickly and forgotten slowly, half a dB a second: a fan that begins to turn is a part of the silence soon
        row_ = db > std::max(silence_ + OVER, FAINT) ? row_ + 1 : 0;
        return row_ >= ROW;
    }

private:
    TwoPoles high_[2]{{300, true}, {300, true}}, low_[2]{{1000, false}, {1000, false}};
    float silence_ = 0;
    int row_ = 0;
    bool known_ = false;
};

}  // namespace boop_robot
