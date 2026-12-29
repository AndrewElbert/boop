// look.cpp - see look.h
#include "look.h"

#include <cmath>

namespace boop {

//                 light  back      eye       eye_low   line      cheek     wool      spark     puff      tear      card      card2     text      quiet
const Look DAY =   {true,  0xFFF0DD, 0xFFFFFF, 0xD5E4FF, 0x232845, 0xFF5C7C, 0xC4D1FF, 0xFFB21E, 0xB9C3DC, 0x56B3FF, 0xFFFFFF, 0xFBDDBE, 0x232845, 0x5C6180};
const Look NIGHT = {false, 0x0B0E16, 0xFFFFFF, 0xD5E4FF, 0xF4F7FF, 0xFF6F91, 0xE9EEFF, 0xFFDC6B, 0xE8EEF8, 0x7CC8FF, 0x171C29, 0x222A3C, 0xF6F8FC, 0x95A1B8};

// The job colors are made for a dark screen. On cream they are too pale for letters, so each one has a stronger brother.
static const Ink BY_DAY[][2] = {
    {tint::BLUE, 0x1F63C6}, {tint::ORANGE, 0xBA4700}, {tint::TEAL, 0x00785E}, {tint::VIOLET, 0x6A45DB}, {tint::PINK, 0xBE1F60}, {tint::GREEN, 0x237A32}, {tint::YELLOW, 0x966000}, {tint::RED, 0xC9302E},
    {tint::PLAIN, 0x4A5178}, {tint::SUN, 0xC07000}, {tint::MOON, 0x6A6FB0}, {tint::CLOUD, 0x6F7C98}, {tint::SNOW, 0x3F7ACB},
};

static float brightness(Ink c)                                                  // 0 to 1, the way eyes see it: green counts most, blue hardly
{
    auto part = [c](int shift) { return powf(float(c >> shift & 255) / 255, 2.2f); };
    return 0.2126f * part(16) + 0.7152f * part(8) + 0.0722f * part(0);
}

float contrast(Ink a, Ink b)
{
    const float x = brightness(a) + 0.05f, y = brightness(b) + 0.05f;
    return x > y ? x / y : y / x;
}

Ink Look::tone(Ink c) const
{
    if (light) for (auto& t : BY_DAY) if (t[0] == c) return t[1];
    for (int i = 0; i < 30 && contrast(c, light ? back : card) < 4.6f; i++) c = mix(c, light ? 0x000000 : 0xFFFFFF, 0.06f);       // colors from the brain, such as those of the trains
    return c;
}

}  // namespace boop
