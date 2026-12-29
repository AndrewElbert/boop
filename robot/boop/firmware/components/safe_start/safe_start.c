// safe_start.c - see safe_start.h
#include "safe_start.h"

#include "esp_attr.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"

#define MARK 0xb00bb00c
enum { CRASHES = 5, RESTARTS = 8 };

static const char* TAG = "safe";
static RTC_NOINIT_ATTR struct { unsigned mark, row, all, quick; } scar;         // this memory stays through a crash and a restart, but not when the power goes off
static esp_reset_reason_t why;

static bool on_trial(void)
{
    esp_ota_img_states_t state;
    return esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK && state == ESP_OTA_IMG_PENDING_VERIFY;
}

static void on_purpose(void);

static void trial_over(void* nothing)
{
    if (!on_trial()) return;
    ESP_LOGE(TAG, "nobody says that this program is fine, so the other one is next");
    esp_unregister_shutdown_handler(on_purpose);
    esp_restart();                                                              // the start program takes the other one then
}

void safe_fine(void)
{
    scar.quick = 0;
    if (on_trial()) ESP_LOGI(TAG, "this program stays: %s", esp_err_to_name(esp_ota_mark_app_valid_cancel_rollback()));
}

static void on_purpose(void) { const unsigned n = scar.quick; safe_fine(), scar.quick = n; }

void safe_forget(void) { scar.row = 0; }

void safe_go_back(void)
{
    ESP_LOGE(TAG, "back to the other program, after %u crashes and %u restarts", scar.row, scar.quick);
    scar.row = scar.quick = 0;
    esp_unregister_shutdown_handler(on_purpose);
    esp_ota_mark_app_invalid_rollback_and_reboot();                             // comes back only if the other program has no good boot entry
    const esp_partition_t* other = esp_ota_get_next_update_partition(NULL);
    if (other && esp_ota_set_boot_partition(other) == ESP_OK) esp_restart();    // looks first if that program is whole
    ESP_LOGE(TAG, "there is no other program that could run, so this one goes on");
    esp_register_shutdown_handler(on_purpose);
}

void safe_start(int trial_seconds)
{
    why = esp_reset_reason();
    const bool crash = why == ESP_RST_PANIC || why == ESP_RST_INT_WDT || why == ESP_RST_TASK_WDT || why == ESP_RST_WDT;
    if (scar.mark != MARK || why == ESP_RST_POWERON) scar.mark = MARK, scar.row = scar.all = scar.quick = 0;
    if (crash) scar.row++, scar.all++;
    else if (why == ESP_RST_SW) scar.quick++;
    else if (why != ESP_RST_BROWNOUT) scar.row = scar.quick = 0;                // somebody pressed the button, or a computer did it through the cable
    esp_register_shutdown_handler(on_purpose);                                  // a crash does not come through there
    if (scar.row >= CRASHES || scar.quick >= RESTARTS) safe_go_back();

    const esp_task_wdt_config_t strict = {
        .timeout_ms = CONFIG_ESP_TASK_WDT_TIMEOUT_S * 1000, .idle_core_mask = (1 << portNUM_PROCESSORS) - 1, .trigger_panic = true};
    ESP_ERROR_CHECK_WITHOUT_ABORT(esp_task_wdt_reconfigure(&strict));

    if (on_trial()) {
        const esp_timer_create_args_t args = {.callback = trial_over, .name = "trial"};
        esp_timer_handle_t timer;
        ESP_ERROR_CHECK(esp_timer_create(&args, &timer));
        ESP_ERROR_CHECK(esp_timer_start_once(timer, trial_seconds * 1000000ull));
    }
}

int safe_row(void) { return (int)scar.row; }
int safe_all(void) { return (int)scar.all; }
esp_reset_reason_t safe_why(void) { return why; }
