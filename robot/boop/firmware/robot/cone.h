// cone.h - spares his small loudspeaker the loudest moments
//
// Speech is soft most of the time, with short peaks that are ten times as high, and the cloud makes those as loud as a number can be. With the volume near 100 they push the cone of the loudspeaker
// further than it can go, and what comes out then nobody has put in: he rattles a bit. The filter for his ear (own_voice.h) knows what went to the loudspeaker and takes that out, but not what the
// loudspeaker made up. So he hardly heard his name while he spoke. Measured on the robot on December 29, 2026, with one sentence and the amplifier at its top:
//      no peak above            0   -3   -5   -7   -9 dB
//      the filter takes out    20   20   23   25   27 dB       with the amplifier 3.5, 5 and 6.5 dB lower: 25, 26, 27
//      all in all he is softer  0  0.5  1.2  1.7  1.8 dB
//      he hears his name at the first call 1 time of 7 (at 0), and 5 times of 7 (at -7 and -9). At the second call always
// So whenever a peak would come out higher than MOST, he lowers his voice for a moment, from a few milliseconds before it, and is back a twentieth of a second later. With the volume below 75 nothing
// happens here. (What people usually do for a small loudspeaker, taking out the low notes, changed nothing: his voice has none.)
//
// Nothing in here knows the chip, so tests/test_voice.py can try it on the Mac.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <utility>

namespace boop_robot {

class Cone {
public:
    static constexpr float MOST = -8;                       // dB: no peak comes out higher. 0 is the highest number there is, with the amplifier at its top

    void play(int16_t* pcm, int n, float amplifier)         // the next piece of his voice, on its way out. amplifier: how loud that one is, in dB
    {
        const int top = std::min(32767, int(32768 * std::pow(10.f, (MOST - amplifier) / 20)));
        if (top == 32767 && gain_ == ONE) return;           // so soft that nothing can happen
        for (; n > 0; pcm += MANY * STEP, n -= MANY * STEP) part(pcm, std::min(n, MANY * STEP), top);
    }

private:
    static constexpr int STEP = 48, MANY = 32;              // samples: 2 ms. And so many steps in one go, a bit more than a piece from the cloud has
    static constexpr int ONE = 1 << 15;                     // as loud as the cloud wants it
    static constexpr int DOWN = ONE / 5, UP = ONE / 50;     // so much his voice may change in one step: down in a few milliseconds, up in fifty

    void part(int16_t* pcm, int n, int top)
    {
        const int steps = (n + STEP - 1) / STEP;
        int at[MANY + 1];                                   // how loud he is at every border between two steps. At first: how loud he may be in the step before it
        for (int k = 0; k < steps; k++) {
            int peak = 1;
            for (int i = k * STEP; i < std::min(n, (k + 1) * STEP); i++) peak = std::max(peak, std::abs(int(pcm[i])));
            at[k + 1] = std::min(ONE, top * ONE / peak);
        }
        at[0] = gain_;
        for (int k = steps - 1, behind = at[steps]; k > 0; k--) at[k] = std::min({std::exchange(behind, at[k]), at[k], at[k + 1] + DOWN});       // the way down, seen from its end. Louder than either step beside it may be he never is
        for (int k = 1; k <= steps; k++) at[k] = std::min(at[k], at[k - 1] + UP);                                                             // and the way up
        for (int k = 0; k < steps; k++) {
            if (at[k] == ONE && at[k + 1] == ONE) continue;
            int gain = at[k] << 8;
            const int change = ((at[k + 1] << 8) - gain) / STEP;
            for (int i = k * STEP; i < std::min(n, (k + 1) * STEP); i++, gain += change) pcm[i] = int16_t(std::clamp((pcm[i] * (gain >> 8) + ONE / 2) >> 15, -top, top));       // a piece can begin with a peak, and nobody saw that coming
        }
        gain_ = at[steps];
    }
    int gain_ = ONE;
};

}  // namespace boop_robot
