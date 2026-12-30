// voice_talk.h - the rest of the robot around M5Stack's application.cc, as far as a talk needs it: the screen, the settings, the lines to the cloud. The chip under it is voice_chip.h.
// test_voice.py makes a one-line file for every header that does not exist here, and each of them only fetches this one. What the cloud, the net and the people do stands in voice_talk.cpp.
#pragma once
#define WHOLE_ROBOT
#include "voice_chip.h"

#include <cJSON.h>

#include <cassert>
#include <cstring>
#include <deque>
#include <string_view>

using esp_err_t = int;
constexpr int ESP_OK = 0, ESP_ERR_TIMEOUT = 0x107, BIT0 = 1, BIT1 = 2;
#define BOARD_NAME "pretend"
[[noreturn]] inline void esp_restart() { give_up("he starts anew"); }
#include <mqtt.h>
#include <udp.h>
inline std::string NetworkError::ToString() const { return "error " + std::to_string(int(code)); }
inline const char* NetworkError::Message() const { return "error"; }

// ---------------------------------------------------------------- what voice_talk.cpp gets to know
void note(const std::string& s);                                                // one line in the diary
void new_state();                                                               // he listens, speaks, rests or calls the cloud
extern bool offers_mqtt, offers_websocket;                                      // the ways that the cloud offers

// ---------------------------------------------------------------- the screen
namespace Lang {
namespace Strings {
// nobody reads most of them here
inline constexpr const char *ACTIVATION = "", *CHECKING_NEW_VERSION = "", *CHECK_NEW_VERSION_FAILED = "%d %s", *CONNECTED_TO = "", *CONNECTING = "", *CONNECT_TO = "", *DETECTING_MODULE = "",
                            *DOWNLOAD_ASSETS_FAILED = "", *ERROR = "", *FOUND_NEW_ASSETS = "%s", *LISTENING = "", *LOADING_ASSETS = "", *LOADING_PROTOCOL = "", *MODEM_INIT_ERROR = "",
                            *NEW_VERSION = "", *OTA_UPGRADE = "", *PIN_ERROR = "", *PLEASE_WAIT = "", *REGISTERING_NETWORK = "", *REG_ERROR = "", *RTC_MODE_OFF = "", *RTC_MODE_ON = "",
                            *SCANNING_WIFI = "", *SPEAKING = "", *STANDBY = "", *UPGRADE_FAILED = "", *UPGRADING = "", *VERSION = "", *SERVER_ERROR = "a message can not be sent",
                            *SERVER_NOT_CONNECTED = "the cloud is not there", *SERVER_NOT_FOUND = "there is no cloud", *SERVER_TIMEOUT = "the cloud does not say hello";
}
namespace Sounds {                                                              // so many pieces of sound: see OggDemuxer in voice_chip.h
inline constexpr std::string_view OGG_ERR_PIN = "1", OGG_ERR_REG = "1", OGG_EXCLAMATION = "123456", OGG_POPUP = "123", OGG_SUCCESS = "12345", OGG_UPGRADE = "1", OGG_VIBRATION = "123";
}
}  // namespace Lang
struct TextGlyph {};
namespace TextGlyphPayload { inline bool Parse(const cJSON*, std::vector<TextGlyph>&, uint8_t&) { return false; } }
inline std::string screen;                                                      // what stands on it now
struct Display {
    void SetupUI() {}
    void SetStatus(const char*) {}
    void SetEmotion(const char*) {}
    void SetChatMessage(const char* who, const char* text) { if (screen = text; *text) note("  the screen shows (" + std::string(who) + "): " + text); }
    void ClearChatMessages() {}
    void ShowNotification(const char*, int = 0) {}
    void UpdateStatusBar(bool = false) {}
    void AddTextGlyphs(const std::vector<TextGlyph>&, uint8_t) {}
};
struct Led { void OnStateChanged() { new_state(); } };                          // the lights are the first to hear of it

// ---------------------------------------------------------------- the lines to the cloud. MQTT and UDP: M5Stack's headers say what they can do
struct Line;
class WebSocket {
public:
    WebSocket() : over_(xEventGroupCreate()) {}
    ~WebSocket() { hang_up(), vEventGroupDelete(over_); }
    void SetHeader(const char*, const char*) {}
    void OnData(std::function<void(const char*, size_t, bool)> f) { on_data_ = std::move(f); }
    void OnDisconnected(std::function<void()> f) { on_gone_ = std::move(f); }
    bool IsConnected() const { return talks_; }
    NetworkResult<> Connect(const char*);
    bool Send(const std::string& text) { return Send(text.data(), text.size(), false); }
    bool Send(const void* data, size_t size, bool sound = false, bool = true);

private:
    void receive();
    void hang_up();
    void gone() { if (talks_.exchange(false) && on_gone_) on_gone_(); }
    std::shared_ptr<Line> line_;
    std::atomic<bool> up_{false}, talks_{false};                                // the line is there, and the cloud has said yes to a WebSocket
    bool works_ = false;                                                        // a task receives
    EventGroupHandle_t over_;                                                   // it has ended
    std::function<void(const char*, size_t, bool)> on_data_;
    std::function<void()> on_gone_;
};
struct NetworkInterface {
    std::unique_ptr<WebSocket> CreateWebSocket(int) { return std::make_unique<WebSocket>(); }
    std::unique_ptr<Mqtt> CreateMqtt(int);
    std::unique_ptr<Udp> CreateUdp(int);
};

// ---------------------------------------------------------------- the board and M5Stack's helpers
enum class NetworkEvent { Scanning, Connecting, Connected, Disconnected, WifiConfigModeEnter, WifiConfigModeExit, ModemDetecting, ModemErrorNoSim, ModemErrorRegDenied, ModemErrorInitFailed,
                          ModemErrorTimeout };
enum class PowerSaveLevel { LOW_POWER, BALANCED, PERFORMANCE };
struct Board {
    static Board& GetInstance() { static Board b; return b; }
    AudioCodec* codec = nullptr;
    PowerSaveLevel power = PowerSaveLevel::LOW_POWER;
    std::function<void(NetworkEvent, const std::string&)> tell;                 // news about the Wi-Fi
    Display display;
    Led led;
    NetworkInterface network;
    AudioCodec* GetAudioCodec() { return codec; }
    Display* GetDisplay() { return &display; }
    Led* GetLed() { return &led; }
    NetworkInterface* GetNetwork() { return &network; }
    std::string GetUuid() { return "1"; }
    std::string GetBoardType() { return "pretend"; }
    void SetPowerSaveLevel(PowerSaveLevel l) { power = l; }
    void SetNetworkEventCallback(std::function<void(NetworkEvent, const std::string&)> f) { tell = std::move(f); }
    void StartNetwork() { start_task(this, [this] { sleep_us(500000), tell(NetworkEvent::Connected, "home"); }); }
};
struct Settings {                                                               // where the cloud is
    std::string of;
    Settings(const char* name, bool = false) : of(name) {}
    std::string GetString(const char* key, const char* = "") { return of == "websocket" ? "wss://cloud" : of == "mqtt" ? (strcmp(key, "endpoint") ? "x" : "cloud:8883") : ""; }
    int GetInt(const char*, int usual = 0) { return usual; }
    void EraseKey(const char*) {}
};
struct SystemInfo { static std::string GetUserAgent() { return "1"; } static std::string GetMacAddress() { return "1"; } static void PrintHeapStats() {} };
struct Assets {
    struct Font { bool glyph_push = false; std::string bundle, charset; int size = 0, bpp = 0; };
    static Assets& GetInstance() { static Assets a; return a; }
    Font text_font_capability() { return {}; }
    bool partition_valid() { return false; }
    bool Download(const std::string&, std::function<void(int, size_t)>) { return true; }
    void Apply() {}
};
struct Ota {                                                                    // the cloud's first answer after the start. There is never a new version
    bool HasServerTime() { return true; }
    bool HasNewVersion() { return false; }
    bool HasActivationChallenge() { return false; }
    bool RequiresAppBinding() { return false; }
    bool HasMqttConfig() { return offers_mqtt; }
    bool HasWebsocketConfig() { return offers_websocket; }
    NetworkResult<> CheckVersion() { return {}; }
    esp_err_t Activate() { return ESP_OK; }
    std::string GetCurrentVersion() { return "1"; }
    std::string GetFirmwareUrl() { return ""; }
    std::string GetFirmwareVersion() { return "1"; }
    static bool Upgrade(const std::string&, std::function<void(int, size_t)>) { return false; }
};
struct McpServer { static McpServer& GetInstance() { static McpServer m; return m; } void AddCommonTools() {} void AddUserOnlyTools() {} void ParseMessage(const cJSON*) {} };
struct Hal { void requestAppSetup() {} };
inline Hal& GetHAL() { static Hal h; return h; }
class AudioService;
struct NotifySubtitle { uint32_t start_ms = 0; std::string text; };
struct NotifyPlayer {
    explicit NotifyPlayer(AudioService&) {}
    bool Start(std::string, std::vector<NotifySubtitle>, uint32_t, std::function<void(uint32_t, const std::string&)>, std::function<void(uint32_t, bool)>) { return false; }
    void Stop() {}
    void OnPlaybackProgress(uint32_t, uint32_t) {}
    void OnPlaybackDrained() {}
    bool IsBusy() const { return false; }
};
namespace boop_robot {
bool stranger();
void line_open(int ms, bool websocket);
}  // namespace boop_robot

// ---------------------------------------------------------------- the crypto library. Nothing is secret here, so it only copies
using psa_status_t = int;
using psa_key_id_t = uint32_t;
struct psa_key_attributes_t {};
struct psa_cipher_operation_t {};
#define PSA_KEY_ATTRIBUTES_INIT {}
#define PSA_CIPHER_OPERATION_INIT {}
enum { PSA_SUCCESS = 0, PSA_KEY_ID_NULL = 0, PSA_KEY_USAGE_ENCRYPT = 1, PSA_KEY_USAGE_DECRYPT = 2, PSA_ALG_CTR = 1, PSA_KEY_TYPE_AES = 1 };
inline int psa_crypto_init() { return 0; }
inline int psa_import_key(psa_key_attributes_t*, const uint8_t*, size_t, psa_key_id_t* id) { *id = 1; return 0; }
inline int psa_destroy_key(psa_key_id_t) { return 0; }
inline void psa_set_key_usage_flags(psa_key_attributes_t*, int) {}
inline void psa_set_key_algorithm(psa_key_attributes_t*, int) {}
inline void psa_set_key_type(psa_key_attributes_t*, int) {}
inline void psa_set_key_bits(psa_key_attributes_t*, int) {}
inline void psa_reset_key_attributes(psa_key_attributes_t*) {}
inline int psa_cipher_encrypt_setup(psa_cipher_operation_t*, psa_key_id_t, int) { return 0; }
inline int psa_cipher_set_iv(psa_cipher_operation_t*, const uint8_t*, size_t) { return 0; }
inline int psa_cipher_update(psa_cipher_operation_t*, const uint8_t* in, size_t n, uint8_t* out, size_t, size_t* done) { memcpy(out, in, n), *done = n; return 0; }
inline int psa_cipher_finish(psa_cipher_operation_t*, uint8_t*, size_t, size_t* n) { *n = 0; return 0; }
inline int psa_cipher_abort(psa_cipher_operation_t*) { return 0; }
