// voice_router.cpp - three routers with one name: to which one does he go? M5Stack's part for the Wi-Fi as it is (wifi_manager.cc and what it needs), our router.cc, and the pretend home of voice_router.h
// Every round is a start of its own, so it gets a program of its own: ./router <round>
#include "voice_router.h"

namespace {
int wrong = 0;
void check(bool ok, const std::string& text) { std::printf("%s%s\n", ok ? "ok    " : "WRONG ", text.c_str()), wrong += !ok; }

constexpr int FAR = 1, MIDDLE = 2, NEAR = 3;
void start(bool ours)
{
    const auto make = [] { WifiManager::GetInstance().Initialize(WifiManagerConfig()); };
    if (ours) boop_robot::forget_channel(), boop_robot::strongest_router(make);
    else make();
    WifiManager::GetInstance().StartStation();
}
int after(int seconds, int wanted)                                              // so many seconds until he is with that one, or -1
{
    for (int t = 0; t < seconds * 10; t++, vTaskDelay(10)) if (WifiManager::GetInstance().IsConnected() && air.at == wanted) return t / 10;
    return -1;
}

void round(const std::string& which)
{
    notes = {{"ssid", "Home"}, {"password", "secret"}, {"channel", "10"}};
    air.home = {{FAR, -63, 10}, {MIDDLE, -61, 10}, {NEAR, -41, 10}};            // as in a home with three routers, and the far one is the quickest
    if (which == "alone") {
        start(false);
        check(after(20, FAR) >= 0, "the pretend home does what the real one did: M5Stack's software alone goes to the router that answers first, with -63 instead of -41");
    } else if (which == "near") {
        start(true);
        const int s = after(20, NEAR);
        check(s >= 0 && s < 6, "with ours he goes to the strongest one (" + std::to_string(s) + " seconds after the start)");
        check(!notes.count("remember_bssid") && notes["ssid"] == "Home" && notes["password"] == "secret", "  nothing of that stays in his notes, and he still knows this home");
        vTaskDelay(6000);
        check(air.at == NEAR, "  a minute later he is still there");
    } else if (which == "own") {
        notes["remember_bssid"] = "0";
        start(true);
        check(after(20, NEAR) >= 0 && notes["remember_bssid"] == "0", "had somebody set that switch before, it stands again as it did");
    } else if (which == "channel") {
        air.home[2].channel = 1;
        start(true);
        check(after(20, NEAR) >= 0, "the strongest one is on another channel than the one in his notes: he finds it all the same");
    } else if (which == "gone") {
        start(true), after(20, NEAR), air.power(NEAR, false);
        const int s = after(60, MIDDLE);
        check(s >= 0 && s < 30, "somebody pulls its plug: " + std::to_string(s) + " seconds later he is with the best of the others");
        air.power(NEAR, true), vTaskDelay(1000), air.power(MIDDLE, false);
        check(after(60, NEAR) >= 0, "  that one goes, too: back to the strongest");
    } else if (which == "full") {
        air.home[2].full = true;
        start(true);
        const int s = after(60, MIDDLE);
        check(s >= 0 && s < 30, "the strongest one sends him away: " + std::to_string(s) + " seconds after the start he is with the next one");
    } else {
        check(false, "there is no round with the name " + which);
    }
}
}  // namespace

int main(int, char** words)
{
    World world(1);
    timers.ring = true;
    start_task(&timers, [] { timers.work(); });
    start_task(&air, [] { air.work(); });
    round(words[1]);
    std::fflush(stdout), std::_Exit(wrong != 0);
}
