// steps.h - what Boop dances: the steps of both dances, pose by pose. How he does them stands in dance.cpp, the only file that needs this one.
//
// One line is one pose, and it begins with the count at which he has to be in it: 1, 2, 3 ... are the beats of the song as dancers count them, and 1.5 is the moment between two of them.
// The steps were read off videos, picture by picture: for the Renegade the version that TikTok knows, for Corvette Corvette the one of the man who made it up.
// He has a very big head and short arms, so a hand that is "in front of the chin" at a dancer is a bit lower or further out here. What has to be right is the moment, the side and the shape.
#pragma once
#include "stage.h"

namespace boop {
namespace {

// He looks at us, so his right hand is on the left of the screen. Here "a" is always what is on the left of the screen, and "b" what is on the right.
// Everything is measured in units of him: standing he is 100 high. (0, 0) is the middle of his hips, and y goes down.
enum Glove : uint8_t { FIST, OPEN, FLAT, PEACE, BEAK, PAW };                    // PEACE: two fingers up. BEAK: thumb and fingers shut, like a mouth. PAW: it hangs from the wrist
enum Way : uint8_t { HIT, GLIDE };                                              // he snaps into the pose, and swings back a little after the count; or he flows into it
enum Extra : uint8_t { PLAIN = 0, LEFT = 1, RIGHT = 2, CLAP = 4,                // small lines fly away from the hand on this side, or from between his hands
                       WHEEL = 8, DICE = 16, THROW = 32,                        // he has a steering wheel in his hands, two dice in the one on the right, and he throws them
                       BLOW_LEFT = 64, BLOW_RIGHT = 128 };                      // stars fly off the palm on this side
constexpr Eyes WINK = Eyes(SUNGLASSES + 1);                                     // one eye open, and the other one shut
struct Hand {
    float x, y;                                                                 // from the middle between his shoulders
    Glove glove = FIST;
    float bend = 1;                                                             // 1: the elbow is outside and low, -1: inside or high, 0: a straight arm
    float turn = 0;                                                             // degrees that the wrist adds to the direction of the arm
    float near = 1;                                                             // bigger than 1: the hand comes towards us
    bool behind = false;                                                        // behind his head and his body
};
struct Stand { float x = 0, down = 0, lean = 0, tilt = 0, turn = 0, bow = 0; }; // his hips to the side; how deep he is in his knees; degrees that the body and the head lean to the right; -1: the body stands sideways, its front to the left; 1: he bends forward, to us
struct Feet { float a = -9, b = 9, up = 0; };                                   // up: so high is the foot on the right in the air
struct Key {
    float at, takes;                                                            // at this count he has to be there, and so many counts the way takes
    Way way;
    Hand a, b;
    Stand stand;
    float yaw, pitch;                                                           // his head: the real one, and the one on the screen
    Eyes eyes = OPEN_EYES;
    float mouth = 0;
    int extra = PLAIN;
    Feet feet = {};
    float shake_x = 0, shake_y = 0, shakes = 0;                                 // while he holds the pose the hand on the right goes round: so wide, so high, so many times in a count
};
struct Part { float at; Ink stage, light; float bounce = 1; };                  // from this count on the stage and his lights have these colors, and so much the beat moves him: his knees, and the light on his body when the bass hits

// ---------------------------------------------------------------- the Renegade: 149 beats a minute, 37 counts
constexpr Key RENEGADE_KEYS[] = {
    {0, 1, GLIDE, {-25, 14}, {25, 14}, {}, 0, 0},                                                                                                             // the song has begun: he finds the beat
    {.5f, .8f, GLIDE, {-30, 18, OPEN}, {38, -8, OPEN}, {-2, 1, 4}, 6, 0},                                                                                     // the woah: one arm swings up and out
    {1, .35f, HIT, {-3, -2}, {7, 21, FIST, 0}, {0, 5, -4, -3}, -3, 6, OPEN_EYES, .6f, LEFT},                                                                  //           a fist under the chin, the other arm shot straight down. He holds it for a whole count
    {2.25f, .3f, GLIDE, {-17, 14, OPEN}, {19, 14, OPEN}, {0, 0}, 0, 0},                                                                                       // the clap: down, open
    {2.6f, .35f, GLIDE, {-32, 11, OPEN}, {38, -9, OPEN}, {0, -1, 2}, 4, 2},                                                                                   //           one hand low, one high
    {3, .35f, HIT, {-4, 3, FLAT}, {4, 3, FLAT}, {0, 4}, 0, -5, HAPPY_EYES, 0, CLAP},                                                                          //           clap
    {3.5f, .5f, GLIDE, {-26, 20}, {39, -8, OPEN}, {2, 0, 2}, 5, 0},                                                                                           // the eight: one hand flies up
    {4, .35f, HIT, {-26, 20}, {-9, 14}, {-2, 3, -5}, -6, -3},                                                                                                 //           and cuts down across the body
    {4.3f, .25f, GLIDE, {-26, 20}, {-4, 0}, {0, 3, 0}, 2, 0},                                                                                                 //           goes up again in front of the chest
    {4.55f, .25f, HIT, {-26, 20}, {38, 10}, {3, 4, 6}, 12, 0, OPEN_EYES, 0, RIGHT},                                                                           //           and whips out
    {5, .4f, GLIDE, {-26, 19}, {40, -7, OPEN, -.5f, 40}, {4, 0, 6}, 16, 0},                                                                                   // the wave: it begins in the fingers on the right,
    {5.5f, .4f, GLIDE, {-27, 18}, {52, -3, OPEN, 0, -15}, {5, -1, 4}, 20, 2},                                                                                 //           goes along the arm,
    {5.95f, .4f, GLIDE, {-33, 11, OPEN, -1, -50}, {51, 4, OPEN, 0, 20}, {-1, 1, -4}, 2, 0},                                                                   //           across the shoulders: the other elbow pops up,
    {6.3f, .3f, GLIDE, {-51, 0, OPEN, 0}, {51, 1, OPEN, 0}, {-2, 0, -2}, -6, 3, HAPPY_EYES, .3f},                                                             //           and out at the other hand
    {6.6f, .3f, HIT, {17, -7, FLAT}, {-17, -5, FLAT}, {0, 4}, 0, -3, OPEN_EYES, 0, CLAP},                                                                     // the X in front of the chin,
    {7, .3f, HIT, {-6, -21, FLAT, 1, 10}, {6, -21, FLAT, 1, -10}, {0, 0}, 0, 3, SHUT_EYES},                                                                   //           both hands up, the face is hidden,
    {7.5f, .3f, HIT, {14, 4, FLAT, 1.2f}, {-14, 8, FLAT, 1.2f}, {0, 4}, 0, -4},                                                                               //           one arm drops flat onto the other,
    {8, .35f, HIT, {-36, -14, OPEN, 1, 10, 1.25f}, {36, -14, OPEN, 1, -10, 1.25f}, {0, 1}, 0, 3, OPEN_EYES, .8f, LEFT | RIGHT},                               //           and stop!
    {8.6f, .4f, GLIDE, {-21, 1}, {30, 7}, {0, 0, -2}, 0, 4},
    {9, .35f, HIT, {-9, 0}, {53, 0, FIST, 0}, {1, 4, -5, -3}, 6, 6, OPEN_EYES, .4f, RIGHT, {-15, 17}},                                                        // punch to the side, and he leans away from it,
    {9.5f, .4f, HIT, {-7, 5}, {-20, -10, FIST, -1}, {0, 3, -8, 4}, 14, 8, SHUT_EYES, 0, PLAIN, {-15, 17}},                                                    //           and the arm swings over in front of the mouth
    {10.2f, .6f, GLIDE, {-17, 14, OPEN}, {21, 14, OPEN}, {0, 8}, 0, -5, OPEN_EYES, 0, PLAIN, {-13, 13}},                                                      // the snap: down,
    {10.6f, .4f, GLIDE, {-27, -4}, {28, -4}, {0, 2}, 0, 2, OPEN_EYES, 0, PLAIN, {-13, 13}},                                                                   //           up,
    {11, .35f, HIT, {-38, -24}, {38, -24}, {0, -2}, 0, 8, HAPPY_EYES, .3f, LEFT | RIGHT, {-13, 13}},                                                          //           snap the fingers,
    {11.5f, .5f, GLIDE, {-26, 4}, {28, 4}, {0, 2}, 0, 2},                                                                                                     //           down
    {12, .35f, HIT, {-26, 10}, {27, 10}, {0, 3}, 2, 0},                                                                                                       // fists at the waist
    {12.6f, .6f, GLIDE, {-30, 9}, {31, 9}, {0, 5, 3, 1, 0, .7f}, 6, -6},                                                                                      // front and side: the head goes first, forward and down,
    {13, .4f, GLIDE, {-31, 7}, {33, 7}, {-1, 6, 5, 3, 0, 1}, 9, -8},
    {13.5f, .5f, GLIDE, {-30, 8}, {32, 7}, {4, 3, -4, -7, 0, .3f}, -10, 0},
    {14, .4f, HIT, {-29, 8}, {31, 6}, {9, 4, -14, -8}, -20, 4, HAPPY_EYES, .2f},                                                                              //           then over to the left, and the hips the other way
    {14.5f, .5f, GLIDE, {-39, -14, OPEN}, {39, -15, OPEN}, {1, 0, -4, -3}, -7, 4},                                                                            // the cross: both hands swing up,
    {15, .35f, HIT, {17, -12, FLAT}, {-17, -10, FLAT}, {-2, 3, -4}, -5, -4, SHUT_EYES, 0, CLAP, {-9, 9, 7}},                                                  //           X in front of the face, and one leg goes up,
    {15.6f, .6f, GLIDE, {-21, 20, FLAT}, {23, 20, FLAT}, {-2, 1, -3}, -4, -5, OPEN_EYES, 0, PLAIN, {-9, 14, 12}},                                             //           kicks back, and everything is wiped away
    {16.1f, .4f, GLIDE, {-27, 16, FLAT}, {28, 16, FLAT}, {0, -1}, -4, 5},
    {16.5f, .35f, HIT, {-47, 9, FLAT, 0}, {-27, 14, FLAT}, {5, 3, 8, 3}, -18, 0, OPEN_EYES, .4f, LEFT, {-18, 9}},                                             // both hands push something away to the left, and that foot taps,
    {17, .5f, GLIDE, {-25, 12, FLAT}, {5, 13, FLAT}, {-1, 1}, -10, 2, OPEN_EYES, 0, PLAIN, {-16, 9}},
    {17.5f, .35f, HIT, {-48, 1, FLAT, 0}, {-28, 6, FLAT}, {5, 4, 8, 3}, -20, 3, OPEN_EYES, .4f, LEFT, {-19, 9}},                                              //           twice, and now higher
    {18, .4f, GLIDE, {-31, 6, OPEN}, {-6, 7, OPEN}, {2, 5}, -8, -3, OPEN_EYES, 0, PLAIN, {-19, 9}},                                                           // both hands scoop up on the left,
    {18.4f, .4f, GLIDE, {-41, -15, OPEN}, {-12, -14, OPEN}, {4, 1, -3}, -10, 4, HAPPY_EYES},
    {18.7f, .3f, GLIDE, {-33, -29, OPEN}, {24, -33, OPEN}, {7, 0, -4, -2}, -8, 8, HAPPY_EYES},                                                                //           go over the head
    {19, .3f, HIT, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {11, 0, -9, -4}, -10, 6, HAPPY_EYES, .3f},                          //           and behind it, and the hips go out
    {19.5f, .5f, GLIDE, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {-2, 4, 3, 3}, 6, 2, HAPPY_EYES, .3f},
    {20, .5f, GLIDE, {-37, -4, OPEN}, {37, -4, OPEN}, {0, 1}, 0, 0},
    {20.6f, .5f, GLIDE, {-27, 19}, {28, -9}, {-1, 0, -4}, 0, 4},                                                                                              // one fist is thrown forward,
    {21, .35f, HIT, {-27, 19}, {25, -15, FIST, 1, 0, 1.65f}, {2, 3, 4}, 10, 0, OPEN_EYES, .5f, RIGHT},
    {21.6f, .5f, GLIDE, {-28, -9}, {27, 19}, {1, 0, 4}, 0, 4},                                                                                                //           then the other
    {22, .35f, HIT, {-25, -15, FIST, 1, 0, 1.65f}, {27, 19}, {-2, 3, -4}, -10, 0, OPEN_EYES, .5f, LEFT},
    {22.5f, .5f, GLIDE, {-26, 20}, {8, 7}, {1, 2, 4}, 12, 2},
    {23, .35f, HIT, {-30, 21, FLAT, 0}, {1, -21, FLAT, 1}, {4, 7, 9, 11}, 24, -8, SHUT_EYES},                                                                 // dab
    {24, .5f, GLIDE, {-24, 20, OPEN}, {25, 19, OPEN}, {0, 0}, 4, 0},
    {24.5f, .5f, GLIDE, {-10, 1}, {30, 9}, {0, 5}, 0, -2, OPEN_EYES, 0, PLAIN, {-13, 13}},                                                                    // the punch once more
    {25, .35f, HIT, {-9, 0}, {53, -1, FIST, 0}, {1, 4, -5, -3}, 6, 9, OPEN_EYES, .4f, RIGHT, {-15, 17}},
    {25.5f, .4f, HIT, {-7, 5}, {-20, -10, FIST, -1}, {0, 3, -8, 4}, 14, 9, SHUT_EYES, 0, PLAIN, {-15, 17}},
    {26, .5f, GLIDE, {-13, 7, OPEN}, {14, 7, OPEN}, {0, 5}, 0, -4},                                                                                           // both hands come up at the sides of the chin
    {26.6f, .4f, GLIDE, {-31, -9, OPEN}, {32, -9, OPEN}, {0, 1}, 0, 2},
    {27, .4f, HIT, {-15, -22, OPEN, 1, 12, 1.1f}, {15, -22, OPEN, 1, -12, 1.1f}, {-3, 3, -3, -9}, -14, -3, SHUT_EYES},                                        //           and in front of the face,
    {27.35f, .4f, GLIDE, {-15, -23, OPEN, 1, 12, 1.1f}, {15, -23, OPEN, 1, -12, 1.1f}, {0, -2, 0, 0}, 0, 13, SHUT_EYES},                                      //           and the head goes round once behind them: from the left over the top to the right
    {27.7f, .4f, GLIDE, {-15, -22, OPEN, 1, 12, 1.1f}, {15, -22, OPEN, 1, -12, 1.1f}, {3, 2, 3, 9}, 14, 0, SHUT_EYES},
    {28.1f, .4f, GLIDE, {-37, -9, OPEN}, {37, -9, OPEN}, {1, 3}, 3, -4, HAPPY_EYES, .3f},
    {28.5f, .4f, GLIDE, {-27, 18}, {15, -3, FLAT}, {0, 5}, 4, 0},                                                                                             // a hand comes to the mouth,
    {29, .35f, HIT, {-27, 19}, {34, -8, FLAT, 1, 40}, {-2, 1, -2, 3}, 10, 2, HAPPY_EYES},                                                                     //           then beside the cheek,
    {29.5f, .5f, GLIDE, {-27, 19}, {41, -5, FLAT, 1, 40, 1.2f}, {2, 1, 4}, 14, 0, SHUT_EYES, .5f, BLOW_RIGHT},                                                //           and he blows something off his palm
    {30.1f, .6f, GLIDE, {-27, 16}, {36, 16, OPEN}, {0, 3}, 2, 0},
    {30.5f, .4f, HIT, {-34, -8, FLAT, 1, -40}, {27, 19}, {2, 1, 2, -3}, -10, 2, HAPPY_EYES},                                                                  //           the same on the other side
    {31, .5f, GLIDE, {-41, -5, FLAT, 1, -40, 1.2f}, {27, 19}, {-2, -1, -4}, -14, 0, SHUT_EYES, .5f, BLOW_LEFT},
    {31.6f, .6f, GLIDE, {-34, 16, OPEN}, {27, 18}, {0, 1}, -2, 0},
    {32, .5f, GLIDE, {-46, 0, OPEN}, {46, 0, OPEN}, {0, 0}, 0, 4},                                                                                            // four times the hips: out to the right and tall on the beat, and between two of them he sinks. Hands behind the head,
    {32.5f, .45f, GLIDE, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {-4, 9, 3, 2}, 5, -3, OPEN_EYES, 0, PLAIN, {-9, 15}},
    {33, .35f, HIT, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {12, -1, -12, -2}, -14, 6, HAPPY_EYES, .3f, PLAIN, {-9, 15}},      //           one,
    {33.5f, .4f, GLIDE, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {-4, 7, 3, 2}, 5, -3, HAPPY_EYES, 0, PLAIN, {-9, 15}},
    {34, .35f, HIT, {-24, -26, FLAT, 1.4f, 0, 1, true}, {24, -26, FLAT, 1.4f, 0, 1, true}, {12, -1, -12, -2}, -14, 6, HAPPY_EYES, .3f, PLAIN, {-9, 15}},      //           two,
    {34.5f, .5f, GLIDE, {-42, -6, OPEN}, {42, -7, OPEN}, {-3, 7, 2}, 4, -3, OPEN_EYES, 0, PLAIN, {-9, 15}},
    {35, .35f, HIT, {15, 16, FLAT}, {-15, 14, FLAT}, {12, 0, -11, -1}, -12, -5, OPEN_EYES, .3f, CLAP, {-9, 15}},                                              //           arms crossed: three,
    {35.5f, .5f, GLIDE, {-20, 8, OPEN}, {22, 8, OPEN}, {-3, 7, 2}, 4, 0, OPEN_EYES, 0, PLAIN, {-9, 15}},
    {36, .35f, HIT, {-22, 17, FLAT, 1.3f}, {22, 17, FLAT, 1.3f}, {12, -1, -11, -2}, -12, 4, HAPPY_EYES, .3f, LEFT | RIGHT, {-9, 15}},                         //           hands on the hips: four
    {36.5f, .5f, GLIDE, {-41, -6, OPEN}, {22, 17, FLAT, 1.3f}, {-3, 6, 2}, 4, 0, OPEN_EYES, 0, PLAIN, {-9, 15}},
    {37, .4f, HIT, {-24, -26, FLAT, 1.4f, 0, 1, true}, {22, 17, FLAT, 1.3f}, {13, 0, -12, -4}, -15, 7, WINK, .25f, PLAIN, {-9, 15}},                          // and stay like that
};
constexpr Part RENEGADE_PARTS[] = {{-99, 0x2A1F5C, 0x8FB8FF}, {5.4f, 0x2A1F5C, 0x8FB8FF, .3f}, {8.5f, 0x123F5A, 0x5CF0D0}, {11, 0x123F5A, 0x5CF0D0, .3f}, {12.4f, 0x123F5A, 0x5CF0D0}, {16.3f, 0x561E50, 0xFF7AC2},
    {24.7f, 0x1D3270, 0x7FA8FF}, {31, 0x1D3270, 0x7FA8FF, 0}, {32.1f, 0x5E2A1E, 0xFFB04A, 0}};                        // from 31 on the song has no bass, and his hips do it all

// ---------------------------------------------------------------- Corvette Corvette: 141 beats a minute, 35 counts
constexpr Key CORVETTE_KEYS[] = {
    {0, 1, GLIDE, {-10, -39, FIST}, {10, -39, FIST}, {0, 1}, 0, -8, OPEN_EYES, 0, PLAIN, {-12, 12}},                                                          // he holds his cap and waits
    {3.5f, .5f, GLIDE, {-8, -14, OPEN}, {12, -14, OPEN}, {0, 4}, 0, -8, OPEN_EYES, 0, PLAIN, {-12, 12}},
    {4, .35f, HIT, {9, 6}, {34, 6, OPEN}, {1, 3, -7, -4}, -5, 7, OPEN_EYES, .3f, RIGHT, {-14, 10}},                                                           // the recoil: one arm across the chest, the other flies out
    {4.4f, .4f, GLIDE, {13, 7}, {44, 9, OPEN}, {2, 2, -10, -4}, -7, -4, OPEN_EYES, 0, PLAIN, {-14, 10}},
    {5, .5f, GLIDE, {10, 20}, {29, 19}, {0, 2}, 0, -2, OPEN_EYES, 0, PLAIN, {-13, 11}},
    {5.5f, .5f, GLIDE, {-9, 21}, {4, 19}, {0, 0}, 0, 0, OPEN_EYES, 0, PLAIN, {-12, 12}},
    {6, .45f, GLIDE, {-34, 12, OPEN}, {-13, 3, OPEN}, {-2, 5, -4}, -6, -2, OPEN_EYES, 0, PLAIN, {-12, 12}},
    {6.5f, .35f, HIT, {-17, 7}, {17, 7}, {0, 5}, 0, -4, OPEN_EYES, .3f, WHEEL, {-12, 12}},                                                                    // he drives: hands on the wheel,
    {7, .45f, GLIDE, {-12, 19}, {12, -5}, {-6, 4, -8, -4}, -18, 0, OPEN_EYES, .4f, WHEEL, {-12, 12}},                                                         //           left,
    {7.5f, .45f, GLIDE, {-13, -4}, {13, 18}, {6, 3, 8, 4}, 16, 0, OPEN_EYES, .4f, WHEEL, {-12, 12}},                                                          //           right,
    {8, .45f, GLIDE, {-14, 17}, {14, -3}, {-4, 4, -6, -3}, -14, 0, HAPPY_EYES, .5f, WHEEL, {-12, 12}},                                                        //           left
    {8.5f, .35f, HIT, {14, 8}, {33, 15}, {4, 3, 5, -12}, 6, 0, HAPPY_EYES, .5f, RIGHT, {-12, 12}},                                                            // pulls back,
    {9, .5f, GLIDE, {-31, 13, OPEN}, {-23, 7, OPEN}, {-1, 1, 0, -8, -1}, -12, 0, HAPPY_EYES, .3f, PLAIN, {-7, 7}},                                            // turns to the side,
    {9.5f, .5f, GLIDE, {-20, 19}, {-12, 20}, {0, -1, 2, -8, -1}, -6, 2, OPEN_EYES, 0, PLAIN, {-5, 5}},
    {10, .5f, GLIDE, {-40, 6, PAW, -1}, {-32, 9, PAW, -1}, {-7, 10, 4, -16, -1}, -2, -3, HAPPY_EYES, .2f, PLAIN, {-6, 6}},
    {10.5f, .35f, HIT, {-40, -9, PAW, 1}, {-31, -6, PAW, 1}, {17, 4, -25, -4, -1}, -14, 6, HAPPY_EYES, .7f, PLAIN, {-6, 6}},                                  // and his behind goes back: one,
    {11, .5f, GLIDE, {-37, 0, PAW, 1}, {-29, 3, PAW, 1}, {-7, 10, 5, -17, -1}, -2, -3, HAPPY_EYES, .4f, PLAIN, {-6, 6}},
    {11.5f, .35f, HIT, {-40, -9, PAW, 1}, {-31, -6, PAW, 1}, {17, 4, -25, -4, -1}, -14, 6, HAPPY_EYES, .7f, PLAIN, {-6, 6}},                                  //           two
    {12, .5f, GLIDE, {-35, 0, PAW, 1}, {-27, 2, PAW, 1}, {-6, 9, 4, -14, -1}, -2, -2, HAPPY_EYES, .4f, PLAIN, {-6, 6}},
    {12.5f, .5f, GLIDE, {-24, 20}, {-17, 7}, {2, 0, 2}, 4, 6, OPEN_EYES, .5f, PLAIN, {-7, 9}},
    {13, .35f, HIT, {-25, 20}, {-25, 13, FLAT, -.6f}, {-6, 4, -5}, -14, 5, HAPPY_EYES, .6f, LEFT, {-21, 6}},                                                  // he pushes something away to the left, with a step,
    {13.5f, .5f, GLIDE, {-36, 19, OPEN}, {38, 19, OPEN}, {-9, 0}, -8, 8, OPEN_EYES, .9f, PLAIN, {-21, 2}},
    {14, .4f, GLIDE, {-32, 21, OPEN}, {33, 21, OPEN}, {-11, 0}, -6, 1, OPEN_EYES, 0, PLAIN, {-20, -3}},
    {14.5f, .35f, HIT, {25, 13, FLAT, -.6f}, {25, 20}, {-8, 4, 5}, 14, -6, OPEN_EYES, 0, RIGHT, {-20, -3}},                                                   //           and to the right
    {15, .5f, GLIDE, {17, 19}, {28, 20}, {-2, 3, 3, 3}, 10, -6, OPEN_EYES, 0, PLAIN, {-16, 12}},
    {15.5f, .5f, GLIDE, {-38, 19, OPEN}, {32, 20, OPEN}, {1, 0}, 4, -5, OPEN_EYES, 0, PLAIN, {-9, 11}},
    {16, .4f, GLIDE, {-33, 21, OPEN}, {30, 21, OPEN}, {1, 0}, 0, -5},
    {16.6f, .5f, GLIDE, {-6, 8, FLAT}, {8, 8, FLAT}, {0, 1}, 2, -4, OPEN_EYES, .3f},                                                                          // he rubs his hands
    {17, .3f, GLIDE, {-4, 8, FLAT}, {6, 7, FLAT}, {0, 1, 2}, 6, -5, HAPPY_EYES, .3f, PLAIN, {}, 5, 2, 2},
    {18, .4f, GLIDE, {-4, 19}, {5, 18}, {-1, 1, 3}, 8, -2, OPEN_EYES, .3f},
    {18.5f, .35f, HIT, {-2, 21}, {36, 14}, {-3, 1, 7}, 14, 0, OPEN_EYES, .4f, DICE, {-10, 12}, 1.5f, 2.5f, 2},                                                // he shakes two dice,
    {19, .5f, GLIDE, {-4, 21}, {31, 16}, {-4, 7, 12, 2}, 18, -5, OPEN_EYES, .4f, DICE, {-10, 12}, 1.5f, 2.5f, 2},
    {19.5f, .5f, GLIDE, {-5, 21}, {37, 12}, {-3, -1, 8}, 14, 6, OPEN_EYES, .6f, DICE, {-10, 12}, 1.5f, 2.5f, 2},
    {20, .5f, GLIDE, {-5, 21}, {24, 17}, {-1, 0, 3}, 4, 6, OPEN_EYES, .3f},
    {20.5f, .35f, HIT, {-34, -5, OPEN, 1, 8}, {34, -5, OPEN, 1, -8}, {0, -2}, 0, 7, OPEN_EYES, .9f, LEFT | RIGHT},                                            // his hands talk: blah,
    {21, .2f, HIT, {-34, -7, BEAK, 1, 8}, {34, -6, BEAK, 1, -8}, {0, -1}, 0, 2},
    {21.25f, .2f, HIT, {-34, -6, OPEN, 1, 8}, {34, -6, OPEN, 1, -8}, {0, -1}, 0, 4, OPEN_EYES, .9f},                                                          //           blah
    {21.5f, .2f, HIT, {-34, -6, BEAK, 1, 8}, {34, -7, BEAK, 1, -8}, {0, -1}, 0, 2},
    {22, .4f, GLIDE, {-6, 21}, {15, 20}, {0, 0}, 2, 2, OPEN_EYES, .3f},
    {22.5f, .4f, GLIDE, {-4, 21}, {36, 14}, {-4, 1, 7}, 12, 1, OPEN_EYES, .3f, DICE, {-10, 12}, 1.5f, 2.5f, 2},                                               // the dice once more. Now almost nothing moves but his wrist, and that is the joke
    {24, 1.4f, GLIDE, {-5, 21}, {37, 13}, {-7, 1, 11}, 20, 1, OPEN_EYES, 0, DICE, {-10, 12}, 1.5f, 2.5f, 2},
    {25.6f, .5f, GLIDE, {-5, 20}, {23, 4}, {-3, 4, -4}, 6, -5, OPEN_EYES, 0, DICE, {-10, 12}},
    {26, .3f, HIT, {-7, 20}, {49, 8, OPEN, 0}, {3, 2, 7}, 20, 0, OPEN_EYES, .8f, THROW, {-10, 12}},                                                           //           and there they fly
    {26.6f, .5f, GLIDE, {-2, 14, OPEN}, {10, 13, OPEN}, {0, 3}, 6, 0},
    {27, .35f, HIT, {13, 3, FLAT}, {-13, 2, FLAT}, {0, -2}, 0, 3, SUNGLASSES, 0, CLAP},                                                                       // arms crossed,
    {27.5f, .35f, HIT, {-20, 1, FLAT, 1.2f}, {20, 1, FLAT, 1.2f}, {0, -1}, 0, 7, SUNGLASSES},                                                                 //           open,
    {28, .35f, HIT, {-37, -13, PEACE, 1, 6}, {38, -14, PEACE, 1, -6}, {-7, -1, 4, 4}, 10, 9, SUNGLASSES, .25f, LEFT | RIGHT},                                 // peace, peace: and stay cool
    {29.2f, 1, GLIDE, {-38, -15, PEACE, 1, 0}, {38, -13, PEACE, 1, 0}, {5, -1, -3, -4}, -8, 9, SUNGLASSES, .25f},
    {30.1f, .8f, GLIDE, {-37, -13, PEACE, 1, 6}, {38, -15, PEACE, 1, -6}, {-4, -1, 3, 3}, 6, 9, SUNGLASSES, .7f},
    {30.6f, .5f, GLIDE, {-20, 5, OPEN}, {21, 5, OPEN}, {0, 4}, 0, 6, OPEN_EYES, .8f},
    {31, .35f, HIT, {17, 9, OPEN}, {-17, 8, OPEN}, {-3, 4, -4, -3}, -14, 5, OPEN_EYES, .9f, CLAP},                                                            // the arms go round,
    {31.5f, .5f, GLIDE, {-40, -8, OPEN}, {40, -8, OPEN}, {0, -1, 0, -8}, -4, 8, OPEN_EYES, .9f},
    {32, .35f, HIT, {17, 11, OPEN}, {-17, 10, OPEN}, {3, 5, 4, -8}, 12, 4, OPEN_EYES, .9f, CLAP},                                                             //           twice
    {32.5f, .5f, GLIDE, {-27, 18}, {38, -6}, {-1, 1, -4, -5}, 0, 4, OPEN_EYES, .5f},
    {33, .35f, HIT, {-27, 18}, {37, -23, FIST, 1.25f}, {-5, 2, -11, -7}, -18, 6, HAPPY_EYES, .5f, RIGHT, {-12, 10}},                                          // look at this muscle:
    {33.5f, .25f, HIT, {-27, 17}, {39, -20, FIST, 1.25f}, {-4, 4, -8, -5}, -14, 3, HAPPY_EYES, .5f, PLAIN, {-12, 10}},                                        //           one,
    {34, .25f, HIT, {-27, 18}, {38, -23, FIST, 1.25f}, {-6, 3, -12, -8}, -20, 6, HAPPY_EYES, .6f, RIGHT, {-12, 10}},                                          //           two
    {34.6f, .5f, GLIDE, {20, -12, FLAT}, {47, -14, FLAT}, {-4, 3, -4}, -6, 8, OPEN_EYES, .6f, PLAIN, {-22, 10}},
    {35, .3f, HIT, {34, -23, FLAT}, {39, -23, FLAT}, {-9, 6, -10, -9}, -16, 11, HAPPY_EYES, .6f, CLAP, {-22, 12}},                                            // a clap high up on the right, and stay like that
};
constexpr Part CORVETTE_PARTS[] = {{-99, 0x4C1420, 0xFF5A5A}, {6.5f, 0x1F2C54, 0x7FC4FF}, {9, 0x6A3218, 0xFFB65C}, {12.8f, 0x3C1D5E, 0xC79BFF}, {18.3f, 0x0E4A36, 0x7DFFB4}, {20.3f, 0x0E4A36, 0x7DFFB4, .1f},
    {26.8f, 0x141C3C, 0x8FA8FF, .15f}, {30.6f, 0x5A1224, 0xFF6464, .7f}};

}  // namespace
}  // namespace boop
