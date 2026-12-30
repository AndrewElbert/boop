// called.h - they called him: do they wait, or ask in one breath?
//
// He is sure of his name only up to a third of a second after its last sound, and by then the question may have begun. And his ding is much louder in his own microphone than whoever
// talks to him: of the questions that came in one breath with his name he understood half with the volume at 100, and all of them at 0 (tried aloud on December 29, 2026). So the last two
// seconds of what he hears lie in here, and after his name he first listens how it goes on, for half a second or so:
//     they go on speaking     no ding, and the cloud gets everything from the end of his name on
//     nobody says anything    the ding, and the cloud gets what comes from now on
//     only a short noise      the ding, a bit later: a cough or a chair is no question
//
// Nothing in here knows the chip, so tests/test_voice.py plays voices against it on the Mac. On the chip only the task of the audio engine touches it.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdlib>
#include <functional>

namespace boop_robot {

class Called {
public:
    static constexpr int PIECE = 512;                       // samples: so much the audio engine brings at a time. 32 ms, and all the numbers below count such pieces
    static constexpr int ROOM = 64 * PIECE;                 // two seconds. The memory for them comes from outside
    static constexpr int LATE = 10;                         // so late he may be sure of his name
    static constexpr int OVER = 8;                          // or so early: then the name and its echo in the room still sound for so long
    static constexpr int CALM = 14;                         // so long nobody says anything: they wait for him
    static constexpr int BREAK = 5;                         // no silence inside a word is as long as that
    static constexpr int CUT = 7, WORD = 4;                 // and before one like that there was only his name, or the cloud gets to hear "Chan. What time is it?" But never without a short word
                                                            // that came first ("Stop ... talking!")
    static constexpr int MOST = 25;                         // by then he has to know
    static constexpr int NOISE = 5;                         // no word is as short as that
    enum Answer { NOT_YET, THEY_GO_ON, THEY_WAIT };

    explicit Called(int16_t* memory) : sound_(memory) {}

    void hears(const int16_t* pcm, int n)                   // everything that the microphone brings, while he listens for his name and afterwards
    {
        int sum = 0;
        for (int i = 0; i < n; i++) sound_[(end_ + i) % ROOM] = pcm[i], sum += std::abs(int(pcm[i]));
        end_ += n, loud_[pieces_++ % LEVELS] = n ? sum / n : 0;
        next_ = std::max(next_, end_ - ROOM);               // nobody has come for it in two seconds
    }
    void name()                                             // with this piece he is sure that it was his name
    {
        int near[NAME], all[LEVELS], before = 0;
        for (int i = 0; i < LEVELS; i++) all[i] = level(i), before = i < BEFORE ? 0 : std::max(before, all[i]);
        std::copy(all, all + NAME, near);
        std::nth_element(near, near + 2, near + NAME, std::greater<int>());                // how loud the voice is: the third loudest piece, because a single one may have been a knock
        // And how loud is the room? What was there before anybody called him: a fan, music. But it may have been somebody who talked, so the quietest moments count, too
        std::nth_element(all, all + 3, all + LEVELS);
        limit_ = std::clamp(std::min(all[3] * 4, before * 4 / 3), near[2] / 8, near[2] * 2 / 5 + 1);
        since_ = quiet_ = row_ = said_ = fresh_ = 0, broke_ = false, answer_ = NOT_YET, from_ = began_ = end_ - LATE * PIECE;
        for (int i = LATE; i--;) look(level(i), end_ - i * PIECE);
        said_ = 0;
    }
    Answer after()                                          // and with every piece that comes then: how does it go on? Once he knows, he stays with it. Only THEY_GO_ON may become THEY_WAIT
    {
        since_++;
        const bool doubt = doubts();
        if (answer_ != NOT_YET && !doubt) return answer_;
        look(level(0), end_);
        if (!doubt && row_ >= 2 && (broke_ || since_ >= OVER)) answer_ = THEY_GO_ON, fresh_ = broke_ ? fresh_ : NOISE + 1;
        else if (quiet_ >= CALM || (!doubt && since_ >= MOST)) answer_ = THEY_WAIT, from_ = end_ - CALM / 2 * PIECE;
        if (answer_ != NOT_YET) next_ = std::max(next_, from_);
        return answer_;
    }
    Answer how() const { return answer_; }
    bool doubts() const { return answer_ == THEY_GO_ON && fresh_ <= NOISE; }               // it may have been only a noise
    int since() const { return since_; }                    // so many pieces ago
    int waits() const { return int((end_ - next_) / 16); }  // so much sound is here that the cloud has not got yet, ms
    int speaks() const { return int((end_ - began_) / 16); }                               // and for so long they have been going on

    // ---- for the cloud
    void begins(int n) { next_ = std::max(next_, end_ - n), answer_ = NOT_YET; }           // nobody has said his name: it gets everything from the last piece on, and nothing twice
    bool take(int16_t* to, int n)                           // the next piece for it. false: there is none yet
    {
        if (end_ - next_ < n) return false;
        for (int i = 0; i < n; i++) to[i] = sound_[(next_ + i) % ROOM];
        next_ += n;
        return true;
    }

private:
    static constexpr int NAME = 28, BEFORE = 54, LEVELS = 80;                              // the loudest part of his name; before that nobody had begun with it; two and a half seconds
    int level(int ago) const { return ago < pieces_ ? loud_[(pieces_ - 1 - ago) % LEVELS] : 0; }
    void look(int level, int64_t end)
    {
        if (level < limit_) { quiet_++, row_ = 0; return; }
        if (!broke_ && quiet_ >= BREAK) broke_ = true, began_ = end - PIECE;               // the name is over, and this is something new
        if (quiet_ >= CUT && said_ < WORD) from_ = end - quiet_ * PIECE;                   // it may have begun softly, so the silence goes with it
        quiet_ = 0, row_++, said_++, fresh_ += broke_;
    }

    int16_t* sound_;
    int64_t end_ = 0, next_ = 0, from_ = 0, began_ = 0;     // in samples since the start: up to here he has heard, and the cloud has got it up to there; from there on it gets the question; and there that began
    int64_t pieces_ = 0;
    int loud_[LEVELS] = {};                                 // how loud each piece was
    int limit_ = 0;                                         // what is louder is a voice as near as the one that called him
    int since_ = 0, quiet_ = 0, row_ = 0, said_ = 0;        // pieces since the name; so many silent or loud ones in a row; and all loud ones since the name
    int fresh_ = 0;                                         // of those the ones that are something new
    bool broke_ = false;                                    // it was silent after the name, and then it was not
    Answer answer_ = NOT_YET;
};

}  // namespace boop_robot
