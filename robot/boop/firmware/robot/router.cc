// router.cc - he goes to the strongest router of a home
//
// Many homes have several of them, and all have the same name.
// M5Stack's part for the Wi-Fi (78__esp-wifi-connect) has two habits. With one router they are good, with three they are not:
//   1. It notes the channel on which it met the router, and after a start it looks there and nowhere else. So he stays with the far one for ever, while the near one stands next to him.
//   2. It listens to all of them, puts the strongest first, and then asks only for "this name on this channel". Whoever answers first gets him. After his last six starts he was heard
//      with anything from -40 to -77, and at -63 he lost his line to the Mac about once a minute.
// For the second one it has a switch that nobody turns on, a note with the name remember_bssid: then it goes to exactly the one that was the strongest. It reads that note when it is made, and
// never again. Is the strongest one gone, or does it send him away? Then it listens again after ten seconds and takes the best of the others. tests/voice_router.cpp plays all of that.
#include "router.h"

#include <cstdio>

#include <nvs.h>

namespace boop_robot {
void forget_channel()
{
    nvs_handle_t notes;
    if (nvs_open("wifi", NVS_READWRITE, &notes) != ESP_OK) return;
    char key[20] = "channel";
    for (int i = 1; i <= 10; i++) nvs_erase_key(notes, key), snprintf(key, sizeof key, "channel%d", i);
    nvs_commit(notes), nvs_close(notes);
}

void strongest_router(const std::function<void()>& make)
{
    constexpr const char* NOTE = "remember_bssid";
    nvs_handle_t notes;
    uint8_t was = 0;
    if (nvs_open("wifi", NVS_READWRITE, &notes) != ESP_OK) return make();
    const bool had = nvs_get_u8(notes, NOTE, &was) == ESP_OK;
    nvs_set_u8(notes, NOTE, 1), nvs_commit(notes);
    make();
    if (had) nvs_set_u8(notes, NOTE, was);                                      // whichever program comes after this one finds the notes as they were
    else nvs_erase_key(notes, NOTE);
    nvs_commit(notes), nvs_close(notes);
}
}  // namespace boop_robot
