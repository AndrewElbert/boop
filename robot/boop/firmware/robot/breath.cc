// breath.cc - breath.h on the chip
//
// It reads from the scheduler's clocks who had the first half, and for how long. simulator/main/talk.cpp runs this file as it is.
#include "breath.h"

#include <atomic>
#include <mutex>

#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/idf_additions.h"
#include "freertos/task.h"

namespace boop_robot {
namespace {
constexpr const char* NAMES[Breath::WHO] = {"nobody", "audio_input", "main", "wifi", "tiT", "esp_timer", "line", "audio_afe"};          // tiT is the net. It works on both halves
std::atomic<TaskHandle_t> tasks[Breath::WHO];               // from 2 on: the microphone's own task needs nobody to find it
Breath breath;                                              // only the microphone's task asks it
std::mutex door;                                            // for its minute, which the pulse takes away
}  // namespace

bool breathless()
{
    const int64_t now = esp_timer_get_time();
    if (!breath.due(now)) return breath.rests(now);
    Breath::Clocks has = {ulTaskGetIdleRunTimeCounterForCore(0)};
    for (int i = 1; i < Breath::WHO; i++) {
        TaskStatus_t t{};
        if (const TaskHandle_t task = i == 1 ? xTaskGetCurrentTaskHandle() : tasks[i].load()) vTaskGetInfo(task, &t, pdFALSE, eReady);
        has[i] = t.ulRunTimeCounter;
    }
    bool out;
    { std::lock_guard<std::mutex> hold(door); out = breath.out(now, has); }
    if (out) vTaskDelay(1);                                 // whoever has waited gets a turn at once
    return breath.rests(now);
}

Breath::Minute tightest()
{
    for (int i = 2; i < Breath::WHO; i++) tasks[i] = xTaskGetHandle(NAMES[i]);                     // it looks through all tasks, so not twice a second
    std::lock_guard<std::mutex> hold(door);
    return breath.tell();
}
}  // namespace boop_robot

extern "C" void esp_task_wdt_isr_user_handler()             // the watchdog has just named who waits in vain, and starts him anew in a moment. The Mac reads this from the cable
{
    using namespace boop_robot;
    esp_rom_printf("task_wdt: the first half of the chip looked %d ms ago. Percent of the half second before that: %s %d", int((esp_timer_get_time() - breath.seen()) / 1000), NAMES[0], breath.last(0));
    for (int i = 1; i < Breath::WHO; i++) esp_rom_printf(", %s %d", NAMES[i], breath.last(i));
    esp_rom_printf("\n");
}
