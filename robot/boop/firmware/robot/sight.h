// sight.h - what his eyes keep of a picture
//
// His camera sends a picture of 320 x 240 points in 40 strips, 50 ms for all of them, and every strip lies in the small fast memory for about 1 ms. M5Stack's software copies all of it to the
// big memory: 153,600 bytes for a photo. That memory is slow, and his voice and his screens need it at the same time. To see where somebody is, one eighth of that is enough. So here every strip
// is made small right where it lies, and only that little goes to the big memory:
//      WIDE    all of it, one point out of four, without colors: 160 x 120
//      SHARP   a window of 160 x 120 points as they are. For somebody whose place is known: twice as sharp, at the same price
//      TALL    the same for somebody who is near: 120 x 160, because a face is higher than wide
//      FULL    all points without colors, 320 x 240: to draw somebody
//      COLOR   as the camera sends it, two bytes for a point
// On the way it adds up how bright 200 small fields are. From that he knows by himself whether anything has moved since the last picture that he sent, and whether something covers his eyes. If nothing
// has changed, nothing is sent, and the Mac has nothing to do.
//
// Nothing in here knows the chip, so tests/test_eyes.py tries it on the Mac.
#pragma once
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <cstring>

namespace boop_robot {

class Sight {
public:
    enum How : uint8_t { WIDE, SHARP, FULL, COLOR, TALL, HOWS };
    static constexpr int W = 320, H = 240, ROW = W * 2, ROWS = 12, COLUMNS = 10, FIELDS = H / ROWS * COLUMNS;          // a field is 32 points wide and 12 high
    static constexpr size_t WHOLE = size_t(ROW) * H;
    static int wide(How h) { return h == TALL ? H / 2 : h < FULL ? W / 2 : W; }
    static int high(How h) { return h == TALL ? W / 2 : h < FULL ? H / 2 : H; }
    static bool small(How h) { return h != FULL && h != COLOR; }                // the ones that come all the time. The others are for a question
    static bool window(How h) { return h == SHARP || h == TALL; }
    static size_t bytes(How h) { return size_t(wide(h)) * size_t(high(h)) * (h == COLOR ? 2 : 1); }

    // the next picture, please. to: room for bytes(how), and nobody else touches it until ready(). left, top: the corner of the window
    void ask(How how, uint8_t* to, int left = 0, int top = 0)
    {
        forget();
        how_ = how, to_ = to, left_ = left < 0 ? 0 : (left > W - wide(how) ? W - wide(how) : left) & ~1, top_ = top < 0 ? 0 : top > H - high(how) ? H - high(how) : top;
        state_ = ASKED;
    }
    void forget()                                           // from now on nothing is written to where he asked for it
    {
        state_.exchange(NOTHING);                           // not with =. The driver's compare_exchange below takes several steps on this chip, under a lock, and only an exchange waits for that lock
        while (inside_) {}                                  // the driver works on the other half of the chip. A strip takes less than 0.1 ms
    }
    bool ready() const { return state_ == READY; }
    int left() const { return left_; }
    int top() const { return top_; }

    // From the driver of the camera, for every strip: where it lies, at which byte of the whole picture it begins, how long it is. false: nobody has asked for that, so it goes where it always goes
    bool strip(const uint8_t* from, size_t at, size_t size)
    {
        inside_ = true;
        const bool mine = take(from, at, size);
        inside_ = false;
        return mine;
    }

    int light() const { return light_; }                    // 0 to 255
    int change() const { return change_; }                  // the field that has changed most since the last picture that was sent, 0 to 255. A lamp that goes on is no movement
    bool covered() const { return light_ < 40 && flat_ < 14; }                  // a hand, or a cap: dark, and everywhere the same. A dark room is that, too, and there is nothing to see in there either
    void sent() { memcpy(last_, fields_, sizeof last_), last_light_ = light_; }

private:
    enum State : uint8_t { NOTHING, ASKED, COMES, READY };
    static constexpr int SAMPLES = ROWS / 2 * 8;            // every second line of a field, and in there every second pair of points: 48 of 384

    bool take(const uint8_t* from, size_t at, size_t size)
    {
        if (State asked = ASKED; !at) state_.compare_exchange_strong(asked, COMES);
        if (state_ != COMES) return false;
        if (at % (ROW * 2) || size % (ROW * 2) || at + size > WHOLE) { state_.exchange(NOTHING); return false; }        // another camera, or another format
        const int first = int(at / ROW), rows = int(size / ROW);
        const uint32_t* in = reinterpret_cast<const uint32_t*>(from);           // a word is two points: how blue, light, how red, light
        switch (how_) {
            case WIDE:
                for (int y = 0; y < rows; y += 2) {
                    const uint32_t *a = in + y * (W / 2), *b = a + W / 2;
                    uint32_t* to = reinterpret_cast<uint32_t*>(to_ + (first + y) / 2 * (W / 2));
                    for (int x = 0; x < W / 2; x += 4) *to++ = four(a + x, b + x);
                }
                break;
            case SHARP: case TALL:
                for (int y = 0; y < rows; y++) if (const int line = first + y - top_; line >= 0 && line < high(how_)) grays(in + y * (W / 2) + left_ / 2, to_ + line * wide(how_), wide(how_));
                break;
            case FULL:
                for (int y = 0; y < rows; y++) grays(in + y * (W / 2), to_ + (first + y) * W, W);
                break;
            default: memcpy(to_ + at, from, size); break;
        }
        for (int y = 0; y < rows; y += 2) add(in + y * (W / 2), sums_ + (first + y) / ROWS * COLUMNS, (first + y) % ROWS == 0);
        if (at + size == WHOLE) end();
        return true;
    }

    // the light of 2 x 2 points -> 1 point, and of four such squares -> 4 points in one word. Written out: this chip has to load every shift that it does not know beforehand
    static uint32_t one(uint32_t a, uint32_t b) { const uint32_t s = (a >> 8 & 0xFF00FF) + (b >> 8 & 0xFF00FF); return (s + (s >> 16)) >> 2 & 0xFF; }
    static uint32_t four(const uint32_t* a, const uint32_t* b) { return one(a[0], b[0]) | one(a[1], b[1]) << 8 | one(a[2], b[2]) << 16 | one(a[3], b[3]) << 24; }
    static void grays(const uint32_t* in, uint8_t* to, int n)                   // n points, only their light. n and to: multiples of 4
    {
        uint32_t* out = reinterpret_cast<uint32_t*>(to);
        for (; n > 0; n -= 4, in += 2) *out++ = (in[0] >> 8 & 0xFF) | (in[0] >> 16 & 0xFF00) | (in[1] << 8 & 0xFF0000) | (in[1] & 0xFF000000);
    }
    static void add(const uint32_t* in, uint16_t* sums, bool fresh)
    {
        for (int c = 0; c < COLUMNS; c++) {
            uint32_t s = 0;
            for (int i = 0; i < 4; i++, in += 4) s += (in[0] >> 8 & 0xFF00FF);
            s = (s & 0xFFFF) + (s >> 16);
            sums[c] = uint16_t(fresh ? s : sums[c] + s);
        }
    }
    void end()
    {
        int all = 0, low = 255, high = 0, most = 0;
        for (int i = 0; i < FIELDS; i++) {
            const int v = sums_[i] / SAMPLES;
            fields_[i] = uint8_t(v), all += v, low = v < low ? v : low, high = v > high ? v : high;
        }
        light_ = all / FIELDS, flat_ = high - low;
        for (int i = 0; i < FIELDS; i++) { const int d = abs(fields_[i] - last_[i] - (light_ - last_light_)); most = d > most ? d : most; }
        change_ = most;
        State comes = COMES;
        state_.compare_exchange_strong(comes, READY);       // unless he has changed his mind meanwhile
    }

    std::atomic<State> state_{NOTHING};
    std::atomic<bool> inside_{false};
    How how_ = WIDE;
    uint8_t* to_ = nullptr;
    int left_ = 0, top_ = 0, light_ = 0, flat_ = 0, change_ = 0, last_light_ = 0;
    uint16_t sums_[FIELDS] = {};
    uint8_t fields_[FIELDS] = {}, last_[FIELDS] = {};
};

}  // namespace boop_robot
