// ear.cpp - his real ear on a simulated chip
//
// Does he hear his name, also while he talks himself? Does he notice when somebody stops talking?
//
// The numbers of the microphone go the way they go on the robot (afe_audio_engine.cc in ../../stackchan.patch), through the same files and through Espressif's real library:
//      own_voice.cc    takes his own voice out while he makes a sound, and makes the rest as loud as the listener wants it
//      Espressif       the listener for his name. It has to be as sure as KEEN
//      clean.h         takes the hum of the room out of what the cloud gets, with Espressif's noise filter
//      hum.h           Espressif's detector of voices. It hears what the cloud gets
// The sound lies in the pretend flash. ../ear.py puts it there: rooms that are made of numbers, and voices of the Mac. Built and started by ../../simulate.sh ear
#include "clean.h"
#include "hum.h"
#include "own_voice.h"

#include "esp_afe_config.h"
#include "esp_afe_sr_models.h"
#include "esp_ns.h"
#include "esp_partition.h"
#include "esp_system.h"
#include "esp_vad.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "model_path.h"
#include <cstdio>
#include <cstring>

using boop_robot::Clean;
using boop_robot::Hum;
using boop_robot::OwnVoice;

constexpr int CLOUD = 960;                                                      // so much goes to the cloud at a time, 60 ms

static void listen(void*)
{
    const esp_partition_t* const flash = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "assets");
    const void *names = nullptr, *sound = nullptr;
    esp_partition_mmap_handle_t h;
    ESP_ERROR_CHECK(esp_partition_mmap(flash, 0, 1 << 20, ESP_PARTITION_MMAP_DATA, &names, &h));
    ESP_ERROR_CHECK(esp_partition_mmap(flash, 1 << 20, 3 << 20, ESP_PARTITION_MMAP_DATA, &sound, &h));
    const int pieces = *static_cast<const int32_t*>(sound);                     // of 32 ms each. Behind it 12 bytes that say nothing
    const int16_t* const all = static_cast<const int16_t*>(sound) + 8;          // the microphone, and between its numbers what goes to the loudspeaker

    // ---- the same settings as in afe_audio_engine.cc
    OwnVoice* const own = boop_robot::own_voice();
    srmodel_list_t* const models = srmodel_load(names);
    afe_config_t* const c = afe_config_init("M", models, AFE_TYPE_SR, AFE_MODE_LOW_COST);
    c->aec_init = c->ns_init = c->agc_init = c->vad_init = false;
    c->wakenet_init = true, c->wakenet_model_name = esp_srmodel_filter(models, ESP_WN_PREFIX, nullptr), c->wakenet_model_name_2 = nullptr;
    c->memory_alloc_mode = AFE_MEMORY_ALLOC_MORE_PSRAM;
    const esp_afe_sr_iface_t* const afe = esp_afe_handle_from_config(c);
    esp_afe_sr_data_t* const data = afe->create_from_config(c);
    afe_config_free(c);
    Clean clean(ns_process, ns_pro_create(10, 1, 16000));
    Hum hum([](void* it, int16_t* piece) { return vad_process_with_trigger(static_cast<vad_handle_t>(it), piece) == VAD_SPEECH; }, vad_create_with_param(VAD_MODE_1, 16000, 30, Hum::VOICE, Hum::OVER));
    if (!own || afe->get_feed_chunksize(data) != OwnVoice::PIECE || afe->get_fetch_chunksize(data) != OwnVoice::PIECE) printf("STOP: Espressif's front end wants other pieces now\n"), esp_restart();
    afe->enable_wakenet(data);
    if (afe->set_wakenet_threshold(data, 1, OwnVoice::KEEN) != 1) printf("STOP: the listener takes no other certainty\n"), esp_restart();

    // ---- piece by piece
    static int16_t both[2 * OwnVoice::PIECE], cloud[CLOUD + OwnVoice::PIECE];
    char row[101];
    int n = 0, waits = 0, quiet = 1000;                                         // pieces since he has made a sound
    bool speaks = false;
    for (int i = 0; i < pieces; i++) {
        memcpy(both, all + size_t(i) * 2 * OwnVoice::PIECE, sizeof both);
        quiet++;
        for (int j = 0; j < OwnVoice::PIECE && quiet; j++) if (both[2 * j + 1]) quiet = 0;
        afe->feed(data, own->take(both, quiet < 19));                           // 0.6 seconds longer than he sounds, as on the robot
        if (const OwnVoice::Told told = own->tell(); told.pieces) boop_robot::tell(told);
        const afe_fetch_result_t* const r = afe->fetch_with_delay(data, 1);
        if (!r || r->ret_value != ESP_OK) printf("STOP: nothing came out of the front end\n"), esp_restart();
        if (r->wakeup_state == WAKENET_DETECTED) printf("NAME %d\n", i);
        memcpy(cloud + waits, r->data, sizeof(int16_t) * OwnVoice::PIECE), waits += OwnVoice::PIECE;
        if (waits >= CLOUD) {
            clean.takes(cloud, CLOUD), speaks = hum.speaks(cloud, CLOUD), waits -= CLOUD;
            memmove(cloud, cloud + CLOUD, sizeof(int16_t) * waits);
        }
        row[n++] = speaks ? 'S' : '.';
        if (n == 100 || i == pieces - 1) row[n] = 0, printf("ROW %d %s\n", i / 100, row), n = 0;
    }
    printf("DONE\n");
    fflush(stdout);
    vTaskDelay(20);
    esp_restart();
}

extern "C" void app_main() { xTaskCreatePinnedToCore(listen, "listen", 12 * 1024, nullptr, 8, nullptr, 0); }
