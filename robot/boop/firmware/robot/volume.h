// volume.h - how loud is he at how many percent?
//
// The amplifier (AW88298) takes its volume as a number with two halves. The upper one counts steps of 6 dB, the lower one steps of half a dB, and after 11 of those comes the next upper step (its
// data sheet, register 0Ch). Espressif's driver writes one number instead, so in every row of 16 percent the lower half came to 12, 13, 14 and 15. The data sheet doesn't know those, and with them
// he became louder when he should have become softer. Measured in the wire to his loudspeaker, on the robot, on December 29, 2026:
//      percent  100   90   80   79   78   75   70   60   50   40
//      dB       -38  -40  -38  -34  -44  -46  -46  -49  -48  -58
// So at 79 percent he was the loudest of all, and his loudspeaker rattled. Now no step is louder than the one above it. Where the driver was right he is as loud as he always was, within one dB:
// what it takes for half a dB was three eighths of one on the average.
//
// Nothing in here knows the chip (volume.cc does), so tests/test_voice.py can try it on the Mac.
#pragma once
#include <algorithm>
#include <cmath>

namespace boop_robot {

inline int volume_code(float db)                                                // db: what the driver believes, half a dB for each percent. 0 is as loud as it goes
{
    const int half = std::clamp(int(std::lround(db * -2 * 0.75f)), 0, 16 * 12 - 1);
    return half / 12 << 4 | half % 12;
}
inline float amplifier(int percent)                                             // and that is what comes of it: 0 dB is its top
{
    const int code = volume_code(float(percent) / 2 - 50 + 2.609f);             // the driver adds what its 3.3 V are less than the amplifier's 5
    return -6.f * float(code >> 4) - 0.5f * float(code & 15);
}

}  // namespace boop_robot
