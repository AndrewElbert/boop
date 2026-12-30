// talk.cpp - he speaks, on a simulated chip
//
// Does anything on it have to wait for ever meanwhile?
// On 2026-12-29 all tests were good, and on the real robot the watchdog bit in the middle of his second sentence. None of the tests had let him say a word.
// Real in here: M5Stack's sound service and its two halves of the ears with our changes, Opus, the scheduler with its two cores and all priorities, the
// guard (breath.cc) and the watchdog. Pretended: the sound chip, the cloud, whatever else is busy on Boop, and Espressif's part: the filter for his own voice and
// the front end behind it. Of those only counts how long they work, because the simulated chip knows no slow memory and would be much too quick: a step for
// 32 ms of sound takes as long as it is told.
// And nobody paints: both halves of the simulated chip share one clock, so whoever works on the one makes the other slower.
//
// At the end the guard is sent away, and the watchdog has to bite, or this test would not have seen what happened on that day. talk.py waits for that.
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstring>

#include "audio_service.h"
#include "door.h"
#include "esp_afe_config.h"
#include "esp_afe_sr_models.h"
#include "esp_heap_caps.h"
#include "esp_ns.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/idf_additions.h"
#include "freertos/semphr.h"
#include "hal/boop/boop_robot.h"
#include "hal/boop/breath.h"
#include "hal/boop/own_voice.h"
#include "settings.h"
#include "soc/timer_group_reg.h"
#include "wake_words/custom_wake_word.h"

namespace {
constexpr int MS = 1000;
int64_t now() { return esp_timer_get_time(); }
void work(int us)                                                               // so much of this task's own time. The simulated clock counts instructions, 4 ns for each (talk.py), so this counts them, too
{
    int turns = us * 125;
    asm volatile("1: addi %0, %0, -1\n bnez %0, 1b" : "+r"(turns));
}

int wrong = 0;
__attribute__((format(printf, 2, 3))) void check(bool ok, const char* text, ...)
{
    va_list all;
    va_start(all, text), printf(ok ? "ok    " : "WRONG "), vprintf(text, all), printf("\n"), va_end(all);
    if (!ok) wrong++;
}

// ---------------------------------------------------------------- the sound chip: every 10 ms it takes a piece and gives one. Six of them wait in each direction, as on Boop
struct Mouth { int pieces = 0, holes = 0, longest = 0, dry = 0; };              // of 10 ms each. dry: so many without a sound since the last one

class SoundChip : public AudioCodec {
public:
    static constexpr int PIECE = 240, WAIT = 6;
    Mouth mouth;
    int lost = 0;                                                               // nobody fetched them from the microphone in time

    SoundChip()
    {
        duplex_ = input_reference_ = true, input_channels_ = 2, input_sample_rate_ = output_sample_rate_ = 24000;
        room_ = xSemaphoreCreateCounting(WAIT, WAIT), fed_ = xSemaphoreCreateCounting(WAIT, 0);
        const esp_timer_create_args_t clock = {.callback = [](void* me) { static_cast<SoundChip*>(me)->tick(); }, .arg = this, .dispatch_method = ESP_TIMER_TASK, .name = "sound", .skip_unhandled_events = false};
        esp_timer_handle_t t;
        ESP_ERROR_CHECK(esp_timer_create(&clock, &t));
        ESP_ERROR_CHECK(esp_timer_start_periodic(t, 10 * MS));
    }

protected:
    int Read(int16_t* to, int n) override                                       // always 10 ms, two channels
    {
        assert(n == 2 * PIECE);
        xSemaphoreTake(fed_, portMAX_DELAY);
        memcpy(to, in_[read_ % WAIT], sizeof in_[0]), read_++;
        return n;
    }
    int Write(const int16_t* from, int n) override
    {
        for (int i = 0; i + PIECE <= n; i += PIECE) xSemaphoreTake(room_, portMAX_DELAY), memcpy(out_[put_ % WAIT], from + i, sizeof out_[0]), put_++;
        return n;
    }

private:
public:
    bool silent() const { return put_ == got_; }

private:
    void tick()
    {
        static const int16_t silence[PIECE] = {};
        const int16_t* sound = silence;
        if (put_ != got_) {
            sound = out_[got_ % WAIT];
            if (mouth.pieces && mouth.dry) mouth.holes++, mouth.longest = std::max(mouth.longest, mouth.dry);
            mouth.pieces++, mouth.dry = 0;
        } else {
            mouth.dry++;
        }
        int16_t* to = in_[heard_ % WAIT];                                       // the room: his voice comes back quieter and from two walls. The second channel has it as it was
        for (int i = 0; i < PIECE; i++) {
            far_[at_ % FAR] = sound[i];
            to[2 * i] = int16_t((far_[(at_ - 200) % FAR] * 26 + far_[(at_ - 330) % FAR] * 10) >> 6), to[2 * i + 1] = sound[i], at_++;
        }
        heard_++;
        if (sound != silence) got_++, xSemaphoreGive(room_);
        if (!xSemaphoreGive(fed_)) read_++, lost++;                   // six wait already: the oldest one is gone
    }
    static constexpr unsigned FAR = 1024;
    int16_t out_[WAIT][PIECE] = {}, in_[WAIT][2 * PIECE] = {}, far_[FAR] = {};
    std::atomic<unsigned> put_{0}, got_{0}, read_{0};
    unsigned heard_ = 0, at_ = FAR;
    SemaphoreHandle_t room_, fed_;
};
SoundChip* chip;

// ---------------------------------------------------------------- Espressif's front end
constexpr int STEP = boop_robot::OwnVoice::PIECE;                               // it takes 32 ms at a time
std::atomic<int> filter{12 * MS};                                               // so long a step of the filter for his own voice works. On the real chip 8.6 ms, and 25 with the one that M5Stack chose
std::atomic<int> filtered{-1000}, told{0};                                      // when it did that for the last time, ms. And what the log gets to know: so many ms he has spoken
bool filters() { return now() / MS - filtered < 60; }
SemaphoreHandle_t steps;
int16_t nothing[STEP];
esp_afe_sr_data_t* const EARS = reinterpret_cast<esp_afe_sr_data_t*>(&nothing);

int feed(esp_afe_sr_data_t*, const int16_t*) { work(1500), xSemaphoreGive(steps); return STEP; }
afe_fetch_result_t* fetch(esp_afe_sr_data_t*, TickType_t most)
{
    static afe_fetch_result_t r;
    r.ret_value = ESP_FAIL;
    if (!xSemaphoreTake(steps, most)) return &r;
    work(7 * MS);                                                               // the listener for his name. On Boop he needs 6 of every 32 ms (2026-12-30)
    r.ret_value = ESP_OK, r.data = nothing, r.data_size = sizeof nothing, r.vad_state = VAD_SILENCE, r.wakeup_state = WAKENET_NO_DETECT;
    return &r;
}
int same(esp_afe_sr_data_t*) { return 0; }
int step(esp_afe_sr_data_t*) { return STEP; }

// ---------------------------------------------------------------- everybody else on Boop
std::atomic<int> patience{0};                                                   // the longest time that the least important task of the first half had to wait, in microseconds
void patient(void*)
{
    for (int64_t last = now();; vTaskDelay(1)) { const int64_t t = now(); patience = std::max(int(patience), int(t - last)), last = t; }
}
void wifi(void*) { for (;; vTaskDelay(1)) work(1500); }                         // 15 % of the first half, before everybody else

// ---------------------------------------------------------------- the cloud, and what he says
std::vector<std::vector<uint8_t>> speech;                                       // two seconds of something like a voice

void record(void* done)
{
    esp_opus_enc_config_t c = AS_OPUS_ENC_CONFIG();
    c.sample_rate = 24000, c.enable_dtx = false;
    void* encoder = nullptr;
    int in_size = 0, out_size = 0;
    ESP_ERROR_CHECK(esp_opus_enc_open(&c, sizeof c, &encoder));
    esp_opus_enc_get_frame_size(encoder, &in_size, &out_size);
    std::vector<int16_t> pcm(size_t(in_size) / 2);
    std::vector<uint8_t> packet(static_cast<size_t>(out_size));
    unsigned dice = 1, at = 0;
    for (int i = 0; i < 33; i++) {
        for (int16_t& v : pcm) {
            dice = dice * 1664525u + 1013904223u;
            const float t = float(at++) / 24000, loud = 0.55f + 0.45f * sinf(t * 24);                      // four syllables in a second
            v = int16_t(loud * (5000 * sinf(t * 880) + 2500 * sinf(t * 2700) + float(int(dice >> 21)) - 1024));
        }
        esp_audio_enc_in_frame_t in = {.buffer = reinterpret_cast<uint8_t*>(pcm.data()), .len = uint32_t(in_size)};
        esp_audio_enc_out_frame_t out = {.buffer = packet.data(), .len = uint32_t(out_size), .encoded_bytes = 0, .pts = 0};
        ESP_ERROR_CHECK(esp_opus_enc_process(encoder, &in, &out));
        speech.emplace_back(packet.begin(), packet.begin() + out.encoded_bytes);
    }
    esp_opus_enc_close(encoder);
    xSemaphoreGive(static_cast<SemaphoreHandle_t>(done));
    vTaskDelete(nullptr);
}

AudioService* service;
bool guarded = true;
struct Talk { int waited, idle, pieces; bool filtered, at_the_end; Mouth mouth; boop_robot::Breath::Minute breath; };       // idle: so many percent of the first half nobody needed

Talk says(int seconds)
{
    Talk t{};
    boop_robot::tightest();
    chip->mouth = {}, patience = 0;
    const int64_t begin = now();
    const uint32_t idle = ulTaskGetIdleRunTimeCounterForCore(0);
    service->BeginAnswer(), service->BeginSentence();
    t.pieces = seconds * 1000 / 60;
    for (int i = 0; i < t.pieces; i++) {                                        // the cloud is five pieces ahead of him
        while (now() < begin + int64_t(std::max(0, i - 5)) * 60 * MS) vTaskDelay(1);
        auto p = std::make_unique<AudioStreamPacket>();
        p->sample_rate = 24000, p->frame_duration = 60, p->answer = true, p->payload = speech[size_t(i) % speech.size()];
        service->PushPacketToDecodeQueue(std::move(p), true);
        t.filtered = t.filtered || filters(), t.at_the_end = filters();
    }
    service->EndAnswer();
    while (!service->IsPlaybackIdle() || !chip->silent()) vTaskDelay(1);
    t.waited = patience / MS, t.idle = int(int64_t(uint32_t(ulTaskGetIdleRunTimeCounterForCore(0) - idle)) * 100 / (now() - begin)), t.mouth = chip->mouth, t.breath = boop_robot::tightest();
    return t;
}
bool whole(const Talk& t) { return t.mouth.pieces >= t.pieces * 6 && t.mouth.pieces < t.pieces * 6 + 20 && !t.mouth.holes; }

void wake_watchdog()                                                            // see boot/main/main.c: the simulated one only takes its settings over when this bit is written, and the real one has no such bit
{
    REG_WRITE(TIMG_WDTWPROTECT_REG(0), 0x50d83aa1);
    REG_SET_BIT(TIMG_WDTCONFIG0_REG(0), BIT(22));
    REG_WRITE(TIMG_WDTFEED_REG(0), 1);
    REG_WRITE(TIMG_WDTWPROTECT_REG(0), 0);
}

void play(void*)
{
    const SemaphoreHandle_t done = xSemaphoreCreateBinary();
    xTaskCreatePinnedToCoreWithCaps(record, "record", 40 * 1024, done, 2, nullptr, 1, MALLOC_CAP_SPIRAM);
    xSemaphoreTake(done, portMAX_DELAY);

    const esp_task_wdt_config_t strict = {.timeout_ms = 5000, .idle_core_mask = 3, .trigger_panic = true};           // as in safe_start.c, only twice as quick
    ESP_ERROR_CHECK(esp_task_wdt_reconfigure(&strict));
    wake_watchdog();
    static char name[] = "wn9l_boop", info[] = "Hi,Stack Chan";
    static char *names[] = {name}, *infos[] = {info};
    static srmodel_list_t models = {};
    models.model_name = names, models.model_info = infos, models.num = 1;
    steps = xSemaphoreCreateCounting(16, 0);
    chip = new SoundChip, Board::GetInstance().codec = chip, chip->Start();
    service = new AudioService;
    service->SetModelsList(&models), service->Initialize(chip), service->Start();
    service->EnableWakeWordDetection(true);
    xTaskCreatePinnedToCore(patient, "sounds", 3072, nullptr, 2, nullptr, 0);
    xTaskCreatePinnedToCore(wifi, "wifi", 3072, nullptr, 23, nullptr, 0);
    boop_robot::tightest();                                                     // it finds the tasks
    vTaskDelay(pdMS_TO_TICKS(1000));
    check(!filters(), "while he is silent, nobody looks for an echo");

    Talk t = says(4);
    check(whole(t), "he speaks for 4 seconds, and all of it comes out: %d pieces of 10 ms, %d holes, the longest %d ms", t.mouth.pieces, t.mouth.holes, t.mouth.longest * 10);
    check(t.filtered && t.at_the_end && !t.breath.out && t.waited < 200, "  meanwhile his voice is taken out of what he hears, and the first half of the chip gets its work done: %d %% are left over, nobody waits longer than %d ms", t.idle, t.waited);
    vTaskDelay(pdMS_TO_TICKS(900));
    check(!filters(), "  a second later nobody looks for an echo any more");
    check(told > 4000 && told < 5200, "  and the log gets to know how loud he was in his own ear, for %d ms", int(told));

    filter = 38 * MS;                                                           // more than the 32 ms for which it is
    t = says(6);
    check(t.waited < 1500, "now that takes longer than the sound lasts. The others on that half of the chip wait for %d ms, and then they get their turn", t.waited);
    check(t.filtered && !t.at_the_end && t.breath.out > 0, "  because the guard has noticed it: his own voice stays in for a while (%d time)", t.breath.out);
    check(whole(t), "  and nobody hears any of that: %d pieces of 10 ms, %d holes, the longest %d ms", t.mouth.pieces, t.mouth.holes, t.mouth.longest * 10);
    check(t.breath.tight[0] < 2 && t.breath.tight[1] > 70 && t.breath.tight[3] > 5, "  the Mac gets to know who had that half of the chip: the microphone %d %%, the Wi-Fi %d %%, nobody %d %%", t.breath.tight[1], t.breath.tight[3], t.breath.tight[0]);
    if (wrong) leave(1);

    printf("NOW   the same without the guard\n"), fflush(stdout);
    guarded = false;
    t = says(9);
    check(false, "the watchdog did not bite, so this test does not see what it is for: the others waited for %d ms at the most, %d %% were left over", t.waited, t.idle);
    leave(1);
}
}  // namespace

// ---------------------------------------------------------------- what the sound service calls
extern "C" bool __real__ZN10boop_robot10breathlessEv();
extern "C" bool __wrap__ZN10boop_robot10breathlessEv() { return guarded && __real__ZN10boop_robot10breathlessEv(); }
namespace boop_robot {
void voice(const int16_t*, int, int) {}
void gentle(int16_t*, int, int) {}
void room(const int16_t*, int, int) {}
void answered(const Answer&) {}
void finished(bool) {}
void chosen(const char*, int) {}
void called(bool, int) {}
void ding() {}
OwnVoice* own_voice()
{
    static int16_t memory[3 * STEP];
    static OwnVoice own(memory);
    own.filter([](void*, int16_t* heard, int16_t*, int16_t* left) { filtered = int(now() / MS), work(filter), memcpy(left, heard, STEP * sizeof *left); }, nullptr);
    return &own;
}
void tell(const OwnVoice::Told& t) { told = t.pieces * 32; }
}  // namespace boop_robot

Settings::Settings(const std::string&, bool) {}
Settings::~Settings() {}
int32_t Settings::GetInt(const std::string&, int32_t usual) { return usual; }
void Settings::SetInt(const std::string&, int32_t) {}
AudioDebugger::~AudioDebugger() {}

extern "C" {
afe_config_t* afe_config_init(const char*, srmodel_list_t*, afe_type_t, afe_mode_t) { return static_cast<afe_config_t*>(calloc(1, sizeof(afe_config_t))); }
void afe_config_free(afe_config_t* c) { free(c); }
vad_handle_t vad_create_with_param(vad_mode_t, int, int, int, int) { static vad_handle_with_trigger_t it; return &it; }                   // the detector of voices. In here nobody speaks but he
vad_state_t vad_process_with_trigger(vad_handle_t, int16_t*) { return work(100), VAD_SILENCE; }
void vad_reset_trigger(vad_handle_t) {}
ns_handle_t ns_pro_create(int, int, int) { static int it; return &it; }                                                                  // the noise filter
void ns_process(ns_handle_t, int16_t* in, int16_t* out) { work(1200), memcpy(out, in, 320); }
const esp_afe_sr_iface_t* esp_afe_handle_from_config(const afe_config_t*)
{
    static esp_afe_sr_iface_t f = {};
    f.create_from_config = [](afe_config_t*) { return EARS; };
    f.feed = feed, f.fetch_with_delay = fetch, f.reset_buffer = same, f.get_feed_chunksize = f.get_fetch_chunksize = step;
    f.enable_wakenet = f.disable_wakenet = f.enable_aec = f.disable_aec = same;
    f.set_wakenet_threshold = [](esp_afe_sr_data_t*, int, float) { return 1; }, f.reset_wakenet_threshold = [](esp_afe_sr_data_t*, int) { return 1; };
    f.print_pipeline = f.destroy = [](esp_afe_sr_data_t*) {};
    return &f;
}
char* esp_srmodel_filter(srmodel_list_t* all, const char* word, const char*) { return strstr(all->model_name[0], word) ? all->model_name[0] : nullptr; }
char* esp_srmodel_get_wake_words(srmodel_list_t* all, char*) { return strdup(all->model_info[0]); }
srmodel_list_t* esp_srmodel_init(const char*) { return nullptr; }
void esp_srmodel_deinit(srmodel_list_t*) {}
}

CustomWakeWord::CustomWakeWord() {}                                             // for names that somebody types in. Boop has none
CustomWakeWord::~CustomWakeWord() {}
bool CustomWakeWord::Initialize(AudioCodec*, srmodel_list_t*) { return false; }
void CustomWakeWord::Feed(const std::vector<int16_t>&) {}
void CustomWakeWord::FeedMono(const int16_t*, size_t) {}
void CustomWakeWord::OnWakeWordDetected(std::function<void(const std::string&)>) {}
void CustomWakeWord::Start() {}
void CustomWakeWord::Stop() {}
size_t CustomWakeWord::GetFeedSize() { return 0; }
void CustomWakeWord::EncodeWakeWordData() {}
bool CustomWakeWord::GetWakeWordOpus(std::vector<uint8_t>&) { return false; }

extern "C" void app_main() { xTaskCreatePinnedToCore(play, "play", 8 * 1024, nullptr, 5, nullptr, 1); }
