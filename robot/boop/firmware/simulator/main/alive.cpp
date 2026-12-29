// alive.cpp - Boop's screen as on the real robot: device.cpp and line.cpp, with everybody talking at once.
//
// A finger that never rests, a voice, a microphone, a cloud, hands, darkness, and at the other end of a real network line a pretend Mac
// (alive.py) that sends the news of a day, garbage too, hangs up, and once refuses the key. Afterwards: was anything lost, did anybody have
// to wait for the screen, does the memory grow, is it still whole?
#include <atomic>
#include <cmath>
#include <cstring>
#include <ctime>
#include <string>

#include "cJSON.h"
#include "door.h"
#include "esp_eth.h"
#include "esp_eth_mac_openeth.h"
#include "esp_event.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_timer.h"
#include "freertos/idf_additions.h"
#include "line.h"

using namespace boop;

namespace {
constexpr int SECONDS = 75;                                                     // so long it goes on

Device* device;
Line* line;
std::atomic<int> sent{0}, unheard{0}, poses{0}, listened{0}, bad{0};
std::atomic<bool> over{false}, shut{false};                                      // everybody stops; and then the screen, too
std::atomic<int64_t> longest[5];                                                // microseconds that somebody had to wait: finger, voice, room, cloud, hand
SemaphoreHandle_t lvgl;

struct Robot : Body {
    void send(const char* json) override { sent++; if (!line->send(json)) unheard++; }
    void listen(bool) override { listened++; }
    void light(int percent) override { if (percent < 0 || percent > 100) bad++, printf("WRONG light %d\n", percent); }
    void sound(const char*) override {}
    void keep(const char*, int) override {}
    uint32_t clock(int* zone) override { *zone = -5 * 3600; return uint32_t(1766941620 + esp_timer_get_time() / 1000000); }
    void pose(Ink, float yaw, float pitch) override { poses++; if (!(fabsf(yaw) < 15 && fabsf(pitch) < 10)) bad++, printf("WRONG head %.1f %.1f\n", yaw, pitch); }
} robot;

struct Door : Doorman {
    int kept = 0, asked = 0;
    bool cable(Home& h) override { return ++asked == 40 && h.read("boop home host.docker.internal 8098 practice_key-1 10.0.2.99"); }        // after two seconds the cable brings the home. The address is wrong, so it has to find the Mac by its name
    void keep(const Home& h) override { kept++; printf("kept %s %d %s\n", h.name, h.port, h.address); }
    int orders = 0, others = 0;
    bool mine(const cJSON* m) override                                           // as in boop_robot.cc
    {
        const char* t = cJSON_GetStringValue(cJSON_GetObjectItemCaseSensitive(m, "t"));
        if (!t || strcmp(t, "tune")) { others++; return false; }
        Tune now;
        now.take(m), device->tune(now), orders++;
        return true;
    }
} cable;

// ---------------------------------------------------------------- what the Mac may change, and what it may not (tune.h)
void is(const char* text, const std::string& got, const std::string& wanted) { if (got != wanted) bad++, printf("WRONG %s makes %s, not %s\n", text, got.c_str(), wanted.c_str()); }
std::string tune(const char* text)                                              // the numbers after this message
{
    Tune t;
    t.light[0] = 77, t.share[1] = 33, t.step[2] = 111;                          // somebody has changed them before
    cJSON* m = cJSON_Parse(text);
    t.take(m), cJSON_Delete(m);
    char s[80];
    snprintf(s, sizeof s, "%d %d, %d %d %d, %d %d %d%s", t.light[0], t.light[1], t.share[0], t.share[1], t.share[2], t.step[0], t.step[1], t.step[2], t.differs() ? "" : " as built");
    return s;
}
std::string closely(const char* text)
{
    cJSON* m = cJSON_Parse(text);
    int every = -1, minutes = -1;
    closer(m, every, minutes), cJSON_Delete(m);
    return std::to_string(every) + " " + std::to_string(minutes);
}
void numbers()
{
    const char* const BUILT = "50 150, 62 45 85, 30 20 40 as built";
    for (const char* t : {R"({"t":"tune"})", R"({"light":[50,150],"share":[62,45,85],"step":[30,20,40]})", R"({"light":[4,90]})", R"({"light":[50,99]})", R"({"light":[401,1000]})", R"({"light":[400,1001]})",
                          R"({"light":[60]})", R"({"light":[60,150,1]})", R"({"light":"60,150"})", R"({"light":["60","150"]})", R"({"light":[1e99,1e99]})", R"({"light":{"0":60,"1":150}})", R"({"share":[29,45,85]})",
                          R"({"share":[62,61,85]})", R"({"share":[62,45,96]})", R"({"share":[0,0,0]})", R"({"step":[30,20,201]})", R"({"step":[30,14,40]})", R"({"step":[-30,20,40]})", R"({"step":[null,20,40]})", R"([1])", "17", "?"}) is(t, tune(t), BUILT);
    is("all of them", tune(R"({"t":"tune","light":[40,90],"share":[70,50,90],"step":[25,20,100]})"), "40 90, 70 50 90, 25 20 100");
    is("one of them", tune(R"({"t":"tune","step":[25,20,100]})"), "50 150, 62 45 85, 25 20 100");
    is("a right one beside a wrong one", tune(R"({"t":"tune","light":[7,8],"share":[80,60,95]})"), "50 150, 80 60 95, 30 20 40");
    is("the limits", tune(R"({"light":[5,10],"share":[30,20,40],"step":[20,15,30]})") + tune(R"({"light":[400,1000],"share":[80,60,95],"step":[100,50,200]})"), "5 10, 30 20 40, 20 15 30400 1000, 80 60 95, 100 50 200");
    is("closer", closely(R"({"t":"closer","every":10,"minutes":10})"), "10 10");
    is("too close, too long", closely(R"({"every":0.5,"minutes":1e9})"), "5 15");
    is("never, and until yesterday", closely(R"({"every":99999,"minutes":-3})"), "60 0");
    is("no numbers", closely(R"({"every":"1"})") + ", " + closely("?"), "5 0, 5 0");
}

template <class F> void timed(int who, F f)
{
    if (over) vTaskSuspend(nullptr);                                            // in the middle of whatever it is
    const int64_t a = esp_timer_get_time();
    f();
    const int64_t t = esp_timer_get_time() - a;
    if (t > longest[who]) longest[who] = t;
}
uint32_t dice()                                                                 // not esp_random(): that one waits 20 microseconds between two numbers, so that they are good enough for secrets
{
    static std::atomic<uint32_t> x{2463534242u};
    uint32_t v = x;
    v ^= v << 13, v ^= v >> 17, v ^= v << 5;
    return x = v;
}
int any(int from, int to) { return from + int(dice() % uint32_t(to - from + 1)); }

// ---------------------------------------------------------------- a display with a cable as slow as the real one: 40 million bits a second
lv_display_t* display;
esp_timer_handle_t cable_timer;
void IRAM_ATTR arrived(void*) { lv_display_flush_ready(display); device->sent(); }
void flush(lv_display_t*, const lv_area_t* a, uint8_t*) { esp_timer_start_once(cable_timer, uint64_t(lv_area_get_size(a)) * 16 / 40 + 20); }
void read_nothing(lv_indev_t*, lv_indev_data_t* d) { d->state = LV_INDEV_STATE_RELEASED; }

void draws(void*)                                                                // the same loop as in M5Stack's software
{
    xSemaphoreTake(lvgl, portMAX_DELAY);
    lv_init();
    lv_tick_set_cb([] { return uint32_t(esp_timer_get_time() / 1000); });
    display = lv_display_create(WIDE_PX, HIGH_PX);
    lv_display_set_color_format(display, LV_COLOR_FORMAT_RGB565);
    const size_t strip = WIDE_PX * 10 * 2;                                       // two of them: one is painted, the other one is on its way
    void* one = heap_caps_malloc(strip, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
    lv_display_set_buffers(display, one, heap_caps_malloc(strip, MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA), strip, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(display, flush);
    lv_indev_t* in = lv_indev_create();
    lv_indev_set_type(in, LV_INDEV_TYPE_POINTER);
    lv_indev_set_read_cb(in, read_nothing);
    device->begin(robot, 7);
    lv_timer_create([](lv_timer_t*) { device->round(); }, 1, nullptr);
    xSemaphoreGive(lvgl);
    while (!shut) {
        xSemaphoreTake(lvgl, portMAX_DELAY);
        lv_timer_handler();
        xSemaphoreGive(lvgl);
        vTaskDelay(1);
    }
    vTaskSuspend(nullptr);
}

// ---------------------------------------------------------------- everybody who has something to tell
void fingers(void*)                                                             // taps, swipes and long presses anywhere, looked at every 20 ms, as on the robot
{
    TickType_t next = xTaskGetTickCount();
    while (!over) {
        const int x0 = any(0, 319), y0 = any(0, 239), x1 = any(0, 2) ? x0 + any(-2, 2) : any(0, 319), y1 = any(0, 2) ? y0 + any(-2, 2) : any(0, 239), n = any(2, 20);
        for (int i = 0; i <= n && !over; i++) timed(0, [&] { device->finger(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, true); }), xTaskDelayUntil(&next, pdMS_TO_TICKS(20));
        for (int i = any(3, 60); i > 0 && !over; i--) timed(0, [&] { device->finger(-1, -1, false); }), xTaskDelayUntil(&next, pdMS_TO_TICKS(20));
    }
    vTaskSuspend(nullptr);
}

void speaks(void*)                                                              // sixty milliseconds of voice at a time
{
    static int16_t pcm[1440];
    double phase = 0;
    for (int block = 0; !over; block++) {
        const double loud = block % 60 < 45 ? 6000 * (1 + sin(block * 0.9)) : 0;
        for (int16_t& s : pcm) s = int16_t(loud * sin(phase += 0.05));
        timed(1, [&] { device->voice(pcm, 1440, 24000); });
        vTaskDelay(pdMS_TO_TICKS(60));
    }
    vTaskSuspend(nullptr);
}

void listens(void*)                                                             // ten milliseconds of microphone at a time
{
    static int16_t pcm[320];
    TickType_t next = xTaskGetTickCount();
    for (int block = 0; !over; block++) {
        for (int16_t& s : pcm) s = int16_t(any(-60, 60) * (block % 300 < 80 ? 60 : 1));
        timed(2, [&] { device->room(pcm, 320, 2); });
        xTaskDelayUntil(&next, pdMS_TO_TICKS(10));
    }
    vTaskSuspend(nullptr);
}

void cloud(void*)
{
    static const char* const FEELS[] = {"neutral", "happy", "laughing", "sleepy", "cloud_off", "download", "loving", "surprised", "no such thing"};
    static const char* const SAYS[] = {"Hi!", "The next train to Alewife leaves in three minutes, and then there is one in eleven minutes.", "Наша погода: снег.", ""};
    while (!over) {
        timed(3, [&] { device->tell("mode", "name", "listening"); }), vTaskDelay(pdMS_TO_TICKS(any(300, 2500)));
        timed(3, [&] { device->tell("heard", "text", "When is the next train?"); }), timed(3, [&] { device->tell("mode", "name", "thinking"); }), vTaskDelay(pdMS_TO_TICKS(any(100, 1500)));
        timed(3, [&] { device->tell("mode", "name", "speaking"); });
        for (int i = any(1, 4); i; i--) timed(3, [&] { device->tell("feel", "name", FEELS[any(0, 8)]); }), timed(3, [&] { device->tell("says", "text", SAYS[any(0, 3)]); }), vTaskDelay(pdMS_TO_TICKS(any(300, 2500)));
        timed(3, [&] { device->tell("mode", "name", "idle"); }), timed(3, [&] { device->tell("state", "text", any(0, 1) ? "" : "Looking for the Wi-Fi"); }), vTaskDelay(pdMS_TO_TICKS(any(100, 6000)));
    }
    vTaskSuspend(nullptr);
}

void hands(void*)
{
    while (!over) {
        vTaskDelay(pdMS_TO_TICKS(any(200, 4000)));
        const int what = any(0, 5);
        timed(4, [&] { if (what < 3) device->pet(true); else if (what < 5) device->shake(); else device->dark(true); });
        vTaskDelay(pdMS_TO_TICKS(any(100, 3000)));
        timed(4, [&] { device->pet(false), device->dark(false); });
        if (!any(0, 9)) device->photo(true), vTaskDelay(pdMS_TO_TICKS(1500)), device->photo(false);
    }
    vTaskSuspend(nullptr);
}

void network()
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_config_t c = ESP_NETIF_DEFAULT_ETH();
    esp_netif_t* n = esp_netif_new(&c);
    eth_mac_config_t mac = ETH_MAC_DEFAULT_CONFIG();
    eth_phy_config_t phy = ETH_PHY_DEFAULT_CONFIG();
    phy.phy_addr = 1, phy.reset_gpio_num = -1, phy.autonego_timeout_ms = 100;
    esp_eth_config_t e = ETH_DEFAULT_CONFIG(esp_eth_mac_new_openeth(&mac), esp_eth_phy_new_generic(&phy));
    esp_eth_handle_t h = nullptr;
    ESP_ERROR_CHECK(esp_eth_driver_install(&e, &h));
    ESP_ERROR_CHECK(esp_netif_attach(n, esp_eth_new_netif_glue(h)));
    ESP_ERROR_CHECK(esp_eth_start(h));
}
int inside() { return int(heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)); }
int outside() { return int(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)); }
int only_face()                                                                 // so much is free outside while there is nothing but the face. Any other two moments can't be compared: an open page needs up to 400 kB
{
    device->finger(-1, -1, false), device->pet(false), device->dark(false);
    device->tell("notices"), device->tell("words"), device->tell("mode"), device->tell("show", "page", "Face");
    device->tell("ring", "id", "x"), device->tell("ring");                      // an alarm takes the place of whatever is open, and then it goes
    vTaskDelay(pdMS_TO_TICKS(3000));
    return outside();
}
}  // namespace

extern "C" void app_main()
{
    esp_log_level_set("esp.emac", ESP_LOG_WARN);
    numbers();
    const int inside0 = inside();
    network();
    printf("RESULT the network takes %d bytes of the memory inside\n", inside0 - inside());
    const int inside1 = inside(), outside1 = outside();
    device = new (heap_caps_malloc(sizeof(Device), MALLOC_CAP_SPIRAM)) Device;
    line = new Line;
    lvgl = xSemaphoreCreateMutex();
    esp_timer_create_args_t t = {};
    t.callback = arrived, t.name = "cable", t.dispatch_method = ESP_TIMER_ISR;
    ESP_ERROR_CHECK(esp_timer_create(&t, &cable_timer));
    esp_timer_handle_t early;                                                   // M5Stack's last picture may still be on the cable when ours begins
    t.callback = [](void*) { device->sent(); }, t.name = "early";
    ESP_ERROR_CHECK(esp_timer_create(&t, &early));
    ESP_ERROR_CHECK(esp_timer_start_once(early, 100));
    vTaskDelay(2);
    TaskHandle_t draw, who[5];
    xTaskCreatePinnedToCore(draws, "draws", 9 * 1024, nullptr, 3, &draw, 1);
    vTaskDelay(pdMS_TO_TICKS(300));
    line->begin(*device, cable, Home{});
    printf("RESULT the screens and the line take %d bytes of the memory inside and %d outside\n", inside1 - inside(), outside1 - outside());
    const int first = only_face();
    xTaskCreatePinnedToCore(listens, "listens", 3072, nullptr, 8, &who[0], 0);
    xTaskCreatePinnedToCore(speaks, "speaks", 3072, nullptr, 4, &who[1], 1);
    xTaskCreatePinnedToCore(fingers, "fingers", 3072, nullptr, 10, &who[2], 0);
    xTaskCreatePinnedToCore(cloud, "cloud", 3072, nullptr, 5, &who[3], 0);
    xTaskCreatePinnedToCore(hands, "hands", 3072, nullptr, 2, &who[4], 1);

    int least = 1 << 30, lost = 0, pictures = 0, touches = 0, slowest = 0, modes = 0;
    double answers = 0;
    for (int s = 1; s <= SECONDS; s++) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        if (inside() < least) least = inside();
        if (s % 5) continue;
        const Device::Pace p = device->pace();
        lost += p.lost, pictures += p.pictures, touches += p.touches, answers += double(p.answer) * p.touches;
        if (p.slowest > slowest) slowest = p.slowest;
        static const char* const MODES[] = {"awake", "asleep", "talk"};
        modes |= 1 << p.mode;
        printf("after %2d s: mostly %s, %3d pictures, %5.1f ms each, worst %5.1f ms on %s, %d lost, line %s, free %d inside %d outside\n", s, MODES[p.mode], p.pictures, p.average / 1000.0, p.worst / 1000.0, ABOUT[p.page].name, p.lost, line->on() ? "on" : line->refused() ? "refused" : "off", inside(), outside());
    }
    const int nods = poses;
    over = true;
    vTaskDelay(pdMS_TO_TICKS(1600));                                            // until the last photo is gone
    const int last = only_face();
    shut = true;
    vTaskDelay(pdMS_TO_TICKS(500));
    static const char* const WHO[] = {"finger", "voice", "microphone", "cloud", "hand"};
    for (int i = 0; i < 5; i++) printf("RESULT the %s waited %.2f ms at the most\n", WHO[i], double(longest[i]) / 1000);
    const auto rest = [](TaskHandle_t t) { return unsigned(uxTaskGetStackHighWaterMark(t)); };
    printf("RESULT stacks, never used: draws %u of 9216, line %u of 6144, listens %u, speaks %u, fingers %u, cloud %u of 3072\n", rest(draw), rest(xTaskGetHandle("line")), rest(who[0]), rest(who[1]), rest(who[2]), rest(who[3]));
    printf("RESULT %d times a finger came or went, and got its picture after %.1f ms on average, %.1f ms at the most\n", touches, touches ? answers / touches / 1000 : 0, slowest / 1000.0);
    printf("RESULT %d pictures, %d poses, %d notes lost, %d commands of which %d had nobody to hear them, home kept %d times\n", pictures, nods, lost, sent.load(), unheard.load(), cable.kept);
    printf("RESULT memory: inside at least %d were free, outside the face alone leaves %d free at the beginning and %d at the end\n", least, first, last);
    if (!heap_caps_check_integrity_all(true)) bad++, printf("WRONG the memory is damaged\n");
    if (lost) bad++, printf("WRONG notes were lost\n");
    printf("RESULT %d orders for the robot itself, %d messages for its screen\n", cable.orders, cable.others);
    if (!cable.orders || !cable.others) bad++, printf("WRONG an order did not come through\n");
    if (!(modes & 1 << Device::TALK)) bad++, printf("WRONG nobody saw that it talked\n");
    if (!line->refused()) bad++, printf("WRONG the last answer of the Mac was not understood\n");
    if (first - last > 10000) bad++, printf("WRONG something keeps memory for ever\n");
    leave(bad ? 1 : 0);
}
