// voice_chip.h - just enough of a pretend chip for M5Stack's audio service, so it runs on the Mac, and nobody hears anything. test_voice.py makes a
// one-line file for every header that audio_service.cc asks for, and each of them only fetches this one. voice_talk.h puts the rest of the robot around it.
//
// It has two clocks. Usually one task works at a time, and at every lock the dice say who is next. Time only goes on when everybody waits. So a minute of
// talk takes a moment, a busy Mac changes nothing, what goes wrong with a seed goes wrong with it again, and when nobody can ever go on, it says so.
// With REAL_TIME the tasks are real threads with the Mac's clock: slower and a little different every time, but then ThreadSanitizer sees two tasks that
// touch the same thing without a lock.
#pragma once
#include <arpa/inet.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "hal/boop/hum.h"
#include "hal/boop/own_voice.h"

#define CONFIG_USE_AUDIO_PROCESSOR 1
#define CONFIG_IDF_TARGET_ESP32S3 1
#define CONFIG_STACKCHAN_AI_AUDIO_METRICS 1
#define CONFIG_STACKCHAN_AI_AUDIO_TRIAL 1

struct cJSON;
#define ESP_LOGE(tag, ...) (std::fprintf(stderr, "E %s: ", tag), std::fprintf(stderr, __VA_ARGS__), std::fputc('\n', stderr))
#define ESP_LOGW(tag, ...) ((void)(tag))
#define ESP_LOGI(tag, ...) ((void)(tag))
#define ESP_LOGD(tag, ...) ((void)(tag))

constexpr int MALLOC_CAP_SPIRAM = 1, MALLOC_CAP_INTERNAL = 2, MALLOC_CAP_8BIT = 4;
inline void* heap_caps_malloc(size_t n, int) { return std::malloc(n); }
inline void* heap_caps_calloc(size_t n, size_t size, int) { return std::calloc(n, size); }
inline void heap_caps_free(void* p) { std::free(p); }
inline unsigned heap_caps_get_free_size(int) { return 0; }
inline unsigned heap_caps_get_minimum_free_size(int) { return 0; }
inline unsigned heap_caps_get_largest_free_block(int) { return 0; }
[[noreturn]] inline void esp_system_abort(const char* why) { std::fprintf(stderr, "ABORT %s\n", why), std::abort(); }
inline void (*last_words)(const char* why) = nullptr;                           // whoever keeps a diary wants to end it himself
[[noreturn]] inline void give_up(const char* why) { if (last_words) last_words(why); std::printf("WRONG %s\n", why), std::fflush(stdout), std::_Exit(3); }

// ---------------------------------------------------------------- time, locks and tasks
#ifdef REAL_TIME
inline int64_t esp_timer_get_time() { return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
inline void sleep_us(int64_t us) { if (us > 0) std::this_thread::sleep_for(std::chrono::microseconds(us)); }
struct Crew {                                                                   // so many tasks still work for whom
    std::mutex door;
    std::map<void*, int> of;
    int count(void* who) { std::lock_guard<std::mutex> l(door); return of[who]; }
    void start(void* who, std::function<void()> f)
    {
        { std::lock_guard<std::mutex> l(door); of[who]++; }
        std::thread([this, who, f] { f(); std::lock_guard<std::mutex> l(door); of[who]--; }).detach();
    }
};
inline Crew crew;
inline int tasks_of(void* who) { return crew.count(who); }
inline void start_task(void* who, std::function<void()> f) { crew.start(who, std::move(f)); }
using Mutex = std::mutex;
using Condition = std::condition_variable;
using SteadyClock = std::chrono::steady_clock;
#else
class World {
public:
    explicit World(unsigned seed) : dice_(seed) { me = new Task, me->ready = true, all_.push_back(me), turn_ = me, here = this; }
    ~World() { delete me, me = nullptr, here = nullptr; }

    int64_t now() { std::lock_guard<std::mutex> l(door_); return now_; }
    void sleep(int64_t us) { Lock l(door_); wait(l, nullptr, us > 0 ? now_ + us : now_ + 1); }
    void leap(int64_t us) { Lock l(door_); now_ += us; }                        // so much time is gone, and nobody had to wait for it
    void start(void* who, std::function<void()> f)
    {
        Task* t = new Task;
        t->ready = true, t->who = who;
        { Lock l(door_); all_.push_back(t); }
        std::thread([this, t, f] {
            here = this, me = t;
            { Lock l(door_); t->bell.wait(l, [&] { return turn_ == t; }); }
            f();
            Lock l(door_);
            std::erase(all_, t), next();
            delete t;
        }).detach();
    }
    int count(void* who) { Lock l(door_); return int(std::count_if(all_.begin(), all_.end(), [&](Task* t) { return t->who == who; })); }
    void lock(const void* m)
    {
        Lock l(door_);
        if (dice_() % 4 == 0) me->ready = true, pass(l);                        // here somebody else may be quicker
        while (locked_.count(m)) wait(l, m, 0);
        locked_.insert(m);
    }
    void unlock(const void* m) { Lock l(door_); locked_.erase(m), ring(m); }
    void wait_for(const void* bell, const void* m, int64_t until)
    {
        {
            Lock l(door_);
            locked_.erase(m), ring(m), wait(l, bell, until);
        }
        lock(m);
    }
    void notify(const void* bell) { Lock l(door_); ring(bell); }
    static inline thread_local World* here = nullptr;

private:
    using Lock = std::unique_lock<std::mutex>;
    struct Task { std::condition_variable bell; bool ready = false; int64_t until = 0; const void* on = nullptr; void* who = nullptr; };
    void ring(const void* what) { for (Task* t : all_) if (what && t->on == what) t->ready = true, t->until = 0, t->on = nullptr; }
    void wait(Lock& l, const void* on, int64_t until) { me->ready = false, me->on = on, me->until = until, pass(l); }
    void pass(Lock& l) { next(); Task* t = me; t->bell.wait(l, [&] { return turn_ == t; }); }
    void next()
    {
        for (;;) {
            std::vector<Task*> can;
            for (Task* t : all_) if (t->ready) can.push_back(t);
            if (!can.empty()) { turn_ = can[dice_() % can.size()], turn_->bell.notify_one(); return; }
            if (all_.empty()) return;
            Task* first = nullptr;
            for (Task* t : all_) if (t->until && (!first || t->until < first->until)) first = t;
            if (!first) give_up(("nobody can ever go on: " + std::to_string(all_.size()) + " tasks wait for each other").c_str());
            now_ = std::max(now_, first->until), first->ready = true, first->until = 0, first->on = nullptr;
        }
    }
    static inline thread_local Task* me = nullptr;
    std::mutex door_;
    std::vector<Task*> all_;
    std::set<const void*> locked_;
    Task* turn_ = nullptr;
    int64_t now_ = 1000000;
    std::mt19937 dice_;
};
inline int64_t esp_timer_get_time() { return World::here->now(); }
inline void sleep_us(int64_t us) { World::here->sleep(us); }
constexpr int64_t TICK = 10000;                                                 // the chip only counts in steps of 10 ms, and who sleeps wakes up at one of them
inline int64_t ticks_from_now(int64_t n) { return (esp_timer_get_time() / TICK + n) * TICK; }
inline int tasks_of(void* who) { return World::here->count(who); }
inline void start_task(void* who, std::function<void()> f) { World::here->start(who, std::move(f)); }
struct SteadyClock {                                                            // the same time for std::chrono
    using duration = std::chrono::microseconds;
    using rep = duration::rep;
    using period = duration::period;
    using time_point = std::chrono::time_point<SteadyClock>;
    static constexpr bool is_steady = true;
    static time_point now() { return time_point(duration(esp_timer_get_time())); }
};
class Mutex {
public:
    void lock() { World::here->lock(this); }
    void unlock() { World::here->unlock(this); }
};
class Condition {
public:
    void notify_all() { World::here->notify(this); }
    void notify_one() { World::here->notify(this); }
    void wait(std::unique_lock<Mutex>& l) { World::here->wait_for(this, l.mutex(), 0); }
    template <class Test> void wait(std::unique_lock<Mutex>& l, Test test) { while (!test()) wait(l); }
    template <class Time> void wait_for(std::unique_lock<Mutex>& l, Time time)                    // as Espressif's pthread_cond_timedwait does it: rounded up, and one step more
    {
        const int64_t us = std::chrono::duration_cast<std::chrono::microseconds>(time).count();
        World::here->wait_for(this, l.mutex(), ticks_from_now(us > 0 ? (us + TICK - 1) / TICK + 1 : 1));
    }
    template <class Time, class Test> bool wait_for(std::unique_lock<Mutex>& l, Time time, Test test)
    {
        const int64_t end = esp_timer_get_time() + std::chrono::duration_cast<std::chrono::microseconds>(time).count();
        while (!test()) {
            const int64_t left = end - esp_timer_get_time();
            if (left <= 0) return false;
            wait_for(l, std::chrono::microseconds(left));
        }
        return true;
    }
};
#endif

// ---------------------------------------------------------------- FreeRTOS
using TickType_t = uint32_t;
using BaseType_t = int;
using EventBits_t = uint32_t;
using TaskHandle_t = void*;
constexpr int pdFALSE = 0, pdTRUE = 1, pdPASS = 1;
constexpr TickType_t portMAX_DELAY = 0xffffffff;
#ifdef REAL_TIME
constexpr int portTICK_PERIOD_MS = 1;
inline void vTaskDelay(TickType_t t) { sleep_us(int64_t(t) * 1000); }
#else
constexpr int portTICK_PERIOD_MS = 10;
inline void vTaskDelay(TickType_t t) { sleep_us(t ? ticks_from_now(t) - esp_timer_get_time() : 0); }
#endif
#define pdMS_TO_TICKS(ms) (TickType_t(ms) / portTICK_PERIOD_MS)
inline TickType_t xTaskGetTickCount() { return TickType_t(esp_timer_get_time() / 1000 / portTICK_PERIOD_MS); }
inline int uxTaskPriorityGet(TaskHandle_t) { return 1; }                        // here all tasks are equal, and the dice say who is next
inline void vTaskPrioritySet(TaskHandle_t, int) {}
#define tskNO_AFFINITY 0x7fffffff
struct EventGroup {
    Mutex door;
    Condition bell;
    EventBits_t bits = 0;
    int64_t since[24] = {};                                                     // when each of them went on
    void on(EventBits_t b) { for (int i = 0; i < 24; i++) if (b & ~bits & 1u << i) since[i] = esp_timer_get_time(); bits |= b; }
};
inline thread_local EventGroup* asked = nullptr;                                // the one that this task looked at last
struct End { void* who; std::atomic<bool> now{false}; std::atomic<EventGroup*> waits{nullptr}; };         // on the chip the task of his ear never ends. Here many robots live one after the other
inline thread_local End* my_end = nullptr;
inline thread_local End** next_end = nullptr;                                   // whoever ends the next task that is started in this way
struct TheEnd {};
using EventGroupHandle_t = EventGroup*;
inline EventGroupHandle_t xEventGroupCreate() { return new EventGroup; }
inline void vEventGroupDelete(EventGroupHandle_t g) { delete g; }
inline EventBits_t xEventGroupGetBits(EventGroupHandle_t g) { std::lock_guard<Mutex> l(g->door); asked = g; return g->bits; }
inline EventBits_t xEventGroupSetBits(EventGroupHandle_t g, EventBits_t b) { std::lock_guard<Mutex> l(g->door); g->on(b), g->bell.notify_all(); return g->bits; }
inline EventBits_t xEventGroupClearBits(EventGroupHandle_t g, EventBits_t b) { std::lock_guard<Mutex> l(g->door); const EventBits_t was = g->bits; g->bits &= ~b; return was; }
inline EventBits_t xEventGroupWaitBits(EventGroupHandle_t g, EventBits_t b, int clear, int, TickType_t most)
{
    if (my_end) my_end->waits = g;
    std::unique_lock<Mutex> l(g->door);
    const auto rings = [&] { return (g->bits & b) != 0 || (my_end && my_end->now); };
    if (most == portMAX_DELAY) g->bell.wait(l, rings);
    else g->bell.wait_for(l, std::chrono::milliseconds(int64_t(most) * portTICK_PERIOD_MS), rings);
    const EventBits_t was = g->bits;
    if (clear) g->bits &= ~b;
    if (my_end) my_end->waits = nullptr;
    if (my_end && my_end->now) throw TheEnd();
    return was;
}
inline void vTaskDelete(TaskHandle_t) {}                                        // the last thing that a task does
inline int xTaskCreate(void (*f)(void*), const char*, uint32_t, void* arg, int, TaskHandle_t*) { start_task(arg, [f, arg] { f(arg); }); return pdPASS; }
inline int xTaskCreatePinnedToCore(void (*f)(void*), const char* n, uint32_t s, void* arg, int p, TaskHandle_t* h, int) { return xTaskCreate(f, n, s, arg, p, h); }
using StackType_t = uint8_t;
struct StaticTask_t { int nothing; };
inline TaskHandle_t xTaskCreateStaticPinnedToCore(void (*f)(void*), const char*, uint32_t, void* arg, int, StackType_t*, StaticTask_t*, int)
{
    End* end = new End{arg};
    if (next_end) *std::exchange(next_end, nullptr) = end;
    start_task(arg, [f, arg, end] { my_end = end; try { f(arg); } catch (const TheEnd&) {} });
    return arg;
}
inline TaskHandle_t xTaskCreateStatic(void (*f)(void*), const char* n, uint32_t s, void* arg, int p, StackType_t* a, StaticTask_t* b) { return xTaskCreateStaticPinnedToCore(f, n, s, arg, p, a, b, 0); }

struct esp_timer_create_args_t { void (*callback)(void*); void* arg; int dispatch_method; const char* name; bool skip_unhandled_events; };
constexpr int ESP_TIMER_TASK = 0;
struct Timer { void (*rings)(void*) = nullptr; void* arg = nullptr; int64_t due = 0, every = 0; };          // due 0: it does not run
using esp_timer_handle_t = Timer*;
struct Timers {                                                                 // one task lets them all ring, as on the chip
    bool ring = false;                                                          // but only for a test that wants it: voice_chip.cpp needs none
    Mutex door;
    Condition bell;
    std::vector<Timer*> all;
    void work()
    {
        for (std::unique_lock<Mutex> l(door);;) {
            Timer* first = nullptr;
            for (Timer* t : all) if (t->due && (!first || t->due < first->due)) first = t;
            const int64_t now = esp_timer_get_time();
            if (!first) bell.wait(l);
            else if (first->due > now) bell.wait_for(l, std::chrono::microseconds(first->due - now));
            else {
                const Timer t = *first;                                         // it may be deleted while it rings
                first->due = t.every ? t.due + t.every : 0, l.unlock(), t.rings(t.arg), l.lock();
            }
        }
    }
    int make(const esp_timer_create_args_t* a, Timer** t)
    {
        if (!ring) return 0;
        std::lock_guard<Mutex> l(door);
        all.push_back(*t = new Timer{a->callback, a->arg});
        return 0;
    }
    int start(Timer* t, uint64_t us, bool again)
    {
        if (!ring) return 0;
        std::lock_guard<Mutex> l(door);
        if (!t->due) t->due = esp_timer_get_time() + int64_t(us), t->every = again ? int64_t(us) : 0, bell.notify_all();
        return 0;
    }
    int stop(Timer* t, bool gone)                                               // gone: whoever starts it after that wakes the watchdog for the memory
    {
        if (!ring) return 0;
        std::lock_guard<Mutex> l(door);
        t->due = 0;
        if (gone) std::erase(all, t), delete t;
        return 0;
    }
};
inline Timers timers;
inline int esp_timer_create(const esp_timer_create_args_t* a, esp_timer_handle_t* t) { return timers.make(a, t); }
inline int esp_timer_start_periodic(esp_timer_handle_t t, uint64_t us) { return timers.start(t, us, true); }
inline int esp_timer_start_once(esp_timer_handle_t t, uint64_t us) { return timers.start(t, us, false); }
inline int esp_timer_stop(esp_timer_handle_t t) { return timers.stop(t, false); }
inline int esp_timer_delete(esp_timer_handle_t t) { return timers.stop(t, true); }

// ---------------------------------------------------------------- Espressif's sound library. A packet of the pretend cloud is {kind, number, number}, and so is what comes out
enum { ESP_AUDIO_ERR_OK = 0, ESP_AUDIO_MONO = 1, ESP_AUDIO_BIT16 = 16, ESP_AUDIO_SAMPLE_RATE_16K = 16000, ESP_OPUS_BITRATE_AUTO = -1, ESP_OPUS_ENC_APPLICATION_AUDIO = 1, ESP_AE_RATE_CVT_PERF_TYPE_SPEED = 1 };
enum esp_opus_enc_frame_duration_t { ESP_OPUS_ENC_FRAME_DURATION_5_MS = 5, ESP_OPUS_ENC_FRAME_DURATION_10_MS = 10, ESP_OPUS_ENC_FRAME_DURATION_20_MS = 20, ESP_OPUS_ENC_FRAME_DURATION_40_MS = 40, ESP_OPUS_ENC_FRAME_DURATION_60_MS = 60,
                                     ESP_OPUS_ENC_FRAME_DURATION_80_MS = 80, ESP_OPUS_ENC_FRAME_DURATION_100_MS = 100, ESP_OPUS_ENC_FRAME_DURATION_120_MS = 120 };
using esp_opus_dec_frame_duration_t = int;
enum esp_audio_dec_recovery_t { ESP_AUDIO_DEC_RECOVERY_NONE, ESP_AUDIO_DEC_RECOVERY_PLC };
struct esp_ae_rate_cvt_cfg_t { uint32_t src_rate, dest_rate; uint8_t channel; int bits_per_sample, complexity, perf_type; };
using esp_ae_rate_cvt_handle_t = void*;
using esp_ae_sample_t = void*;
struct esp_opus_dec_cfg_t { uint32_t sample_rate; int channel; esp_opus_dec_frame_duration_t frame_duration; bool self_delimited; };
struct esp_opus_enc_config_t { int sample_rate, channel, bits_per_sample, bitrate; esp_opus_enc_frame_duration_t frame_duration; int application_mode, complexity; bool enable_fec, enable_dtx, enable_vbr; };
struct esp_audio_dec_in_raw_t { uint8_t* buffer; uint32_t len, consumed; esp_audio_dec_recovery_t frame_recover; };
struct esp_audio_dec_out_frame_t { uint8_t* buffer; uint32_t len, needed_size, decoded_size; };
struct esp_audio_dec_info_t { int nothing; };
struct esp_audio_enc_in_frame_t { uint8_t* buffer; uint32_t len; };
struct esp_audio_enc_out_frame_t { uint8_t* buffer; uint32_t len, encoded_bytes; };
inline int esp_ae_rate_cvt_open(const esp_ae_rate_cvt_cfg_t*, esp_ae_rate_cvt_handle_t* h) { *h = nullptr; return 0; }
inline int esp_ae_rate_cvt_close(esp_ae_rate_cvt_handle_t) { return 0; }
inline int esp_ae_rate_cvt_reset(esp_ae_rate_cvt_handle_t) { return 0; }
inline int esp_ae_rate_cvt_get_max_out_sample_num(esp_ae_rate_cvt_handle_t, uint32_t in, uint32_t* out) { *out = in; return 0; }
inline int esp_ae_rate_cvt_process(esp_ae_rate_cvt_handle_t, esp_ae_sample_t, uint32_t, esp_ae_sample_t, uint32_t*) { return 0; }
struct Decoder { int samples; bool busy; };
inline int esp_opus_dec_open(const esp_opus_dec_cfg_t* c, uint32_t, void** h) { *h = new Decoder{int(c->sample_rate) / 1000 * c->frame_duration, false}; return 0; }
inline int esp_opus_dec_close(void* h) { delete static_cast<Decoder*>(h); return 0; }
inline int esp_opus_dec_reset(void* h) { static_cast<Decoder*>(h)->busy = false; return 0; }
enum { LOUD = 1, QUIET = 2, MADE_UP = 3, SOFT = 4 };                             // SOFT: a loud one, played half as loud
constexpr int MARK = 300;                                                       // here a pretend piece says what it is: behind the joint that a bridge leaves in it, and before the end that a bridge repeats
struct Label { int kind, number; };
inline Label label(const std::vector<int16_t>& pcm, size_t i)                   // is here such a mark? kind 0: no
{
    if (i + 2 >= pcm.size()) return {0, 0};
    if (pcm[i] == -20001 && pcm[i + 2] == -20002) return {LOUD, pcm[i + 1]};
    if (pcm[i] == 299 && pcm[i + 2] == -299) return {QUIET, pcm[i + 1]};
    if (pcm[i] == -20001 / 2 && pcm[i + 2] == -20002 / 2) return {SOFT, pcm[i + 1] * 2};
    return {0, 0};
}
inline int esp_opus_dec_decode(void* h, esp_audio_dec_in_raw_t* in, esp_audio_dec_out_frame_t* out, esp_audio_dec_info_t*)
{
    Decoder* d = static_cast<Decoder*>(h);
    if (!in->buffer || out->len < uint32_t(d->samples) * 2) return -1;
    d->busy = true;
    sleep_us(9000);
    if (in->len < 3) return -1;
    int16_t* pcm = reinterpret_cast<int16_t*>(out->buffer);
    const bool quiet = in->buffer[0] == QUIET;
    const int number = in->buffer[1] * 256 + in->buffer[2];
    for (int i = 0; i < d->samples; i++) pcm[i] = quiet ? 0 : 5000;
    pcm[MARK] = quiet ? 299 : -20001, pcm[MARK + 1] = int16_t(quiet ? number % 250 : number), pcm[MARK + 2] = quiet ? -299 : -20002;
    out->decoded_size = uint32_t(d->samples) * 2;
    return 0;
}
struct Encoder {};
struct Heard { uint32_t first, last; int32_t jumps, own; uint32_t at; };                     // a piece of what he hears: from this moment to that one, 2 ms each, and whether something is missing between them. 0: silence that he has made up. own: he hears himself in it
inline Heard heard(const void* piece) { Heard h; memcpy(&h, piece, sizeof h); return h; }
inline int esp_opus_enc_open(const esp_opus_enc_config_t*, uint32_t, void** h) { *h = new Encoder; return 0; }
inline int esp_opus_enc_close(void* h) { delete static_cast<Encoder*>(h); return 0; }
inline int esp_opus_enc_get_frame_size(void*, int* in, int* out) { *in = 1920, *out = 200; return 0; }
inline int esp_opus_enc_process(void*, esp_audio_enc_in_frame_t* in, esp_audio_enc_out_frame_t* out)
{
    sleep_us(8000);
    const int16_t* pcm = reinterpret_cast<const int16_t*>(in->buffer);          // which moments are in it? The pretend microphone has written that into the sound
    constexpr int LOUDER = boop_robot::OwnVoice::LOUDER;                        // his ear has made everything so much louder
    const auto moment = [&](int i) { uint32_t n = 0; for (int k = 0; k < 32; k++) n |= uint32_t((pcm[i * 32 + k] * 1024 + LOUDER / 2) / LOUDER & 1) << k; return n; };
    Heard h{moment(0), 0, 0, int32_t(std::count_if(pcm, pcm + 960, [](int v) { return v > 2000 * LOUDER / 1024; })), uint32_t(esp_timer_get_time() / 1000)};
    for (int i = 1; i < 30; i++) h.jumps += moment(i) != h.first + uint32_t(i) + uint32_t(h.jumps);
    h.last = moment(29);
    memset(out->buffer, 0, 60), memcpy(out->buffer, &h, sizeof h), out->encoded_bytes = 60;
    return 0;
}

// ---------------------------------------------------------------- the loudspeaker (it holds 80 ms) and the microphone
struct Person {                                                                 // somebody in his room
    std::atomic<bool> speaks{false};                                            // now
    std::atomic<int64_t> name{0};                                               // when Espressif's part was sure to have heard his name, us
    std::function<void()> heard;                                                // he has really heard it: a moment before he may have stopped listening for it
};
inline Person person;
struct Echo {                                                                   // somebody takes his own voice out of what he hears, just now
    std::atomic<int64_t> last{-1000000};
    operator bool() const { return esp_timer_get_time() - last < 50000; }
};
inline Echo echo;
constexpr int OWN = 3000;                                                       // so loud
class AudioCodec {
public:
    AudioCodec() { echo.last = -1000000; }                                      // every robot has a new clock
    virtual ~AudioCodec() = default;
    void Start() {}
    void SetInputGain(float db) { gain = db; }
    void EnableInput(bool on) { in_ = on; if (on) heard_with = gain.load(); }   // the real one looks at its gain only here
    std::atomic<float> gain{37.5f}, heard_with{0};
    void EnableOutput(bool on) { out_ = on; }
    bool duplex() const { return true; }
    bool input_reference() const { return true; }                               // the second channel is what the loudspeaker says
    int input_sample_rate() const { return 16000; }
    int output_sample_rate() const { return 24000; }
    int output_volume() const { return 70; }
    int input_channels() const { return 2; }
    bool input_enabled() const { return in_; }
    bool output_enabled() const { return out_; }
    virtual void OutputData(std::vector<int16_t>& pcm) = 0;
    bool InputData(std::vector<int16_t>& pcm)                                   // 60 ms of sound wait for whoever comes too late, and he gets them at once. What is older is lost
    {
        const int64_t t = esp_timer_get_time(), n = int64_t(pcm.size() / 2), late = ((t - 60000) * 16 / 1000 - at_) / 32 * 32;
        at_ += std::max<int64_t>(late, 0) + n;
        if (const int64_t ready = at_ * 1000 / 16; ready > t) sleep_us(ready - t);
        for (int64_t i = 0, k = at_ - n; i < n; i++, k++) {                     // every 2 ms have their number in them. Beside them stands what the loudspeaker says, and he hears that, too
            const int own = k < sounds_ ? OWN : 0;
            pcm[i * 2] = int16_t(((person.speaks ? 400 : 16) | (k / 32 >> k % 32 & 1)) + own), pcm[i * 2 + 1] = int16_t(own);
        }
        return true;
    }

protected:
    void sounds(double until) { sounds_ = int64_t(until * 16); }                // the loudspeaker, in ms. He hears himself

private:
    std::atomic<int64_t> sounds_{0};
    std::atomic<bool> in_{false}, out_{false};
    int64_t at_ = 0;                                                            // the next moment of sound, 16 for a millisecond
};
#ifndef WHOLE_ROBOT                                                             // voice_talk.h has a bigger board
struct NoSound : AudioCodec { void OutputData(std::vector<int16_t>&) override {} };
struct Board {                                                                  // asked only for the numbers of the loudspeaker, and those are always the same
    static Board& GetInstance() { static Board b; return b; }
    AudioCodec* GetAudioCodec() { static NoSound s; return &s; }
};
#endif

// ---------------------------------------------------------------- Espressif's part of his ear, as afe_audio_engine.cc uses it: what goes in comes out again, in pieces of 32 ms, and somebody says what is in it
struct Work {                                                                   // what that costs the microphone's half of the chip. His voice is made on the other one, so everybody here goes on meanwhile
    int step = 0;                                                               // so many microseconds for every 32 ms of sound. 0: nothing, as in most tests
    int64_t all = 0, idle = 0, since = 0, longest = 0;                          // of it so far; so long that half did nothing; since when it has not; and the longest time without that
    void on()
    {
        if (!step) return;
        const int64_t now = esp_timer_get_time();
        if (now - all > idle + 100) idle = now - all, since = now;
        sleep_us(step), all += step, longest = std::max(longest, now + step - since);
    }
};
inline Work work;
namespace boop_robot {                                                          // in the place of own_voice.cc: a filter that knows at once what is his own
inline std::atomic<int> told{0};                                                // so long he has spoken, says the log. In pieces of 32 ms
inline OwnVoice* own_voice()                                                    // every robot in a test has his own ear. It stays, as on the real chip
{
    auto* const own = new OwnVoice(new int16_t[3 * OwnVoice::PIECE]);
    own->filter([](void*, int16_t* heard, int16_t* said, int16_t* left) { echo.last = esp_timer_get_time(), work.on(); for (int i = 0; i < OwnVoice::PIECE; i++) left[i] = int16_t(heard[i] - said[i]); }, nullptr);
    return own;
}
inline void tell(const OwnVoice::Told& t) { told = t.pieces; }
}  // namespace boop_robot
#define ESP_WN_PREFIX "wn"
#define ESP_MN_PREFIX "mn"
#define ESP_VADN_PREFIX "vadnet"
constexpr int ESP_FAIL = -1;
enum vad_state_t { VAD_SILENCE, VAD_SPEECH };
enum wakenet_state_t { WAKENET_NO_DETECT, WAKENET_DETECTED = 2 };
enum { AFE_TYPE_FD, AFE_TYPE_SR, AFE_MODE_LOW_COST, AEC_MODE_FD_LOW_COST, AEC_NLP_LEVEL_VERYAGGR, VAD_MODE_0, VAD_MODE_1, AFE_MEMORY_ALLOC_MORE_PSRAM };
struct srmodel_list_t { int num; char** model_name; };
inline srmodel_list_t* esp_srmodel_init(const char*) { static char name[] = "wn9_boop", *names[] = {name}; static srmodel_list_t all{1, names}; return &all; }
inline void esp_srmodel_deinit(srmodel_list_t*) {}
inline char* esp_srmodel_filter(srmodel_list_t* m, const char* prefix, const char*) { return strcmp(prefix, ESP_WN_PREFIX) ? nullptr : m->model_name[0]; }
inline const char* esp_srmodel_get_wake_words(srmodel_list_t*, const char*) { return "Hi"; }
struct afe_config_t {
    size_t channels;
    bool aec_init, ns_init, vad_init, wakenet_init, agc_init;
    int aec_mode, aec_nlp_level, vad_mode, vad_min_noise_ms, memory_alloc_mode;
    char *vad_model_name, *wakenet_model_name, *wakenet_model_name_2;
};
inline afe_config_t* afe_config_init(const char* channels, srmodel_list_t*, int, int) { return new afe_config_t{strlen(channels)}; }
inline void afe_config_free(afe_config_t* c) { delete c; }
struct afe_fetch_result_t { int16_t* data; int data_size; wakenet_state_t wakeup_state; int wakenet_model_index; vad_state_t vad_state; int ret_value; };
struct esp_afe_sr_data_t {
    static inline std::atomic<esp_afe_sr_data_t*> here{nullptr};                // the one that was made last
    std::atomic<bool> name{false};                                              // it listens for his name
    std::atomic<int64_t> gave{0}, began{0};                                     // when somebody took a piece out of it for the last time, and when it last threw away what was left in it and began anew
    static inline std::atomic<int> vad_needs{1};                                // so many loud pieces in a row are a voice. The real one wants four
    int loud = 0;
    bool vad = false;                                                           // it has a detector of its own
    static inline thread_local bool voice = false;                              // was the piece that this task has taken out last a voice?
    std::atomic<int> row{0};                                                    // so many pieces in a row it has looked at. His name is 0.6 seconds long, and nobody knows it by its last sound
    static constexpr int NAME = 19;
    std::atomic<float> sure{0};                                                 // 0: as sure as Espressif wants it
    Mutex door;
    Condition bell;
    std::vector<int16_t> have;
    size_t channels = 1;
    int16_t piece[512];
    afe_fetch_result_t result;
    End* end = nullptr;                                                         // of the task that takes the pieces out
    bool works() const { return esp_timer_get_time() - gave < 200000; }         // or he is deaf
};
struct esp_afe_sr_iface_t {
    esp_afe_sr_data_t* create_from_config(afe_config_t* c) const { auto* d = new esp_afe_sr_data_t; d->channels = c->channels, d->vad = c->vad_init, d->have.reserve(51 * 512), next_end = &d->end; return esp_afe_sr_data_t::here = d; }
    void destroy(esp_afe_sr_data_t* d) const                                    // that task has to be gone before
    {
        while (d->end && tasks_of(d->end->who)) {
            d->end->now = true;
            { std::lock_guard<Mutex> l(d->door); d->bell.notify_all(); }
            if (EventGroup* g = d->end->waits) { std::lock_guard<Mutex> l(g->door); g->bell.notify_all(); }
            sleep_us(1000);
        }
        delete d;
    }
    void print_pipeline(esp_afe_sr_data_t*) const {}
    int get_feed_chunksize(esp_afe_sr_data_t*) const { return 512; }
    int get_fetch_chunksize(esp_afe_sr_data_t*) const { return 512; }
    void enable_wakenet(esp_afe_sr_data_t* d) const { if (!d->name.exchange(true)) d->row = 0; }
    void disable_wakenet(esp_afe_sr_data_t* d) const { d->name = false; }
    int set_wakenet_threshold(esp_afe_sr_data_t* d, int which, float sure) const { d->sure = which == 1 ? sure : 9; return 1; }
    int reset_wakenet_threshold(esp_afe_sr_data_t* d, int which) const { d->sure = which == 1 ? 0 : 9; return 1; }
    void enable_aec(esp_afe_sr_data_t*) const {}                                // its own filter, the one for telephone calls. Boop does not use it
    void disable_aec(esp_afe_sr_data_t*) const {}
    void reset_buffer(esp_afe_sr_data_t* d) const { std::lock_guard<Mutex> l(d->door); d->have.clear(), d->row = 0, d->began = esp_timer_get_time(); }
    void feed(esp_afe_sr_data_t* d, const int16_t* in) const
    {
        std::lock_guard<Mutex> l(d->door);
        for (size_t i = 0; i < 512; i++) d->have.push_back(in[i * d->channels]);
        if (d->have.size() > 50 * 512) d->have.erase(d->have.begin(), d->have.begin() + 512);
        d->bell.notify_all();
    }
    afe_fetch_result_t* fetch_with_delay(esp_afe_sr_data_t* d, TickType_t) const
    {
        std::unique_lock<Mutex> l(d->door);
        d->bell.wait(l, [&] { return d->have.size() >= 512 || (my_end && my_end->now); });
        if (my_end && my_end->now) throw TheEnd();
        std::copy_n(d->have.begin(), 512, d->piece), d->have.erase(d->have.begin(), d->have.begin() + 512);
        const int64_t t = esp_timer_get_time();
        d->loud = d->piece[511] > 1000 ? d->loud + 1 : 0;
        if (d->piece[511] > OWN * boop_robot::OwnVoice::LOUDER / 1024) d->row = 0;      // he hears himself, and that drowns everybody else
        const bool named = d->name && ++d->row >= d->NAME && person.name && t - person.name.exchange(0) < 100000;
        if (named && person.heard) person.heard();
        d->voice = d->loud >= d->vad_needs;
        d->gave = t, d->result = {d->piece, 1024, named ? WAKENET_DETECTED : WAKENET_NO_DETECT, 1, d->vad && d->voice ? VAD_SPEECH : VAD_SILENCE, 0};
        return &d->result;
    }
};
inline const esp_afe_sr_iface_t* esp_afe_handle_from_config(afe_config_t*) { static const esp_afe_sr_iface_t library; return &library; }
using vad_handle_t = int*;                                                      // the detector alone. The sounds in here are only numbers, and what they mean only the front end knows
inline vad_handle_t vad_create_with_param(int, int rate, int piece_ms, int, int) { static int it; return rate == 16000 && piece_ms == 30 ? &it : nullptr; }
inline std::atomic<int> vad_asked{0};                                           // so many times, 30 ms each
inline vad_state_t vad_process_with_trigger(vad_handle_t, int16_t* in)
{
    return vad_asked++, esp_afe_sr_data_t::voice && std::any_of(in, in + 480, [](int16_t x) { return x != 0; }) ? VAD_SPEECH : VAD_SILENCE;
}
inline std::atomic<int> vad_forgot{0};
inline void vad_reset_trigger(vad_handle_t) { vad_forgot++; }
using ns_handle_t = void*;                                                      // the noise filter: here it changes nothing, but it counts. Or it takes everything away
inline std::atomic<bool> ns_takes_all{false};
inline std::atomic<int> ns_asked{0};                                            // so many times, 10 ms each
inline ns_handle_t ns_pro_create(int ms, int, int rate) { static int it; return ms == 10 && rate == 16000 ? &it : nullptr; }
inline void ns_process(ns_handle_t, int16_t* in, int16_t* out) { ns_asked++, std::transform(in, in + 160, out, [](int16_t x) { return ns_takes_all ? int16_t(0) : x; }); }
class CustomWakeWord {                                                          // other words than his name. Nobody uses that
public:
    bool Initialize(AudioCodec*, srmodel_list_t*) { return true; }
    void FeedMono(const int16_t*, size_t) {}
    void OnWakeWordDetected(std::function<void(const std::string&)>) {}
    void Start() {}
    void Stop() {}
    void EncodeWakeWordData() {}
    bool GetWakeWordOpus(std::vector<uint8_t>&) { return false; }
};
constexpr int GENTLE = 77;                                                      // so the sound looks behind its mark when somebody has looked after the loudspeaker
struct Ear {                                                                    // what the tests want to know about it, and what they say into it
    bool hears_names() const { const auto* e = esp_afe_sr_data_t::here.load(); return e && e->name && e->works() && e->row >= e->NAME - 1; }
    bool hears_its_name() { return hears_names() && (person.name = esp_timer_get_time(), true); }
};
inline Ear ear;
inline bool vad_twice() { auto* const d = esp_afe_sr_data_t::here.load(); return d && d->vad; }                           // the front end looks for voices, too
inline float how_sure() { auto* const d = esp_afe_sr_data_t::here.load(); return d ? d->sure.load() : -1; }                // he has to be of his name. 0: as Espressif wants it
class OggDemuxer {                                                              // a sound of its own: "n" pieces
public:
    void OnPacket(std::function<void(const uint8_t*, int, int, size_t)> f) { f_ = std::move(f); }
    void Reset() {}
    void Process(const uint8_t*, size_t n) { for (size_t i = 0; i < n; i++) { const uint8_t p[3] = {LOUD, 0x70, uint8_t(i)}; f_(p, 24000, 60, 3); } }

private:
    std::function<void(const uint8_t*, int, int, size_t)> f_;
};
struct AudioDebugger { void Feed(const std::vector<int16_t>&) {} };

namespace boop_robot {
struct Answer;
void voice(const int16_t* pcm, int n, int rate);
void gentle(int16_t* pcm, int n, int volume);
void room(const int16_t* pcm, int n, int channels);
void answered(const Answer& a);
void finished(bool yes);
void called(bool they_go_on, int ms);
void ding();
bool breathless();
}  // namespace boop_robot
