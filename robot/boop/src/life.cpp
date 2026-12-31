// life.cpp - see life.h
#include "life.h"

#include <cmath>
#include <cstring>

namespace boop {
namespace {
inline float hold(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
inline float toward(float now, float want, float seconds, float quick) { return now == want ? now : now + (want - now) * (1 - expf(-seconds * quick)); }
}  // namespace

float Life::any(float a, float b)                                               // a random number, the same row for the same seed
{
    seed_ ^= seed_ << 13, seed_ ^= seed_ >> 17, seed_ ^= seed_ << 5;
    return a + (b - a) * float(seed_ & 0xFFFFFF) / float(0x1000000);
}

void Life::begin(uint32_t seed)
{
    seed_ = seed ? seed : 1;
    face.pose(NEUTRAL);
    face.want[OPEN_L] = face.want[OPEN_R] = 0;
    face.snap();                                                                // it opens its eyes
}

void Life::play(std::initializer_list<Act> list)
{
    act_n_ = 0;
    for (const Act& a : list) if (act_n_ < 5) acts_[act_n_++] = a;
}

void Life::act(Feeling f, float seconds) { play({{f, seconds}}); }

// ---------------------------------------------------------------- what happens to it
void Life::feel(Feeling f)
{
    wake();
    if (f == feeling_ && feeling_left_ > 0) { feeling_left_ = 7; return; }
    feeling_ = f, feeling_left_ = f == NEUTRAL ? 0 : 7;
}

void Life::mode(Mode m)
{
    if (m == mode_) return;
    if (m != IDLE) wake(), act_n_ = 0;                                          // a talk is more important than what it was just doing
    if (m == HEARING) face.kick(SIZE_L, 1.2f), face.kick(SIZE_R, 1.2f), feeling_left_ = 0;
    if (mode_ == TALKING && feeling_left_ > 0) feeling_left_ = 4;               // keep the look for a moment after the last word
    mode_ = m, mode_since_ = 0, voice_ = 0, syllable_ = 0, still_ = nod_t_ = nod_in_ = 0;
}

void Life::watch(float x, float y)
{
    wake();
    if (!finger_) turns_ = 0, way_ = 0, turn_x_ = x, finger_t_ = 0;
    finger_ = true, finger_x_ = x, finger_y_ = y;
    const int way = x > turn_x_ + 14 ? 1 : x < turn_x_ - 14 ? -1 : 0;           // left, right, left, right: that tickles
    if (way) {
        if (way == -way_) turns_++, turns_t_ = 0;
        way_ = way, turn_x_ = x;
    }
    if (turns_ >= 3) play({{LAUGHING, 1.0f}}), turns_ = 1;
}

void Life::let_go() { finger_ = false, gaze_in_ = 0.5f; }

Life::Spot Life::tap(float x, float y)
{
    const float ex = APART * 0.5f, ey = EYE_Y;
    if (shows_ == ASLEEP) {
        wake();
        play({{SURPRISED, 0.7f}, {HAPPY, 1.2f}});
        return CHEEK;                                                           // the first tap only wakes it
    }
    for (int side = -1; side <= 1; side += 2) {
        if (fabsf(x - side * ex) < EYE_W * 0.5f + 2 && fabsf(y - ey) < EYE_H * 0.5f + 2) {
            pokes_ = poke_t_ > 0 ? pokes_ + 1 : 1, poke_t_ = 9;
            if (pokes_ >= 3) {
                pokes_ = 0;
                play({{ANGRY, 2.2f}, {SAD, 0.7f}, {HAPPY, 1.4f}});              // it forgives quickly
                face.toss(PUFF, side * (ex + EYE_W * 0.5f + 12), ey - 20, side * 26, -14, 20, 0.9f);
            } else {
                play({{OUCH, 0.8f}});
                hurt_ = side > 0 ? OPEN_R : OPEN_L;
                face.now[hurt_] = 0.05f;
                face.kick(SHIFT_X, -side * 130.f);
            }
            return side < 0 ? LEFT_EYE : RIGHT_EYE;
        }
        if (fabsf(x - side * (ex + EYE_W * 0.36f)) < 30 && y > ey + EYE_H * 0.5f && y < ey + EYE_H * 0.5f + 40) {
            play({{BLISS, 1.1f}});
            face.toss(HEART_BIT, x, y - 12, side * 12, -46, 20);
            return CHEEK;
        }
    }
    if (fabsf(x) < 34 && y > ey - 20 && y < MOUTH_Y + 24) {                   // boop!
        boops_++;
        face.kick(SHIFT_Y, 120), face.kick(BLUSH, 5);
        if (boops_ % 5 == 0) play({{BOOPED, 0.7f}, {SILLY, 1.6f}});
        else play({{BOOPED, 0.8f}, {LAUGHING, 1.1f}});
        for (int i = -1; i <= 1; i++) face.toss(i ? SPARK_BIT : HEART_BIT, i * 24.f, MOUTH_Y - 26, i * 70.f, i ? -50 : -80, i ? 20 : 16, 0.8f);
        return NOSE;
    }
    return NOWHERE;
}

void Life::pet(bool on)
{
    if (on) wake();
    if (on && !petted_) pet_t_ = 0, toss_in_ = 0.35f;
    if (!on && petted_ && pet_t_ > 0.5f) play({{HAPPY, 1.6f}});
    petted_ = on;
}

void Life::shake()
{
    wake();
    petted_ = false;
    if (shows_ != WOOZY) for (int i = 0; i < 4; i++) face.toss(STAR, -60 + i * 40.f, EYE_Y - 40, any(-40, 40), any(-60, -20), any(16, 24), 1.4f);
    play({{WOOZY, 2.4f}, {CONFUSED, 0.8f}});
}

void Life::lift()
{
    wake();
    play({{SURPRISED, 0.8f}, {HAPPY, 1.6f}});
    face.kick(SHIFT_Y, 160);
}

void Life::dark(bool on)
{
    if (dark_ && !on && drowsy_ > 0) play({{YAWNING, 1.6f}, {HAPPY, 1.2f}});    // good morning
    dark_ = on;
    if (!on && drowsy_ > 9) face.sweep();                                       // no more z z z
    if (!on) drowsy_ = 0;
}

void Life::wake()
{
    awake_ = dark_ ? 14 : 0;                                                    // in the dark it dozes off again soon
    idle_in_ = any(16, 34);
    if (drowsy_ > 9) face.sweep();
    if (drowsy_ > 0 || naps()) drowsy_ = 0, face.kick(SIZE_L, 1.5f), face.kick(SIZE_R, 1.5f);
    quiet_ = peek_ = 0, look_back();
}

void Life::hears()
{
    // One sound alone may come from the neighbors: it opens its eyes and looks who is there, and after two minutes it naps again. Somebody who is in the room is heard more than once
    look_back();
    if (naps()) wake(), gaze_in_ = 0.5f, quiet_ = NAP - 120;
    else quiet_ = fmaxf(0, quiet_ - 60);
}

// ---------------------------------------------------------------- what he sees
void Life::sees(int people, float yaw, float pitch)
{
    if (people && naps()) wake();                                               // one eye was open, and there they are
    if (people && !there()) look_back(), aside_ = true, gaze_in_ = 0;           // his eyes go there at once
    people_ = people, seen_ = 0;
    // Real eyes do not glide along with somebody. They stay, and then they jump. And whoever only breathes has not moved
    if (fabsf(yaw - home_x_) > 1.5f || fabsf(pitch - home_y_) > 2.5f) home_x_ = hold(yaw, -42, 42), home_y_ = hold(pitch, -10, 30);
    if (people) quiet_ = fminf(quiet_, NAP - 180);                              // he does not nap while somebody is there, and not in the first minutes after that
}

void Life::sign(const char* name)
{
    const auto is = [name](const char* s) { return !strcmp(name, s); };
    const bool free = mode_ == IDLE && !petted_ && !finger_;                    // in a talk a small sign is enough: his face belongs to what he says
    const auto hand = [this](float wave) { face.toss(wave ? WAVING : THUMB, EYE_OUT + 26, MOUTH_Y + 12, 0, 0, wave ? 1 : 1.25f, wave ? 1.9f : 1.6f); };
    if (naps()) wake();
    if (is("hello")) {                                                          // somebody is back: three quick blinks, and a hand
        blink_t_ = 0, blinks_ = 3, face.kick(SIZE_L, 1.3f), face.kick(SIZE_R, 1.3f), face.kick(SHIFT_Y, -110), hand(1);
        if (free) play({{HAPPY, 2.4f}});
    } else if (is("wave")) { hand(1); if (free) play({{HAPPY, 2}}); }
    else if (is("smile")) { if (free && smiled_ <= 0) smiled_ = 15, play({{HAPPY, 2.6f}}); }
    else if (is("up")) { hand(0); if (free) play({{PROUD, 1.8f}}); }
    else if (is("palm")) face.toss(WAVING, 0, MOUTH_Y - 26, 0, 0, 1.5f, 0.9f), face.kick(SHIFT_Y, 90);           // his own hand comes up against it
    else if (is("fist")) face.toss(STAR, 0, MOUTH_Y - 6, 0, 0, 34, 0.7f), face.kick(SHIFT_Y, -150);
    else if (is("heart")) { if (free) play({{LOVING, 3}}); else for (int i = -1; i <= 1; i += 2) face.toss(HEART_BIT, i * (EYE_OUT - 6), EYE_TOP + 6, i * 16.f, -36, 22); }
    else if (is("victory")) { if (free) play({{WINKING, 1.6f}}); }
    else if (is("rock")) { if (free) play({{COOL, 3}}); }
    else if (is("down")) { if (free) play({{SAD, 1.8f}}); }
}

void Life::body(float yaw, float pitch, bool looks, bool covered)
{
    if (!body_) head_x_ = yaw, head_y_ = pitch;
    body_ = true, to_x_ = yaw, to_y_ = pitch, looks_ = looks;
    if (covered_ && !covered && mode_ == IDLE) play({{HAPPY, 1.4f}});           // there you are again
    covered_ = covered;
}

void Life::glance()                                                             // at whoever is there for some seconds, then at something else, and back. Longer than three seconds is a stare, and in a talk he looks away less
{
    aside_ = !aside_;
    const bool blinks = any(0, 1) < (aside_ ? 0.35f : 0.6f);
    const float reach = mode_ == HEARING ? 0.22f : mode_ == TALKING ? 0.4f : 0.8f;
    gaze_x_ = aside_ ? (any(0, 1) < 0.5f ? -1 : 1) * any(reach * 0.45f, reach) : 0, gaze_y_ = aside_ ? any(-0.45f, 0.4f) * reach : 0;
    gaze_in_ = !aside_ ? any(2.6f, 4.2f) : mode_ == HEARING ? any(0.4f, 0.8f) : mode_ == TALKING ? any(0.7f, 1.5f) : any(1.4f, 3.8f);
    if (blinks && blink_t_ < 0) blink_t_ = 0, blinks_ = 1;
}

void Life::music(Tune t)
{
    if (t == BEAT && music_ != BEAT) toss_in_ = 0.6f, tune_ = 0;
    music_ = t;
}

void Life::wear(Hat h) { own_hat_ = h; }

// ---------------------------------------------------------------- which feeling shows
Feeling Life::choose()
{
    if (act_n_) return acts_[0].f;
    if (petted_ && pet_t_ > 0.12f) return pet_t_ > 7 && fmodf(pet_t_, 9) > 7 ? LOVING : BLISS;
    const bool felt = feeling_left_ > 0 && feeling_ != NEUTRAL;
    switch (mode_) {
        case HEARING: return LISTENING;
        case THINKS: return THINKING;
        case TALKING: return felt ? feeling_ : NEUTRAL;
        default: break;
    }
    if (felt) return feeling_;
    if (drowsy_ > 9) return ASLEEP;
    if (drowsy_ > 2.6f) return SLEEPY;
    if (drowsy_ > 0) return YAWNING;
    if (naps()) return quiet_ < NAP + 1.8f ? YAWNING : RELAXED;
    return NEUTRAL;
}

void Life::greet(Feeling f)
{
    const float out = EYE_OUT, top = EYE_TOP;
    switch (f) {
        case HAPPY: case DELICIOUS: face.kick(SHIFT_Y, -90); break;
        case LAUGHING: case FUNNY: face.kick(SHIFT_Y, -130); break;
        case LOVING: for (int i = -1; i <= 1; i += 2) face.toss(HEART_BIT, i * (out - 6), top + 6, i * 16.f, -36, 22); break;
        case KISSY: face.toss(HEART_BIT, 18, MOUTH_Y - 4, 46, -52, 24, 1.8f); break;
        case SURPRISED: face.kick(SHIFT_Y, -150); face.toss(WOW, out + 14, top + 9, 4, -5, 32, 1.3f); break;
        case SHOCKED: face.kick(SHIFT_Y, -200); break;
        case CONFUSED: face.toss(WHAT, out + 17, top + 10, 4, -4, 34, 2.0f); break;          // beside the eye: any higher, and it flies into the temperature
        case PROUD: case CONFIDENT: for (int i = -1; i <= 1; i += 2) face.toss(SPARK_BIT, i * (out + 8), top + 4 + i * 6, 0, -8, 24, 1.1f); break;
        case COOL: face.toss(SPARK_BIT, out - 12, EYE_Y - 24, 0, 0, 30, 1.2f); break;
        case ANGRY: face.toss(PUFF, out + 14, EYE_Y - 26, 24, -14, 18, 0.9f); break;
        case WINKING: face.toss(STAR, out + 6, EYE_Y - 26, 30, -30, 20, 1.0f); break;
        default: break;
    }
}

void Life::toss_more(float seconds)                                             // what keeps flying while a feeling lasts
{
    if ((toss_in_ -= seconds) > 0) return;
    const float out = EYE_OUT, top = EYE_TOP, side = any(0, 1) < 0.5f ? -1 : 1;
    toss_in_ = 0.4f;
    switch (shows_) {
        case CRYING: face.toss(TEAR, side * (APART * 0.5f + EYE_W * 0.18f), EYE_Y + EYE_H * 0.42f, side * 8, 10, 17, 0.75f); toss_in_ = any(0.25f, 0.55f); break;
        case LOVING: case BLISS: case KISSY: face.toss(HEART_BIT, side * any(out - 30, out + 6), top + any(-4, 24), side * any(4, 16), any(-46, -30), any(14, 24), 1.7f); toss_in_ = any(0.55f, 1.0f); break;
        case ASLEEP: case SLEEPY: face.toss(ZED, 14 - out, top + 26, -13, -19, any(17, 25), 2.6f); toss_in_ = 1.5f; break;
        case WOOZY: face.toss(STAR, any(-90, 90), top - 4, any(-30, 30), any(-26, 6), any(14, 22), 1.1f); toss_in_ = 0.5f; break;
        default:
            if (music_ == BEAT && mode_ == IDLE) face.toss(NOTE, side * any(out - 10, out + 14), top + any(36, 56), side * 7, any(-22, -15), any(22, 30), 2.0f), toss_in_ = any(0.9f, 1.8f);        // they are gone before they reach the clock
    }
}

// When it has been quiet for a while he looks around the room: far to one side, up to the ceiling, or down at the desk. The eyes jump there and the head comes after them, and when it is there
// the eyes are nearly in the middle again, as with people. A sound, a finger or his name ends it. Once a minute, because on such a way the motors in his neck run twice as long as for a glance
void Life::look_far(float dt)
{
    if (mode_ != IDLE || act_n_ || petted_ || finger_ || drowsy_ > 0 || naps() || music_ || feeling_left_ > 0 || there()) { far_t_ = 0; return; }
    if (far_t_ > 0) {
        if ((far_t_ -= dt) <= 0) gaze_x_ = gaze_y_ = 0, gaze_in_ = any(1.5f, 3);
        return;
    }
    if ((far_in_ -= dt) > 0) return;
    const int where = pick(5);                                                  // mostly to a side
    far_x_ = home_x_ + (any(0, 1) < 0.5f ? -1 : 1) * (where < 3 ? any(11, 14) : any(0, 5)), far_y_ = home_y_ + (where < 3 ? any(-2, 4) : where == 3 ? any(7, 9) : any(-8.5f, -6.5f));
    far_t_ = far_long_ = any(4.5f, 7), far_in_ = any(40, 80);
    if (blink_t_ < 0) blink_t_ = 0, blinks_ = 1;
}

void Life::look_back()                                                          // somebody is there: he looks to the front
{
    if (far_t_ > 0) gaze_x_ = gaze_y_ = 0, gaze_in_ = any(1.5f, 3);
    far_in_ = any(20, 45), far_t_ = 0;
}

void Life::step(float dt)
{
    dt = hold(dt, 0, 0.1f);
    time_ = fmodf(time_ + dt, LAP), since_ += dt, mode_since_ += dt;
    if (act_n_ && (acts_[0].seconds -= dt) <= 0) { act_n_--; for (int i = 0; i < act_n_; i++) acts_[i] = acts_[i + 1]; }
    if (feeling_left_ > 0 && mode_ != TALKING) feeling_left_ -= dt;
    if (poke_t_ > 0) poke_t_ -= dt;
    if (petted_) pet_t_ += dt;
    if (music_ == BEAT) tune_ = fmodf(tune_ + dt, 9.92f);
    if (finger_) finger_t_ += dt, turns_t_ += dt;
    if (turns_t_ > 0.6f) turns_ = 0;
    if (awake_ > 0) awake_ -= dt;
    else if (dark_ && mode_ == IDLE && !petted_ && !finger_ && !act_n_) drowsy_ += dt;
    quiet_ = dark_ || mode_ != IDLE || petted_ || finger_ || music_ ? 0 : hold(quiet_ + dt, 0, NAP + 9);
    if (peek_ > 0) peek_ -= dt;
    seen_ += dt, smiled_ -= smiled_ > 0 ? dt : 0;
    if (!body_) to_x_ = home_x_, to_y_ = home_y_;                               // nobody says where the head is, so it is where it should be
    const float turn = 12 * dt;                                                 // as fast as his neck (robot/neck.h)
    head_x_ += hold(to_x_ - head_x_, -turn, turn), head_y_ += hold(to_y_ - head_y_, -turn, turn);

    before_ = shows_;
    shows_ = choose();
    if (shows_ != before_) greet(shows_), since_ = 0, toss_in_ = shows_ == ASLEEP ? toss_in_ : hold(toss_in_, 0, 0.4f);      // sleepy and asleep both make Zs: one after the other
    face.pose(shows_);
    float* w = face.want;
    toss_more(dt);

    // looking: at the finger, at whoever talks, or just around
    const bool shut = w[OPEN_L] < 0.3f && w[OPEN_R] < 0.3f;
    look_far(dt);
    const bool with = there() && !naps();
    ahead_x_ = ahead_y_ = 0;
    if ((gaze_in_ -= dt) <= 0 && with) glance();
    else if (gaze_in_ <= 0) {
        const float reach = mode_ == HEARING ? 0.12f : mode_ == TALKING ? 0.3f : 0.75f;
        const bool home = any(0, 1) < (mode_ == IDLE ? 0.45f : 0.7f);
        const float was = gaze_x_;
        gaze_x_ = home ? 0 : any(-reach, reach), gaze_y_ = home ? 0 : any(-reach, reach) * 0.6f;
        gaze_in_ = naps() ? (looks_ || people_ ? any(12, 30) : any(25, 70)) : mode_ == IDLE ? any(1.1f, 4.2f) : any(0.8f, 2.4f);
        if (naps()) peek_ = 1.4f;                                               // now and then one eye looks whether everything is all right
        if (fabsf(gaze_x_ - was) > 0.5f && any(0, 1) < 0.5f && blink_t_ < 0) blink_t_ = 0, blinks_ = 1;       // eyes blink when they jump
    }
    if (finger_) {
        w[LOOK_X] = hold(finger_x_ / 105, -1, 1), w[LOOK_Y] = hold((finger_y_ - EYE_Y) / 95, -1, 1);
        const float near = 1 - hold(fabsf(finger_x_) / 40, 0, 1);               // right in front of the nose
        if (finger_y_ > EYE_Y - 30 && finger_y_ < MOUTH_Y + 20) w[CROSS] += near * 0.9f;
        if (shows_ == NEUTRAL) w[SMILE] += 0.25f, w[BLUSH] += 0.15f;
    } else if (far_t_ > 0) {
        const float ahead = far_long_ - far_t_ < 1.6f ? 0.065f : 0.025f;         // the head is under way, or there
        w[LOOK_X] += (far_x_ - home_x_) * ahead, w[LOOK_Y] -= (far_y_ - home_y_) * ahead * 1.6f;
    } else if (shows_ != THINKING && shows_ != EMBARRASSED) {
        // His eyes are at home where somebody is. As long as his head is on its way there they are ahead of it, and when it arrives they are in the middle again
        const float x = hold((home_x_ - head_x_) / 24, -0.95f, 0.95f), y = hold((head_y_ - home_y_) / 18, -0.95f, 0.95f);
        w[LOOK_X] = hold(w[LOOK_X] + gaze_x_ + x, -1.1f, 1.1f), w[LOOK_Y] = hold(w[LOOK_Y] + gaze_y_ + y, -1.1f, 1.1f);
        ahead_x_ = x + (with && mode_ == IDLE ? gaze_x_ : 0), ahead_y_ = y + (with && mode_ == IDLE ? gaze_y_ : 0);
    }
    if (covered_ && mode_ == IDLE && shows_ != ASLEEP) w[OPEN_L] = w[OPEN_R] = 0.05f, w[BEND_L] = w[BEND_R] = 0.7f, w[SMILE] = fmaxf(w[SMILE], 0.9f);           // a hand is on his eyes
    if (peek_ > 0 && shows_ == RELAXED) w[OPEN_R] = 0.6f, w[TOP_R] = 0.3f, w[BEND_R] = 0;
    if (shows_ == OUCH) w[hurt_] = 0.05f, w[TOP_L + hurt_] = 0;                 // the poked eye stays shut for a moment
    if (shows_ == WOOZY) w[SHIFT_X] = sinf(time_ * 5) * 7, w[ROLL] = sinf(time_ * 3.4f) * 0.07f;
    if (shows_ == LAUGHING || shows_ == FUNNY) w[SHIFT_Y] += sinf(since_ * 21) * 3.4f, w[OPEN] += sinf(since_ * 21) * 0.14f;
    if (shows_ == BLISS) w[ROLL] = sinf(pet_t_ * 2.6f) * 0.045f, w[SHIFT_Y] += 4;
    if (shows_ == ANGRY) w[SHIFT_X] += sinf(time_ * 38) * 0.8f;
    if (shows_ == CRYING) w[SHIFT_Y] += sinf(since_ * 13) * 1.2f;
    if (shows_ == LISTENING) w[ROLL] = 0.045f * (fmodf(mode_since_, 9) > 4.5f ? 1 : -1) * hold(mode_since_ - 0.6f, 0, 1);       // the head leans a little, like a dog that listens
    // the head nods from side to side for eight beats, then it only listens for eight: a turning face is the most expensive picture there is
    if (music_ && shows_ == NEUTRAL) w[SMILE] += 0.3f, w[ROLL] = music_ == SOFT || tune_ > 4.96f ? 0 : fmodf(tune_, 1.24f) < 0.62f ? 0.05f : -0.05f;

    // blinking
    if ((blink_in_ -= dt) <= 0 && blink_t_ < 0) blink_t_ = 0, blinks_ = any(0, 1) < 0.16f ? 2 : 1;
    if (blink_t_ >= 0) {
        blink_t_ += dt;
        face.blink = blink_t_ < 0.06f ? 1 - blink_t_ / 0.06f : hold((blink_t_ - 0.08f) / 0.09f, 0, 1);
        if (blink_t_ >= 0.17f) face.blink = 1, blink_t_ = --blinks_ > 0 ? 0 : -1, blink_in_ = any(1.8f, 5.6f);
        if (shut || shows_ == SHOCKED) face.blink = 1;
    }

    // the voice opens the mouth. Without a level from the speaker it makes up syllables
    if (mode_ == TALKING) {
        float level = loud_;
        if (level < 0) {
            if ((syllable_in_ -= dt) <= 0) syllable_ = any(0, 1) < 0.14f ? 0 : any(0.3f, 1), syllable_in_ = syllable_ ? any(0.09f, 0.17f) : any(0.1f, 0.3f);
            level = syllable_ * (0.55f + 0.45f * sinf(syllable_in_ * 22));
        }
        voice_ = toward(voice_, hold(level, 0, 1), dt, level > voice_ ? 34 : 15);
        // A small nod when his voice comes back after a pause: so it goes with his sentences. Not with every one, or he looks like a machine, and not with the first one: there his head still comes back from thinking.
        // Only the head: eyes that go along were half as much again to paint while he speaks
        nod_in_ -= dt, nod_t_ -= dt;
        if (voice_ < 0.06f) vowel_ = any(-0.3f, 0.35f), still_ += dt;
        else {
            if (still_ > 0.25f && mode_since_ > 1.2f && nod_in_ <= 0 && any(0, 1) < 0.8f) nod_t_ = 0.8f, nod_ = any(3, 4.5f), nod_in_ = any(2.2f, 4);
            still_ = 0;
        }
        w[WIDE] *= 1 + vowel_ * voice_;
        if (w[SMILE] > 0.5f) w[SMILE] = 0.5f + (w[SMILE] - 0.5f) * 0.6f;
    } else voice_ = toward(voice_, 0, dt, 15);
    face.talk = voice_ < 0.03f ? 0 : voice_ * 0.8f;
    for (int i = 0; i < 5; i++) {                                               // the five bars while it listens
        const float wave = mode_ == HEARING ? 0.24f + 0.16f * sinf(time_ * 5 - i * 1.1f) : 0, level = loud_ < 0 ? wave : wave * 0.5f + loud_ * (1 - 0.22f * fabsf(i - 2.f));
        bars_[i] = toward(bars_[i], mode_ == HEARING ? hold(level, 0.12f, 1) : 0, dt, 16);
    }

    // small things when nobody wants anything from it
    if (mode_ == IDLE && !act_n_ && !petted_ && !finger_ && drowsy_ <= 0 && !naps() && feeling_left_ <= 0 && far_t_ <= 0 && (idle_in_ -= dt) <= 0) {
        idle_in_ = any(18, 45);
        switch (pick(dark_ ? 1 : 6)) {
            case 0: play({{HAPPY, 1.5f}}); break;
            case 1: play({{WINKING, 1.0f}}); break;
            case 2: gaze_x_ = -0.9f, gaze_y_ = -0.1f, gaze_in_ = 0.8f; break;
            case 3: gaze_x_ = 0.5f, gaze_y_ = -0.9f, gaze_in_ = 1.6f; face.toss(NOTE, 70, EYE_Y - 44, 10, -20, 24, 1.8f); break;
            case 4: play({{BLISS, 0.9f}}); break;
            default: play({{PROUD, 1.2f}}); break;
        }
    }

    // Breathing, in half pixels, so that a face at rest costs almost nothing. While he speaks or listens he holds his breath: nobody sees it beside a mouth that moves, but
    // it was more than half of all that the chip painted then, and at that time it has to unpack his voice, too
    const bool sleeps = shows_ == ASLEEP;
    if (voice_ < 0.03f && mode_ != HEARING) breath_ = fmodf(breath_ + dt * (sleeps || naps() ? 1.3f : 1.9f), 6.2831853f);
    const float air = sinf(breath_);
    face.breath = floorf(air * (sleeps ? 2.4f : 1.6f) * 2 + 0.5f) * 0.5f;
    sleep.step(dt, sleeps, air, any(0, 1));
    if (sleeps && sleep.peeks()) w[OPEN_R] = 0.62f, w[TOP_R] = 0.3f, w[LOOK_X] = sleep.looks(), w[LOOK_Y] = 0.1f, w[OPEN] = 0.16f, w[WIDE] = 0.4f, w[SMILE] = 0;      // who was that?
    else if (sleeps) w[LOOK_X] = w[LOOK_Y] = 0, w[OPEN] = 0.12f * floorf(sleep.puff() * 6) / 6;

    // hats
    const Hat hat = own_hat_ != NO_HAT ? own_hat_ : shows_ == ASLEEP || shows_ == SLEEPY ? NIGHTCAP : music_ ? HEADPHONES : NO_HAT;
    if (hat != hat_ && face.now[WEAR] < 0.05f) hat_ = hat, face.hat = hat;
    w[WEAR] = hat == hat_ && hat != NO_HAT && w[GLASSES] <= 0 ? 1 : 0;
    face.step(dt);
}

void Life::draw(Scene& s, float x, float y, float scale, bool small) const
{
    face.draw(s, x, y, scale, small);
}

void Life::draw_ears(Scene& s, float x, float y) const                          // the five bars that move while it listens
{
    s.place(x, y, 1);
    for (int i = 0; i < 5; i++) s.box((i - 2) * 11.f, 0, 6, 5 + bars_[i] * 20, 3, face.look->tone(tint::BLUE));
}

void Life::draw_bed(Scene& s, float x, float y, float scale) const
{
    sleep.draw(s, *face.look, x + face.now[SHIFT_X] * scale, y + (face.now[SHIFT_Y] + face.breath) * scale, scale);
}

void Life::dream(int n)                                                         // to try one out: it falls asleep at once
{
    if (n < 0 || n >= Sleep::DREAMS) return;
    dark_ = true, awake_ = 0, drowsy_ = 10, act_n_ = 0, feeling_left_ = 0;
    sleep.dream(Sleep::Dream(n));
}

Ink Life::glow() const
{
    const auto wave = [this] { return 0.6f + 0.4f * sinf(time_ * 4); };
    switch (shows_) {
        case LISTENING: return mix(0, tint::BLUE, 0.35f + 0.65f * hold(loud_ < 0 ? wave() : loud_, 0, 1));
        case THINKING: return mix(0, tint::VIOLET, wave());
        case BLISS: case LOVING: case KISSY: return mix(0, tint::PINK, wave());
        case ANGRY: case OUCH: return mix(0, tint::RED, wave());
        case WOOZY: case SURPRISED: case SHOCKED: return mix(0, tint::YELLOW, wave());
        case LAUGHING: case FUNNY: case HAPPY: return mix(0, tint::ORANGE, 0.7f);
        case SAD: case CRYING: return mix(0, 0x3355CC, 0.5f);
        case ASLEEP: return mix(0, 0x223366, 0.3f * wave());
        default: return mode_ == TALKING ? mix(0, tint::TEAL, 0.3f + 0.7f * voice_) : 0;
    }
}

// What a feeling does to the head, on top of where the eyes look: so many degrees to the side and up. In a talk only, because the small faces that he makes when he is alone would keep his neck busy
static void lean(Feeling f, float& yaw, float& pitch)
{
    switch (f) {
        case THINKING: yaw += 1, pitch += 1.5f; break;                          // with his eyes that makes 7 and 5
        case SAD: pitch -= 3; break;
        case CRYING: pitch -= 5; break;                                         // here his eyes do not look down by themselves
        case ANGRY: pitch -= 4; break;
        case SLEEPY: case EMBARRASSED: pitch -= 1.5f; break;
        case HAPPY: case DELICIOUS: case LAUGHING: case FUNNY: case COOL: pitch += 4; break;
        case SURPRISED: case SHOCKED: pitch += 5; break;
        case PROUD: case CONFIDENT: pitch += 2.5f; break;
        case LOVING: case KISSY: yaw += 5, pitch += 3; break;
        case CONFUSED: yaw -= 7, pitch += 2; break;
        case WINKING: yaw += 5; break;
        default: break;
    }
}

void Life::head(float& yaw, float& pitch) const                                 // from where the face wants to be: on its way there it bounces, and a neck should not
{
    if (naps()) { yaw = home_x_, pitch = home_y_ - 5; return; }
    yaw = home_x_ + (face.want[LOOK_X] - ahead_x_) * 9 + face.want[SHIFT_X] * 0.4f;              // when somebody is there only his eyes wander, and his head stays with them
    const bool shakes = shows_ == LAUGHING || shows_ == FUNNY;                  // with laughter, three times a second: that is too quick for a neck
    pitch = home_y_ - (face.want[LOOK_Y] - ahead_y_) * 5 - (shakes ? 0 : face.want[SHIFT_Y] * 0.5f) + (shows_ == ASLEEP ? -9 : 0);
    if (!act_n_ && (mode_ == THINKS || mode_ == TALKING)) lean(shows_, yaw, pitch);
    if (nod_t_ > 0) pitch -= nod_;
    if (far_t_ > 0) yaw = far_x_, pitch = far_y_;
}

}  // namespace boop
