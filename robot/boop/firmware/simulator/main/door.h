// door.h - the simulator's door to the Mac: files come and go through the simulator itself (simcall), so there is no card in between
#pragma once
#include <cstdio>
#include <cstdlib>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

inline int door(int what, int a = 0, int b = 0, int c = 0)
{
    register int a2 asm("a2") = what;
    register int a3 asm("a3") = a;
    register int a4 asm("a4") = b;
    register int a5 asm("a5") = c;
    asm volatile("simcall" : "+r"(a2), "+r"(a3) : "r"(a4), "r"(a5) : "memory");
    return a2;
}
[[noreturn]] inline void leave(int code) { fflush(stdout); vTaskDelay(20); door(1, code); while (true) {} }
inline int open_file(const char* name, bool to_write) { return door(5, int(name), to_write ? 01 | 0100 | 01000 : 0, 0644); }

inline char* whole_file(const char* name)
{
    const int f = open_file(name, false);
    if (f < 0) return nullptr;
    size_t size = 0, room = 1 << 16;
    char* text = static_cast<char*>(malloc(room));
    for (int n; (n = door(3, f, int(text + size), int(room - size - 1))) > 0;) {
        size += size_t(n);
        if (room - size < 5000) text = static_cast<char*>(realloc(text, room *= 2));
    }
    door(6, f);
    text[size] = 0;
    return text;
}
