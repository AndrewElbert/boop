// sleep.h - what one sees while Boop sleeps: a blanket, a snore bubble, and what it dreams.
//
// It is always the same little story. Boop breathes for a while, then a dream comes, and the bubble at its mouth grows with
// every breath. When the bubble bursts, the dream is gone too. One eye looks who that was, and Boop sleeps on.
// The first dreams come quickly, later in the night there is one now and then: a dark bedroom should stay calm.
#pragma once
#include "look.h"
#include "scene.h"

namespace boop {

class Sleep {
public:
    enum Dream : uint8_t { TRAIN, SHEEP, DUCK, PIZZA, SPACE, DREAMS };
    static const char* const NAMES[DREAMS];                             // the brain knows them too: Boop can tell what it dreamed

    void step(float dt, bool asleep, float air, float luck);            // air: -1 to 1, the breath; luck: a random number from 0 to 1
    void dream(Dream d);                                                // this one, now
    const char* news() { const char* n = news_; news_ = nullptr; return n; }        // the name of a dream that has just begun, only once
    float aside() const;                                                // 0: the face is in the middle, 1: it has made room for a dream
    bool peeks() const { return act_ == BURST && t_ > 0.12f && t_ < 1.7f; }         // one eye is open
    float looks() const { return t_ < 0.95f ? 0.9f : -0.8f; }           // and that is where it looks
    float below() const;                                                // the blanket: so many pixels under its place. 62 and more: it is not there
    float puff() const { return size_ > 0 ? 0.5f + 0.5f * air_ : 0; }   // how much air goes into the bubble right now
    void draw(Scene& s, const Look& l, float x, float y, float scale) const;       // (x, y) and scale: where the face is

private:
    enum Act : uint8_t { REST, DREAMS_NOW, BURST };
    Act act_ = REST;
    Dream now_ = TRAIN;
    uint8_t had_ = 0, count_ = 0;                                       // which dreams it had already (one bit each), and how many tonight
    float t_ = 0, air_ = 0, size_ = 0, cover_ = 0, aside_ = 0, cloud_ = 0;
    const char* news_ = nullptr;
};

}  // namespace boop
