// memory.cpp - where LVGL gets its memory. The chip has two kinds: about 300 kB inside, fast and nearly used up by the voice and the Wi-Fi (19 kB are
// left while Boop waits for "Hi, Stack Chan"), and 8 MB beside it. Labels and buttons are small, so they would all go into the small one. Here they don't.
#include "esp_heap_caps.h"
#include "fast_memory.h"
#include "lvgl.h"

// "The least that was ever free" is the sum of what every region of the memory had in its worst moment. M5Stack keeps 64 kB inside the chip back for whoever
// asks for fast memory by name, and this region joins the others only after the start. To such a late one Espressif gives a worst moment of 0. So until
// 2026-12-29 the pulse left the reserve out: 39 kB at the least, while 114 were free. From here on all regions count anew, and together
void boop::count_memory() { heap_caps_monitor_local_minimum_free_size_start(); }

extern "C" {
void lv_mem_init() {}
void lv_mem_deinit() {}
void* lv_malloc_core(size_t size) { return heap_caps_malloc_prefer(size, 2, MALLOC_CAP_SPIRAM, MALLOC_CAP_DEFAULT); }
void* lv_realloc_core(void* p, size_t size) { return heap_caps_realloc_prefer(p, size, 2, MALLOC_CAP_SPIRAM, MALLOC_CAP_DEFAULT); }
void lv_free_core(void* p) { heap_caps_free(p); }
void lv_mem_monitor_core(lv_mem_monitor_t*) {}
lv_result_t lv_mem_test_core() { return LV_RESULT_OK; }
lv_mem_pool_t lv_mem_add_pool(void*, size_t) { return nullptr; }
void lv_mem_remove_pool(lv_mem_pool_t) {}
}
