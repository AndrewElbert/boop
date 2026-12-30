// boop_robot.h - a stand-in for main/talk.cpp
// What M5Stack's sound service calls in our program. The real one brings the screens and the body with it
#pragma once
#include <cstdint>

namespace boop_robot {
struct Answer;
void voice(const int16_t* pcm, int n, int rate);
void gentle(int16_t* pcm, int n, int volume);
void room(const int16_t* pcm, int n, int channels);
bool breathless();
void answered(const Answer& a);
void finished(bool yes);
void chosen(const char* what, int percent);
void called(bool they_go_on, int ms);
void ding();
}  // namespace boop_robot
