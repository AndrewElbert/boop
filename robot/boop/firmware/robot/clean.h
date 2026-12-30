// clean.h - the cloud gets the words without the hum
//
// In one room something hums all day. Whoever spoke softly there was often not understood, and single words got lost. Two filters take the hum out of what goes to the cloud:
//      nothing below DEEP. There a fan or a fridge is the loudest, and words are clear without it, as on the telephone
//      Espressif's noise filter (esp_ns.h) learns how loud the room is at every pitch, and takes that away
// The detector of voices (hum.h) hears the same. The listener for his name does not: he was taught with rooms as they are.
//
// Nothing in here knows the chip, and no sound is kept but the last 10 ms, so tests/test_voice.py tries it on the Mac.
#pragma once
#include <algorithm>
#include <cstdint>

#include "room.h"

namespace boop_robot {

class Clean {
public:
    static constexpr int PART = 160;                        // the noise filter wants 10 ms at a time
    static constexpr float DEEP = 200;                      // Hz
    using Filter = void (*)(void* it, int16_t* in, int16_t* out);

    Clean(Filter filter, void* it) : filter_(filter), it_(it) {}                           // it: null, when there was no memory for it. Then only the deep notes go

    void takes(int16_t* pcm, int n)                         // the next piece for the cloud, whole parts of 10 ms. It is clean afterwards
    {
        for (int i = 0; i < n; i++) pcm[i] = int16_t(std::clamp(high_[1].takes(high_[0].takes(pcm[i])), -32768.f, 32767.f));
        int16_t part[PART];
        for (int i = 0; it_ && i + PART <= n; i += PART) filter_(it_, pcm + i, part), std::copy(part, part + PART, pcm + i);
    }

private:
    const Filter filter_;
    void* const it_;
    TwoPoles high_[2]{{DEEP, true}, {DEEP, true}};
};

}  // namespace boop_robot
