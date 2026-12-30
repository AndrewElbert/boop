// breath.h - does the first half of the chip still get a moment for itself?
//
// The microphone's task works there. While he speaks it also takes his own voice out of what it hears, and on 2026-12-29 a step of that took longer than the
// sound that it was for. From then on the next sound was always there already, the task never had to wait, and whoever comes after it got no turn any more.
// After ten seconds the chip's watchdog started him anew, in the middle of a sentence. (Why it was so slow: quick_ear.cc.)
// So the task looks twice a second whether its half of the chip was free for a moment. If not, it leaves that work out for a minute. The price: for that long he
// does not notice his name while he speaks himself. And it writes down who had the tightest half second, so that nobody has to guess next time.
// It only does that when it has taken the time itself: while a line to the cloud opens, its keys need this half for a second, and that is nobody's fault.
//
// Nothing in here knows the chip (that is breath.cc), so tests/test_voice.py can take his breath away on the Mac. Moments are in microseconds.
#pragma once
#include <algorithm>
#include <cstdint>
#include <utility>

namespace boop_robot {

class Breath {
public:
    static constexpr int64_t LOOK = 500000, REST = 60000000;
    static constexpr int LEAST = 2, MINE = 50;              // so many percent of the time have to be left. If not, it is the microphone's fault from so many percent on
    static constexpr int WHO = 8, EAR = 7;                  // nobody, the microphone, and six others. The last of them is the listener for his name, who works here, too
    static constexpr int BOTH = 75, LONG = 4;               // so when those two have so many percent, it is also their fault, but only after so many looks: he often catches up for a second, when a line has just opened
    using Clocks = uint32_t[WHO];                           // for how many microseconds each of them has had this half so far. They begin at 0 again after 71 minutes
    struct Minute { int out = 0, tight[WHO] = {-1}; };      // so often it was out of breath, and who had how many percent of the tightest half second. -1: nobody has looked

    bool due(int64_t now) const { return now - seen_ >= LOOK; }
    bool rests(int64_t now) const { return now < until_; }  // without the heavy work
    bool out(int64_t now, const Clocks& has)                // true: since the last look nobody else had a chance
    {
        const int64_t since = now - std::exchange(seen_, now);
        for (int i = 0; i < WHO; i++) {
            last_[i] = i && (!had_[i] || !has[i]) ? 0 : int(std::min<int64_t>(100, int64_t(uint32_t(has[i] - had_[i])) * 100 / since));                  // one that is new or gone tells nothing
            had_[i] = has[i];
        }
        if (since > 2 * LOOK) return full_ = 0, false;      // the microphone was off, so this says nothing
        if (minute_.tight[0] < 0 || last_[0] < minute_.tight[0]) for (int i = 0; i < WHO; i++) minute_.tight[i] = last_[i];
        full_ = last_[0] < LEAST && last_[1] + last_[EAR] >= BOTH ? full_ + 1 : 0;
        if (full_ < LONG && (last_[0] >= LEAST || last_[1] < MINE)) return false;
        minute_.out++, until_ = now + REST, full_ = 0;
        return true;
    }
    Minute tell() { return std::exchange(minute_, {}); }    // and begins the next one
    int64_t seen() const { return seen_; }                  // the last look, and who had how many percent of the time before it
    int last(int who) const { return last_[who]; }

private:
    int64_t seen_ = 0, until_ = 0;
    Clocks had_ = {};
    int last_[WHO] = {}, full_ = 0;
    Minute minute_;
};

// ---- breath.cc
bool breathless();                                          // for the microphone's task, after every piece of sound: true as long as it has to leave the heavy work out
Breath::Minute tightest();                                  // for the pulse: the time since the last call

}  // namespace boop_robot
