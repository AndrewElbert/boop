// hum.h - he notices when somebody stops talking, also where something hums
//
// Espressif's detector says whether somebody is speaking, and his face goes by it: he listens, or he thinks. In one room there is a steady hum, 17 dB louder than the silence in a quiet one.
// From then on it took the hum for a voice and mostly did not notice an end. With its real library in the simulator, and a hum made of numbers, it does the same: in every pause it heard somebody.
// So it gets the sound that the cloud gets, without the hum (clean.h), and so soft that the silence of the room, which he learns, is never louder than SILENCE. From 8 dB above that on it begins to take
// a hum for a voice.
// The first version had only the high-pass of clean.h in front of it. That was right in every pause, but of a soft sentence in the hum it noticed only 40 to 74 %, and he could begin to think while
// somebody still spoke (docs/tried.md, 2026-12-30).
//
// Nothing in here knows the chip, and no sound is kept but the last 30 ms, so tests/test_voice.py tries it on the Mac.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace boop_robot {

class Hum {
public:
    static constexpr int PIECE = 480;                       // the detector wants 30 ms at a time
    static constexpr int VOICE = 192, OVER = 160;           // ms: after so long it is a voice, and after so long without one it is over. What the noise filter leaves of a hum is sometimes
                                                            // like a short word, and a soft word has holes. With 128 and 100, Espressif's own numbers, he took three times as much of the silence for a voice
    static constexpr float SILENCE = 44;                    // dB: 46 below the loudest there is
    static constexpr float FORGETS = 0.01f;                 // dB for each 10 ms: one a second. So a hum that gets louder is a part of the silence soon, and a long sentence is not: it has short pauses
    using Detector = bool (*)(void* it, int16_t* piece);    // is that a voice? No piece: somebody else may speak next, so forget who spoke

    Hum(Detector detector, void* it) : detector_(detector), it_(it) {}

    void begins()                                           // he begins to listen. What was there before does not count, but the silence of the room he still knows
    {
        at_ = 0, sum_ = 0, speaks_ = false;
        detector_(it_, nullptr);
    }
    bool speaks(const int16_t* pcm, int n)                  // what he hears while he listens, in pieces of any length. true: somebody is speaking
    {
        for (int i = 0; i < n; i++) {
            const float x = pcm[i];
            piece_[at_++] = pcm[i], sum_ += x * x;
            if (at_ % PART == 0) learns(10 * std::log10(sum_ / PART + 0.1f)), sum_ = 0;
            if (at_ == PIECE) at_ = 0, speaks_ = asks();
        }
        return speaks_;
    }

private:
    static constexpr int PART = 160;                        // 10 ms

    void learns(float db)
    {
        if (!known_) silence_ = db, known_ = true;
        silence_ += db < silence_ ? (db - silence_) * 0.1f : FORGETS;
    }
    bool asks()
    {
        if (silence_ > SILENCE) {
            const float softer = std::pow(10.f, (SILENCE - silence_) / 20);
            for (int16_t& x : piece_) x = int16_t(x * softer);
        }
        return detector_(it_, piece_);
    }

    const Detector detector_;
    void* const it_;
    int16_t piece_[PIECE];
    float sum_ = 0, silence_ = 0;
    int at_ = 0;
    bool known_ = false, speaks_ = false;
};

}  // namespace boop_robot
