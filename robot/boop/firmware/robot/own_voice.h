// own_voice.h - he hears his name while he speaks
//
// His loudspeaker sits a few centimeters from his microphone, so he hears himself much louder than whoever calls him. M5Stack turns the microphone up as far as it goes, for voices from across
// the room. Then his own voice is cut off at the top, and what is cut off nobody can take out again. Behind it came Espressif's filter for telephone calls, which holds down whatever is left.
// Tried aloud on December 29, 2026, with the volume at 100: of 43 calls while he spoke he heard none. So now
//      the microphone stands at GAIN (afe_audio_engine.cc turns it down), and his voice fits in. At 18 dB it did so only up to a volume of 78: there he heard 8 calls of 9, and 2 of 25 above that.
//      At 9 dB he hears a caller in a quiet room, near and far, as well as with M5Stack's 37.5 (65 calls of 84, all three), at 6 dB not quite (60)
//      while the loudspeaker sounds, Espressif's filter for listeners takes his voice out, and lets everything else through as it is
//      at last all of it becomes as loud as it always was. The listener for his name needs that: with everything so much softer he hears 20 calls instead of 26, and from far away none
//      and the listener for his name may be a bit less sure than Espressif wants (KEEN). Out of the silence of a real room, with his head still, he heard 12 calls of 21 at 0.587, and all 21 at 0.54. Of 27
//      calls that were 27 to 35 dB softer than his own voice it hears 13 and 19. What that costs, with Espressif's real library and the voices of the Mac: nothing in 50 minutes of ordinary English, and at
//      0.5 it was fooled 3 times. In 25 minutes of texts full of words that sound like his name ("the next train") 3 times instead of never, and 8 times at 0.5. With his real voice on the robot never,
//      even at 0.5, in 28 answers full of such words
//      and when he says the words himself that wake him ("just say Hi, Stack Chan!"), nobody has called him. In a quiet room what is left of them is soft but clear, and he believed it 2 times of 7
//
// It also adds up how loud he is in his own ear, for the log: a few numbers for everything that he says, no sound.
// Nothing in here knows the chip (that is own_voice.cc), so tests/test_voice.py can try it on the Mac.
#pragma once
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <utility>

namespace boop_robot {

class OwnVoice {
public:
    static constexpr int PIECE = 512;                       // samples: so much the filter takes at a time. 32 ms
    static constexpr float GAIN = 9, USUAL = 37.5f;         // of the microphone, in dB: now, and in M5Stack's program
    static constexpr int LOUDER = 27246;                    // the difference as a factor, in 1024ths
    static constexpr float KEEN = 0.54f;                    // so sure his listener has to be that somebody has called him. By itself it wants 0.587
    static constexpr int TOP = 32000;                       // what is louder than that has probably been cut off
    using Filter = void (*)(void* it, int16_t* heard, int16_t* said, int16_t* left);

    struct Loud {                                           // one of the three: what the microphone hears, what goes to the loudspeaker, what is left of it
        int64_t sum = 0; int top = 0, cut = 0;             // whole numbers: with half ones the chip would be busy for longer than with everything else in here
        void add(const int16_t* pcm, int n) { for (int i = 0; i < n; i++) { const int v = std::abs(int(pcm[i])); sum += v * v, top = std::max(top, v), cut += v >= TOP; } }
        int db(int pieces) const { return pieces && sum > 0 ? int(std::lround(10 * std::log10(double(sum) / pieces / PIECE / 32768 / 32768))) : -99; }     // on the average. 0 is as loud as it goes
        int top_db() const { return top ? int(std::lround(20 * std::log10(top / 32768.))) : -99; }
    };
    struct Told { int pieces = 0; Loud heard, said, left; };                               // about one thing that he said

    explicit OwnVoice(int16_t* memory) : heard_(memory), said_(memory + PIECE), left_(memory + 2 * PIECE) {}                     // room for three pieces
    void filter(Filter filter, void* it) { filter_ = filter, it_ = it; }                   // without one he hears himself, and all the rest works

    int16_t* take(const int16_t* both, bool sounds)         // the next piece from the microphone, and between its numbers those that went to the loudspeaker. What comes back is for the listener
    {
        for (int i = 0; i < PIECE; i++) heard_[i] = both[2 * i], said_[i] = both[2 * i + 1];
        int16_t* const now = sounds && filter_ ? left_ : heard_;
        if (now == left_) {
            filter_(it_, heard_, said_, left_);
            sum_.pieces++, sum_.heard.add(heard_, PIECE), sum_.said.add(said_, PIECE), sum_.left.add(left_, PIECE);
        }
        else if (sum_.pieces) told_ = std::exchange(sum_, {});
        if (int n = name_; n > 0 && n < ALWAYS) name_.compare_exchange_strong(n, n - 1);
        for (int i = 0; i < PIECE; i++) now[i] = int16_t(std::clamp((now[i] * LOUDER + 512) >> 10, -32768, 32767));
        return now;
    }
    Told tell() { return std::exchange(told_, {}); }        // he has just finished something. No pieces: he has not

    // ---- the words that wake him, in his own mouth. From any task
    static bool name_in(const char* text)                   // however somebody writes them: "Hi, Stack Chan!", "StackChan"
    {
        static constexpr char NAME[] = "stackchan";
        int at = 0;
        for (; *text && NAME[at]; text++) {
            const int c = *text | 32;                       // small letters. Everything else does not count
            if (c >= 'a' && c <= 'z') at = c == NAME[at] ? at + 1 : c == NAME[0];
        }
        return !NAME[at];
    }
    void says_name(bool yes) { if (int always = ALWAYS; yes) name_ = ALWAYS; else name_.compare_exchange_strong(always, AFTER); }                   // he begins a sentence with them, or one without
    bool says_name() const { return name_ > 0; }            // whoever calls him now is himself

private:
    static constexpr int ALWAYS = 1 << 30, AFTER = 25;      // pieces: the listener is sure up to a third of a second after a word, and the loudspeaker is a bit behind, too
    int16_t *heard_, *said_, *left_;
    Filter filter_ = nullptr;
    void* it_ = nullptr;
    Told sum_, told_;
    std::atomic<int> name_{0};
};

// ---- own_voice.cc
OwnVoice* own_voice();                                      // with its filter. It stays as long as the program runs. nullptr: no memory
void tell(const OwnVoice::Told& told);                      // into the log

}  // namespace boop_robot
