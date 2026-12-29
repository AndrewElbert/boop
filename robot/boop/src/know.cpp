// know.cpp - see know.h
#include "know.h"

#include <cstdio>
#include <cstring>

namespace boop {

void put(char* to, size_t size, const char* from)
{
    if (!from) from = "";
    size_t n = strlen(from);
    if (n >= size) {
        n = size - 1;
        while (n && (from[n] & 0xC0) == 0x80) n--;                              // letters like é are two bytes long
    }
    memmove(to, from, n);
    to[n] = 0;
}

Quoted::Quoted(const char* from)
{
    size_t n = 0;
    for (; *from && n < sizeof s - 3; from++) {
        if (*from == '"' || *from == '\\') s[n++] = '\\';
        s[n++] = static_cast<unsigned char>(*from) < 32 ? ' ' : *from;
    }
    s[n] = 0;
}

const char* Know::weekday(int i)
{
    static const char* const names[] = {"Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"};
    return names[(i % 7 + 7) % 7];
}

const char* Know::month(int i)
{
    static const char* const names[] = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};
    return names[((i - 1) % 12 + 12) % 12];
}

Know::Clock Know::clock(uint32_t at) const                                      // from days since 1970 to a date, without the C library
{
    const int64_t local = int64_t(at) + zone;
    const int days = int(local / 86400), rest = int(local % 86400);
    const int z = days + 719468, era = z / 146097, doe = z - era * 146097, yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const int doy = doe - (365 * yoe + yoe / 4 - yoe / 100), mp = (5 * doy + 2) / 153;
    Clock c;
    c.day = doy - (153 * mp + 2) / 5 + 1;
    c.month = mp < 10 ? mp + 3 : mp - 9;
    c.year = yoe + era * 400 + (c.month <= 2);
    c.weekday = (days + 4) % 7;
    c.hour = rest / 3600, c.minute = rest / 60 % 60, c.second = rest % 60;
    return c;
}

void Know::time_text(char* to, size_t size, uint32_t at, bool half) const
{
    if (!zoned) { put(to, size, "–:––"); return; }
    const Clock c = clock(at);
    snprintf(to, size, half ? "%d:%02d %s" : "%d:%02d", (c.hour + 11) % 12 + 1, c.minute, c.hour < 12 ? "AM" : "PM");
}

void Know::day_text(char* to, size_t size, uint32_t at) const
{
    const int64_t days = (int64_t(at) + zone) / 86400 - (int64_t(now) + zone) / 86400;
    const Clock c = clock(at);
    if (days == 0) put(to, size, c.hour >= 17 ? "tonight" : "today");
    else if (days == 1) put(to, size, "tomorrow");
    else if (days > 1 && days < 7) snprintf(to, size, "%.3s", weekday(c.weekday));
    else snprintf(to, size, "%.3s %d", month(c.month), c.day);
}

void Know::last_text(char* to, size_t size) const
{
    const int64_t days = (int64_t(now) + zone) / 86400 - (int64_t(last) + zone) / 86400;
    if (days == 0) time_text(to, size, last);
    else if (days == 1) put(to, size, "yesterday");
    else day_text(to, size, last);
}

const Notice* Know::trouble(bool trains) const
{
    if (!old()) for (const Notice& n : notices) if (n.bad && n.trains == trains) return &n;
    return nullptr;
}

int Know::leave_in(const Train& t, uint32_t* which) const
{
    for (int i = 0; i < t.n; i++) {
        const int left = int(t.at[i]) - int(now) - (t.walk > 0 ? t.walk * 60 : 0);
        if (left < -20) continue;                                               // too late for that one
        if (which) *which = t.at[i];
        return left;
    }
    return -9999;
}

const Train* Know::next_train(int* seconds) const
{
    const Train* best = nullptr;
    int least = 1 << 30;
    for (const Train& t : trains) {
        const int left = leave_in(t);
        if (left > -9999 && left < least) best = &t, least = left;
    }
    if (seconds && best) *seconds = least;
    return best;
}

const Plan* Know::next_plan() const
{
    for (const Plan& p : plans) if (!p.all_day && !p.rung && p.at + 300 > now) return &p;
    return nullptr;
}

const Timer* Know::next_timer() const
{
    const Timer* best = nullptr;
    for (const Timer& t : timers) if (t.at > now && !t.alarm && (!best || t.at < best->at)) best = &t;
    return best;
}

const Timer* Know::next_alarm() const
{
    const Timer* best = nullptr;
    for (const Timer& t : timers) if (t.at > now && t.alarm && (!best || t.at < best->at)) best = &t;
    return best;
}

// ---------------------------------------------------------------- which event is Boop talking about?
static char low(char c) { return c >= 'A' && c <= 'Z' ? char(c + 32) : c; }
static bool letter(char c) { return (low(c) >= 'a' && low(c) <= 'z') || (c >= '0' && c <= '9') || (c & 0x80); }

static bool holds(const char* text, const char* word, size_t n)                 // as a whole word; capital letters do not matter
{
    const char first = low(*word);
    int left = 600;                                                             // more letters of a sentence are never shown (Boop::queue_), so the rest must not cost time
    for (const char* p = text; *p && left--; p++) {
        if (low(*p) != first || (p != text && letter(p[-1]))) continue;         // in this order: nearly every letter is a different one
        size_t i = 1;
        while (i < n && p[i] && low(p[i]) == low(word[i])) i++;
        if (i == n && !letter(p[n])) return true;
    }
    return false;
}

static float shared(const char* name, const char* text)                         // how much of a name is in a text, 0 to 1. Short words such as "the" do not count
{
    int hits = 0, all = 0;
    for (const char* p = name; *p;) {
        while (*p && !letter(*p)) p++;
        const char* from = p;
        while (*p && letter(*p)) p++;
        const size_t n = size_t(p - from);
        if (n >= 4) all++, hits += holds(text, from, n);
    }
    return all ? float(hits) / float(all) : 0;
}

bool Know::mentioned(const char* sentence, int* which) const
{
    float best = 0.55f;                                                         // more than half of the words have to be there
    bool found = false;
    const auto compare = [&](const char* name, int i, float bonus) { const float s = shared(name, sentence); if (s > 0 && s + bonus > best) best = s + bonus, *which = i, found = true; };
    for (int i = 0; i < out.n; i++) compare(out.row[i].title, i, 0.02f), compare(out.row[i].place, i, 0);
    return found;
}

}  // namespace boop
