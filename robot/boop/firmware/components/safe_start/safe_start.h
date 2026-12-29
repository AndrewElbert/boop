// safe_start.h - the way back.
//
// Boop has room for two programs, and M5Stack's original stays in the other place. Whatever ours does, nobody should have to know what a cable or a
// terminal is: the original comes back by itself.
//
//   on trial             at its first start a program is on trial. It has so many seconds to call safe_fine(). When it crashes before, or the power goes off,
//                        or nobody calls, the start program (bootloader) takes the original
//   a stuck task         is a crash, and not only a complaint on the console
//   5 crashes in a row   bring the original back. "In a row" means: nobody has called safe_forget() between them
//   8 quick restarts     the same, when a program restarts again and again without ever being fine
//
// ../../simulator/boot_test.py plays all of it, and a lot more, on a simulated chip with the robot's real bootloader. Plain C, so that its stand-in can use it.
#pragma once
#include "esp_system.h"

#ifdef __cplusplus
extern "C" {
#endif

void safe_start(int trial_seconds);         // the first line of app_main. It may restart into the original
void safe_fine(void);                       // it has run for a minute: the trial is over. A restart on purpose counts as fine, too
void safe_forget(void);                     // it has run well for a long time: old crashes are forgotten
void safe_go_back(void);                    // to the original, and it stays there. Comes back only if there is no other program that could run

int safe_row(void);                         // crashes in a row
int safe_all(void);                         // crashes since the power came on
esp_reset_reason_t safe_why(void);          // why it started this time

#ifdef __cplusplus
}
#endif
