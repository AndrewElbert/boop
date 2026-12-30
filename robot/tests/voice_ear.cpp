// voice_ear.cpp - does he hear others while he speaks himself? That is own_voice.h and own_voice.cc as they are, with a pretend memory, and in the place of Espressif's filter one that knows
// the echo by heart. And is he louder at 80 percent than at 79? That is volume.h and volume.cc. And the loudest moments of his voice: cone.h. The filter asks for the same pieces of memory in the same order as the real one (esp-sr 2.4.7, written down on 2026-12-29 while that ran on the simulated chip).
// test_voice.py puts empty files in the place of Espressif's headers: what they would bring stands here.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <set>
#include <string>
#include <vector>

// ---------------------------------------------------------------- the chip
using TaskHandle_t = int*;
int me, somebody;
TaskHandle_t running = &me;
TaskHandle_t xTaskGetCurrentTaskHandle() { return running; }
enum : uint32_t { MALLOC_CAP_INTERNAL = 1, MALLOC_CAP_8BIT = 2, MALLOC_CAP_DMA = 4, MALLOC_CAP_SPIRAM = 8 };
size_t room = 0;                                                                // so much is free inside
std::map<void*, size_t> in, everything;                                         // what lies there, and all there is
size_t heap_caps_get_free_size(uint32_t) { return room; }
void* get(size_t align, size_t bytes, uint32_t caps)
{
    if (caps & MALLOC_CAP_INTERNAL && bytes > room) return nullptr;
    void* const p = std::aligned_alloc(align, (bytes + align - 1) / align * align);
    everything[p] = bytes;
    if (caps & MALLOC_CAP_INTERNAL) in[p] = bytes, room -= bytes;
    return p;
}
void* heap_caps_aligned_alloc(size_t align, size_t bytes, uint32_t caps) { return get(align, bytes, caps); }
void all_away() { for (const auto& [p, size] : everything) std::free(p); for (const auto& [p, size] : in) room += size; everything.clear(), in.clear(); }
std::string said;
#define SAY(tag, ...) do { char line_[400]; snprintf(line_, sizeof line_, __VA_ARGS__); said += std::string(tag) + ": " + line_ + "\n"; } while (0)
#define ESP_LOGI SAY
#define ESP_LOGW SAY
#define ESP_LOGE SAY

// ---------------------------------------------------------------- the library
extern "C" {
void* __wrap_heap_caps_aligned_calloc(size_t, size_t, size_t, uint32_t);
void* __wrap_dl_fft_table_acquire(int, int, uint32_t, int*);
void* __real_heap_caps_aligned_calloc(size_t align, size_t count, size_t size, uint32_t caps) { void* const p = get(align, count * size, caps); if (p) memset(p, 0, count * size); return p; }
void* __real_dl_fft_table_acquire(int kind, int points, uint32_t caps, int*) { return get(16, size_t(points) * (kind == 1 ? 8 : 4), caps); }
}
enum aec_mode_t { AEC_MODE_SR_LOW_COST = 0, AEC_MODE_SR_HIGH_PERF = 1 };
struct aec_config_t { int mic_num, ref_num, out_num, filter_length, sample_rate; uint32_t caps; aec_mode_t mode; int nlp_level; };
struct aec_handle_t { int frame_size; } handle{512};

struct Ask { char how; int size; };                                             // c: a piece, t: a table with so many points, i: a piece that the library itself wants inside
const std::vector<Ask> ESPRESSIF = {{'c', 8192}, {'c', 4100}, {'c', 8192}, {'c', 8192}, {'c', 2048}, {'c', 4096}, {'c', 4096}, {'c', 2048}, {'c', 8192}, {'c', 4096}, {'c', 4096}, {'c', 4096}, {'c', 4096},
                                    {'c', 4100}, {'c', 4096}, {'c', 4096}, {'i', 8200}, {'r', 2048}, {'t', 2048}, {'c', 1024}, {'c', 1024}, {'c', 1024}, {'c', 1024}};
const std::set<int> BUSY = {0, 3, 16, 18};                                      // the two pieces and the table for which it waited the longest, and what it wants inside itself
std::vector<Ask> asks = ESPRESSIF;
bool crowd = false, none = false;                                               // somebody else asks in the middle of it; there is no filter at all
std::vector<void*> pieces, others;
aec_config_t wanted;

void* ask(const Ask& a)
{
    const uint32_t slow = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    return a.how == 'c' || a.how == 'i' ? __wrap_heap_caps_aligned_calloc(16, size_t(a.size) / 2, 2, a.how == 'i' ? MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT : slow) : __wrap_dl_fft_table_acquire(a.how == 't' ? 1 : 2, a.size, slow, nullptr);
}
aec_handle_t* aec_create_from_config(aec_config_t* how)
{
    wanted = *how, pieces.clear(), others.clear();
    for (const Ask& a : asks) {
        if (crowd) running = &somebody, others.push_back(ask(a)), running = &me;
        pieces.push_back(ask(a));
    }
    return none ? nullptr : &handle;
}
int aec_get_chunksize(const aec_handle_t* h) { return h->frame_size; }
int steps = 0;
void aec_process(const aec_handle_t*, int16_t* heard, int16_t* own, int16_t* left) { steps++; for (int i = 0; i < 512; i++) left[i] = int16_t(heard[i] - own[i] / 2); }      // half of his voice comes back, at once

// ---------------------------------------------------------------- the driver of the loudspeaker
struct esp_codec_dev_vol_range_t { struct { int vol; float db_value; } min_vol, max_vol; };
extern "C" {
int __wrap_esp_codec_dev_vol_calc_reg(const esp_codec_dev_vol_range_t*, float);
int __real_esp_codec_dev_vol_calc_reg(const esp_codec_dev_vol_range_t* r, float db)                                // word for word Espressif's, without the two ends
{
    const float ratio = float(r->max_vol.vol - r->min_vol.vol) / (r->max_vol.db_value - r->min_vol.db_value);
    return db >= r->max_vol.db_value ? r->max_vol.vol : db <= r->min_vol.db_value ? r->min_vol.vol : int((db - r->min_vol.db_value) * ratio + float(r->min_vol.vol));
}
}

#include "own_voice.cc"
#include "volume.cc"
#include "cone.h"
using boop_robot::OwnVoice;

// ----------------------------------------------------------------
int bad = 0;
void check(const char* name, bool ok) { bad += !ok, printf("%s%s\n", ok ? "ok    " : "WRONG ", name); }

std::set<int> make(size_t free)                                                 // a filter. Which of its pieces lie inside?
{
    room = free, said.clear();
    boop_robot::make();                                                         // the few bytes of the object itself stay: on the chip there is only one
    std::set<int> inside;
    for (size_t i = 0; i < pieces.size(); i++) if (in.count(pieces[i])) inside.insert(int(i));
    return inside;
}

void sound()
{
    constexpr int N = OwnVoice::PIECE;
    alignas(16) int16_t memory[3 * N];
    OwnVoice ear(memory);
    ear.filter([](void*, int16_t* a, int16_t* b, int16_t* c) { aec_process(nullptr, a, b, c); }, nullptr);
    const auto voice = [](int i) { return int(150 * sin(i * 0.21)); };          // somebody who calls him from a meter away, louder than the lower microphone hears it
    const auto own = [](int i) { return int(24000 * sin(i * 0.05) * sin(i * 0.0007)); };                               // and he himself
    int16_t both[2 * N], silent[8 * N], loud[8 * N];
    const auto piece = [&](int k, bool speaks) { for (int i = 0; i < N; i++) { const int at = k * N + i, he = speaks ? own(at) : 0; both[2 * i] = int16_t(voice(at) + he / 2), both[2 * i + 1] = int16_t(he); } };
    steps = 0;
    for (int k = 0; k < 8; k++) piece(k, false), memcpy(silent + k * N, ear.take(both, false), 2 * N);
    bool same = true;
    for (int i = 0; i < 8 * N; i++) same &= abs(silent[i] - int(lround(voice(i) * pow(10, (OwnVoice::USUAL - OwnVoice::GAIN) / 20)))) <= 1;
    check("in silence everybody gets one channel, as loud as with M5Stack's microphone", same && !steps && !ear.tell().pieces);
    for (int k = 0; k < 8; k++) piece(k, true), memcpy(loud + k * N, ear.take(both, true), 2 * N);
    check("while he speaks the filter takes every piece once, and whoever calls him comes out as loud as in silence", steps == 8 && !memcmp(silent, loud, sizeof loud));
    check("as long as he speaks there is nothing to tell", !ear.tell().pieces);
    piece(0, false), ear.take(both, false);
    const auto t = ear.tell();
    int top = 0; double sum = 0, theirs = 0;
    for (int i = 0; i < 8 * N; i++) top = std::max(top, abs(own(i))), sum += double(own(i)) * own(i), theirs += double(voice(i)) * voice(i);
    const auto db = [](double much) { return int(lround(20 * log10(much / 32768))); };
    check("then the numbers are right: how loud on the average, and at most", t.pieces == 8 && t.said.db(8) == db(sqrt(sum / 8 / N)) && t.said.top_db() == db(top) && abs(t.heard.db(8) - t.said.db(8) + 6) <= 1
          && t.left.db(8) == db(sqrt(theirs / 8 / N)) && !t.said.cut);
    check("and they are told once", !ear.tell().pieces);
    for (int i = 0; i < N; i++) both[2 * i] = i % 4 ? 100 : i % 8 ? 32767 : -32768, both[2 * i + 1] = 0;
    const int16_t* out = ear.take(both, true);
    bool ends = true;
    for (int i = 0; i < N; i++) ends &= out[i] == (i % 4 ? 2661 : i % 8 ? 32767 : -32768);
    ear.take(both, false);
    const auto u = ear.tell();
    said.clear(), boop_robot::tell(u);
    check("what is too loud stays at the end of the numbers, and the log says how much was cut off", ends && u.heard.cut == N / 4 && said.find("his own voice for 32 ms") != said.npos && said.find("cut off 250 of 1000") != said.npos);
    bool knows = true;
    for (const char* t : {"Just say Hi, Stack Chan!", "I am a StackChan.", "stack-chan", "Hi Stack\u00a0Chan", "STACK CHAN", "a s stack Chan", "ststackchan", "Stack Chan"}) knows &= OwnVoice::name_in(t);
    for (const char* t : {"", "Stack", "I can stack a chair", "the stack changes", "chan stack", "Hi, I'm Boop!", "tackchan", "stackcan", "Bonjour \u00e7a va"}) knows &= OwnVoice::name_in(t) == !strcmp(t, "the stack changes");
    check("he knows the words that wake him when they are in his own sentence, however somebody writes them", knows);
    ear.says_name(true);
    for (int k = 0; k < 400; k++) ear.take(both, k % 3 != 0);
    const bool all = ear.says_name();
    ear.says_name(false);
    int more = 0;
    for (; ear.says_name() && more < 1000; more++) ear.take(both, true);
    ear.says_name(false);
    check("  while he says them, and most of a second longer, whoever calls him is himself", all && more > 12 && more < 32 && !ear.says_name());
    OwnVoice deaf(memory);
    piece(3, true);
    const int before = steps, first = std::clamp(int(lround(both[2] * pow(10, (OwnVoice::USUAL - OwnVoice::GAIN) / 20))), -32768, 32767);
    check("without a filter he hears himself, and nothing falls over", deaf.take(both, true)[1] == first && steps == before && !deaf.tell().pieces);
}

void volume()
{
    const esp_codec_dev_vol_range_t amplifier{{0xC0, -96}, {0, 0}}, other{{0, -95.5f}, {255, 32}};
    const auto wants = [](int percent) { return (percent ? percent * 0.5f - 50 : -96) + 2.609f; };                 // what the driver makes of a percent: 0.5 dB, and its 3.3 V are not the 5 V of the amplifier
    const auto is = [](int code) { return -6.f * float(code >> 4) - 0.5f * float(code & 15); };                    // what the amplifier makes of the number, says its data sheet
    bool known = true, falls = true, usual = true, same = true;
    float before = 0;
    for (int percent = 100; percent; percent--) {
        const int code = __wrap_esp_codec_dev_vol_calc_reg(&amplifier, wants(percent)), old = __real_esp_codec_dev_vol_calc_reg(&amplifier, wants(percent));
        known &= (code & 15) < 12 && code >= 0 && code < 0xC0;
        same &= boop_robot::amplifier(percent) == is(code);
        falls &= is(code) <= before && before - is(code) <= 0.5f, before = is(code);
        if ((old & 15) < 12) usual &= fabs(is(code) - is(old)) <= 1;
    }
    check("the amplifier only gets numbers that its data sheet knows", known);
    check("  no percent is louder than the one above it, and none is a jump", falls && before < -34);
    check("  where Espressif's driver was right he is as loud as he always was", usual);
    check("  100 is as loud as it goes, and at 0 nobody hears him", !__wrap_esp_codec_dev_vol_calc_reg(&amplifier, wants(100)) && is(__wrap_esp_codec_dev_vol_calc_reg(&amplifier, wants(0))) < -65);
    check("  and we know what comes of a percent", same && !boop_robot::amplifier(100) && boop_robot::amplifier(50) == -17);
    check("  and other sound chips get Espressif's own answer", __wrap_esp_codec_dev_vol_calc_reg(&other, -20) == __real_esp_codec_dev_vol_calc_reg(&other, -20) && __wrap_esp_codec_dev_vol_calc_reg(&other, -20) == 151);
}

std::vector<int16_t> speech(int n)                                              // syllables of a fifth of a second, soft and loud ones by chance, up to the highest number there is. Some go from loud to soft all at once
{
    std::vector<int16_t> pcm(static_cast<size_t>(n));
    double much = 0; unsigned dice = 7;
    for (int i = 0; i < n; i++) {
        const int at = i % 4800;
        if (!at) dice = dice * 1103515245 + 12345, much = pow(10, -double(dice >> 16 & 1023) / 1023 * 1.7);
        double wave = 0; for (int k = 1; k < 9; k++) wave += cos(2 * M_PI * 230 * k * i / 24000. + k * k) / k;         // a voice: a tone and those above it
        pcm[size_t(i)] = int16_t(std::clamp(wave * 24000 * much * pow(sin(M_PI * at / 4800.), 2) * (at > 2400 && dice & 1 << 20 ? .4 : 1), -32768., 32767.));
    }
    return pcm;
}

void cone()
{
    using boop_robot::Cone;
    const auto cloud = speech(24000 * 20);
    const auto top_of = [](const std::vector<int16_t>& v) { int t = 0; for (int x : v) t = std::max(t, abs(x)); return t; };
    const auto db = [](const std::vector<int16_t>& v) { double s = 0; for (double x : v) s += x * x; return 10 * log10(s / double(v.size())); };
    const auto play = [&](float amplifier, auto size) { Cone c; auto out = cloud; for (int at = 0, n; at < int(out.size()); at += n) n = std::min(size(), int(out.size()) - at), c.play(out.data() + at, n, amplifier); return out; };
    const auto pieces = [] { return 1440; };                                    // as they come from the cloud: 60 ms
    unsigned dice = 1;
    const auto any = [&] { dice = dice * 1103515245 + 12345; return int(dice >> 16) % 3500 + 1; };
    bool never = true, slow = true, back = true; double less = 0;
    for (const float amplifier : {0.f, -2.f, -5.f, -7.5f}) {
        const int top = int(32768 * pow(10, (Cone::MOST - amplifier) / 20));
        const auto out = play(amplifier, pieces);
        never &= top_of(cloud) > 32000 && top_of(out) <= top && top_of(out) > top * 97 / 100 && top_of(play(amplifier, any)) <= top;
        less = std::max(less, db(cloud) - db(out));
        double before = 1; size_t last = 0; int since = 1 << 20;                // so many samples since the last peak
        for (size_t i = 0; i < out.size(); i++) {
            since = abs(cloud[i]) > top ? 0 : since + 1;
            if (since > 24 * 80 && (i + 24 * 8 >= out.size() || *std::max_element(cloud.begin() + long(i), cloud.begin() + long(i) + 24 * 8) <= top)) back &= out[i] == cloud[i];
            if (abs(cloud[i]) < 4000) continue;
            const double gain = double(out[i]) / cloud[i];
            if (i % 1440 > 48) slow &= fabs(gain - before) < 0.005 * double(i - last) + 0.0005;     // 0.5 percent from one number to the next. Only a peak right at the beginning of a piece comes as a surprise
            before = gain, last = i;
        }
    }
    check("no peak of his voice comes out higher than his loudspeaker can go, however long the pieces are", never);
    check("  he gets there without a jump, and is as loud as always a twentieth of a second later", slow && back);
    printf("      so all of it is %.1f dB softer\n", less);
    check("  that costs less than half of what a lower volume would cost", less < -Cone::MOST / 2);
    check("  and softer than that nobody touches it", play(-8, pieces) == cloud && play(-20, any) == cloud);
}

int main()
{
    sound();
    volume();
    cone();
    constexpr size_t MUCH = 118000;                                             // as on December 29, when he made it
    check("the filter's two busiest pieces and its table lie inside, and nothing else that it wants outside", make(MUCH) == BUSY && said.empty());
    check("that costs 41 kB, with the 8 that the library takes for itself", MUCH - room > 40000 && MUCH - room < 42500);
    check("it is the filter for listeners, with one microphone and an echo of 96 ms", wanted.mode == AEC_MODE_SR_HIGH_PERF && wanted.filter_length == 4 && wanted.mic_num == 1 && wanted.ref_num == 1 && wanted.sample_rate == 16000);
    bool good = true;
    for (size_t i = 0; i < pieces.size(); i++) {
        good &= uintptr_t(pieces[i]) % 16 == 0;
        for (int k = 0; asks[i].how == 'c' && k < asks[i].size; k++) good &= !static_cast<char*>(pieces[i])[k];
    }
    check("every piece begins where the chip can take 16 bytes at once, and is empty", good);
    check("whoever asks later gets what they always got", !in.count(__wrap_heap_caps_aligned_calloc(16, 8192, 1, MALLOC_CAP_SPIRAM)) && !in.count(__wrap_dl_fft_table_acquire(1, 2048, MALLOC_CAP_SPIRAM, nullptr)));
    all_away();

    bool whole = true, kept = true, told = true, grows = true;
    size_t before = 0;
    for (size_t free = 9000; free <= MUCH; free += 500) {
        std::set<int> got = make(free);
        got.erase(16);                                                          // that one the library takes itself, whatever is left
        whole &= pieces.size() == asks.size() && std::find(pieces.begin(), pieces.end(), nullptr) == pieces.end();
        kept &= got.empty() || room + 8200 >= size_t(32 * 1024);
        told &= (got.size() < 3) == (said.find("boop: only " + std::to_string(got.size()) + " of the filter's 3") == 0);
        grows &= got.size() >= before || got.count(18) , before = got.size();
        all_away();
    }
    check("with less and less room he always gets a whole filter", whole && grows && before == 3);
    check("the last 32 kB stay for the Wi-Fi and everybody else", kept);
    check("and when something had to stay outside, the log says so", told);

    crowd = true;
    const std::set<int> mine = make(MUCH);
    int theirs = 0;
    for (void* p : others) theirs += in.count(p) > 0;
    check("somebody else who asks in the middle of it changes nothing", mine == BUSY && theirs == 1);                 // the one that asks for the fast memory itself
    crowd = false, all_away();

    for (Ask& a : asks) a.size += 64;
    check("another version of the library, with other pieces: nothing wrong lies inside", make(MUCH) == std::set<int>{16} && said.find("boop: only 0 of") == 0);
    all_away(), asks = ESPRESSIF, none = true, make(MUCH);
    check("when there is no filter at all, the log says what that means", said.find("he does not hear his name while he speaks") != said.npos);
    all_away(), none = false, handle.frame_size = 256, make(MUCH);
    check("the same for one that wants other steps than ours", said.find("he does not hear his name while he speaks") != said.npos);
    all_away();
    printf("ok    it ran to its end\n");
    return bad != 0;
}
