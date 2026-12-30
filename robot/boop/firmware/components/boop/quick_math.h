#pragma once
// sinf, cosf, floorf and ceilf for our own files: CMakeLists.txt puts this in front of each of them. The preview in the browser has the usual ones, and the pictures are the same.
// The library's sine is exact for every angle, also for 5000. Above 201 it multiplies with 200 digits of 2/pi for that, more than a thousand steps. Boop's waves are sinf(clock * 5), and his
// clock runs for 52 minutes before it begins anew, so nearly all of them went that way. Here whole turns come off first, in two parts: the first has so few digits that nothing gets rounded.
// The result is at most 0.000002 beside the exact one, for every angle that his clock can make. The gaps between two such angles are a thousand times as wide.
// The library's floor and ceil take the number apart bit by bit. The chip has one instruction that cuts off what stands behind the point.
#include <cmath>
static inline float whole_turns_off(float a) { const float n = a * 0.15915494f, k = float(int(n + (n < 0 ? -0.5f : 0.5f))); return (a - k * 6.28125f) - k * 0.0019353072f; }
static inline float quick_sinf(float a) { return sinf(a > 3.2f || a < -3.2f ? whole_turns_off(a) : a); }
static inline float quick_cosf(float a) { return cosf(a > 3.2f || a < -3.2f ? whole_turns_off(a) : a); }
static inline float quick_floorf(float v) { const int i = int(v); return float(i - (v < float(i))); }
static inline float quick_ceilf(float v) { const int i = int(v); return float(i + (v > float(i))); }
#define sinf quick_sinf
#define cosf quick_cosf
#define floorf quick_floorf
#define ceilf quick_ceilf
