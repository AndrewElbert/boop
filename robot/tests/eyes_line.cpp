// eyes_line.cpp - the real boop/firmware/robot/eyes.cc with a pretend chip: when does he look, what goes over the line, and what stays in his memory? Built and run by test_eyes.py, which also makes
// the empty files that eyes.cc wants to include. The time is a number that only this file moves, so an hour takes no time.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

// ---------------------------------------------------------------- the pretend chip
static int64_t now_us = 1000000;
static int64_t esp_timer_get_time() { return now_us; }
#define ESP_LOGI(tag, ...) (void)tag
constexpr int MALLOC_CAP_SPIRAM = 1, ESP_OK = 0, I2C_ADDR_BIT_LEN_7 = 0;
static std::map<void*, size_t> rooms;
static int dirty = 0;                                       // so many times something of a picture was left in memory that he gave back
static void* heap_caps_aligned_alloc(size_t, size_t n, int) { void* p = calloc(1, n); return rooms[p] = n, p; }
static void heap_caps_free(void* p)
{
    if (!p) return;
    bool left = false;
    for (size_t i = 0; i < rooms[p]; i++) left |= static_cast<uint8_t*>(p)[i] != 0;
    dirty += left, rooms.erase(p), free(p);
}
struct cJSON { std::map<std::string, cJSON> of; std::vector<cJSON> list; int valueint = 0; };
static const cJSON* cJSON_GetObjectItemCaseSensitive(const cJSON* m, const char* name) { const auto i = m->of.find(name); return i == m->of.end() ? nullptr : &i->second; }
static const cJSON* cJSON_GetArrayItem(const cJSON* m, int i) { return m && size_t(i) < m->list.size() ? &m->list[size_t(i)] : nullptr; }
static bool cJSON_IsNumber(const cJSON* m) { return m && m->list.empty(); }
typedef void* i2c_master_dev_handle_t;
struct i2c_device_config_t { int dev_addr_length, device_address, scl_speed_hz; };
static bool deaf = false;                                   // the sensor does not answer
static int bars = 0;                                        // what it paints: 0 the room, 1 its bars
static int tries = 0;                                       // so many times he has said something to it
static int wires = 0;                                       // so often he asked for a way to it. The library does not always take one back
static int i2c_master_bus_add_device(void*, i2c_device_config_t*, i2c_master_dev_handle_t* h) { return *h = &bars, wires++, ESP_OK; }
static int i2c_master_transmit(i2c_master_dev_handle_t, const uint8_t* b, size_t, int) { tries++; if (!deaf && b[0] == 0x2E) bars = b[1]; return deaf ? 1 : ESP_OK; }
namespace hal_bridge { static void* board_get_i2c_bus() { return nullptr; } }
class StackChanCamera {
public:
    std::recursive_mutex photo;
    int wished = 0;
    bool broken = false;
    std::unique_lock<std::recursive_mutex> TryLockFrame() { return std::unique_lock(photo, std::try_to_lock); }
    bool Look() { return wished++, !broken; }
};
namespace boop { struct Slice { uint8_t head[24]; const uint8_t* from = nullptr; size_t size = 0; }; }
#include "eyes.cc"
using boop_robot::eyes;

// ---------------------------------------------------------------- the room, the line and the Mac
static int bad = 0;
static void check(const char* name, bool ok, double a = 0, double b = 0) { bad += !ok, printf(ok ? "ok    %s\n" : "WRONG %s (%g, %g)\n", name, a, b); }
struct Run {
    StackChanCamera cam;
    int part_ms = 2, next = 600, answers_after = 150, wrong = 0, pictures = 0, seen = 0;                    // the Mac asks for the next one after `next`, and answers after so long. < 0: never
    bool moves = true, hand = false, late = false;          // hand: one lies on his camera. late: a picture that he has asked for does not come
    int left = 0, top = 0, corner[2] = {};                  // where the Mac wants a closer look, and where he says that it was
    double busy = 0;                                        // seconds
    size_t biggest = 0;                                     // bytes in one part
    std::vector<uint8_t> room[3], got, dark = std::vector<uint8_t>(boop_robot::Sight::WHOLE, 12);           // what his camera shows, again and again: a shadow goes from left to right
    int64_t frame = 0, answer = 0, colored = 0;             // colored: when the first part of a picture with colors came
    Run()
    {
        uint32_t dice = 5;
        for (int k = 0; k < 3; k++) for (size_t i = 0; i < boop_robot::Sight::WHOLE; i++) dice = dice * 1103515245 + 12345, room[k].push_back(uint8_t(170 + int(dice >> 16) % 30 - (int(i % 640) / 214 == k ? 60 : 0)));
    }
    void rules(int on, int with_bars = 0, int all = 0) { cJSON m; m.of["on"].valueint = on, m.of["bars"].valueint = with_bars, m.of["all"].valueint = all, eyes.rules(&m); }
    void told(int how) { cJSON m; m.of["n"].valueint = 1, m.of["next"].valueint = next, m.of["want"].list.resize(3), m.of["want"].list[0].valueint = how, m.of["want"].list[1].valueint = left, m.of["want"].list[2].valueint = top, eyes.answer(&m); }
    void show()                                             // one picture of his camera, 40 strips
    {
        seen += moves;
        for (size_t at = 0; at < boop_robot::Sight::WHOLE; at += 3840) boop_strip((hand ? dark : room[seen % 3]).data() + at, at, 3840);
    }
    void go(double seconds, int how = 0)
    {
        for (const int64_t end = now_us + int64_t(seconds * 1e6); now_us < end; now_us += eyes.pause() * 1000) {
            if (answer && now_us >= answer) answer = 0, told(how);
            boop::Slice p;
            if (eyes.slice(p)) {                            // between two parts the line listens for a moment, as in line.cpp
                boop_robot::Head h;
                memcpy(&h, p.head, sizeof h);
                if (!h.at) got.clear(), colored = h.how == 3 ? now_us : colored, corner[0] = h.left, corner[1] = h.top;
                const size_t all = size_t(h.wide) * h.high * (h.how == 3 ? 2 : 1);
                wrong += h.mark != 0x45 || h.at != got.size() || !p.size || h.at + p.size > all || h.yaw != 30 || h.pitch != 80 || h.age > 400;
                got.insert(got.end(), p.from, p.from + p.size), biggest = std::max(biggest, p.size);
                now_us += part_ms * 1000, busy += part_ms / 1e3, eyes.sent(part_ms * 1000);
                if (got.size() == all) pictures++, answer = answers_after < 0 ? 0 : now_us + answers_after * 1000;
            }
            if (const int w = cam.wished; w != wished_) wished_ = w, frame = cam.broken || late ? 0 : now_us + 50000;
            if (frame && now_us >= frame) frame = 0, show();
        }
    }
    double question()                                       // somebody asks for a color, and from then on every answer of the Mac asks for that. -> so many ms until its first part comes
    {
        const int usual = next; const int64_t from = now_us;
        for (next = 0, colored = 0, told(3); !colored && now_us - from < 20000000;) go(0.001, 3);
        next = usual, answer = 0;
        const double ms = double(colored - from) / 1000;
        return go(2), ms;
    }
    void body(bool still, bool awake, bool talks) { eyes.body(3, 8, still, awake, talks); }
private:
    int wished_ = 0;
};

int main()
{
    Run r;
    eyes.begin(&r.cam), r.body(true, true, false), r.go(60);
    check("without a word from the Mac he never looks, and keeps no room for it", !r.cam.wished && rooms.empty() && !eyes.looking(), r.cam.wished);
    r.rules(1), r.body(true, false, false), r.go(60);
    check("in the dark and while his eyes are shut he does not look either", !r.cam.wished && rooms.empty() && !eyes.looking(), r.cam.wished);

    r.body(true, true, false), r.go(60);
    check("then he looks, and about every 0.8 seconds, as the Mac wants it", r.pictures > 65 && r.pictures < 80 && eyes.looking() && !r.wrong, r.pictures, r.wrong);
    check("a part and the two heads in front of it fill four packets", r.biggest + 24 + 8 == 4 * 1440, double(r.biggest));
    check("no room for more than one small picture", rooms.size() == 1 && rooms.begin()->second == 19200, double(rooms.size()));
    int n = r.pictures;
    r.next = 150, r.go(60), r.next = 600;
    check("a hand could stop something: more than twice a second. Only what keeps the line busy counts as busy, not the pauses in between", r.pictures - n > 120 && r.pictures - n < 180, r.pictures - n);
    n = r.pictures, r.body(true, true, true), r.go(60);
    check("half as often while somebody talks with him", r.pictures - n > 35 && r.pictures - n < 50, r.pictures - n);
    n = r.cam.wished, r.body(false, true, false), r.go(30);
    check("not at all while his head turns", r.cam.wished <= n + 1, r.cam.wished - n);
    r.body(true, true, false), r.moves = false, r.go(3), n = r.pictures, r.go(60);
    check("nothing moves: he sends one picture in ten seconds", r.pictures - n >= 5 && r.pictures - n <= 7, r.pictures - n);
    r.next = 50, n = r.cam.wished, r.go(60), r.next = 600;
    check("and however soon the Mac wants the next one, he rests for 0.3 seconds when nothing has changed", r.cam.wished - n > 120 && r.cam.wished - n < 180, r.cam.wished - n);
    r.rules(1, 0, 1), r.go(3), n = r.pictures, r.go(60);
    check("but the Mac may ask for all of them", r.pictures - n > 65 && r.pictures - n < 80, r.pictures - n);
    r.rules(1);
    r.moves = true;

    r.left = 61, r.top = 500, r.go(5, 1);
    check("a closer look at one place: he says where it was, and never looks over the edge", r.got.size() == 19200 && r.corner[0] == 60 && r.corner[1] == 120 && !r.wrong, r.corner[0], r.corner[1]);
    r.left = r.top = 0, r.go(5, 3), r.go(1, 3);
    check("a picture with colors: 153,600 bytes in the right order", r.got.size() == 153600 && !r.wrong, double(r.got.size()));
    for (const bool talks : {false, true}) for (const bool moves : {true, false}) {
        double most = 0, all = 0;
        r.body(true, true, talks), r.moves = moves;
        for (int i = 0; i < 60; i++) { r.go(3 + i * 0.037); const double ms = r.question(); all += ms / 60, most = std::max(most, ms); }
        char name[120];
        snprintf(name, sizeof name, "a question for a color%s: its picture comes at once%s", talks ? " in a talk" : "", moves ? "" : ", also when nothing moves");
        check(name, most < 400 && all < 130, all, most);              // the most: he has just begun a small picture, and the Mac answers to that one first
    }
    r.body(true, true, false), r.moves = true;
    r.go(5), check("and afterwards only the small room again", rooms.size() == 1 && rooms.begin()->second == 19200, double(rooms.size()));

    n = r.cam.wished;
    std::thread([&] { r.cam.photo.lock(); }).join();        // somebody else has the camera for a photo
    r.go(10), check("somebody takes a photo: he waits", r.cam.wished <= n + 1, r.cam.wished - n);
    new (&r.cam.photo) std::recursive_mutex;                // the thread that held it is gone
    n = r.pictures, r.go(10), check("and then he looks again", r.pictures > n + 5, r.pictures - n);
    r.cam.broken = true, r.go(1), eyes.count(), n = r.cam.wished, r.go(20);
    const int failed = eyes.count().failed;
    check("his camera does not start: he tries again every two seconds, and tells it", r.cam.wished - n > 7 && r.cam.wished - n < 12 && failed == r.cam.wished - n, r.cam.wished - n, failed);
    r.cam.broken = false, n = r.pictures, r.go(10), check("and it works again", r.pictures > n + 5, r.pictures - n);
    r.late = true, r.go(3), eyes.count(), n = r.cam.wished, r.go(27);
    const int lost = eyes.count().failed;
    check("a picture does not come: he gives up after 0.7 seconds, and tries again two seconds later", r.cam.wished - n > 8 && r.cam.wished - n < 12 && abs(lost - (r.cam.wished - n)) < 2, r.cam.wished - n, lost);
    r.late = false, n = r.pictures, r.go(10), check("and the next one comes", r.pictures > n + 5, r.pictures - n);
    r.hand = true, r.go(3), n = r.pictures, r.go(30);
    check("a hand on his camera: he notices it, and sends nothing, for there is nothing to see", eyes.covered() && r.pictures == n, eyes.covered(), r.pictures - n);
    r.hand = false, r.go(3), check("and he notices that it is gone", !eyes.covered() && r.pictures > n, eyes.covered(), r.pictures - n);

    // ---------------------------------------------------------------- a bad Wi-Fi: his voice needs it more than his pictures
    double most = 0;
    for (const int after : {150, 6000, -1}) for (const int ms : {2, 60, 300, 900, 1500, 3000, 5000}) {
        r.answers_after = after, r.part_ms = ms, r.answer = 0, r.go(120);                  // it needs a picture to notice
        const double busy = r.busy; const int64_t from = now_us;
        r.go(ms < 300 ? 300 : 3600);
        most = std::max(most, (r.busy - busy) / (double(now_us - from) / 1e6));
    }
    check("however slow the line is, and whether the Mac answers or not: the pictures keep it busy for a fifth of the time at most", most > 0.15 && most < 0.21, most);
    r.answers_after = 150, r.part_ms = 2, r.go(120);
    eyes.count(), n = r.pictures, r.go(60);
    check("a good line again: as often as before, and no try fails", r.pictures - n > 65 && !eyes.count().failed, r.pictures - n);

    // ---------------------------------------------------------------- the test picture, and a sensor that does not hear
    r.rules(1, 1), r.go(5), check("for a test his camera paints bars", bars == 1);
    deaf = true, r.rules(1, 0), r.go(3), n = r.cam.wished, tries = 0, r.go(20);
    check("it does not hear that it should stop: no picture comes out of that, and he tells it again every two seconds", bars == 1 && r.cam.wished == n && tries > 7 && tries < 12, r.cam.wished - n, tries);
    deaf = false, r.go(10), check("and when it hears again, it goes on with the room", !bars && r.cam.wished > n, bars, r.cam.wished - n);
    r.rules(1, 1), r.go(5), deaf = true, eyes.gone(), tries = 0, r.go(20), n = tries, deaf = false, r.go(10);
    check("the line breaks in the middle of a test: the bars still go, and until then he tells it every two seconds", !bars && rooms.empty() && n > 7 && n < 12, bars, n);
    check("for all of that he asked for one way to his camera, and keeps it", wires == 1, wires);

    // ---------------------------------------------------------------- closed again
    r.rules(1), r.go(5), n = r.cam.wished;
    check("(his eyes are open again)", eyes.looking() && rooms.size() == 1);
    r.rules(0), r.go(60);
    check("closed: no look, no green dot, no room, and nothing of a picture was left in what he gave back", r.cam.wished == n && !eyes.looking() && rooms.empty() && !dirty, r.cam.wished - n, dirty);
    r.rules(1), r.go(5), r.body(true, false, false), r.go(1);
    check("he falls asleep with open eyes: the same", !eyes.looking() && rooms.empty() && !dirty, double(rooms.size()), dirty);
    return bad != 0;
}
