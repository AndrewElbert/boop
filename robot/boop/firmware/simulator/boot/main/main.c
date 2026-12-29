// main.c - a stand-in for a program on Boop, only for the simulator. It is built once and plays every part: the last sector of its slot, which
// nobody else uses, says in plain words who it is and what it does, for example "ours 2 valid again off". ../boot_test.py writes these words.
//   2        wait so many seconds                      valid    mark itself valid, as the plan says
//   crash    abort()                                   confirm  the same, but only if it is on trial: M5Stack's own program does it this way
//   hang     interrupts off and an endless loop        safe     safe_start(), with a trial of 5 seconds
//   loop     an endless loop with interrupts on        good     safe_fine() and safe_forget()
//   restart  restart by itself                         back     safe_go_back()
//   again    restart, until its third start since      switch   go to the other slot in ESP-IDF's usual way, with a new boot entry
//            the power came on                         off      the power goes off: the simulator ends
//   again-crash  safe_forget(), as after ten good minutes, and then a crash; until its eighth start, then the power goes off
//   /        what follows is for the starts when it is already valid, what comes before for all others
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_attr.h"
#include "esp_flash.h"
#include "esp_flash_chips/esp_flash_types.h"
#include "esp_ota_ops.h"
#include "esp_partition.h"
#include "esp_psram.h"
#include "esp_rom_sys.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "safe_start.h"
#include "soc/interrupts.h"
#include "soc/timer_group_reg.h"

static RTC_NOINIT_ATTR unsigned starts, starts_of[2];                           // since the power came on: they stay through a restart

static const char* state_name(const esp_partition_t* slot)
{
    static const char* const names[] = {"new", "trial", "valid", "bad", "aborted"};
    esp_ota_img_states_t s;
    return esp_ota_get_state_partition(slot, &s) != ESP_OK ? "no-entry" : s <= ESP_OTA_IMG_ABORTED ? names[s] : "undefined";
}

static const char* reason_name(void)
{
    switch (esp_reset_reason()) {
        case ESP_RST_POWERON: return "power";
        case ESP_RST_SW: return "restart";
        case ESP_RST_PANIC: return "crash";
        case ESP_RST_INT_WDT: return "interrupt-watchdog";
        case ESP_RST_TASK_WDT: return "task-watchdog";
        default: return "other";
    }
}

// ---------------------------------------------------------------- three things that the simulator does not do like the chip
// 1. The watchdogs are set up by ESP-IDF with the robot's settings. But the simulated ones only take settings over when bit 22 is written, as on
//    the smaller chips. The S3 has no such bit, so ESP-IDF never writes it, and without this no simulated watchdog would ever bite.
static void wake_watchdogs(void)
{
    for (int i = 0; i < 2; i++) {
        REG_WRITE(TIMG_WDTWPROTECT_REG(i), 0x50d83aa1);
        REG_SET_BIT(TIMG_WDTCONFIG0_REG(i), BIT(22));
        REG_WRITE(TIMG_WDTFEED_REG(i), 1);
        REG_WRITE(TIMG_WDTWPROTECT_REG(i), 0);
    }
}

// 2. After a bite the watchdog's wire stays up through the restart, so the next program would be bitten at once. This runs before that can happen.
__attribute__((constructor)) static void calm_watchdog(void)
{
    for (int cpu = 0; cpu < 2; cpu++) esp_rom_route_intr_matrix(cpu, ETS_TG1_WDT_LEVEL_INTR_SOURCE, ETS_INT_WDT_INUM);
    REG_WRITE(TIMG_INT_CLR_TIMERS_REG(1), BIT(2));
}

// 3. A door out of the simulator (simcall), the chip has none.
static void power_off(void)
{
    fflush(stdout), vTaskDelay(pdMS_TO_TICKS(500));                             // what was printed last needs a moment to get out
    register int a2 asm("a2") = 1;
    register int a3 asm("a3") = 0;
    asm volatile("simcall" : "+r"(a2), "+r"(a3) : : "memory");
}

void app_main(void)
{
    const esp_partition_t* me = esp_ota_get_running_partition();
    unsigned* mine = &starts_of[me->subtype == ESP_PARTITION_SUBTYPE_APP_OTA_1];
    if (esp_reset_reason() == ESP_RST_POWERON) starts = starts_of[0] = starts_of[1] = 0;
    starts++, ++*mine;

    char words[160] = "";
    esp_flash_default_chip->read_mode = SPI_FLASH_SLOWRD;                       // the simulated flash loses two bytes when the driver reads in the fast way
    esp_partition_read(me, me->size - 4096, words, sizeof words - 1);
    char *rest, *word = strtok_r(words, " ", &rest);
    const char* state = state_name(me);
    printf("START %s %s %s after %s, psram %u\n", me->label, word ? word : "nobody", state, reason_name(), (unsigned)esp_psram_get_size());
    if (starts > 14) printf("ENOUGH\n"), power_off();
    char* when_valid = word ? strchr(rest, '/') : NULL;
    if (when_valid && !strcmp(state, "valid")) rest = when_valid + 1;

    while (word && (word = strtok_r(NULL, " ", &rest)) && *word != '/') {
        printf("DO %s\n", word);
        if (atoi(word)) vTaskDelay(pdMS_TO_TICKS(1000 * atoi(word)));
        else if (!strcmp(word, "crash")) abort();
        else if (!strcmp(word, "hang")) { wake_watchdogs(); portDISABLE_INTERRUPTS(); while (true) {} }
        else if (!strcmp(word, "loop")) { wake_watchdogs(); while (true) {} }
        else if (!strcmp(word, "restart")) esp_restart();
        else if (!strcmp(word, "again")) { if (*mine < 3) esp_restart(); }
        else if (!strcmp(word, "again-crash")) { if (*mine > 7) power_off(); safe_forget(); abort(); }
        else if (!strcmp(word, "off")) power_off();
        else if (!strcmp(word, "valid")) ESP_ERROR_CHECK(esp_ota_mark_app_valid_cancel_rollback());
        else if (!strcmp(word, "confirm")) { if (!strcmp(state, "trial")) ESP_ERROR_CHECK(esp_ota_mark_app_valid_cancel_rollback()); }
        else if (!strcmp(word, "switch")) { ESP_ERROR_CHECK(esp_ota_set_boot_partition(esp_ota_get_next_update_partition(NULL))); esp_restart(); }
        else if (!strcmp(word, "safe")) safe_start(5);
        else if (!strcmp(word, "good")) safe_fine(), safe_forget();
        else if (!strcmp(word, "back")) safe_go_back();
        else printf("WRONG word: %s\n", word);
    }
}
