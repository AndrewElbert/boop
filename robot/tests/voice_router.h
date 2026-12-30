// voice_router.h - a pretend home with several routers of one name, for M5Stack's part for the Wi-Fi. test_voice.py makes a one-line file for every header
// that it asks for, and each of them only fetches this one. The clock and the tasks are those of voice_chip.h.
#pragma once
#include <cstring>

#include "voice_chip.h"

using esp_err_t = int;
enum { ESP_OK = 0, ESP_ERR_INVALID_STATE = 0x103, ESP_ERR_NVS_NOT_FOUND = 0x1102, ESP_ERR_NVS_NO_FREE_PAGES = 0x110d, ESP_ERR_NVS_NEW_VERSION_FOUND = 0x1110 };
#define ESP_ERROR_CHECK(x) do { if ((x) != ESP_OK) give_up("the chip would crash here: " #x); } while (0)
#define ESP_IDF_VERSION_VAL(a, b, c) ((a) * 10000 + (b) * 100 + (c))
#define ESP_IDF_VERSION ESP_IDF_VERSION_VAL(6, 1, 0)
inline const char* esp_err_to_name(int) { return "?"; }
constexpr EventBits_t BIT0 = 1, BIT1 = 2, BIT2 = 4;

// ---------------------------------------------------------------- his notes: they stay when he is off
inline std::map<std::string, std::string> notes;
using nvs_handle_t = int;
enum { NVS_READONLY, NVS_READWRITE };
inline int nvs_flash_init() { return ESP_OK; }
inline int nvs_flash_erase() { return ESP_OK; }
inline int nvs_open(const char*, int, nvs_handle_t* h) { *h = 1; return ESP_OK; }
inline void nvs_close(nvs_handle_t) {}
inline int nvs_commit(nvs_handle_t) { return ESP_OK; }
inline int nvs_erase_key(nvs_handle_t, const char* key) { return notes.erase(key) ? ESP_OK : ESP_ERR_NVS_NOT_FOUND; }
template <class T> int read_note(const char* key, T* v) { const auto n = notes.find(key); if (n == notes.end()) return ESP_ERR_NVS_NOT_FOUND; *v = T(std::stoi(n->second)); return ESP_OK; }
inline int nvs_get_u8(nvs_handle_t, const char* key, uint8_t* v) { return read_note(key, v); }
inline int nvs_get_i8(nvs_handle_t, const char* key, int8_t* v) { return read_note(key, v); }
inline int nvs_set_u8(nvs_handle_t, const char* key, uint8_t v) { notes[key] = std::to_string(v); return ESP_OK; }
inline int nvs_set_str(nvs_handle_t, const char* key, const char* v) { notes[key] = v; return ESP_OK; }
inline int nvs_get_str(nvs_handle_t, const char* key, char* to, size_t* room)
{
    const auto n = notes.find(key);
    if (n == notes.end() || n->second.size() >= *room) return ESP_ERR_NVS_NOT_FOUND;
    strcpy(to, n->second.c_str());
    return ESP_OK;
}

// ---------------------------------------------------------------- Espressif's Wi-Fi, as far as somebody asks for it here
using esp_event_base_t = const char*;
inline const char WIFI_EVENT[] = "wifi", IP_EVENT[] = "ip";
enum { ESP_EVENT_ANY_ID = -1, WIFI_EVENT_SCAN_DONE = 1, WIFI_EVENT_STA_START, WIFI_EVENT_STA_CONNECTED, WIFI_EVENT_STA_DISCONNECTED, IP_EVENT_STA_GOT_IP };
enum { WIFI_MODE_STA, WIFI_IF_STA, WIFI_PS_NONE, WIFI_PS_MIN_MODEM, WIFI_PS_MAX_MODEM, ESP_MAC_WIFI_STA, WIFI_CONNECT_AP_BY_SIGNAL };
enum { WIFI_FAST_SCAN, WIFI_ALL_CHANNEL_SCAN };
using wifi_auth_mode_t = int;
using wifi_ps_type_t = int;
struct wifi_init_config_t { bool nvs_enable; };
#define WIFI_INIT_CONFIG_DEFAULT() wifi_init_config_t{true}
#define CHANNEL_TO_BIT_NUMBER(c) (c)
#define CHANNEL_TO_BIT(c) (1u << (c))
struct wifi_scan_config_t { uint8_t channel; struct { uint16_t ghz_2_channels; uint32_t ghz_5_channels; } channel_bitmap; };
struct wifi_ap_record_t { uint8_t bssid[6]; uint8_t ssid[33]; uint8_t primary; int8_t rssi; wifi_auth_mode_t authmode; };
union wifi_config_t { struct { uint8_t ssid[32], password[64]; int scan_method; bool bssid_set; uint8_t bssid[6], channel; uint16_t listen_interval; int sort_method; uint8_t failure_retry_cnt; } sta; };
struct wifi_event_sta_disconnected_t { uint8_t reason; };
struct esp_ip4_addr_t { uint32_t addr; };
struct ip_event_got_ip_t { struct { esp_ip4_addr_t ip; } ip_info; };
struct esp_netif_t {};
using esp_event_handler_t = void (*)(void*, esp_event_base_t, int32_t, void*);
using esp_event_handler_instance_t = void*;

struct Router { int number, strength, channel; bool on = true, full = false; };          // full: it sends everybody away
struct Air {
    std::vector<Router> home;                                                   // in the order in which they answer
    int at = 0;                                                                 // the number of the one that he is connected to. 0: none
    std::map<std::string, std::pair<esp_event_handler_t, void*>> tell;

    void soon(int ms, std::function<void()> f) { later_.emplace_back(esp_timer_get_time() + int64_t(ms) * 1000, std::move(f)); }
    void work()                                                                 // the task that brings the news, one after the other
    {
        for (;; vTaskDelay(1)) for (size_t i = 0; i < later_.size();) {
            if (later_[i].first > esp_timer_get_time()) { i++; continue; }
            const auto f = std::move(later_[i].second);
            later_.erase(later_.begin() + long(i)), f(), i = 0;
        }
    }
    void news(const char* who, int what, void* about = nullptr) { if (tell[who].first) tell[who].first(tell[who].second, who, what, about); }
    void lost(int why) { at = 0; wifi_event_sta_disconnected_t e{uint8_t(why)}; news(WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED, &e); }
    void power(int number, bool on)
    {
        for (Router& r : home) if (r.number == number) r.on = on;
        if (!on && at == number) at = 0, soon(3000, [this] { lost(200); });     // he notices that when he has not heard it for so long
    }
    static wifi_ap_record_t record(const Router& r)
    {
        wifi_ap_record_t a = {};
        a.bssid[5] = uint8_t(r.number), a.primary = uint8_t(r.channel), a.rssi = int8_t(r.strength), strcpy(reinterpret_cast<char*>(a.ssid), "Home");
        return a;
    }
    void listen(const wifi_scan_config_t* c)
    {
        const int one = c ? c->channel : 0, some = c ? c->channel_bitmap.ghz_2_channels : 0;
        soon(one || some ? 130 : 2500, [=, this] {
            heard_.clear();
            for (const Router& r : home) if (r.on && (!one || r.channel == one) && (!some || (some >> r.channel & 1))) heard_.push_back(record(r));
            news(WIFI_EVENT, WIFI_EVENT_SCAN_DONE);
        });
    }
    void go()
    {
        soon(200, [this] {
            std::vector<Router> can;
            const auto& s = asked_.sta;
            for (const Router& r : home) if (r.on && (!s.bssid_set || s.bssid[5] == r.number)) can.push_back(r);
            if (can.empty()) return lost(201);
            if (s.scan_method == WIFI_ALL_CHANNEL_SCAN) std::sort(can.begin(), can.end(), [](const Router& a, const Router& b) { return a.strength > b.strength; });
            else std::stable_partition(can.begin(), can.end(), [&](const Router& r) { return r.channel == s.channel; });         // it begins on that channel, and takes the first one that answers
            if (can[0].full) return lost(17);
            at = can[0].number;
            soon(400, [this] { ip_event_got_ip_t e = {}; if (at) news(IP_EVENT, IP_EVENT_STA_GOT_IP, &e); });
        });
    }
    std::vector<wifi_ap_record_t> heard_;
    wifi_config_t asked_ = {};

private:
    std::vector<std::pair<int64_t, std::function<void()>>> later_;
};
inline Air air;

inline int esp_wifi_init(const wifi_init_config_t*) { return ESP_OK; }
inline int esp_wifi_deinit() { return ESP_OK; }
inline int esp_wifi_set_mode(int) { return ESP_OK; }
inline int esp_wifi_set_ps(int) { return ESP_OK; }
inline int esp_wifi_set_max_tx_power(int) { return ESP_OK; }
inline int esp_wifi_start() { air.soon(20, [] { air.news(WIFI_EVENT, WIFI_EVENT_STA_START); }); return ESP_OK; }
inline int esp_wifi_stop() { return ESP_OK; }
inline int esp_wifi_scan_start(const wifi_scan_config_t* c, bool) { air.listen(c); return ESP_OK; }
inline int esp_wifi_scan_stop() { return ESP_OK; }
inline int esp_wifi_scan_get_ap_num(uint16_t* n) { *n = uint16_t(air.heard_.size()); return ESP_OK; }
inline int esp_wifi_scan_get_ap_records(uint16_t* n, wifi_ap_record_t* to) { std::copy_n(air.heard_.begin(), *n, to); return ESP_OK; }
inline int esp_wifi_set_config(int, wifi_config_t* c) { air.asked_ = *c; return ESP_OK; }
inline int esp_wifi_connect() { air.go(); return ESP_OK; }
inline int esp_wifi_disconnect() { return ESP_OK; }
inline int esp_wifi_sta_get_ap_info(wifi_ap_record_t* to) { for (const Router& r : air.home) if (r.number == air.at) { *to = Air::record(r); return ESP_OK; } return ESP_FAIL; }
inline int esp_read_mac(uint8_t* mac, int) { memset(mac, 0, 6); return ESP_OK; }
inline int esp_event_loop_create_default() { return ESP_OK; }
inline int esp_event_handler_instance_register(const char* who, int, esp_event_handler_t f, void* arg, esp_event_handler_instance_t* i) { air.tell[who] = {f, arg}, *i = &air; return ESP_OK; }
inline int esp_event_handler_instance_unregister(const char* who, int, esp_event_handler_instance_t) { air.tell.erase(who); return ESP_OK; }
inline int esp_netif_init() { return ESP_OK; }
inline esp_netif_t* esp_netif_create_default_wifi_sta() { static esp_netif_t n; return &n; }
inline void esp_netif_destroy_default_wifi(esp_netif_t*) {}
inline int esp_netif_set_hostname(esp_netif_t*, const char*) { return ESP_OK; }
inline char* esp_ip4addr_ntoa(const esp_ip4_addr_t*, char* to, int) { return strcpy(to, "?"); }

struct WifiConfigurationAp {                                                    // the page for a new home: nobody needs it here
    void SetSsidPrefix(const std::string&) {}
    void SetLanguage(const std::string&) {}
    void SetShowOtaConfig(bool) {}
    void SetShowSleepConfig(bool) {}
    void OnExitRequested(std::function<void()>) {}
    void Start() {}
    void Stop() {}
    std::string GetSsid() { return {}; }
    std::string GetWebServerUrl() { return {}; }
};
