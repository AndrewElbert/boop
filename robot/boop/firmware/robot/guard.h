// guard.h - Boop's side of the way back to M5Stack's original (components/safe_start): when is this program fine, and when was it good?
//
//   after one minute           the trial of a new version is over, if the talking part does its work
//   3 crashes in a row         for ten minutes it stays without the line to the Mac: what comes in from outside is the most likely reason
//   after ten good minutes     old crashes are forgotten. After three in a row it takes twenty, so that a Mac that makes it crash again still brings the original back
#pragma once
#include <cstdint>

namespace boop_robot::guard {

void start();                                               // before anything else. It may restart into the original
void update(int64_t now);                                   // from time to time, with the microseconds since the start
bool careful();                                             // it has crashed often: begin without the Mac

int crashes();                                              // since the power came on
const char* reason();                                       // why it started this time: power, restart, crash, stuck, weak, cable, button
const char* build();                                        // "1 4548664": the version, and the state of the source it was built from

}  // namespace boop_robot::guard
