// board.h - a stand-in for main/talk.cpp: as much of M5Stack's board as its sound service asks for
#pragma once
class AudioCodec;
struct Board {
    AudioCodec* codec = nullptr;
    static Board& GetInstance() { static Board b; return b; }
    AudioCodec* GetAudioCodec() { return codec; }
};
