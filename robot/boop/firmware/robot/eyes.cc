// eyes.cc - see eyes.h
#include "eyes.h"

#include "cJSON.h"
#include "driver/i2c_master.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "hal/board/hal_bridge.h"
#include "hal/board/stackchan_camera.h"

namespace boop_robot {
Eyes eyes;
namespace {
constexpr char TAG[] = "eyes";
constexpr int TRIFLE = 6, KNOWN = 10000;                    // less than that has changed: nothing has moved (sight.h). But after ten seconds the Mac gets a picture anyway
constexpr int LATE = 700, PATIENCE = 4000, PAUSE = 2000;    // ms: a picture takes 50 to 100, the Mac's answer 100 to 300
constexpr size_t PART = 4 * 1440 - 32;                      // bytes in one part. With the two heads in front they fill four packets, and that is all that finds room on its way out: so the line never waits in the middle of one
constexpr uint8_t MARK = 0x45;
Sight sight;

int number(const cJSON* m, const char* name, int otherwise = 0)
{
    const cJSON* v = cJSON_GetObjectItemCaseSensitive(m, name);
    return cJSON_IsNumber(v) ? v->valueint : otherwise;
}
struct __attribute__((packed)) Head {                       // in front of every part. robot/eyes.py reads the same
    uint8_t mark, how;
    uint16_t number, wide, high;
    uint32_t at;
    int16_t yaw, pitch;
    uint16_t left, top, age;
    uint8_t light, change;
};
static_assert(sizeof(Head) == sizeof(boop::Slice::head));
}  // namespace

void Eyes::rules(const cJSON* m)
{
    const bool on = number(m, "on") > 0;
    all_ = number(m, "all") > 0, bars_ = number(m, "bars") > 0;
    if (on != on_) ESP_LOGI(TAG, "%s", on ? "he may look" : "his camera rests");
    after_ = 0, want_ = 0, answered_ = true, on_ = on;
}

void Eyes::answer(const cJSON* m)
{
    const cJSON* want = cJSON_GetObjectItemCaseSensitive(m, "want");
    uint32_t v[3] = {};
    for (int i = 0; i < 3; i++) if (const cJSON* x = cJSON_GetArrayItem(want, i); cJSON_IsNumber(x) && x->valueint > 0) v[i] = uint32_t(x->valueint);
    const int next = number(m, "next", 1000);
    after_ = next < 0 ? 0 : next > 60000 ? 60000 : next, want_ = (v[0] & 7) << 24 | (v[1] & 0xFFF) << 12 | (v[2] & 0xFFF);
    if (next == 0) next_ = 0;                               // somebody waits for this one: he does not finish his rest
    answered_ = true;
}

int Eyes::pause() const
{
    if (state_ == TAKES) return esp_timer_get_time() - began_ < 50000 ? 50 : 10;                 // no picture comes in less than 50 ms
    return state_ == SENDS ? 10 : 50;
}

void Eyes::gone()
{
    on_ = false;
    if (picture_ || looking_ || painted_) put_away();
}

void Eyes::wipe()                                           // the room for a picture goes back empty: nothing of what he saw stays in his memory
{
    if (picture_) memset(picture_, 0, size_), heap_caps_free(picture_);
    picture_ = nullptr, size_ = 0;
}

void Eyes::put_away()                                       // he shuts his eyes
{
    sight.forget(), wipe();
    looking_ = covered_ = false, state_ = RESTS;
    if (painted_) bars(false);
    next_ = painted_ ? esp_timer_get_time() + PAUSE * 1000 : 0;                 // the camera has not heard it: once more, in a while
}

void Eyes::bars(bool on)                                    // so everything can be measured without a look into the room
{
    static i2c_master_dev_handle_t sensor = nullptr;        // once it is there it stays. The library takes nothing back while somebody else talks on that wire, so every now and then a piece of memory would be lost
    i2c_device_config_t c = {};
    c.dev_addr_length = I2C_ADDR_BIT_LEN_7, c.device_address = 0x21, c.scl_speed_hz = 100000;
    if (!sensor && i2c_master_bus_add_device(hal_bridge::board_get_i2c_bus(), &c, &sensor) != ESP_OK) { sensor = nullptr; return; }
    const uint8_t page[] = {0xFE, 0}, paint[] = {0x2E, uint8_t(on)};
    if (i2c_master_transmit(sensor, page, 2, 50) == ESP_OK && i2c_master_transmit(sensor, paint, 2, 50) == ESP_OK) painted_ = on;
    ESP_LOGI(TAG, "the camera paints %s", painted_ ? "colored bars" : "what it sees");
}

bool Eyes::slice(boop::Slice& p)
{
    const int64_t now = esp_timer_get_time();
    if (!on_ || !awake_ || !camera_) {
        if (picture_ || looking_ || (painted_ && now >= next_)) put_away();
        return false;
    }
    if (state_ == RESTS) {
        if (now < next_ || !still_) return false;           // while his head turns, everything would be smeared
        if (painted_ != bars_) {
            bars(bars_);
            if (painted_ != bars_) { rest(now, PAUSE); return false; }          // no real picture may come out of a test
            rest(now, 200);
            return false;
        }
        const uint32_t want = want_;
        how_ = (want >> 24) < Sight::HOWS ? Sight::How(want >> 24) : Sight::WIDE;
        if (const size_t need = Sight::bytes(how_); size_ < need || size_ > need * 2) {
            wipe();
            picture_ = static_cast<uint8_t*>(heap_caps_aligned_alloc(16, need, MALLOC_CAP_SPIRAM)), size_ = picture_ ? need : 0;
            if (!picture_) { rest(now, PAUSE); return false; }
        }
        const auto mine = camera_->TryLockFrame();
        if (!mine) { rest(now, 300); return false; }        // somebody takes a photo
        sight.ask(how_, picture_, int(want >> 12 & 0xFFF), int(want & 0xFFF));
        if (!camera_->Look()) { sight.forget(), failed_++, rest(now, PAUSE); return false; }
        from_yaw_ = int16_t(yaw_ * 10), from_pitch_ = int16_t(pitch_ * 10), began_ = now, looking_ = true, state_ = TAKES, looks_++;
        return false;
    }
    if (state_ == TAKES) {
        if (!sight.ready()) {
            if (now - began_ > LATE * 1000) sight.forget(), failed_++, rest(now, PAUSE);
            return false;
        }
        const bool asked = !Sight::small(Sight::How(want_ >> 24));                              // meanwhile somebody has asked for another one
        const int took = int((now - began_) / 1000), after = asked ? 0 : after_ < 300 ? 300 : int(after_);
        if (took > slowest_) slowest_ = took;
        covered_ = sight.covered() && !painted_ && sight.light() * 2 + 20 < bright_;           // it was bright just now
        if (!covered_) bright_ = sight.light();
        const bool small = Sight::small(how_);              // for the others somebody waits
        if (covered_ && small) { rest(now, after); return false; }                              // there is nothing to see
        if (small && !all_ && sight.change() < TRIFLE && now - sent_ < KNOWN * 1000) { rest(now, talks_ ? after * 2 : after); return false; }                 // everything is where it was
        sight.sent(), at_ = 0, number_++, sents_++, heavy_ = 0, state_ = SENDS;
    }
    if (state_ == SENDS) {
        const size_t all = Sight::bytes(how_), left = all - at_;
        const int64_t age = (now - began_) / 1000 - 50;
        const bool window = Sight::window(how_);
        const Head h = {MARK, how_, number_, uint16_t(Sight::wide(how_)), uint16_t(Sight::high(how_)), uint32_t(at_), from_yaw_, from_pitch_, uint16_t(window ? sight.left() : 0), uint16_t(window ? sight.top() : 0),
                        uint16_t(age < 0 ? 0 : age), uint8_t(sight.light()), uint8_t(sight.change())};
        memcpy(p.head, &h, sizeof h);
        p.from = picture_ + at_, p.size = left < PART ? left : PART;
        at_ += p.size;
        if (at_ >= all) answered_ = false, sent_ = now, state_ = WAITS;
        return true;
    }
    // He waits for what the Mac says to it. While somebody talks with him, his voice and his face come first, so he looks half as often. And with a bad Wi-Fi a picture never takes more than a fifth of the time
    const bool late = !answered_ && now - sent_ > PATIENCE * 1000;
    if (answered_ || late) {
        const int calm = late ? PAUSE : talks_ && Sight::small(how_) && after_ > 50 ? after_ * 2 : int(after_), slow = heavy_ / 250;         // ms: four times as long as the line was busy with it
        failed_ += late, rest(now, calm > slow ? calm : slow);
    }
    return false;
}

Eyes::Count Eyes::count() { return {looks_.exchange(0), sents_.exchange(0), failed_.exchange(0), slowest_.exchange(0), late_.exchange(0), strip_.exchange(0)}; }

}  // namespace boop_robot

// from the driver of the camera (stackchan.patch): a strip of a picture lies in the fast memory. true: it is taken care of
extern "C" bool boop_strip(const uint8_t* from, size_t at, size_t size)
{
    const int64_t begins = esp_timer_get_time();
    const bool mine = boop_robot::sight.strip(from, at, size);
    if (mine) boop_robot::eyes.read(int(esp_timer_get_time() - begins));
    return mine;
}
// and meanwhile the next strip has come: from then on the camera writes over this one
extern "C" void boop_late() { boop_robot::eyes.late(); }
