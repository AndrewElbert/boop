// boop_robot.h - where Boop's own program meets M5Stack's software.
//
// M5Stack's files call these functions at a few places (stackchan.patch shows all of them). Nobody has to wait here: whatever concerns the
// screen goes into the box of device.h. Before begin() they do nothing, so M5Stack's own menu and its apps stay as they were.
#pragma once
#include <cstdint>

#include "esp_lcd_panel_io.h"
#include "lvgl.h"

namespace boop_robot {

void start();                                               // the very first thing after the power comes on
void begin(lv_display_t* display, esp_lcd_panel_io_handle_t cable);          // Boop's face takes over the screen. Call it while LVGL is locked
bool on();                                                  // since then
void update();                                              // every 20 ms, always from the same task: the head, the lights, the battery, the light in the room

// what the talking part does
void status(const char* text);                              // M5Stack's line for the status: listening, speaking, standby, or a step of the start
void feel(const char* emotion);
void words(const char* who, const char* text);              // "user", "assistant" or "system"
void news(const char* text);                                // M5Stack's short notices, such as the Wi-Fi. "": there is no Wi-Fi here that it knows
void photo(bool on);                                        // a picture of the camera covers the screen
void remind(const char* what);                              // a reminder that the cloud has put into the robot itself
bool stranger();                                            // the cloud does not know this robot. true: the face tells it, and two taps bring M5Stack's program, which can pair it again
void chosen(const char* what, int percent);                 // somebody asked for this "light" or this "volume"

// what happens to the body
void finger(int count, int x, int y);                       // from the touch screen, again and again
bool needed();                                              // since the last question somebody touched it, or something will ring soon: do not switch off now
void nap(bool on);                                          // on battery: nobody has used it for five minutes
void voice(const int16_t* pcm, int n, int rate);            // on its way to the loudspeaker
void room(const int16_t* pcm, int n, int channels);         // from the microphone
void looked();                                              // the cloud has moved the head, so ours rests for a while
void colored();                                             // the same for the lights

struct BodyLock { BodyLock(); ~BodyLock(); };               // for motors, lights and reminders: two tasks use them

}  // namespace boop_robot
