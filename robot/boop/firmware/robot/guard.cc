// guard.cc - see guard.h
#include "guard.h"

#include "application.h"
#include "boop_robot.h"
#include "build.h"
#include "esp_log.h"
#include "safe_start.h"

namespace boop_robot::guard {
namespace {
constexpr int64_t SECOND = 1000000, FINE = 60 * SECOND, GOOD = 600 * SECOND;
constexpr int TRIAL = 180, CAREFUL = 3;                     // seconds; crashes

// The installer looks for this at a fixed place in the file, so it can tell our program from M5Stack's
extern "C" const __attribute__((section(".rodata_custom_desc"), used)) char boop_mark[64] = "BOOP " BOOP_VERSION " " BOOP_BUILD;
}  // namespace

void start()
{
    safe_start(TRIAL);
    ESP_LOGI("boop", "Boop %s, started after: %s, crashes: %d in a row, %d since the power came on", build(), reason(), safe_row(), safe_all());
}

void update(int64_t now)
{
    static bool fine = false, good = false;
    if (!fine && now > FINE) {
        fine = true;
        if (on()) Application::GetInstance().Schedule(safe_fine);               // when the talking part comes to do it, it works, too
        else safe_fine();                                                       // M5Stack's menu is open
    }
    static const int64_t enough = careful() ? 2 * GOOD : GOOD;
    if (!good && now > enough) good = true, safe_forget();
}

bool careful() { return safe_row() >= CAREFUL; }
int crashes() { return safe_all(); }
const char* build() { return boop_mark + 5; }

const char* reason()
{
    switch (safe_why()) {
        case ESP_RST_POWERON: return "power";
        case ESP_RST_SW: return "restart";
        case ESP_RST_PANIC: return "crash";
        case ESP_RST_INT_WDT: case ESP_RST_TASK_WDT: case ESP_RST_WDT: return "stuck";
        case ESP_RST_BROWNOUT: return "weak";                                   // not enough power: a thin cable, or the motors pulled too hard
        case ESP_RST_USB: return "cable";
        default: return "button";
    }
}

}  // namespace boop_robot::guard
