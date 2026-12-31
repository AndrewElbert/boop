// know.h - what Boop knows right now: the time, the weather, trains, timers, plans, lists.
//
// The brain on the Mac sends small JSON messages, one for each subject: {"t": "sky", "now": 41, ...}. read() puts them into
// plain structs with fixed sizes. No heap, no strings that grow: on a small computer that runs for months this is what keeps
// the memory in one piece. A screen that wants to know whether something changed looks at the number in seen[].
#pragma once
#include <cstddef>
#include <cstdint>
#include "drawing.h"

namespace boop {

enum Topic : uint8_t { SKY, TRAINS, PLANS, TIMERS, OUT, MUSIC, NOTICES, WORDS, RING, MAIL, TOPICS };

template <class T, int N> struct Rows {                     // a list with room for N
    T row[N]; int n = 0;
    T* add() { return n < N ? &row[n++] : nullptr; }
    const T* begin() const { return row; }
    const T* end() const { return row + n; }
    T* begin() { return row; }
    T* end() { return row + n; }
};

struct Train { char tag[5], to[26], stop[24]; uint32_t ink; int walk, n; uint32_t at[4]; };         // walk: minutes to the stop, -1 unknown
struct Hour { uint32_t at; int temp, rain; uint8_t code; bool night; };
struct Sky { bool known, night; int now, high, low, rain; uint8_t code; char text[28], place[24], more[24], say[72], brief[30], take[12]; Rows<Hour, 6> hours; };
struct Plan { uint32_t at; char what[56]; char kind; bool all_day, rung; };                           // kind: e event, r reminder, a alarm, b birthday, c chore; rung: here, without the brain
struct Timer { char id[14], what[30]; uint32_t at, made; bool alarm, rung; };
struct Outing { char title[72], place[40], address[56], price[16], ages[12], way[48], link[124]; uint32_t at; uint8_t show; bool map, going; };     // map: the link leads to a map, not to tickets
struct Spot { bool on; char name[48], area[28], food[28], price[8], order[90], when[40], way[48], link[124]; uint8_t dish; };                 // the must-try restaurant of the weekend
struct Pick { char say[34], name[22]; bool calm; };                                                    // something to choose; say: the words for the brain
struct Music {                                                                                          // a song from the Spotify app, or a calm sound of the Mac
    enum Kind : uint8_t { NOTHING, SONG, CALM } kind; bool playing;
    char name[74], by[50], cover[18], hint[112]; int volume, length;                                    // cover: which picture belongs to it; hint: why there are no songs; volume: 0 to 100; length in seconds
    uint32_t began; int at;                                                                             // when a song that plays would have begun, or where a paused one waits
    Rows<Pick, 6> picks;
    int second(uint32_t now) const { const int s = playing ? int(now - began) : at; return s < 0 ? 0 : length && s > length ? length : s; }         // how far it is
};
struct Cover { static constexpr int SIDE = 96; char id[18]; uint16_t px[SIDE * SIDE]; };               // the picture of an album
struct Words {                                                                                          // the quote for this day, and the goal that grows out of it
    bool on, done, seen; char id[14], say[260], by[50], note[64], why[60], goal[140], good;             // seen: somebody saw or heard them already; good: for y you, w the world, b both
    int stars, moon; uint32_t day;                                                                      // how many goals were lived so far; how the moon stood; when this day began
};
struct Notice { char title[34], text[150]; bool bad, trains; };
struct Ring { bool on, alarm; char id[14], what[76]; };
struct Self { bool known, plugged; int battery, wifi; char version[24], state[72]; };                    // the robot's own body. battery in percent, wifi from 0 to 3; state: what it is busy with while it starts, or why it can't talk
struct Mail { bool on; char id[40], to[20], from[20], text[820]; };                             // 400 letters, also Russian ones

class Know {
public:
    uint32_t now = 0;                                       // seconds since 1970
    int zone = 0;                                           // the local time is that many seconds ahead
    bool online = false;                                    // the brain is there
    bool zoned = false;                                     // it has told us the time zone; before that every clock would be wrong by hours
    uint32_t last = 0;                                      // when the brain was there for the last time
    Sky sky{};
    Drawing drawing;                                        // of whoever sits there. Only as long as it is on the screen
    Rows<Train, 6> trains;
    char no_trains[90] = "", train_to[26] = "";                                 // train_to: the one somebody asked about or tapped
    Rows<Plan, 7> plans;
    Rows<Timer, 5> timers;
    char calm[64] = "Be here now.";                         // a few words for where nothing waits. The brain sends others now and then
    Rows<Outing, 12> out;
    Spot spot{};
    char out_title[48] = "This weekend";
    int pick = 0;                                           // the idea that Boop is talking about
    unsigned picked = 0;                                    // counts up with every one
    Music music{};
    Cover cover{};
    Words words{};
    char note[110] = "";                                    // the brain's answer to the last wish, when it did not work
    unsigned notes = 0;
    Rows<Notice, 4> notices;
    Ring ring{};
    Mail mail{};
    Self self{};
    unsigned seen[TOPICS] = {};                             // counts up whenever something came in

    // the local clock
    struct Clock { int year, month, day, weekday, hour, minute, second; };                           // month 1 to 12, weekday 0 is Sunday
    Clock clock(uint32_t at) const;
    Clock clock() const { return clock(now); }
    void time_text(char* to, size_t size, uint32_t at, bool half = true) const;                       // 6:45 PM, or 6:45 without half
    void day_text(char* to, size_t size, uint32_t at) const;                                          // today, tomorrow, Fri, Jan 9
    bool old() const { return !online && now > last + 2 * 3600; }                                     // nobody brought news for two hours: the weather is a different one by now
    void last_text(char* to, size_t size) const;                                                      // since when: 4:45 PM, yesterday, Dec 27
    static const char* weekday(int i);
    static const char* month(int i);

    int leave_in(const Train& t, uint32_t* which = nullptr) const;       // seconds until one has to go for the next train that can be caught; -9999 none
    const Train* next_train(int* seconds = nullptr) const;               // the one to leave for first
    const Notice* trouble(bool trains) const;                            // the worst bad news about the weather or the trains, or nullptr
    const Plan* next_plan() const;
    const Timer* next_timer() const;
    const Timer* next_alarm() const;
    bool mentioned(const char* sentence, int* which) const;              // is this about one of the ideas on the screen?
};

void put(char* to, size_t size, const char* from);                       // copies a text and never cuts a letter in half
template <size_t N> void put(char (&to)[N], const char* from) { put(to, N, from); }

struct Quoted { char s[260]; explicit Quoted(const char* from); };        // a text that may stand inside of a JSON message

}  // namespace boop
