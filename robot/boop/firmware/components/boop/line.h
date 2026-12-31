// line.h - the line to the Mac. The brain sends the news, Boop's screen sends what somebody tapped (robot/remote.py is the other end).
//
// It has a task of its own, so a slow network never holds up a picture. When the Mac is away, it knocks again and again, with longer and longer
// pauses, and Boop goes on without it: a timer still rings, only the weather gets old.
#pragma once
#include <atomic>
#include <mutex>
#include <vector>

#include "device.h"

namespace boop {

struct Home {                                               // where the Mac is. It comes once, through the USB cable
    char name[64] = "", key[48] = "", address[48] = "";     // the Mac's name in the home network; the secret key; where it was the last time
    int port = 0;
    bool known() const { return name[0] && key[0] && port; }
    bool read(const char* line);                            // "boop home <name> <port> <key> <address>". false: that was something else
};

struct Slice {                                               // of something large: what it is, and where its bytes lie. They stay there until the next question
    uint8_t head[24];
    const uint8_t* from = nullptr;
    size_t size = 0;
};

struct Doorman {                                            // what the line needs from the robot. Called in the line's own task, which must not write to the flash
    virtual bool cable(Home&) { return false; }             // did a new home come through the cable?
    virtual void keep(const Home&) {}                       // remember it
    virtual bool mine(const cJSON*) { return false; }       // a message came. true: it was for the robot itself (see tune.h), so its screen does not get it
    virtual bool slice(Slice&) { return false; }              // a picture for the Mac goes part by part, whenever the line has nothing else to say. true: here is one
    virtual void sent(int) {}                               // so many microseconds that part kept the line busy: with a bad Wi-Fi it has to wait until the one before it has arrived
    virtual int pause() { return 50; }                      // and so many ms later the line asks for the next one, if nobody says anything before
    virtual void gone() {}                                  // the line has broken
};

class Line {
public:
    void begin(Device& device, Doorman& door, const Home& home);
    bool send(const char* json);                            // from any task, never waits. false: nobody would hear it
    bool on() const { return on_; }
    bool refused() const { return refused_; }               // the Mac is there, but it does not know our key

private:
    void run();
    bool rest(int ms);                                      // waits, with an eye on the cable. true: a new home came
    int dial(const char* host);                             // a connection, or -1
    bool greet(int s, const char* host);                    // from an ordinary web request to a line that stays open
    void talk(int s);                                       // until the line breaks
    bool frames();                                          // false: enough
    bool say(int s, int kind, const char* text, size_t size);
    bool show(int s, const Slice& p);
    bool room(size_t size);

    Device* device_ = nullptr;
    Doorman* door_ = nullptr;
    Home home_;
    char found_[48] = "";                                   // the address behind the last connection
    std::mutex lock_;
    std::vector<char*> out_;
    std::atomic<bool> on_{false}, refused_{false};
    uint8_t* in_ = nullptr;
    size_t have_ = 0, room_ = 0;
    int socket_ = -1;
};

}  // namespace boop
