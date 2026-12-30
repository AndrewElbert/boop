// device.cpp - see device.h
#include "device.h"

#include <algorithm>
#include <cmath>

#include "cJSON.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"

namespace boop {
namespace {
constexpr int64_t QUEUE = 15000;                                                // so long a sound is on its way to the loudspeaker

float level(const int16_t* pcm, int n, int step)                                // how loud, in decibels: 0 is the loudest there is, silence is about -80
{
    int64_t sum = 0;
    int count = 0;
    for (int i = 0; i < n; i += step, count++) sum += int32_t(pcm[i]) * pcm[i];
    return count ? 10 * log10f(float(sum) / float(count) + 1) - 90.3f : -90;
}
float between(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }

void clocks(const TaskHandle_t (&tasks)[Device::BESIDE], uint32_t (&at)[Device::BESIDE + 1])          // for how many microseconds this task has had the chip so far, and then the others
{
    taskYIELD();                                                                // the system only adds it up when it chooses who is next
    for (int i = 0; i <= Device::BESIDE; i++) {
        TaskStatus_t t{};
        if (!i || tasks[i - 1]) vTaskGetInfo(i ? tasks[i - 1] : nullptr, &t, pdFALSE, eReady);
        at[i] = t.ulRunTimeCounter;
    }
}
}  // namespace

void Device::begin(Body& body, uint32_t seed)
{
    // The parts of a message are many small pieces. They go to the big memory: the small, fast one inside the chip is nearly full
    cJSON_Hooks hooks = {[](size_t size) { return heap_caps_malloc_prefer(size, 2, MALLOC_CAP_SPIRAM, MALLOC_CAP_DEFAULT); }, [](void* p) { free(p); }};
    cJSON_InitHooks(&hooks);
    body_ = &body;
    lv_display_t* d = lv_display_get_default();
    lv_display_set_theme(d, nullptr);                                           // our things get their looks from us
    lv_display_delete_refr_timer(d);                                            // from now on round() says when a picture is due
    lv_display_set_user_data(d, this);
    lv_display_add_event_cb(d, [](lv_event_t* e) { static_cast<Device*>(lv_event_get_user_data(e))->on_cable_ = true; }, LV_EVENT_FLUSH_START, this);
    lv_display_set_flush_wait_cb(d, [](lv_display_t* d) { static_cast<Device*>(lv_display_get_user_data(d))->wait(); });
    in_ = lv_indev_get_next(nullptr);
    lv_indev_set_mode(in_, LV_INDEV_MODE_EVENT);                                // the same for the finger
    lv_indev_set_group(in_, nullptr);
    lv_indev_set_user_data(in_, &app_);
    lv_indev_set_read_cb(in_, [](lv_indev_t* in, lv_indev_data_t* data) {
        const Boop* app = static_cast<Boop*>(lv_indev_get_user_data(in));
        data->point = app->finger, data->state = app->finger_down ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
    });
    app_.begin(body, seed);
}

// ---------------------------------------------------------------- the box
bool Device::drop(Note n)
{
    std::lock_guard<std::mutex> hold(lock_);
    const size_t have = box_.size();
    if (n.kind == FINGER && have > 1 && n.on && box_[have - 1].kind == FINGER && box_[have - 1].on && box_[have - 2].kind == FINGER && box_[have - 2].on) {
        box_[have - 1] = n;                                                     // of a finger that moves only the start and the last place count
        return true;
    }
    if (have >= (n.kind == NEWS ? ROOM - HANDS : ROOM)) { pace_.lost++; return false; }
    box_.push_back(n);
    return true;
}

void Device::finger(int x, int y, bool down)
{
    if (!down && !down_) return;                                                // only one task calls this, so these need no lock
    if (down && down_ && x == x_ && y == y_) return;
    if (down) x_ = x, y_ = y;                                                   // when it has gone, the sensor no longer knows where it was
    const bool turn = down != down_;
    if (drop({FINGER, down, int16_t(x_), int16_t(y_)})) down_ = down;
    int64_t none = 0;
    if (turn && down_ == down) touched_.compare_exchange_strong(none, esp_timer_get_time());         // after the note is in the box
}

bool Device::news(cJSON* m) { return m && drop({NEWS, true, 0, 0, m}); }

bool Device::news(const char* json)
{
    cJSON* m = cJSON_Parse(json);
    if (news(m)) return true;
    cJSON_Delete(m);
    return false;
}

bool Device::tell(const char* subject, const char* name, const char* value)
{
    cJSON* m = cJSON_CreateObject();
    cJSON_AddStringToObject(m, "t", subject);
    if (name) cJSON_AddStringToObject(m, name, value ? value : "");
    if (news(m)) return true;
    cJSON_Delete(m);
    return false;
}

void Device::take(const Note& n)
{
    switch (n.kind) {
        case FINGER: app_.touch(n.x, n.y, n.on); break;
        case HAND: app_.pet(n.on); break;
        case SHAKEN: app_.shake(); break;
        case DARK: app_.dark(n.on); break;
        case HEARS: app_.life.hears(); break;
        case NEWS: app_.take(n.m), cJSON_Delete(n.m); break;
    }
}

void Device::tune(const Tune& t)
{
    std::lock_guard<std::mutex> hold(lock_);
    tune_ = t;
}

// ---------------------------------------------------------------- how loud it is
void Device::voice(const int16_t* pcm, int n, int rate)                          // what comes now is heard after everything that came before
{
    const int size = rate / 50;                                                 // 20 ms
    for (int i = 0; i + size <= n; i += size) {
        const float loud = between((level(pcm + i, size, 1) + 42) / 28);
        const int64_t now = esp_timer_get_time();
        std::lock_guard<std::mutex> hold(lock_);
        if (next_sound_ < now) next_sound_ = now + QUEUE;
        sounds_[sound_++ % SOUNDS] = {next_sound_, loud};
        next_sound_ += 20000;
    }
}

void Device::room(const int16_t* pcm, int n, int channels)
{
    const float db = level(pcm, n, channels);
    floor_ += db < floor_ ? (db - floor_) * 0.1f : 0.004f;                      // every room has its own silence: it is learned quickly, and forgotten slowly. Only the microphone's task uses this one
    const float loud = between((db - floor_ - 6) / 26);
    std::lock_guard<std::mutex> hold(lock_);
    room_ = loud > room_ * 0.8f ? loud : room_ * 0.8f, room_at_ = esp_timer_get_time();
}

float Device::loudness(int64_t now)                                             // of its own voice or of the room. Below 0: nobody knows
{
    const Life::Mode mode = app_.life.mode();
    std::lock_guard<std::mutex> hold(lock_);
    if (mode == Life::HEARING) return now - room_at_ < 300000 ? room_ : -1;
    if (mode != Life::TALKING || !sound_) return -1;
    const Sound* best = nullptr;
    for (const Sound& s : sounds_) if (s.at && s.at <= now + 10000 && now - s.at < 250000 && (!best || s.at > best->at)) best = &s;
    return best ? best->loud : 0;                                               // a pause between two sentences
}

// ---------------------------------------------------------------- pictures
// A strip of 320 x 20 points needs 2.6 ms to the display. Meanwhile LVGL paints the next one. When that is ready first, LVGL would run in circles;
// here the others get that time
void Device::wait()
{
    const int64_t from = esp_timer_get_time();
    while (on_cable_ && esp_timer_get_time() - from < 500000) xSemaphoreTake(arrived_, pdMS_TO_TICKS(20));
    if (on_cable_.exchange(false)) { std::lock_guard<std::mutex> hold(lock_); pace_.stuck++; }          // it got lost. A strip that is not quite right is better than a screen that never moves again
    idle_ += esp_timer_get_time() - from;
}

void Device::sent()
{
    BaseType_t woken = pdFALSE;
    on_cable_ = false;
    xSemaphoreGiveFromISR(arrived_, &woken);
    portYIELD_FROM_ISR(woken);
}

int Device::round()
{
    const int64_t begin = esp_timer_get_time(), touched = touched_.exchange(0);             // a finger that comes or goes does not wait for its turn: it gets its answer now
    if (const int64_t wait = due_ - begin; wait > 3000 && !touched) return int(wait / 1000);        // the clock of the tasks only knows steps of 10 ms: rather a bit early than 10 ms late
    const int64_t since = last_ ? begin - last_ : 16000;
    const float dt = float(since) / 1e6f;
    last_ = begin, idle_ = 0;
    TaskHandle_t others[BESIDE];
    uint32_t had[BESIDE + 1], has[BESIDE + 1];
    { std::lock_guard<std::mutex> hold(lock_); work_.swap(box_); std::copy(beside_, beside_ + BESIDE, others); }
    clocks(others, had);
    const bool still = photo_;
    layer(lv_layer_top(), still);                                               // there it is. Otherwise nobody looks at that layer (boop.cpp)
    if (still) app_.whole();                                                    // a page that was only just coming has to be there when the photo goes
    if (!still) for (const Note& n : work_) take(n);
    else for (const Note& n : work_) if (n.kind != FINGER || !n.on) take(n);    // a finger means the photo. That it has gone is for both, or the button under it stays pressed
    work_.clear();

    int zone = 0;
    const uint32_t epoch = body_->clock(&zone);
    if (!app_.know.zoned && epoch) app_.know.zone = zone, app_.know.zoned = true;        // until the Mac says it, the robot's own setting counts
    if (epoch != now_) {
        const Timer *timer = app_.know.next_timer(), *alarm = app_.know.next_alarm();
        now_ = epoch, rings_ = timer && (!alarm || timer->at < alarm->at) ? timer->at : alarm ? alarm->at : 0;
    }
    app_.loud(loudness(begin));
    if (!still) app_.tick(dt > 0.25f ? 0.25f : dt, epoch);
    lv_indev_read(in_);
    lv_display_refr_timer(nullptr);
    float yaw, pitch;
    app_.life.head(yaw, pitch);
    body_->pose(app_.glow(), yaw, pitch);

    // How much of the time the screen may take. The rest is for whoever listens for "Hi, Stack Chan" on the same half of the chip. In a talk there is
    // more to do for the others: the voice is unpacked, and the echo is taken out of what the microphone hears. And when a page or a pop-up comes or
    // the posters fly past, that is over in two seconds at the most, and only more pictures make it smooth
    const int64_t busy = esp_timer_get_time() - begin - idle_;
    const Mode mode = app_.life.mode() != Life::IDLE ? TALK : app_.life.asleep() ? ASLEEP : AWAKE;
    std::lock_guard<std::mutex> hold(lock_);
    due_ = begin + (app_.hides() ? 0 : tune_.until_next(int(busy), app_.finger_down, mode == TALK, mode == ASLEEP, app_.moves()));     // a new screen is made, and nobody has seen anything of it yet: the picture that begins to show it comes at once
    pace_.pictures++, busy_ += busy, spent_[mode] += since;
    if (busy > pace_.worst) {                                                   // slow because of its own work, or because somebody else had the chip? The two need different repairs
        clocks(others, has);
        pace_.worst = int(busy), pace_.page = app_.page(), pace_.own = int(has[0] - had[0]), pace_.thief = -1, pace_.took = 0;
        for (int i = 0; i < BESIDE; i++)
            if (const int took = int(has[i + 1] - had[i + 1]); took > pace_.took) pace_.thief = i, pace_.took = took;
    }
    const int64_t end = esp_timer_get_time();
    if (int64_t none = 0; touched && app_.hides()) touched_.compare_exchange_strong(none, touched);             // that one also has the answer to the finger
    else if (touched) {
        const int took = int(end - touched);
        pace_.touches++, answers_ += took;
        if (took > pace_.slowest) pace_.slowest = took;
    }
    return int((due_ - end) / 1000);
}

void Device::beside(const TaskHandle_t (&tasks)[BESIDE])
{
    std::lock_guard<std::mutex> hold(lock_);
    std::copy(tasks, tasks + BESIDE, beside_);
}

Device::Pace Device::pace()
{
    std::lock_guard<std::mutex> hold(lock_);
    Pace p = pace_;
    p.average = p.pictures ? int(busy_ / p.pictures) : 0, p.answer = p.touches ? int(answers_ / p.touches) : 0;
    p.mode = spent_[TALK] > spent_[AWAKE] && spent_[TALK] > spent_[ASLEEP] ? TALK : spent_[ASLEEP] > spent_[AWAKE] ? ASLEEP : AWAKE;
    pace_ = {}, busy_ = answers_ = spent_[AWAKE] = spent_[ASLEEP] = spent_[TALK] = 0;
    return p;
}

}  // namespace boop
