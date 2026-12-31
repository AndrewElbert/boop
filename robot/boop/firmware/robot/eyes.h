// eyes.h - his camera, when he may look
//
// The Mac says when he may look and how fast (robot/eyes.py), and tells him where somebody is. Without the Mac, without that word, in the dark and while his own eyes are shut he takes no picture at all.
// The place in the program that takes a picture also lights the green dot on his screen, so one never happens without the other: see looking().
//
// He has no task of his own for that. The line to the Mac asks for the next part of a picture whenever it has nothing else to say (components/boop/line.cpp), and all the work is done there, in small steps.
#pragma once
#include <atomic>
#include <cstdint>

#include "line.h"
#include "sight.h"

struct cJSON;
class StackChanCamera;

namespace boop_robot {

class Eyes {
public:
    void begin(StackChanCamera* camera) { camera_ = camera; }
    void rules(const cJSON* m);                             // {"t":"eyes","on":1,"bars":0,"all":0}: may he look? bars: his camera paints colored bars instead. all: send every picture, also when nothing moves
    void answer(const cJSON* m);                            // {"t":"sees",...,"next":400,"want":[0,0,0]}: what the Mac says to a picture: when the next one, and how (Sight::How, and the corner of the window)
    bool slice(boop::Slice& p);                               // in the task of the line, again and again. true: here is the next part of a picture
    void sent(int us) { heavy_ += us; }                     // and so long it kept the line busy
    int pause() const;                                      // and in so many ms again, please
    void gone();                                            // the line to the Mac has broken, and with it the word that he may look

    // from the body, 50 times a second: where his head is, in degrees; does it stand still; may he look now (awake, not in the dark, no photo on the glass); does somebody talk with him
    void body(float yaw, float pitch, bool still, bool awake, bool talks) { yaw_ = yaw, pitch_ = pitch, still_ = still, awake_ = awake, talks_ = talks; }
    bool looking() const { return looking_; }               // the green dot: his camera takes pictures, and has not been put away yet
    bool covered() const { return covered_; }               // a hand is on his eyes
    struct Count { int looks, sent, failed, slowest, late, strip; };            // since the last question. slowest: from the wish to the picture, in ms. late: so many strips the camera was writing over before he had read them
    Count count();                                                              // strip: the longest time that he needed for one, in microseconds
    void read(int us) { if (us > strip_) strip_ = us; }     // from the driver of the camera
    void late() { late_++; }

private:
    enum State : uint8_t { RESTS, TAKES, SENDS, WAITS };
    void rest(int64_t now, int ms) { state_ = RESTS, next_ = now + int64_t(ms) * 1000; }
    void bars(bool on);
    void wipe();
    void put_away();

    StackChanCamera* camera_ = nullptr;
    std::atomic<State> state_{RESTS};
    std::atomic<bool> on_{false}, all_{false}, bars_{false}, looking_{false}, covered_{false}, still_{true}, awake_{false}, talks_{false}, answered_{false};
    std::atomic<float> yaw_{0}, pitch_{0};
    std::atomic<int> after_{1000};                          // what the last answer said: so many ms until the next look,
    std::atomic<uint32_t> want_{0};                         // and how and where, in one number
    uint8_t* picture_ = nullptr;
    size_t size_ = 0, at_ = 0;                              // how much room it has; how much of it is sent
    int64_t next_ = 0, began_ = 0, sent_ = 0;               // when he looks again; when he wished for this picture; when all of the last one was sent
    int bright_ = 0, heavy_ = 0;                            // how bright it was before something covered his eyes; how long the last picture kept the line busy, in microseconds
    Sight::How how_ = Sight::WIDE;
    uint16_t number_ = 0;
    int16_t from_yaw_ = 0, from_pitch_ = 0;                 // where his head was when he took it, in tenths of a degree
    bool painted_ = false;                                  // the camera paints its bars, or it has not heard yet that it should stop
    std::atomic<int> looks_{0}, sents_{0}, failed_{0}, slowest_{0}, late_{0}, strip_{0};
};
extern Eyes eyes;

}  // namespace boop_robot
