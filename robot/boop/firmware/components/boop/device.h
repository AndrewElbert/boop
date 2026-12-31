// device.h - Boop's screen program as a part of a real robot.
//
// boop.h may only be touched from one place at a time, and drawing a picture takes longer than a voice can wait. So everybody who has something
// to tell (the finger, the voice, the microphone, the cloud, the Mac ...) only drops a note into a box, and right before the next picture the box
// is emptied. Nobody ever waits for the screen, and the screen never waits for anybody.
#pragma once
#include <atomic>
#include <mutex>
#include <vector>

#include "boop.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "tune.h"

namespace boop {

struct Body : Host {                                        // what the robot has beside a screen. The task that draws calls these, so none of them may take long
    virtual uint32_t clock(int* zone) = 0;                  // seconds since 1970, and by how many seconds the local time is ahead. 0: nobody has told the time yet
    virtual void pose(const Stance& s, bool dances) = 0;    // after every picture: the colors for the lights, and where the head would like to look, in degrees. In a dance it goes there at once
};

class Device {
public:
    Device() : arrived_(xSemaphoreCreateBinary()) { box_.reserve(ROOM), work_.reserve(ROOM); }          // from here on everybody may drop something in, and a strip of an older picture may arrive
    void begin(Body& body, uint32_t seed);                  // call it while LVGL is locked: it takes over the display and the finger
    int round();                                            // draws the next picture if it is time. Gives for how many ms there is nothing to do. Always from the same task

    // for everybody, from any task, at any time
    void finger(int x, int y, bool down);
    void pet(bool on) { drop({HAND, on}); }
    void shake() { drop({SHAKEN}); }
    void dark(bool on) { drop({DARK, on}); }
    void hears() { drop({HEARS}); }                         // something is to be heard in the room
    void photo(bool on) { photo_ = on; }                    // somebody else shows a picture on top of ours, so ours rests
    bool news(const char* json);                            // a message, see read.cpp. false: it is no JSON, or there is no room
    bool news(cJSON* m);                                    // the same, taken apart already. When it returns true, it belongs to the box
    bool tell(const char* subject, const char* name = nullptr, const char* value = nullptr);          // a small one: {"t": subject, name: value}
    void voice(const int16_t* pcm, int n, int rate);        // these sounds go to the loudspeaker now, so the mouth can follow them
    void room(const int16_t* pcm, int n, int channels);     // and these come from the microphone (the first channel counts)
    void tune(const Tune& t);                               // how often it draws, and how much of the time that may take

    void sent();                                            // from the interrupt: a strip of the picture has arrived at the display

    enum Mode : uint8_t { AWAKE, ASLEEP, TALK };
    struct Pace {                                           // times in microseconds
        Mode mode = AWAKE;                                  // what Boop did for most of this time
        int pictures = 0, average = 0, worst = 0;           // the work for a picture, without waiting for the cable, and the worst one
        int own = 0, thief = -1, took = 0;                  // of the worst one: how much was its own work, who of beside() had the chip for the longest time meanwhile, and how long
        PageId page = FACE;                                 // on which screen that was
        int touches = 0, answer = 0, slowest = 0;           // a finger came or went, and so long it took until the picture with the answer was drawn
        int lost = 0, stuck = 0;                            // notes that found no room; strips that never arrived
    };
    Pace pace();                                            // since the last question
    static constexpr int BESIDE = 7;
    void beside(const TaskHandle_t (&tasks)[BESIDE]);       // who else wants the chip. nullptr: that place is empty
    bool rings_within(int seconds) const { const uint32_t at = rings_, now = now_; return at && now && at < now + uint32_t(seconds); }          // a timer or an alarm

private:
    enum Kind : uint8_t { FINGER, HAND, SHAKEN, DARK, HEARS, NEWS };
    struct Note { Kind kind; bool on = false; int16_t x = 0, y = 0; cJSON* m = nullptr; };
    struct Sound { int64_t at; float loud; };
    static constexpr size_t ROOM = 96, HANDS = 32;          // so many notes have room, and that many places are kept for hands
    static constexpr int SOUNDS = 32;

    bool drop(Note n);
    void wait();                                            // for the cable to the display
    void take(const Note& n);
    float loudness(int64_t now);

    Boop app_;
    Body* body_ = nullptr;
    lv_indev_t* in_ = nullptr;
    std::mutex lock_;                                       // for what stands below, and only for the moment of a copy
    std::vector<Note> box_, work_;
    Sound sounds_[SOUNDS] = {};
    int sound_ = 0;
    int64_t next_sound_ = 0;
    float room_ = 0, floor_ = -50;
    int64_t room_at_ = 0;
    Pace pace_;
    int64_t busy_ = 0, answers_ = 0, spent_[3] = {};        // the last one: how long it was in which mode
    TaskHandle_t beside_[BESIDE] = {};
    Tune tune_;
    bool down_ = false;
    int x_ = 0, y_ = 0;
    std::atomic<bool> photo_{false}, on_cable_{false};      // on_cable: a strip is on its way
    std::atomic<int64_t> touched_{0};                       // when a finger came or went, and has no answer yet
    std::atomic<uint32_t> rings_{0}, now_{0};               // seconds since 1970
    SemaphoreHandle_t arrived_;
    int64_t idle_ = 0;                                      // microseconds of this picture in which it only waited
    int64_t last_ = 0, due_ = 0;                            // only for the task that draws
};

}  // namespace boop
