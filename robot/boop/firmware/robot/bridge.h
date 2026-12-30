// bridge.h - a piece of his voice is late: nobody shall hear a hole
//
// This goes on with the sound from before.
//
// A vowel is one little wave again and again, 70 to 450 times a second. The last wave is repeated, soon the last two, then the last three: always the same
// one would beep. Slowly it gets quieter. A hiss ("s", "f") has no such wave: there the last bit runs back and forth. When the right piece is here, the
// bridge goes on until the two waves fit, and then one is laid over the other.
//
// Espressif's decoder promises to do this. Tried on the simulated chip with a real voice, it gives silence and then a bang, and behind the hole it is right
// again no sooner than if nobody had told it anything. So it never hears of a hole.
//
// Nothing in here knows the chip: tests/voice_bridge.cpp plays it on the Mac.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <vector>

namespace boop_robot {

class Bridge {
public:
    void begin(int rate) { ms_ = rate / 1000, made_ = 0, past_.assign(size_t(PAST * ms_), 0); }                  // an answer begins: what was before does not matter

    bool quiet() const                                      // he was just silent, so there is nothing to go on with, and nobody would hear a hole
    {
        return std::all_of(past_.end() - std::min(int(past_.size()), CALM * ms_), past_.end(), [](int16_t v) { return v > -300 && v < 300; });
    }

    std::vector<int16_t> make(int n)                        // nothing is here, so this goes on: n samples
    {
        if (!made_) look();
        std::vector<int16_t> out(static_cast<size_t>(n));
        for (int16_t& v : out) v = sample();
        return out;
    }

    void next(std::vector<int16_t>& pcm)                    // a piece that the cloud has sent. Behind a bridge it gets a joint, and in every case its end is remembered
    {
        const int joint = JOINT * ms_;
        if (made_ && int(pcm.size()) >= joint) {
            std::vector<int16_t> more(static_cast<size_t>(wave_ + joint));
            for (int16_t& v : more) v = sample();
            const int at = wave_ ? fits(more.data(), pcm.data(), joint) : 0;
            for (int i = 0; i < joint; i++) pcm[size_t(i)] = int16_t((more[size_t(at + i)] * (joint - i) + pcm[size_t(i)] * i) / joint);
            pcm.insert(pcm.begin(), more.begin(), more.begin() + at);
        }
        made_ = 0;
        const int keep = std::min(int(pcm.size()), int(past_.size()));
        std::move(past_.begin() + keep, past_.end(), past_.begin());
        std::copy(pcm.end() - keep, pcm.end(), past_.end() - keep);
    }

private:
    static constexpr int PAST = 50, LOOK = 20, HISS = 8, JOINT = 5, CALM = 15;                   // milliseconds: so much it remembers, in so much it looks for a wave, so much of a hiss runs back and forth, so long two sounds lie over each other, and after so long without a sound he is silent
    static constexpr int FULL = 20, SOFT = 60, END = 120;                       // until then it is as loud as before, then three quarters, and then silent
    static constexpr int THIRD = 3;                         // it looks for the wave in every third sample first

    void look()                                             // which wave was it?
    {
        const int n = int(past_.size()), window = LOOK * ms_ / THIRD, least = 1000 * ms_ / 450 / THIRD, most = 1000 * ms_ / 70 / THIRD;
        int peak = 1;
        for (int i = n - (window + most + 1) * THIRD; i < n; i++) peak = std::max(peak, std::abs(int(past_[size_t(i)])));
        int down = 0;
        while (peak >> down > 1023) down++;                 // small enough that no sum below gets too big for 32 bits
        std::vector<int16_t> small(static_cast<size_t>(window + most));
        const int m = int(small.size());
        for (int i = 0; i < m; i++) {
            const int16_t* p = &past_[size_t(n - (m - i) * THIRD)];
            small[size_t(i)] = int16_t((p[0] + p[1] + p[2]) / THIRD >> down);
        }
        const int16_t* const end = small.data() + m - window;
        int32_t all = 1;
        for (int i = 0; i < window; i++) all += end[i] * end[i];
        int64_t best = 0;
        int lag = 0;
        for (int k = least; k <= most; k++) {
            int32_t both = 0, then = 1;
            for (int i = 0; i < window; i++) both += end[i] * end[i - k], then += end[i - k] * end[i - k];
            if (both <= 0) continue;
            const int64_t like = int64_t(both) * both / then;                   // 0: nothing alike, as much as "all": the same wave
            if (like > best) best = like, lag = k;
        }
        wave_ = best * 3 > all ? fine(lag * THIRD, down) : 0;
        waves_ = wave_ ? std::min(3, (n - wave_ / 4) / wave_) : 0;
        turn_ = 0, at_ = 0, jump_ = wave_ ? past_[size_t(n - 1)] - past_[size_t(n - 1 - wave_)] : 0;
    }

    int fine(int near, int down) const                      // the same once more with all samples around that place
    {
        const int n = int(past_.size()), window = LOOK * ms_;
        const int16_t* const end = past_.data() + n - window;
        int64_t best = -1;
        int lag = near;
        for (int k = near - THIRD; k <= near + THIRD; k++) {
            int32_t both = 0, then = 1;
            for (int i = 0; i < window; i++) {
                const int a = end[i] >> down, b = end[i - k] >> down;
                both += a * b, then += b * b;
            }
            const int64_t like = both > 0 ? int64_t(both) * both / then : 0;
            if (like > best) best = like, lag = k;
        }
        return lag;
    }

    int fits(const int16_t* more, const int16_t* pcm, int joint) const          // so many samples later the bridge fits best to the new piece
    {
        int64_t best = 0, all = 1;
        int at = 0;
        for (int i = 0; i < joint; i += 2) all += int64_t(pcm[i]) * pcm[i];
        for (int k = 0; k < wave_; k++) {
            int64_t both = 0, then = 1;
            for (int i = 0; i < joint; i += 2) both += more[k + i] * pcm[i], then += more[k + i] * more[k + i];
            if (both <= 0) continue;
            both >>= 10;
            const int64_t like = both * both / ((then >> 20) + 1);
            if (like > best) best = like, at = k;
        }
        return best * 4 > all ? at : 0;                     // they have nothing in common: then at once
    }

    int raw()                                               // the sound without its loudness
    {
        const int n = int(past_.size());
        if (!wave_) {                                       // a hiss: back and forth
            const int far = HISS * ms_ - 1, k = (made_ + 1) % (2 * far);
            return past_[size_t(n - 1 - (k < far ? k : 2 * far - k))];
        }
        static constexpr int8_t BACK[] = {1, 1, 2, 1, 2, 1, 3, 2, 1};           // so many waves back, and in the end 3, 2, 1 again and again
        const auto from = [&](int turn) { return n - std::min(int(BACK[turn < 9 ? turn : 6 + turn % 3]), waves_) * wave_; };
        const int soft = wave_ / 4, left = wave_ - at_;
        int v = past_[size_t(from(turn_) + at_)];
        if (left < soft) v = (v * left + past_[size_t(from(turn_ + 1) - left)] * (soft - left)) / soft;             // slowly over into what comes before the next one
        if (++at_ == wave_) at_ = 0, turn_++;
        const int smooth = 2 * ms_;
        if (made_ < smooth) v += jump_ * (smooth - made_) / smooth;             // the last sample from before and the first one of the bridge do not fit exactly
        return v;
    }

    int16_t sample()
    {
        const int v = raw(), full = FULL * ms_, soft = SOFT * ms_, end = END * ms_;
        const int loud = made_ < full ? 1024 : made_ < soft ? 1024 - 256 * (made_ - full) / (soft - full) : made_ < end ? 768 * (end - made_) / (end - soft) : 0;
        made_++;
        return int16_t(std::clamp(v * loud / 1024, -32768, 32767));
    }

    std::vector<int16_t> past_;                             // what sounded last
    int ms_ = 24;                                           // samples in a millisecond
    int made_ = 0;                                          // so long is the bridge already
    int wave_ = 0, waves_ = 0;                              // so long is one wave, 0: a hiss. So many of them are remembered
    int turn_ = 0, at_ = 0, jump_ = 0;                      // which repetition it is in, where in it, and how far the first sample was off
};

}  // namespace boop_robot
