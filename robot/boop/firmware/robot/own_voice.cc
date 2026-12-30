// own_voice.cc - Espressif's filter for that
//
// While he speaks, one step of it has to be done every 32 ms. It asks for 110 kB, and nearly all of that lies in the slow memory, to which the screens want the same road. The filter before
// this one waited there for so long that on 2026-12-29 the watchdog started him anew in the middle of a sentence. So the pieces for which it waits the longest lie in the fast memory.
// Both played on the Mac with the real library and his slow memory, alone, and with others who also use the cache (simulator/slow):
//      inside                          one step                    percent of the microphone's half of the chip
//      nothing                         11.3 ms    12.6 ms          35      39
//      the table and two pieces, 33 kB  7.6 ms     8.6 ms          24      27
// The library calls these functions, and the linker sends the calls here first (components/boop/CMakeLists.txt). It knows the pieces by the order in which the library asks and by their size,
// as in esp-sr 2.4.7. When another version asks for others, they lie outside, the log says so, and nothing else happens.
#include "own_voice.h"

#include "esp_aec.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

extern "C" void* __real_heap_caps_aligned_calloc(size_t align, size_t count, size_t size, uint32_t caps);
extern "C" void* __real_dl_fft_table_acquire(int kind, int points, uint32_t caps, int* extra);

namespace {
constexpr size_t LEAVE = 32 * 1024;                                             // so much stays free for the Wi-Fi and everybody else. What has no room beside that lies outside
constexpr uint32_t INSIDE = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
constexpr int TABLE = 1, POINTS = 2048;                                         // DL_FFT_TBL_F32_FFT4R: sines for the way from sound to frequencies and back, 8 bytes for each point
constexpr int ASKS = 4;
constexpr size_t PIECES[ASKS] = {8192, 0, 0, 8192};                             // in the order in which it asks. 0: outside is good enough for this one
constexpr int ALL = 3;
TaskHandle_t maker = nullptr;                                                   // whoever makes the filter just now
int asked = 0, quick = 0;                                                       // so many of ALL lie inside

bool fits(size_t bytes) { return maker == xTaskGetCurrentTaskHandle() && heap_caps_get_free_size(MALLOC_CAP_DMA) >= bytes + LEAVE; }
}  // namespace

extern "C" void* __wrap_heap_caps_aligned_calloc(size_t align, size_t count, size_t size, uint32_t caps)                // the whole program asks here, and gets what it always got
{
    if (maker && maker == xTaskGetCurrentTaskHandle()) {
        const int i = asked++;
        const size_t bytes = count * size;
        if (i < ASKS && PIECES[i] && PIECES[i] == bytes && fits(bytes + align))
            if (void* const p = __real_heap_caps_aligned_calloc(align, count, size, INSIDE)) return quick++, p;
    }
    return __real_heap_caps_aligned_calloc(align, count, size, caps);
}

extern "C" void* __wrap_dl_fft_table_acquire(int kind, int points, uint32_t caps, int* extra)
{
    if (kind == TABLE && points == POINTS && fits(size_t(points) * 8))
        if (void* const p = __real_dl_fft_table_acquire(kind, points, INSIDE, extra)) return quick++, p;
    return __real_dl_fft_table_acquire(kind, points, caps, extra);
}

namespace boop_robot {
namespace {
OwnVoice* make()
{
    auto* const memory = static_cast<int16_t*>(heap_caps_aligned_alloc(16, 3 * OwnVoice::PIECE * sizeof(int16_t), MALLOC_CAP_SPIRAM));
    if (!memory) return nullptr;
    auto* const own = new OwnVoice(memory);
    aec_config_t how = {};
    how.mic_num = how.ref_num = how.out_num = 1, how.sample_rate = 16000, how.caps = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT, how.mode = AEC_MODE_SR_HIGH_PERF;
    how.filter_length = 4;                                                      // an echo of 96 ms. With 2 he hears 1 call of 9 instead of 8, with 8 a step takes twice as long, and with 3 or 6 the filter does nothing
    asked = quick = 0, maker = xTaskGetCurrentTaskHandle();
    aec_handle_t* const filter = aec_create_from_config(&how);
    maker = nullptr;
    if (filter && aec_get_chunksize(filter) == OwnVoice::PIECE) own->filter([](void* it, int16_t* heard, int16_t* said, int16_t* left) { aec_process(static_cast<aec_handle_t*>(it), heard, said, left); }, filter);
    else ESP_LOGE("boop", "there is no filter for his own voice, so he does not hear his name while he speaks");
    if (quick < ALL) ESP_LOGW("boop", "only %d of the filter's %d busiest pieces lie in the fast memory, so it is slow", quick, ALL);
    return own;
}
}  // namespace

OwnVoice* own_voice()
{
    static OwnVoice* const it = make();
    return it;
}

void tell(const OwnVoice::Told& t)
{
    const auto cut = [&](const OwnVoice::Loud& l) { return int(int64_t(l.cut) * 1000 / (t.pieces * OwnVoice::PIECE)); };
    ESP_LOGI("boop", "his own voice for %d ms: in his ear %d dB, at most %d, cut off %d of 1000; to the loudspeaker %d dB, at most %d, cut off %d of 1000; after the filter %d dB, at most %d", t.pieces * 32,
             t.heard.db(t.pieces), t.heard.top_db(), cut(t.heard), t.said.db(t.pieces), t.said.top_db(), cut(t.said), t.left.db(t.pieces), t.left.top_db());
}

}  // namespace boop_robot
