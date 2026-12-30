// voice.h - what keeps his voice whole, and what the Mac hears about it.
//
// The cloud sends his voice in pieces of 60 ms, hardly faster than he speaks. M5Stack's program hands each one to the loudspeaker as soon as it is
// here, so the first one that comes a little late leaves a hole in the middle of a word. Here a few pieces wait before he begins. How many he learns:
// as long as the latest piece of his last answers was late, and a bit more. In his own pauses, where nobody hears it, he lays in a stock for later.
// And when a piece is still not here in time, bridge.h goes on with the sound from before.
//
// Nothing in here knows the chip, so tests/test_voice.py plays bad nets against it on the Mac. Whoever calls a Voice holds the lock of M5Stack's audio
// service. Moments are in microseconds, lengths of sound in milliseconds.
#pragma once
#include <algorithm>
#include <cstdint>
#include <utility>

namespace boop_robot {

struct Answer {                                             // how one of his answers went
    int pieces = 0, missing = 0;                            // of sound: so many came, and so many never came. Over a WebSocket none can get lost, it only gets late
    int spoke = 0;                                          // so long he spoke
    int holes = 0, silent = 0, longest = 0;                 // holes inside a sentence, long enough to be heard: how many, all of them together, the longest
    int hidden = 0, stretched = 0;                          // so often a bridge went over a hole (bridge.h); pauses that he made longer
    int waited = 0;                                         // between his sentences and in his pauses the cloud left him without sound for so long
    int late = 0, held = 0;                                 // so late was the latest piece, and so long the first one waited here
    int thought = -1, felt = -1;                            // until his first sound: since the cloud had understood the words, and since somebody had fallen silent. -1: not known
    int paused = 0;                                         // so often somebody went on although he believed already that they had finished
};

class Voice {
public:
    static constexpr int LEAST = 120, START = 240;          // so much waits before he begins: at the least, and at the most
    static constexpr int STOCK = 360, MOST = 900;           // so much he wants to have in stock, at the least and at the most. His first pauses bring it, so it costs no waiting
    static constexpr int SPARE = 60;                        // so much more than he seems to need
    static constexpr int HOLE = 10, HIDE = 40;              // a shorter hole nobody hears. So long before the loudspeaker falls silent it has to be bridged
    static constexpr int STEP = 20, BRIDGE = 120;           // a bridge grows by so much at a time. A longer one would only be a hum
    static constexpr int WORDS = 400;                       // what is shorter was no question: the end of his name, the pop, a cough
    static constexpr int NEW = 2000;                        // after so long without a word it is the next question, or only a noise. Small noises must not add up to a question
    static constexpr int NO_WORDS = 5000, NO_ANSWER = 20000;            // so long the cloud may think about the words before he believes that there were none; and about the answer

    // ---- from the microphone. The cloud answers when it has heard enough silence, and the microphone brings that only as fast as time goes by
    void patience(int ms, int pieces, bool in_words) { patience_ = ms, ahead_ = pieces, in_words_ = in_words; }         // see Tune in tune.h
    void listens() { began_ = pause_ = told_ = 0, words_ = 0, believed_ = known_ = false; }             // a new question begins
    bool speaks(int64_t now)                                // somebody talks to him. true: they go on, although he believed that they had finished, and the cloud has not said so yet
    {
        const bool believed = std::exchange(believed_, false), something_new = now - stopped_ > NEW * 1000;
        if (something_new) words_ = 0;
        paused_ += believed && !something_new, began_ = now, pause_ = 0;
        return believed && !known_;
    }
    void silence(int64_t now)                               // whoever talks to him has just stopped
    {
        if (began_) words_ += int((now - began_) / 1000);
        began_ = 0, stopped_ = pause_ = now;
    }
    bool finished(int64_t now)                              // a piece from the microphone leaves for the cloud. Does he believe that this was all? He says so only once for each time that
    {                                                       // somebody falls silent
        if (!pause_ || now - pause_ < patience_ * 1000) return false;
        pause_ = 0;
        return believed_ = words_ >= WORDS;
    }
    int ahead() const { return ahead_; }                    // and then so many pieces of silence go with it
    // Or he tells the cloud. Everything that he has heard is on its way: what should he say now? That this was all. And when somebody goes on, or when the cloud has nothing to say to that:
    // that he listens again. Nobody knows whether it still hears him then
    enum Words { NOTHING, THAT_WAS_ALL, I_LISTEN };
    Words tells(int64_t now)
    {
        if (!told_) return in_words_ && believed_ && !known_ ? told_ = now, THAT_WAS_ALL : NOTHING;
        if (now - told_ < (known_ ? NO_ANSWER : believed_ ? NO_WORDS : 0) * 1000) return NOTHING;
        return told_ = 0, believed_ = known_ = false, I_LISTEN;
    }
    // ---- from the cloud
    void understood(int64_t now) { asked_ = now, known_ = true; }              // the cloud knows the words
    void begins()                                           // he will answer. When he still speaks, this is only more of the same answer
    {
        if (on_) { over_ = false; return; }
        a_ = {}, on_ = true, over_ = holding_ = quiet_ = false, base_ = dry_ = 0, bridged_ = 0;
    }
    // A piece is here, and so many before it never came. opens: the first one of a sentence, and for that one the cloud may take its time.
    // It says how much of the missing sound shall be bridged
    int came(int64_t now, int ms, int missing, bool opens)
    {
        if (!on_) return 0;
        if (!a_.pieces) missing = 0;                        // what is missing before the first one belonged to the answer before
        a_.pieces++, a_.missing += missing;
        if (opens || !base_) base_ = now, sum_ = 0;
        else sum_ += missing * ms;
        a_.late = std::max(a_.late, int((now - base_) / 1000) - sum_), sum_ += ms;
        if (!holding_ && now >= dry_) holding_ = true, since_ = now;
        return std::min(missing * ms, BRIDGE);
    }
    void ends()                                             // nothing more will come
    {
        if (on_ && !over_) over_ = true, learned_ = std::max(a_.late, learned_ - learned_ / 8);
    }
    bool on() const { return on_; }
    bool over() const { return over_; }

    // ---- from the loudspeaker
    bool rests(int64_t now) const { return on_ && !over_ && now >= dry_; }          // it is silent, so the next piece may wait for others
    bool enough(int here) const { return over_ || here >= want(); }                 // so much sound is here: may he begin?
    int64_t latest() const { return since_ + (want() + 30) * 1000; }                // and then he begins with what he has
    bool fresh() const { return !dry_; }                    // nothing of this answer has sounded yet
    void plays(int64_t now, int ms, bool opens, bool bridge, bool quiet)        // a piece goes to the loudspeaker. bridge: made up here. quiet: he is silent at its end
    {
        if (!on_) return;
        const int hole = dry_ && now > dry_ ? int((now - dry_) / 1000) : 0;
        if (!dry_) {
            a_.held = int((now - since_) / 1000);
            if (asked_) a_.thought = int((now - asked_) / 1000);
            if (stopped_ && now - stopped_ < 30000000) a_.felt = int((now - stopped_) / 1000);
        } else if (opens || quiet_) a_.waited += hole;
        else if (hole >= HOLE) a_.holes++, a_.silent += hole, a_.longest = std::max(a_.longest, hole);
        dry_ = std::max(dry_, now) + int64_t(ms) * 1000;    // the loudspeaker has so much more to say, no matter how long it takes to hand it over
        a_.spoke += ms, holding_ = false, quiet_ = quiet;
        a_.hidden += bridge && !bridged_, bridged_ = bridge ? bridged_ + ms : 0;
    }
    int64_t hide_at() const { return on_ && !over_ && dry_ && !quiet_ && bridged_ < BRIDGE ? dry_ - HIDE * 1000 : 0; }              // when nothing is here by then, it has to be bridged. 0: no
    int owes(int gone) const { return std::max(0, gone - bridged_); }           // so much of the sound that never came is not bridged yet
    bool stretch(int64_t now, int here, bool quiet)         // a piece in which he says nothing: shall it sound twice?
    {
        if (!on_ || over_ || !quiet || !dry_ || here + int((dry_ - now) / 1000) >= goal()) return false;
        a_.stretched++;
        return true;
    }
    Answer done()                                           // he has said everything
    {
        on_ = false, asked_ = stopped_ = 0;
        a_.paused = std::exchange(paused_, 0);
        return a_;
    }

private:
    int want() const { return std::min(START, std::max(LEAST, learned_ + SPARE)); }
    int goal() const { return std::min(MOST, std::max(STOCK, std::max(learned_, a_.late) + SPARE)); }

    Answer a_;
    bool on_ = false, over_ = false;                        // he answers; and the cloud has sent the last piece
    bool holding_ = false, quiet_ = false;                  // pieces wait here while the loudspeaker is silent; what sounded last ended in a pause
    int learned_ = 0, sum_ = 0, bridged_ = 0;               // the lateness he expects; sound of this sentence so far; so long is the bridge that sounds
    int64_t base_ = 0, since_ = 0, dry_ = 0;                // the first piece of this sentence came; the first one that waits came; then the loudspeaker has said everything
    int64_t asked_ = 0, stopped_ = 0;                       // the cloud understood the words; whoever talked to him fell silent
    int patience_ = 600, ahead_ = 0;                        // after so long without a word he believes that somebody has finished; and then so many pieces of silence go ahead
    bool in_words_ = false;                                 // and he tells the cloud
    int64_t told_ = 0;                                      // when he did
    int64_t began_ = 0, pause_ = 0;                         // since then somebody speaks; or since then nobody does any more, and he has not thought about it yet
    int words_ = 0, paused_ = 0;                            // so long somebody has spoken in this question; and for the next answer
    bool believed_ = false, known_ = false;                 // he believes that they have finished; and the cloud has said so
};

}  // namespace boop_robot
