// boop_robot.cc - see boop_robot.h
#include "boop_robot.h"

#include <atomic>
#include <cmath>
#include <cstring>
#include <ctime>
#include <new>
#include <string>

#include "application.h"
#include "apps/common/reminder/reminder.h"
#include "assets/assets.h"
#include "assets/lang_config.h"
#include "board.h"
#include "cJSON.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_lvgl_port.h"
#include "esp_random.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/idf_additions.h"
#include "guard.h"
#include "hal/board/hal_bridge.h"
#include "hal/hal.h"
#include "hal/usb_serial_jtag_ll.h"
#include "esp_wifi.h"
#include "light_sensor.h"
#include "line.h"
#include "nvs.h"
#include "safe_start.h"
#include "settings.h"
#include "stackchan/stackchan.h"
#include "system_info.h"
#include "wifi_manager.h"

namespace boop_robot {
namespace {
using boop::Device;
using boop::Home;
using boop::Ink;

const char* TAG = "boop";
constexpr int64_t MS = 1000, SECOND = 1000 * MS, MINUTE = 60 * SECOND;
constexpr float HOME_PITCH = 15;                            // degrees: a robot on a desk looks up at people a little
constexpr int64_t REST[] = {0, 10 * SECOND, 5 * SECOND, 2500 * MS};             // between two moves of the head, for the levels 1 to 3 of M5Stack's setting

std::atomic<Device*> device{nullptr};
boop::Line* line;
LightSensor eye;
SemaphoreHandle_t body;
std::mutex door;                                            // for the next three
Home home, come;
bool came = false;

enum { RESTS, CALLS, HEARS, THINKS, SPEAKS };
std::atomic<bool> ready{false}, trouble{false}, lost{false}, napping{false}, hand{false}, wanted{false}, dark{false}, beep{false}, relight{false};
std::atomic<bool> unknown{false}, owes{false};              // the cloud does not know this robot any more; one of the robot's own reminders is waiting
std::atomic<int> bells{0}, shown{RESTS};                    // so often it still has to ring; what the face was told last
std::atomic<int64_t> hush{0}, sure{0};                      // until then it tries to end the talk; until then a second tap means yes
std::atomic<int64_t> status_at{0}, line_until{0}, used_at{0}, head_free{0}, lights_free{0}, tapped_at{0}, drawn_at{0}, talked_at{0};
std::string reminds;                                        // its text, for snoozing. Under BodyLock
enum Step { START, DISPLAY, SCREENS, WIFI, VOICE, LINE, STEPS };
std::atomic<int> free_at[STEPS];                            // how much of the memory inside the chip was free after every step of the start
constexpr int USUAL = 60;                                   // seconds from pulse to pulse
std::atomic<int> often{USUAL};                              // the Mac wants to look closer: so many seconds,
std::atomic<int64_t> often_until{0};                        // until then
std::atomic<bool> tuned{false};                             // it tries other numbers than the ones in tune.h

int64_t now_us() { return esp_timer_get_time(); }
int inside() { return int(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)); }
void reached(Step s) { if (!free_at[s]) free_at[s] = inside(); }
DeviceState talking() { return Application::GetInstance().GetDeviceState(); }
void later(std::function<void()> f) { Application::GetInstance().Schedule(std::move(f)); }      // in the main task, which may write to the flash
void used() { wanted = true, used_at = now_us(); }

const char* plain() { return unknown ? "The cloud doesn't know me any more. Tap me" : ""; }          // when there is nothing else to say

void show_line(const char* text, int seconds = 0)           // one line under the face, for so long. 0: until something else happens
{
    device.load()->tell("state", "text", text);
    line_until = seconds ? now_us() + seconds * SECOND : 0;
}

void face(int mode)
{
    static const char* const NAMES[] = {"idle", "calling", "listening", "thinking", "speaking"};
    shown = mode, device.load()->tell("mode", "name", NAMES[mode]);
}

void tell_mac(const char* kind, const char* text)                              // how the talk goes. The cable tells the same, but so Boop can stand anywhere in the house
{
    if (!line->on()) return;
    cJSON* m = cJSON_CreateObject();
    cJSON_AddStringToObject(m, "do", "felt"), cJSON_AddStringToObject(m, "kind", kind), cJSON_AddStringToObject(m, "text", text);
    if (char* s = cJSON_PrintUnformatted(m)) line->send(s), cJSON_free(s);
    cJSON_Delete(m);
}

struct Robot : boop::Body {
    std::atomic<int> lamp{-1};
    std::atomic<Ink> glow{0};
    std::atomic<float> yaw{0}, pitch{0};

    void send(const char* json) override
    {
        const char* minutes = strstr(json, "\"do\":\"snooze\"") ? strstr(json, "\"minutes\":") : nullptr;
        if (minutes || strstr(json, "\"do\":\"heard\"")) bells = 0;
        if (minutes && strstr(json, "\"id\":\"robot\"")) {                       // the Mac knows nothing about this one. "Heard" it may always hear: who taps Stop wants silence everywhere
            BodyLock lock;
            tools::create_reminder(uint32_t(atoi(minutes + 10)) * 60000, reminds, false);
        } else line->send(json);
    }

    void listen(bool on) override                                               // M5Stack's software knows only one button: "talk or stop"
    {
        const DeviceState s = talking();
        hush = 0, tapped_at = now_us();
        if (on && unknown) {                                                    // see stranger()
            if (tapped_at < sure) later(safe_go_back);
            else sure = tapped_at + 10 * SECOND, show_line("Tap again, and M5Stack's program comes to pair me", 10);
            return;
        }
        if (!on) hush = s == kDeviceStateIdle ? 0 : now_us() + 4 * SECOND;      // first it has to fall silent, then it can hang up. See stop_talking()
        else if (s == kDeviceStateIdle || s == kDeviceStateSpeaking || s == kDeviceStateNotifying || (s == kDeviceStateActivating && trouble)) Application::GetInstance().ToggleChatState();          // the last one: try again now, not in a minute
    }

    void light(int percent) override { lamp = percent; }

    void sound(const char* name) override                                       // "tick" is only for the preview: a loudspeaker that wakes up for every touch clicks louder than the tick
    {
        if (name[0] == 'p') beep = true;
        if (name[0] == 'r') bells = 3, used();
        if (name[0] == 'h') bells = 0;                                          // hush
    }

    void keep(const char* name, int value) override
    {
        if (name[0] == 'l') later([value] { Settings("display", true).SetInt("brightness", value < 1 ? 1 : value); });
        else later([value] { Board::GetInstance().GetAudioCodec()->SetOutputVolume(value), beep = true; });      // and here is how loud that is
    }

    void menu() override { later([] { GetHAL().requestWarmReboot(0); }); }

    uint32_t clock(int* zone) override
    {
        const time_t t = time(nullptr);
        if (t < 1767225600) return 0;                                           // before 2026: nobody has set it yet
        struct tm here, there;
        localtime_r(&t, &here), gmtime_r(&t, &there);
        int days = here.tm_yday - there.tm_yday;
        if (days > 1) days = -1;                                                // December 31 and January 1
        if (days < -1) days = 1;
        *zone = ((days * 24 + here.tm_hour - there.tm_hour) * 60 + here.tm_min - there.tm_min) * 60;
        return uint32_t(t);
    }

    void pose(Ink g, float y, float p) override { glow = g, yaw = y, pitch = p; }
} robot;

struct Cable : boop::Doorman {
    bool cable(Home& h) override
    {
        std::lock_guard<std::mutex> hold(door);
        if (!came) return false;
        h = come, came = false;
        return true;
    }
    void keep(const Home& h) override
    {
        { std::lock_guard<std::mutex> hold(door); home = h; }
        later([h] {
            Settings s("boop", true);
            s.SetString("mac", h.name), s.SetString("key", h.key), s.SetString("address", h.address), s.SetInt("port", h.port);
        });
    }
    bool mine(const cJSON* m) override                                          // see tune.h
    {
        const char* t = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(m, "t"));
        if (t && !strcmp(t, "tune")) {
            boop::Tune now;
            now.take(m), device.load()->tune(now), eye.limits(now.light[0], now.light[1]), tuned = now.differs();
            return true;
        }
        if (!t || strcmp(t, "closer")) return false;
        int every, minutes;
        boop::closer(m, every, minutes);
        often_until = 0, often = every, often_until = now_us() + minutes * MINUTE;
        return true;
    }
} cable;

void draw(lv_timer_t*)                                                          // in LVGL's task, which holds its lock
{
    static bool first = true;
    if (first) {
        first = false;
        device.load()->begin(robot, esp_random());
        GetHAL().bootLogo.reset();
    }
    device.load()->round();
    drawn_at = now_us(), reached(SCREENS);
    lvgl_port_task_wake(LVGL_PORT_EVENT_USER, nullptr);                         // otherwise the loop sleeps for two ticks, and that is 10 ms too late for the next picture
}

bool arrived(esp_lcd_panel_io_handle_t, esp_lcd_panel_io_event_data_t*, void* display)          // from the interrupt of the cable to the display
{
    lv_display_flush_ready(static_cast<lv_display_t*>(display));
    device.load()->sent();
    return false;
}

// ---------------------------------------------------------------- the body, 50 times a second
void move_head(int64_t now)                                                     // the eyes are quick, the head comes after them: not for every glance, and slowly
{
    static float yaw = 0, pitch = 0;
    static int64_t differs = 0, moved = 0;
    static const int level = [] { const int l = hal_bridge::get_xiaozhi_config().idleRandomMovementLevel; return l < 0 ? 0 : l > 3 ? 3 : l; }();
    const float to_yaw = dark ? 0 : fmaxf(-15, fminf(15, robot.yaw)), to_pitch = fmaxf(-12, fminf(12, robot.pitch)) + (hand ? 4 : 0);          // against the hand that pets it
    const DeviceState s = talking();
    if (now < head_free) { yaw = 99; return; }                                  // wherever it looks then, afterwards it comes back
    if (moved && fabsf(to_yaw - yaw) < 4 && fabsf(to_pitch - pitch) < 3) { differs = 0; return; }
    if (!differs) differs = now;
    if ((!level && moved && yaw < 90) || !ready) return;
    if (s != kDeviceStateIdle) return;                                          // the motors hum, and the microphone sits right beside them
    if (now - differs < 250 * MS || (moved && now - moved < (hand ? SECOND : dark ? 10 * SECOND : REST[level]))) return;
    yaw = to_yaw, pitch = to_pitch, moved = now, differs = 0;
    GetStackChan().motion().moveWithSpeed(int(-yaw * 10), int((HOME_PITCH + pitch) * 10), 150);        // tenths of a degree; for the motor, plus is its own right
}

void shine(int64_t now)                                                         // the lights on the body
{
    static uint32_t shown = 0;
    static int64_t at = 0;
    if (now < lights_free) { shown = ~0u; return; }                             // whatever color they have then, afterwards it goes
    if (now - at < 100 * MS) return;                                            // one change takes 5 ms on a slow wire that the touch screen needs, too
    const Ink c = robot.glow;
    const float k = dark ? 0.1f : 0.3f;                                         // twelve bright lights
    const auto part = [&](int shift, uint32_t steps) { return uint32_t(float(c >> shift & 255) * k) & steps; };
    const uint32_t want = part(16, 0xF8) << 16 | part(8, 0xFC) << 8 | part(0, 0xF8);         // finer steps they do not know
    if (want == shown) return;
    GetHAL().showRgbColor(uint8_t(want >> 16), uint8_t(want >> 8), uint8_t(want)), shown = want, at = now;
}

void lamp()                                                                     // behind the screen. M5Stack's software knows 9 steps, and every one of them is a message to the power chip
{
    static int shown = -1;
    const int want = robot.lamp;
    if (want < 0) return;
    const int step = want ? 20 + want * 8 / 100 : 0;
    if (!relight.exchange(false) && step == shown) return;
    Board::GetInstance().GetBacklight()->SetBrightness(uint8_t(want)), shown = step;
}

void stop_talking(int64_t now)
{
    static bool asked = false;
    if (!hush) { asked = false; return; }
    const DeviceState s = talking();
    auto& app = Application::GetInstance();
    if (s == kDeviceStateConnecting) hush = now + 4 * SECOND;                   // it still calls the cloud: nothing to hang up yet
    else if (s == kDeviceStateListening) hush = 0, app.ToggleChatState();
    else if (s == kDeviceStateNotifying) hush = 0, app.StopListening();         // a message ends, and nobody has to say anything now
    else if (s != kDeviceStateSpeaking) hush = 0;
    else if (!asked) asked = true, app.ToggleChatState();                       // it asks the cloud to stop
    else if (now > hush) hush = 0, app.ToggleChatState();                       // and it talks on: now the line goes dead
}

void sounds(void*)                                                              // a task of its own, because whoever hands over a sound has to wait until most of it was played
{
    auto& app = Application::GetInstance();
    for (vTaskDelay(pdMS_TO_TICKS(3000));; vTaskDelay(pdMS_TO_TICKS(20))) {     // at first the loudspeaker is not ready yet
        if (talking() == kDeviceStateSpeaking || talking() == kDeviceStateListening) { beep = false; continue; }          // the voice comes through the same door
        if (beep.exchange(false)) app.PlaySound(Lang::Sounds::OGG_POPUP);
        if (int n = bells; n > 0 && app.GetAudioService().IsPlaybackIdle() && bells.compare_exchange_strong(n, n - 1)) app.PlaySound(OGG_NEW_NOTIFICATION);          // a Stop in this moment counts
    }
}

void tell_state(int64_t now)
{
    static DeviceState told = kDeviceStateUnknown;
    const DeviceState s = talking();
    if (!line->on()) { told = kDeviceStateUnknown; return; }                    // as soon as the Mac is there, it hears how things are
    if (s == told) return;
    if (told == kDeviceStateIdle && (s == kDeviceStateConnecting || s == kDeviceStateListening) && now - tapped_at > 3 * SECOND) tell_mac("woke", "");          // nobody has tapped, so somebody has called
    told = s, tell_mac("state", DeviceStateMachine::GetStateName(s));
}

void listen_to_cable()                                                          // the Mac can say through the USB cable where it lives
{
    static char text[256];
    static size_t have = 0;
    uint8_t in[64];
    if (!usb_serial_jtag_ll_rxfifo_data_available()) return;
    const uint32_t n = usb_serial_jtag_ll_read_rxfifo(in, sizeof in);
    for (uint32_t i = 0; i < n; i++) {
        if (in[i] != '\n' && in[i] != '\r') { if (have < sizeof text - 1) text[have++] = char(in[i]); continue; }
        text[have] = 0;
        Home h;
        const bool good = have && h.read(text);
        memset(text, 0, sizeof text), have = 0;                                 // there was a key in it
        if (!good) continue;
        ESP_LOGI(TAG, "the cable says where the Mac is");
        std::lock_guard<std::mutex> hold(door);
        come = h, came = true;
    }
}

// ---------------------------------------------------------------- once a second
bool night()                                                                    // without a light sensor: late, and nobody is there
{
    int zone = 0;
    const uint32_t t = robot.clock(&zone);
    const uint32_t hour = (t + uint32_t(zone)) / 3600 % 24;
    return t && (hour >= 23 || hour < 6) && now_us() - used_at > 5 * MINUTE;
}

void tell_self(int wifi)                                                        // for the card "how I am"
{
    static int battery_was = -1, wifi_was = -1, plug_was = -1, wait = 0, silent = 0;
    int battery = 0;
    bool charging = false, discharging = false;
    if (Board::GetInstance().GetBatteryLevel(battery, charging, discharging)) silent = 0;
    else if (++silent < 20) return;
    else battery = -1, discharging = false;                                     // the power chip says nothing. The card and the way to M5Stack's menu are there all the same
    if (wait) wait--;
    if (discharging == plug_was && (wait || (battery == battery_was && wifi == wifi_was))) return;          // the plug at once, the rest is not that urgent
    char t[128];
    snprintf(t, sizeof t, "{\"t\":\"self\",\"battery\":%d,\"plug\":%s,\"wifi\":%d,\"version\":\"Boop %.*s\"}", battery, discharging ? "false" : "true", wifi, int(strcspn(guard::build(), " ")), guard::build());
    if (device.load()->news(t)) battery_was = battery, wifi_was = wifi, plug_was = discharging, wait = 10;
}

void forget_channel()                                                           // M5Stack's software notes on which channel it met the router, and after a start it looks there and nowhere else. In a home with
{                                                                               // two of them it so stays with the far one for ever, while the near one stands next to it. Without the note it takes the strongest
    nvs_handle_t notes;
    if (nvs_open("wifi", NVS_READWRITE, &notes) != ESP_OK) return;
    char key[20] = "channel";
    for (int i = 1; i <= 10; i++) nvs_erase_key(notes, key), snprintf(key, sizeof key, "channel%d", i);
    nvs_commit(notes), nvs_close(notes);
}

void pulse(int64_t now)                                                         // how it feels from the inside, for the Mac
{
    constexpr size_t ROOM = 1024;
    static char* const text = static_cast<char*>(heap_caps_malloc(ROOM, MALLOC_CAP_SPIRAM));
    static const char* const MODES[] = {"awake", "asleep", "talk"};             // as in Device::Mode. In M5Stack's menu there is no line, so nobody would hear a pulse
    static int64_t last = 0;
    static int cost = 0;                                                        // so many microseconds the last one took
    static bool told = false;                                                   // what the steps of the start left: once is enough
    if (!text) return;
    const int64_t begin = now_us();
    const int seconds = int((now - last + SECOND / 2) / SECOND);
    const Device::Pace p = device.load()->pace();
    int battery = -1;
    bool charging = false, discharging = false;
    Board::GetInstance().GetBatteryLevel(battery, charging, discharging);
    const auto left = [](const char* task) { const TaskHandle_t t = task ? xTaskGetHandle(task) : nullptr; return int(task && !t ? 0 : uxTaskGetStackHighWaterMark(t)); };
    nvs_stats_t saves{};
    nvs_get_stats(nullptr, &saves);
    wifi_ap_record_t router{};
    if (esp_wifi_sta_get_ap_info(&router) != ESP_OK) router.rssi = 0, router.primary = 0;
    // who had the chip since the last pulse, in thousandths of the time: the screen, whoever listens for "Hi, Stack Chan", and nobody. They share one half. Then the microphone and nobody on the other half
    static constexpr const char* WHO[] = {"taskLVGL", "audio_afe", "IDLE1", "audio_input", "IDLE0"};
    static uint32_t had[5] = {};
    int load[5];
    for (int i = 0; i < 5; i++) {
        TaskStatus_t t{};
        if (const TaskHandle_t task = xTaskGetHandle(WHO[i])) vTaskGetInfo(task, &t, pdFALSE, eReady);
        load[i] = int(uint32_t(t.ulRunTimeCounter - had[i]) / uint32_t((now - last) / 1000 + 1)), had[i] = t.ulRunTimeCounter;
    }
    char steps[96] = "";
    if (!told) snprintf(steps, sizeof steps, ",\"steps\":[%d,%d,%d,%d,%d,%d]", int(free_at[START]), int(free_at[DISPLAY]), int(free_at[SCREENS]), int(free_at[WIFI]), int(free_at[VOICE]), int(free_at[LINE]));
    snprintf(text, ROOM,
             "{\"do\":\"pulse\",\"build\":\"%s\",\"up\":%d,\"why\":\"%s\",\"crashes\":%d,\"seconds\":%d,\"mode\":\"%s\",\"pictures\":%d,\"work\":%d,\"worst\":%d,\"page\":\"%s\",\"touches\":%d,\"answer\":%d,\"slowest\":%d,\"lost\":%d,\"stuck\":%d,"
             "\"inside\":%d,\"lowest\":%d,\"dma\":%d,\"dma_low\":%d,\"block\":%d,\"outside\":%d,\"stacks\":[%d,%d,%d,%d,%d,%d,%d],\"load\":[%d,%d,%d,%d,%d],\"saves\":%d,\"battery\":%d,\"plugged\":%s,\"wifi\":%d,\"channel\":%d,\"light\":%d,\"dark\":%s,\"cost\":%d,\"tuned\":%s%s}",
             guard::build(), int(now / SECOND), guard::reason(), guard::crashes(), seconds, MODES[p.mode], p.pictures, p.average, p.worst, boop::ABOUT[p.page].name, p.touches, p.answer, p.slowest, p.lost, p.stuck,
             inside(), int(heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL)),
             int(heap_caps_get_free_size(MALLOC_CAP_DMA)), int(heap_caps_get_minimum_free_size(MALLOC_CAP_DMA)), int(heap_caps_get_largest_free_block(MALLOC_CAP_DMA)),          // what the Wi-Fi and the display can use. 8 kB of the memory inside are too slow for them
             int(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)), left("taskLVGL"), left("line"), left(nullptr), left("main"), left("opus_codec"), left("audio_input"), left("audio_output"), load[0], load[1], load[2], load[3], load[4], int(saves.available_entries), battery, discharging ? "false" : "true",
             router.rssi, router.primary, eye.bright(), dark ? "true" : "false", cost, tuned ? "true" : "false", steps);
    if (line->send(text) && free_at[VOICE]) told = true;                        // without the cloud the voice comes late: then they come again
    last = now, cost = int(now_us() - begin);
}

void right_face(int64_t now)                                                    // M5Stack's software tells with a line of text what it does, and a line can get lost. A face that listens for ever would be a lie
{
    static int64_t wrong = 0;
    const DeviceState s = talking();
    const int is = s == kDeviceStateListening ? HEARS : s == kDeviceStateSpeaking || s == kDeviceStateNotifying ? SPEAKS : s == kDeviceStateConnecting ? CALLS : RESTS, was = shown;
    if (is == was || (is == HEARS && was == THINKS)) wrong = 0;
    else if (!wrong) wrong = now;
    else if (now - wrong > 1500 * MS) wrong = 0, face(is);
}

void still_alive(int64_t now)                                                   // somebody who waits for ever makes no noise: the screen stands still, or nobody listens. Then it does what the owner would do, too
{
    static int64_t asked = 0;
    if (now > asked) asked = now + 10 * SECOND, later([] { talked_at = now_us(); });
    const bool screen = now - drawn_at > 30 * SECOND;
    if (!screen && now - talked_at < 5 * MINUTE) return;                        // a slow cloud may take its time
    ESP_LOGE(TAG, "%s is stuck, so I start again", screen ? "the screen" : "the talking part");
    abort();
}

void every_second(int64_t now)
{
    static bool network = false, knocks = false, went = false;
    static int64_t pulse_at = 0, asked = 0, there = 0;
    const int wifi = int(GetHAL().getWifiStatus());
    if (const int64_t until = line_until; until && now > until) line_until = 0, device.load()->tell("state", "text", plain());
    if (wifi && !network) network = true, reached(WIFI), GetHAL().startSntp();  // the right time, also when the cloud is away
    if (wifi && !knocks && (!guard::careful() || now > 10 * MINUTE)) knocks = true, line->begin(*device, cable, home);         // not earlier: without a network its first call would be a crash. After many crashes the Mac waits outside for a while
    tell_self(wifi);
    const bool is_dark = napping || (eye.works() ? eye.dark() : night());
    if (is_dark != dark) dark = is_dark, device.load()->dark(is_dark);
    if (ready && !went) went = true, device.load()->tell("feel", "name", "happy");             // everything is there, the day can begin
    const int64_t gap = (now < often_until ? int(often) : USUAL) * SECOND;
    if (pulse_at > now + gap) pulse_at = now + gap;
    if (line->on()) reached(LINE);
    if (line->on() && now > pulse_at) { if (pulse_at) pulse(now); pulse_at = now + (pulse_at ? gap : 10 * SECOND); }
    if (line->on() || !knocks) there = now;
    else if (now > asked) {                                                     // the Mac reads this through the cable, and answers
        std::lock_guard<std::mutex> hold(door);
        const bool stranger = !home.known() || line->refused();
        if (stranger || now - there > 2 * MINUTE) { ESP_LOGI(TAG, "looking for a home"); asked = now + (stranger ? 20 : 120) * SECOND; }
    }
    { BodyLock lock; owes = !tools::get_active_reminders().empty(); }
    right_face(now);
    still_alive(now);
    guard::update(now);
}
}  // namespace

BodyLock::BodyLock() { xSemaphoreTakeRecursive(body, portMAX_DELAY); }
BodyLock::~BodyLock() { xSemaphoreGiveRecursive(body); }

bool on() { return device != nullptr; }

void start()
{
    guard::start();
    reached(START);
    body = xSemaphoreCreateRecursiveMutex();
    GetHAL().onHeadPetGesture.connect([](HeadPetGesture g) {
        if (!on() || (g != HeadPetGesture::Press && g != HeadPetGesture::Release)) return;
        hand = g == HeadPetGesture::Press, used(), device.load()->pet(hand);
    });
    GetHAL().onImuMotionEvent.connect([](ImuMotionEvent e) { if (on() && e == ImuMotionEvent::Shake) used(), device.load()->shake(); });
}

void begin(lv_display_t* display, esp_lcd_panel_io_handle_t wire)
{
    reached(DISPLAY);
    forget_channel();
    {
        Settings s("boop", false);
        boop::put(home.name, s.GetString("mac").c_str()), boop::put(home.key, s.GetString("key").c_str()), boop::put(home.address, s.GetString("address").c_str()), home.port = s.GetInt("port");
    }
    void* room = heap_caps_malloc(sizeof(Device), MALLOC_CAP_SPIRAM);           // the screens know a lot, and the small memory inside the chip is precious
    if (!room || !(line = new (std::nothrow) boop::Line)) { ESP_LOGE(TAG, "no memory for the face"); return; }
    drawn_at = talked_at = now_us();                                            // M5Stack's menu may have been open for hours
    device = new (room) Device;
    eye.begin(hal_bridge::board_get_i2c_bus());
    device.load()->tell("state", "text", "Waking up");
    const int loud = int(Settings("audio", false).GetInt("output_volume", 70));
    char t[80];
    snprintf(t, sizeof t, "{\"t\":\"set\",\"light\":%d,\"volume\":%d}", int(Settings("display", false).GetInt("brightness", 75)), loud > 0 ? loud : 10);         // M5Stack's software makes a 10 out of 0 at every start
    device.load()->news(t);
    static const esp_lcd_panel_io_callbacks_t CALLS = {.on_color_trans_done = arrived};
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_lcd_panel_io_register_event_callbacks(wire, &CALLS, display));
    lv_timer_create(draw, 1, nullptr);
    xTaskCreatePinnedToCoreWithCaps(sounds, "sounds", 5 * 1024, nullptr, 2, nullptr, 0, MALLOC_CAP_SPIRAM);
    used();
}

void update()
{
    static int64_t second = 0;
    static const bool watched = esp_task_wdt_add(nullptr) == ESP_OK;            // ten seconds without a turn here are a crash
    if (watched) esp_task_wdt_reset();
    const int64_t now = now_us();
    {
        BodyLock lock;
        tools::update_reminders();
        GetStackChan().update();
        if (on()) move_head(now), shine(now);
    }
    if (!on()) return;
    lamp();
    stop_talking(now);
    tell_state(now);
    listen_to_cable();
    eye.update(now);
    if (now > second) second = now + SECOND, every_second(now);
}

// ---------------------------------------------------------------- what the talking part does
void status(const char* text)
{
    if (!on() || !text) return;
    const auto is = [text](const char* s) { return !strcmp(text, s); };
    status_at = now_us();
    trouble = is(Lang::Strings::ERROR);
    face(is(Lang::Strings::LISTENING) ? HEARS : is(Lang::Strings::SPEAKING) ? SPEAKS : is(Lang::Strings::CONNECTING) ? CALLS : RESTS);          // the last one also when the line breaks in the middle of a word
    if (is(Lang::Strings::STANDBY)) { reached(VOICE); if (!ready.exchange(true) || line_until) show_line(plain()); }
    else if (is(Lang::Strings::CHECKING_NEW_VERSION)) show_line("Saying hi to the cloud");
    else if (is(Lang::Strings::LOADING_PROTOCOL)) show_line("Almost there");
    else if (is(Lang::Strings::ACTIVATION)) show_line("The cloud wants to know who I am");
    if (!is(Lang::Strings::STANDBY)) used();
}

void feel(const char* emotion)
{
    if (!on() || !emotion) return;
    if (!strcmp(emotion, "neutral") && now_us() - status_at < 100 * MS) return;          // M5Stack's software wipes the face with every new status. Boop keeps a smile a moment longer
    device.load()->tell("feel", "name", emotion);
}

void words(const char* who, const char* text)
{
    if (!on() || !who || !text) return;
    Device& d = *device;
    if (!strcmp(who, "user")) {
        if (text[0]) d.tell("heard", "text", text), face(THINKS), tell_mac("heard", text);
    } else if (!strcmp(who, "assistant")) {
        if (text[0] == '%') tell_mac("tool", text + 1 + strspn(text + 1, " "));             // "% something" is the name of a tool
        else if (text[0]) d.tell("says", "text", text), tell_mac("said", text);
    } else if (!text[0]) {
        if (ready) show_line(plain());
    } else if (text != SystemInfo::GetUserAgent()) {
        const auto starts = [text](const char* s) { return !strncmp(text, s, strcspn(s, "%")); };
        show_line(starts(Lang::Strings::CHECK_NEW_VERSION_FAILED) || starts(Lang::Strings::SERVER_NOT_CONNECTED) ? "I can't reach the cloud. I'll try again"
                : starts(Lang::Strings::SERVER_NOT_FOUND) ? "Looking for the cloud"
                : starts(Lang::Strings::SERVER_TIMEOUT) ? "The cloud doesn't answer"
                : starts(Lang::Strings::SERVER_ERROR) ? "That didn't get through. Is the Wi-Fi okay?" : text, ready ? 12 : 0);
    }
}

void news(const char* text)
{
    if (!on() || !text) return;
    const auto starts = [text](const char* s) { return !strncmp(text, s, strlen(s)); };
    if (!text[0]) lost = true, show_line("No Wi-Fi I know. Pull down: battery, then M5Stack menu");
    else if (starts(Lang::Strings::CONNECTED_TO)) { lost = false; if (!ready) show_line("Found the Wi-Fi"); }
    else if (ready || lost) return;                                             // later it looks for it in silence
    else if (starts(Lang::Strings::SCANNING_WIFI)) show_line("Looking for the Wi-Fi");
    else if (starts(Lang::Strings::CONNECT_TO)) show_line("Joining the Wi-Fi");
}

bool stranger()
{
    if (!on()) return false;
    unknown = true, show_line(plain());
    return true;
}

void photo(bool is) { if (on()) used(), device.load()->photo(is); }

void remind(const char* what)
{
    if (!on()) return;
    cJSON* m = cJSON_CreateObject();
    cJSON_AddStringToObject(m, "t", "ring"), cJSON_AddStringToObject(m, "id", "robot"), cJSON_AddStringToObject(m, "kind", "reminder"), cJSON_AddStringToObject(m, "what", what);
    if (!device.load()->news(m)) cJSON_Delete(m);
    { BodyLock lock; reminds = what; }
    bells = 3, used();
}

void chosen(const char* what, int percent)
{
    if (!on()) return;
    char t[48];
    snprintf(t, sizeof t, "{\"t\":\"set\",\"%s\":%d}", what, percent);
    device.load()->news(t);
    if (what[0] == 'l') relight = true;                                         // M5Stack's software sets the lamp itself now, but asleep it should stay weak
}

// ---------------------------------------------------------------- what happens to the body
void finger(int count, int x, int y)
{
    static bool down = false, beside = false;                                   // only the clock of the touch screen calls this
    if (!on()) return;
    if (count <= 0) { if (down) device.load()->finger(0, 0, false); down = beside = false; return; }
    if (!down && y > 243) beside = true;                                        // the glass is higher than the picture
    if (beside) return;
    down = true, used();
    device.load()->finger(x < 0 ? 0 : x > 319 ? 319 : x, y < 0 ? 0 : y > 239 ? 239 : y, true);
}

bool needed() { return on() && (wanted.exchange(false) || owes || device.load()->rings_within(45 * 60)); }
void nap(bool is) { if (on()) napping = is; }
void voice(const int16_t* pcm, int n, int rate) { if (on()) device.load()->voice(pcm, n, rate); }
void room(const int16_t* pcm, int n, int channels) { if (on()) device.load()->room(pcm, n, channels); }
void looked() { head_free = now_us() + 25 * SECOND; }
void colored() { lights_free = now_us() + 10 * MINUTE; }

}  // namespace boop_robot
