// line.cpp - a small WebSocket client: see line.h
#include "line.h"

#include <cstdio>
#include <cstring>

#include "cJSON.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/idf_additions.h"
#include "freertos/task.h"
#include "lwip/netdb.h"
#include "lwip/sockets.h"

namespace boop {
namespace {
constexpr char TAG[] = "line";
constexpr int64_t SILENT = 50'000'000;                                          // the Mac says something every 20 seconds, if only "are you there?". After 50 without a word it is gone
constexpr size_t MOST = 160 * 1024;                                             // no message is that long
constexpr int PAUSES[] = {1000, 2000, 4000, 8000, 10000}, LONG_PAUSE = 600'000;
enum { TEXT = 1, BYTES = 2, CLOSE = 8, PING = 9, PONG = 10 };                   // kinds of frames

char* big(const char* from, size_t size)                                        // a copy in the big memory
{
    char* to = static_cast<char*>(heap_caps_malloc(size + 1, MALLOC_CAP_SPIRAM));
    if (to) memcpy(to, from, size), to[size] = 0;
    return to;
}
bool online()                                                                   // has the robot got a place in the network?
{
    esp_netif_t* n = esp_netif_get_default_netif();
    esp_netif_ip_info_t ip;
    return n && !esp_netif_get_ip_info(n, &ip) && ip.ip.addr;
}
bool flat(const char* s, size_t size)                                           // cJSON calls itself for every bracket inside a bracket. Ours have four at the most; a thousand would need more memory than this task has
{
    int depth = 0;
    for (bool quoted = false; size--; s++) {
        if (*s == '"') quoted = !quoted;
        else if (quoted) { if (*s == '\\' && size) s++, size--; }
        else if (*s == '[' || *s == '{') { if (++depth > 8) return false; }
        else if (*s == ']' || *s == '}') depth--;
    }
    return true;
}
void patience(int s, int what, int ms) { timeval t = {ms / 1000, ms % 1000 * 1000}; setsockopt(s, SOL_SOCKET, what, &t, sizeof t); }
bool push(int s, const char* data, size_t size)
{
    while (size) {
        const int n = ::send(s, data, size, 0);
        if (n <= 0) return false;
        data += n, size -= size_t(n);
    }
    return true;
}
}  // namespace

bool Home::read(const char* line)
{
    Home h;
    if (sscanf(line, "boop home %63[A-Za-z0-9.-] %d %47[A-Za-z0-9_-] %47[0-9.]", h.name, &h.port, h.key, h.address) < 3 || h.port <= 0 || h.port > 65535) return false;
    *this = h;
    return true;
}

void Line::begin(Device& device, Doorman& door, const Home& home)
{
    device_ = &device, door_ = &door, home_ = home;
    out_.reserve(24);
    xTaskCreatePinnedToCoreWithCaps([](void* self) { static_cast<Line*>(self)->run(); }, "line", 6 * 1024, this, 2, nullptr, 0, MALLOC_CAP_SPIRAM);
}

bool Line::send(const char* json)
{
    if (!on_) return false;
    char* copy = big(json, strlen(json));
    std::lock_guard<std::mutex> hold(lock_);
    if (!copy || out_.size() >= 24) { free(copy); return false; }
    out_.push_back(copy);
    return true;
}

bool Line::rest(int ms)
{
    for (; ms > 0; ms -= 100) {
        vTaskDelay(pdMS_TO_TICKS(100));
        if (Home h; door_->cable(h)) { home_ = h, refused_ = false, door_->keep(home_); return true; }
    }
    return false;
}

void Line::run()
{
    for (int tries = 0;;) {
        if (!home_.known() || !online()) { rest(500); continue; }
        char local[72];
        snprintf(local, sizeof local, strchr(home_.name, '.') ? "%s" : "%s.local", home_.name);
        const int64_t before = esp_timer_get_time();
        // where it was the last time, that is the quickest; if it has moved, its name still finds it
        for (const char* host : {home_.address, local}) {
            socket_ = host[0] ? dial(host) : -1;
            if (socket_ < 0) continue;
            const bool good = greet(socket_, host);
            if (good && strcmp(found_, home_.address)) put(home_.address, found_), door_->keep(home_);
            if (good) talk(socket_);
            close(socket_), socket_ = -1;
            if (good) break;
        }
        if (on_.exchange(false)) {
            ESP_LOGI(TAG, "the Mac is gone");
            door_->gone();
            while (!device_->tell("bye")) vTaskDelay(pdMS_TO_TICKS(50));
        }
        {
            std::lock_guard<std::mutex> hold(lock_);
            for (char* s : out_) free(s);
            out_.clear();
        }
        free(in_), in_ = nullptr, have_ = room_ = 0;
        if (refused_) ESP_LOGW(TAG, "my key does not fit");
        if (esp_timer_get_time() - before > 60'000'000) tries = 0;              // that one was good for a while
        const int most = int(sizeof PAUSES / sizeof *PAUSES) - 1;
        if (rest(refused_ ? LONG_PAUSE : PAUSES[tries < most ? tries : most])) tries = 0; else tries++;
    }
}

int Line::dial(const char* host)
{
    addrinfo want = {}, *found = nullptr;
    want.ai_family = AF_INET, want.ai_socktype = SOCK_STREAM;
    char port[8];
    snprintf(port, sizeof port, "%d", home_.port);
    if (getaddrinfo(host, port, &want, &found) || !found) return -1;
    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s >= 0) {
        fcntl(s, F_SETFL, O_NONBLOCK);                                          // or a Mac that sleeps would hold us up for a minute
        fd_set set;
        FD_ZERO(&set);
        FD_SET(s, &set);
        timeval t = {4, 0};
        int trouble = 0;
        socklen_t size = sizeof trouble;
        if (connect(s, found->ai_addr, found->ai_addrlen) && (errno != EINPROGRESS || select(s + 1, nullptr, &set, nullptr, &t) != 1 || getsockopt(s, SOL_SOCKET, SO_ERROR, &trouble, &size) || trouble)) close(s), s = -1;
        else inet_ntoa_r(reinterpret_cast<sockaddr_in*>(found->ai_addr)->sin_addr, found_, sizeof found_);
    }
    freeaddrinfo(found);
    if (s < 0) return s;
    fcntl(s, F_SETFL, 0);
    const int yes = 1;
    setsockopt(s, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof yes);
    patience(s, SO_SNDTIMEO, 5000), patience(s, SO_RCVTIMEO, 5000);
    return s;
}

bool Line::room(size_t size)
{
    if (size <= room_) return true;
    size_t want = room_ ? room_ : 4096;
    while (want < size) want *= 2;
    uint8_t* more = static_cast<uint8_t*>(heap_caps_realloc(in_, want, MALLOC_CAP_SPIRAM));
    if (!more) return false;
    in_ = more, room_ = want;
    return true;
}

bool Line::greet(int s, const char* host)
{
    static const char ABC[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    char text[320], nonce[25];
    for (int i = 0; i < 22; i++) nonce[i] = ABC[esp_random() & 63];             // sixteen bytes by chance, as text. The last letter carries only two bits of them
    nonce[21] = "AQgw"[esp_random() & 3], memcpy(nonce + 22, "==", 3);
    snprintf(text, sizeof text, "GET /live HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n", host, home_.port, nonce);
    have_ = 0;
    if (!room(4096) || !push(s, text, strlen(text))) return false;
    for (char* end = nullptr; !end;) {
        const int n = have_ < 2000 ? recv(s, in_ + have_, 2000 - have_, 0) : 0;
        if (n <= 0) return false;
        in_[have_ += size_t(n)] = 0;
        end = strstr(reinterpret_cast<char*>(in_), "\r\n\r\n");
        if (!end) continue;
        if (!strstr(reinterpret_cast<char*>(in_), " 101 ")) return false;       // somebody else lives there now
        const size_t used = size_t(end + 4 - reinterpret_cast<char*>(in_));
        memmove(in_, in_ + used, have_ -= used);                                // the first news may have come along already
    }
    snprintf(text, sizeof text, R"({"key":"%s","role":"robot"})", home_.key);
    return say(s, TEXT, text, strlen(text));
}

bool Line::say(int s, int kind, const char* text, size_t size)
{
    char* f = static_cast<char*>(heap_caps_malloc(size + 8, MALLOC_CAP_SPIRAM));
    if (!f || size > 65535) { free(f); return false; }
    const uint32_t mask = esp_random();                                         // the rules want that whoever calls scrambles its words with a number by chance
    size_t head = 2;
    f[0] = char(0x80 | kind), f[1] = char(0x80 | (size < 126 ? size : 126));
    if (size >= 126) f[2] = char(size >> 8), f[3] = char(size), head = 4;
    memcpy(f + head, &mask, 4), head += 4;
    for (size_t i = 0; i < size; i++) f[head + i] = char(text[i] ^ (mask >> i % 4 * 8));
    const bool good = push(s, f, head + size);
    free(f);
    return good;
}

// A part of a picture. The rules want every byte scrambled with some number, and here that number is zero: so all of it goes out from where it lies, without a copy
bool Line::show(int s, const Slice& p)
{
    const size_t size = sizeof p.head + p.size;
    uint8_t f[8 + sizeof p.head] = {0x80 | BYTES, 0x80 | 126, uint8_t(size >> 8), uint8_t(size)};
    if (size < 126 || size > 65535) return false;
    memcpy(f + 8, p.head, sizeof p.head);
    iovec both[] = {{f, sizeof f}, {const_cast<uint8_t*>(p.from), p.size}};      // in one go, so that they fill whole packets
    msghdr all = {};
    all.msg_iov = both, all.msg_iovlen = 2;
    const int gone = int(::sendmsg(s, &all, 0)) - int(sizeof f);
    return gone >= 0 && push(s, reinterpret_cast<const char*>(p.from) + gone, p.size - size_t(gone));
}

void Line::talk(int s)
{
    int pause = 50;                                                             // so often it looks whether there is something to send
    patience(s, SO_RCVTIMEO, pause), patience(s, SO_SNDTIMEO, 20'000);          // a bad minute of the Wi-Fi is no reason to hang up
    int64_t heard = esp_timer_get_time();
    while (frames()) {
        while (true) {
            char* next = nullptr;
            {
                std::lock_guard<std::mutex> hold(lock_);
                if (!out_.empty()) next = out_.front(), out_.erase(out_.begin());
            }
            if (!next) break;
            const bool good = say(s, TEXT, next, strlen(next));
            free(next);
            if (!good) return;
        }
        if (Home h; door_->cable(h)) { home_ = h, refused_ = false, door_->keep(home_); return; }
        if (Slice p; door_->slice(p)) {                                         // what he sees comes last, and between two parts there is room for what he says
            const int64_t begins = esp_timer_get_time();
            if (!show(s, p)) return;
            door_->sent(int(esp_timer_get_time() - begins));
        }
        if (const int next = door_->pause(); next != pause) patience(s, SO_RCVTIMEO, pause = next);
        if (!room(have_ + 1500)) return;
        const int n = recv(s, in_ + have_, room_ - have_, 0);
        if (n > 0) have_ += size_t(n), heard = esp_timer_get_time();
        else if (!n || (errno != EAGAIN && errno != EWOULDBLOCK) || esp_timer_get_time() - heard > SILENT) return;
    }
}

bool Line::frames()
{
    size_t at = 0;
    while (have_ - at >= 2) {
        const uint8_t* f = in_ + at;
        size_t head = 2, size = f[1] & 127;
        if (size == 126) { if (have_ - at < 4) break; size = size_t(f[2] << 8 | f[3]), head = 4; }
        else if (size == 127) { if (have_ - at < 10) break; size = size_t(f[6]) << 24 | size_t(f[7] << 16 | f[8] << 8 | f[9]), head = 10; }
        if (f[1] & 128 || size > MOST) return false;                            // nothing that the Mac would ever send
        if (have_ - at < head + size) { if (!room(at + head + size)) return false; break; }
        const char* body = reinterpret_cast<const char*>(f + head);
        const int kind = f[0] & 15;
        if (kind == TEXT) {
            if (!on_.exchange(true)) {
                refused_ = false;
                ESP_LOGI(TAG, "the Mac is there");
            }
            cJSON* m = flat(body, size) ? cJSON_ParseWithLength(body, size) : nullptr;
            if (m && door_->mine(m)) cJSON_Delete(m);
            else if (m) {
                for (int i = 0; !device_->news(m); i++) {                       // the box is full: the screen is busy, so wait a little
                    if (i == 100) { cJSON_Delete(m); break; }
                    vTaskDelay(pdMS_TO_TICKS(20));
                }
            }
        } else if (kind == PING) { if (!say(socket_, PONG, body, size < 125 ? size : 125)) return false; }
        else if (kind == CLOSE) { refused_ = size >= 2 && (f[head] << 8 | f[head + 1]) == 4401; return false; }
        at += head + size;
    }
    if (at) memmove(in_, in_ + at, have_ -= at);
    return true;
}

}  // namespace boop
