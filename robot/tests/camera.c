// camera.c - the real driver of his camera (Espressif's, with our change from stackchan.patch) with a pretend chip around it. Built and run by test_camera.py.
// The pretend camera is the worst one there is: in a storm its bell for "a picture begins" rings at every single moment in which the chip allows an interrupt. That is how a gap of a few millionths of a
// second gets found. On the real robot it rang because of noise: until the camera sends pictures its outputs are off, and the wire hangs in the air.
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// ---------------------------------------------------------------- the words that the driver knows from its libraries
typedef int esp_err_t;
enum { ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_NO_MEM = 0x101, ESP_ERR_INVALID_ARG, ESP_ERR_INVALID_STATE };
#define ESP_CAM_CTRL_DVP_ENABLE 1
#define CONFIG_CAM_CTRL_DVP_TASK_STACK_SIZE 3072
#define CONFIG_CAM_CTRL_DVP_DMA_BUFFER_SIZE BUFFER
#define ESP_IDF_VERSION_VAL(a, b, c) ((a) << 16 | (b) << 8 | (c))
#define ESP_IDF_VERSION ESP_IDF_VERSION_VAL(6, 0, 0)
#define ESP_LOGE(tag, ...) (void)tag
#define ESP_LOGW(tag, ...) (void)tag
#define ESP_LOGI(tag, ...) (void)tag
#define ESP_LOGD(tag, ...) (void)tag
#define ESP_EARLY_LOGE(tag, ...) (void)tag
#define ESP_RETURN_ON_FALSE(a, err, tag, ...) do { if (!(a)) return err; } while (0)
#define ESP_RETURN_ON_ERROR(x, tag, ...) do { esp_err_t e_ = (x); if (e_) return e_; } while (0)
#define ESP_GOTO_ON_FALSE(a, err, to, tag, ...) do { if (!(a)) { ret = err; goto to; } } while (0)
#define ESP_GOTO_ON_ERROR(x, to, tag, ...) do { esp_err_t e_ = (x); if (e_) { ret = e_; goto to; } } while (0)
#define IRAM_ATTR
enum { MALLOC_CAP_8BIT = 1, MALLOC_CAP_INTERNAL = 2, MALLOC_CAP_DMA = 4, ESP_INTR_FLAG_LOWMED = 1, ESP_INTR_FLAG_IRAM = 2 };
static int kept;                                            // pieces of memory that nobody has given back yet
static void* heap_caps_calloc(size_t n, size_t size, int caps) { return kept++, calloc(n, size); }
static void* heap_caps_aligned_alloc(size_t align, size_t size, int caps) { return kept++, malloc(size); }
static void heap_caps_free(void* p) { kept -= p != NULL, free(p); }

typedef struct esp_cam_ctlr_t esp_cam_ctlr_t;
typedef esp_cam_ctlr_t* esp_cam_ctlr_handle_t;
typedef struct { void* buffer; size_t buflen, received_size; } esp_cam_ctlr_trans_t;
typedef struct { bool (*on_get_new_trans)(esp_cam_ctlr_handle_t, esp_cam_ctlr_trans_t*, void*); bool (*on_trans_finished)(esp_cam_ctlr_handle_t, esp_cam_ctlr_trans_t*, void*); } esp_cam_ctlr_evt_cbs_t;
struct esp_cam_ctlr_t {
    esp_err_t (*enable)(esp_cam_ctlr_t*), (*start)(esp_cam_ctlr_t*), (*stop)(esp_cam_ctlr_t*), (*disable)(esp_cam_ctlr_t*), (*del)(esp_cam_ctlr_t*);
    esp_err_t (*register_event_callbacks)(esp_cam_ctlr_t*, const esp_cam_ctlr_evt_cbs_t*, void*);
    void *get_internal_buffer, *get_buffer_len, *alloc_buffer, *format_conversion;
};
typedef struct { int vsync_io, xclk_io; } esp_cam_ctlr_dvp_pin_config_t;
typedef int cam_clock_source_t;
typedef struct {
    int ctlr_id, clk_src, input_data_color_type; uint32_t h_res, v_res, xclk_freq; bool pin_dont_init, pic_format_jpeg, external_xtal; const esp_cam_ctlr_dvp_pin_config_t* pin;
} esp_cam_ctlr_dvp_config_t;
static esp_err_t esp_cam_ctlr_dvp_init(int id, cam_clock_source_t clock, const esp_cam_ctlr_dvp_pin_config_t* p) { return ESP_OK; }
static uint32_t color_hal_pixel_format_fourcc_get_bit_depth(int color) { return 16; }

// ---------------------------------------------------------------- the pretend chip
static jmp_buf crashed, idle;
static const char* why = "";
static void crash(const char* what) { why = what, longjmp(crashed, 1); }

typedef int gpio_num_t;
enum { GPIO_NUM_NC = -1 };
enum { GPIO_INTR_DISABLE, GPIO_INTR_POSEDGE, GPIO_INTR_NEGEDGE };
static struct { void (*call)(void*); void* with; bool on; int type; } pin;
static bool storm;
static int locked;
static bool ringing;                                        // the interrupt runs right now
static void edge(void)                                      // the bell: a picture begins, or it is only noise
{
    if (!pin.call || !pin.on || pin.type != GPIO_INTR_NEGEDGE || locked) return;
    ringing = true, pin.call(pin.with), ringing = false;
}
static int esp_rom_printf(const char* words, ...) { if (ringing) crash("the interrupt prints. Its words lie in the flash, and that may be off right now"); return 0; }
static void now(void) { if (storm) edge(); }                // right now, in the worst moment
typedef int portMUX_TYPE;
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(m) (now(), locked++, (void)(m))
#define portEXIT_CRITICAL(m) (locked--, now(), (void)(m))
static esp_err_t gpio_install_isr_service(int how) { return ESP_OK; }
static esp_err_t gpio_set_intr_type(gpio_num_t n, int type) { return now(), pin.type = type, now(), ESP_OK; }
static esp_err_t gpio_isr_handler_add(gpio_num_t n, void (*call)(void*), void* with) { return pin.call = call, pin.with = with, pin.on = true, now(), ESP_OK; }              // yes, the real one switches it on, too
static esp_err_t gpio_isr_handler_remove(gpio_num_t n) { return now(), pin.on = false, pin.call = NULL, ESP_OK; }
static esp_err_t gpio_intr_enable(gpio_num_t n) { return pin.on = true, now(), ESP_OK; }
static esp_err_t gpio_intr_disable(gpio_num_t n) { return now(), pin.on = false, ESP_OK; }

typedef int BaseType_t;
enum { pdFALSE, pdTRUE, pdPASS = 1, configMAX_PRIORITIES = 25 };
#define portMAX_DELAY 0xffffffffu
#define portYIELD_FROM_ISR() (void)0
typedef struct { int n, room; size_t size; uint8_t what[8][8]; } Queue;
typedef Queue* QueueHandle_t;
typedef void* TaskHandle_t;
static int full;                                            // so many messages found no room
static QueueHandle_t xQueueCreate(int room, size_t size) { Queue* q = calloc(1, sizeof *q); return now(), kept++, q->room = room, q->size = size, q; }
static void vQueueDelete(QueueHandle_t q) { now(), kept--, free(q), now(); }
static BaseType_t xQueueSendFromISR(QueueHandle_t q, const void* what, BaseType_t* wake)
{
    if (!q) crash("the interrupt writes to a queue that is not there yet");
    if (q->n == q->room) return full++, pdFALSE;
    return memcpy(q->what[q->n++], what, q->size), *wake = pdTRUE, pdPASS;
}
static int steps;                                           // in a storm its task never finds rest, so after so many steps we go on
static BaseType_t xQueueReceive(QueueHandle_t q, void* what, uint32_t patience)
{
    if (!q->n || !steps--) longjmp(idle, 1);                // its task would sleep now
    return memcpy(what, q->what[0], q->size), memmove(q->what[0], q->what[1], sizeof q->what[0] * (size_t)(--q->n)), pdPASS;
}
static int uxQueueMessagesWaiting(QueueHandle_t q) { return q->n; }
static struct { void (*run)(void*); void* with; } task;
static BaseType_t xTaskCreate(void (*run)(void*), const char* name, int stack, void* with, int rank, TaskHandle_t* handle) { return now(), task.run = run, task.with = with, *handle = &task, now(), pdPASS; }
static void vTaskDelete(TaskHandle_t t) { now(), task.run = NULL; }
static void work(void) { steps = 200; if (task.run && !setjmp(idle)) task.run(task.with); }     // its task runs until there is nothing left to do

#define DMA_DESCRIPTOR_BUFFER_MAX_SIZE 4095
#define DMA_DESCRIPTOR_BUFFER_OWNER_DMA 1
typedef struct dma_descriptor_s { struct { uint32_t size : 12, length : 12, reserved : 4, err_eof : 1, reserved29 : 1, suc_eof : 1, owner : 1; } dw0; void* buffer; struct dma_descriptor_s* next; } dma_descriptor_t;
typedef struct Channel { bool there, on; const dma_descriptor_t* to; } *gdma_channel_handle_t;
typedef struct { int unused; } gdma_event_data_t;
typedef struct { int direction; } gdma_channel_alloc_config_t;
typedef struct { bool auto_update_desc, owner_check; } gdma_strategy_config_t;
typedef struct { size_t max_data_burst_size; bool access_ext_mem; } gdma_transfer_config_t;
typedef struct { bool (*on_recv_eof)(gdma_channel_handle_t, gdma_event_data_t*, void*); } gdma_rx_event_callbacks_t;
#define GDMA_MAKE_TRIGGER(a, b) 0
#define CAM_V_SYNC_IDX 0
static struct { struct { struct { uint32_t dscr_bf0; } in; } channel[5]; } GDMA;
static struct Channel wire;
static bool (*strip_there)(gdma_channel_handle_t, gdma_event_data_t*, void*);
static void* strip_with;
static esp_err_t gdma_new_ahb_channel(const gdma_channel_alloc_config_t* c, void* tx, gdma_channel_handle_t* rx) { return now(), wire = (struct Channel){true}, *rx = &wire, ESP_OK; }
static esp_err_t gdma_connect(gdma_channel_handle_t c, int to) { return now(), ESP_OK; }
static esp_err_t gdma_apply_strategy(gdma_channel_handle_t c, const gdma_strategy_config_t* how) { return now(), ESP_OK; }
static esp_err_t gdma_config_transfer(gdma_channel_handle_t c, const gdma_transfer_config_t* how) { return now(), ESP_OK; }
static esp_err_t gdma_get_channel_id(gdma_channel_handle_t c, int* id) { return now(), *id = 0, ESP_OK; }
static esp_err_t gdma_register_rx_event_callbacks(gdma_channel_handle_t c, const gdma_rx_event_callbacks_t* calls, void* with) { return now(), strip_there = calls->on_recv_eof, strip_with = with, ESP_OK; }
static esp_err_t gdma_disconnect(gdma_channel_handle_t c) { return now(), ESP_OK; }
static esp_err_t gdma_del_channel(gdma_channel_handle_t c) { return now(), c->there = c->on = false, ESP_OK; }
static esp_err_t gdma_reset(gdma_channel_handle_t c) { return now(), c->on = false, ESP_OK; }
static esp_err_t gdma_start(gdma_channel_handle_t c, intptr_t to) { return now(), c->to = (const dma_descriptor_t*)to, c->on = true, ESP_OK; }
static esp_err_t gdma_stop(gdma_channel_handle_t c) { return now(), c->on = false, ESP_OK; }

typedef struct { struct { uint32_t cam_vs_eof_en; } cam_ctrl; struct { uint32_t cam_rec_data_bytelen; } cam_ctrl1; bool on; } lcd_cam_dev_t;
typedef struct { lcd_cam_dev_t* hw; } cam_hal_context_t;
typedef struct { int port, cam_data_width; bool bit_swap_en, byte_swap_en; } cam_hal_config_t;
static lcd_cam_dev_t LCD_CAM;
#define HAL_FORCE_MODIFY_U32_REG_FIELD(where, field, v) (where).field = (v)
static void cam_hal_init(cam_hal_context_t* h, const cam_hal_config_t* c) { now(), h->hw = &LCD_CAM; }
static void cam_hal_deinit(cam_hal_context_t* h) { now(), h->hw->on = false; }
static void cam_ll_reset(lcd_cam_dev_t* d) { now(), d->on = false; }
static void cam_ll_fifo_reset(lcd_cam_dev_t* d) { now(); }
static void cam_ll_start(lcd_cam_dev_t* d) { now(), d->on = true; }
static void cam_hal_stop_streaming(cam_hal_context_t* h) { now(), h->hw->on = false; }
static void esp_rom_gpio_connect_in_signal(int pin_number, int signal, bool turned) { now(); }
static void esp_rom_delay_us(int us) { now(); }

#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wpointer-to-int-cast"
#include DRIVER
#pragma clang diagnostic pop

// ---------------------------------------------------------------- what he shows it, and who takes the pictures
enum { WIDE = 320, HIGH = 240, WHOLE = WIDE * HIGH * 2 };
static uint8_t shown[WHOLE], whole[WHOLE];
static size_t at, next_at;                                  // where in its picture the camera is, and which strip should come next
static bool takes;                                          // he wants a small picture, so he takes the strips himself
static int strips, wrong, late, done, places, asked;
bool boop_strip(const uint8_t* from, size_t where, size_t size)
{
    if (!where) next_at = 0;
    strips++, wrong += where != next_at || where + size > WHOLE || memcmp(from, shown + where, size) != 0, next_at = where + size;
    return takes;
}
void boop_late(void) { late++; }
static bool give(esp_cam_ctlr_handle_t c, esp_cam_ctlr_trans_t* t, void* with) { asked++; if (places) t->buffer = whole, t->buflen = WHOLE; return false; }
static bool take(esp_cam_ctlr_handle_t c, esp_cam_ctlr_trans_t* t, void* with) { done += t->received_size == WHOLE, places--; return false; }

static void strip(void)                                     // the camera fills the next part of the driver's buffer, whether it was read or not
{
    if (!wire.on || !LCD_CAM.on || at >= WHOLE) return;
    for (bool last = false; !last; wire.to = wire.to->next) {
        const size_t size = wire.to->dw0.size;
        for (size_t i = 0; i < size; i++) ((uint8_t*)wire.to->buffer)[i] = at + i < WHOLE ? shown[at + i] : 0;
        at += size, last = wire.to->dw0.suc_eof;
    }
    strip_there(&wire, NULL, strip_with);
}
static void bell(void) { edge(), at = 0, work(); }          // this ends the picture before, and begins a new one
static void rows(int lags, int until)                       // what is in it. lags: so many strips come before its task gets to them. until: it breaks off after so many bytes
{
    static uint32_t dice = 7;
    for (int i = 0; i < WHOLE; i++) dice = dice * 1103515245u + 12345u, shown[i] = (uint8_t)(dice >> 16);
    for (int k = 0; at < WHOLE && wire.on && (int)at < until; k++) { strip(); if (k % (lags + 1) == lags) work(); }
    work();
}
static void picture(int lags) { bell(), rows(lags, WHOLE); }

static int bad;
static void check(const char* name, bool ok, int a, int b) { bad += !ok, printf(ok ? "ok    %s\n" : "WRONG %s (%d, %d)\n", name, a, b); }
static esp_cam_ctlr_handle_t begin(void)
{
    static const esp_cam_ctlr_dvp_pin_config_t pins = {46, GPIO_NUM_NC};
    const esp_cam_ctlr_dvp_config_t how = {.h_res = WIDE, .v_res = HIGH, .input_data_color_type = 1, .pin_dont_init = true, .external_xtal = true};
    const esp_cam_ctlr_evt_cbs_t calls = {give, take};
    esp_cam_ctlr_handle_t c = NULL;
    if (esp_cam_ctlr_dvp_init_ext(0, 0, &pins) || esp_cam_new_dvp_ctlr_ext(&how, &c)) return NULL;
    return c->register_event_callbacks(c, &calls, NULL) || c->enable(c) || c->start(c) ? NULL : c;
}
static void end(esp_cam_ctlr_handle_t c) { c->stop(c), c->disable(c), c->del(c); }

int main(void)
{
    volatile int round = 0;
    storm = true;
    if (setjmp(crashed)) return printf("WRONG a picture begins while the driver starts: the chip goes on (%s)\n", why), 1;
    for (; round < 3; round++) {
        esp_cam_ctlr_handle_t c = begin();
        if (!c) break;
        places = 2, work(), work(), end(c);
    }
    check("a picture begins while the driver starts, works or ends: the chip goes on, three times", round == 3 && !kept && !pin.call, round, kept);
    storm = false, places = 0, asked = done = strips = 0;

    esp_cam_ctlr_handle_t c = begin();
    check("the driver is ready for the first picture", c && pin.on && pin.type == GPIO_INTR_NEGEDGE, pin.on, pin.type);
    picture(0), picture(0);
    check("nobody has room for a picture: it asks each time, and takes none", asked == 2 && !strips && !done, asked, strips);

    const int parts = WHOLE / 3840 / (BUFFER >= 16384 ? 2 : 1);               // the driver makes its half of the buffer smaller until a picture is a whole number of them
    places = 1, takes = false, picture(0), bell();
    check("he does not want this one: he sees every strip once, in the right order, and the whole picture goes to the slow memory", done == 1 && strips == parts && !wrong && !memcmp(whole, shown, WHOLE), strips, wrong);
    places = 1, takes = true, strips = done = 0, memset(whole, 0, WHOLE), picture(0), bell();
    int touched = 0;
    for (int i = 0; i < WHOLE; i++) touched += whole[i] != 0;
    check("he wants a small one: he gets every strip, and nothing of the whole picture goes to the slow memory", done == 1 && strips == parts && !wrong && !touched && !late, strips, touched);
    places = 1, strips = done = 0, picture(1), bell();
    check("his task comes too late to every second strip: it tells him so", done == 1 && late > 0 && late <= parts / 2, late, done);
    places = 2, late = wrong = strips = done = 0, bell(), rows(0, WHOLE / 2), bell();         // the driver hands over one old strip more. sight.h throws away what does not go on from the top to the bottom (eyes_sight.cpp)
    check("a picture breaks off in the middle: nobody gets it", !done && wrong <= 1 && next_at < WHOLE, done, wrong);
    wrong = strips = 0, rows(0, WHOLE), bell();
    check("and the next one is whole", done == 1 && !wrong && strips == parts, done, wrong);
    places = 1, done = 0, bell(), bell(), bell(), wrong = strips = 0, rows(0, WHOLE), bell();
    check("the bell rings three times without a picture (a bad moment on the wire): the next one is whole all the same", done == 1 && !wrong && strips == parts, done, wrong);
    places = 1, done = 0, bell();
    for (int i = 0; i < 6; i++) edge();
    work(), wrong = strips = 0, rows(0, WHOLE), bell();
    check("it rings six times while its task can't run (the flash is being erased): some of it gets lost, and it goes on", done == 1 && full > 0 && !wrong && strips == parts, done, full);
    end(c);
    check("at the end all memory is given back", !kept && !pin.call && !task.run, kept, pin.on);
    return bad != 0;
}
