// quick_line.cc - the lines to the cloud, without their two waits
//
// 1. A small piece that shall go out waits until the one before it has arrived. That is an old rule of the net (Nagle), made for slow cables. The cloud is a
//    quarter of a second away, so it would hear every word late, and most of all the last one. The keys for a line end with three such pieces, too: with the rule that
//    takes 0.56 seconds, and 0.26 without it (measured from the Mac on 2026-12-30). So every line with keys may send at once, from its first piece on.
// 2. For every talk both sides agree on new keys, and the certificates are checked: two trips and a lot of work for the chip. For five minutes the
//    cloud remembers the last ones, when he shows the ticket that it gave him.
//
// M5Stack's network part calls esp_tls_conn_new_sync(), and that calls mbedtls_ssl_set_bio() as soon as both sides are connected. The linker sends the two calls here first
// (components/boop/CMakeLists.txt).
#include <atomic>
#include <cstring>
#include <memory>

#include "esp_tls.h"
#include "lwip/sockets.h"
#include "mbedtls/net_sockets.h"
#include "mbedtls/ssl.h"

extern "C" int __real_esp_tls_conn_new_sync(const char* host, int length, int port, const esp_tls_cfg_t* settings, esp_tls_t* line);

namespace {
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
struct Ticket {
    char host[64] = "";
    int port = 0;
    esp_tls_client_session_t* session = nullptr;
    ~Ticket() { if (session) esp_tls_free_client_session(session); }
};
std::atomic<Ticket*> last{nullptr};                                             // whoever opens a line takes it out, so two of them never use the same one
#endif
}  // namespace

extern "C" void __real_mbedtls_ssl_set_bio(mbedtls_ssl_context* ssl, void* wire, mbedtls_ssl_send_t* send, mbedtls_ssl_recv_t* receive, mbedtls_ssl_recv_timeout_t* patience);
extern "C" void __wrap_mbedtls_ssl_set_bio(mbedtls_ssl_context* ssl, void* wire, mbedtls_ssl_send_t* send, mbedtls_ssl_recv_t* receive, mbedtls_ssl_recv_timeout_t* patience)
{
    const int yes = 1;
    if (wire && send == mbedtls_net_send) setsockopt(static_cast<mbedtls_net_context*>(wire)->fd, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof yes);       // a line of the net, and not the keys of a Wi-Fi
    __real_mbedtls_ssl_set_bio(ssl, wire, send, receive, patience);
}

extern "C" int __wrap_esp_tls_conn_new_sync(const char* host, int length, int port, const esp_tls_cfg_t* settings, esp_tls_t* line)
{
    if (!settings || settings->timeout_ms) return __real_esp_tls_conn_new_sync(host, length, port, settings, line);          // somebody else, with his own ideas
    esp_tls_cfg_t mine = *settings;
    mine.timeout_ms = 6000;                                                     // the net is gone: do not wait for ever
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
    std::unique_ptr<Ticket> ticket(last.exchange(nullptr));
    if (ticket && ticket->port == port && int(strlen(ticket->host)) == length && !strncmp(ticket->host, host, size_t(length))) mine.client_session = ticket->session;
#endif
    const int open = __real_esp_tls_conn_new_sync(host, length, port, &mine, line);
    if (open != 1) return open;
#ifdef CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS
    if (auto fresh = std::make_unique<Ticket>(); length < int(sizeof fresh->host)) {
        memcpy(fresh->host, host, size_t(length)), fresh->port = port, fresh->session = esp_tls_get_client_session(line);
        if (fresh->session) delete last.exchange(fresh.release());
    }
#endif
    return open;
}
