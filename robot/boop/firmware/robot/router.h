// router.h - he goes to the strongest router of a home. See router.cc
#pragma once
#include <functional>

namespace boop_robot {
void forget_channel();                                      // at every start, before anybody asks for the Wi-Fi
void strongest_router(const std::function<void()>& make);   // around the line where M5Stack's software makes its part for the Wi-Fi
}  // namespace boop_robot
