// tune.cpp - see tune.h
#include "tune.h"

#include <cstddef>
#include <cstring>

#include "cJSON.h"

namespace boop {
namespace {
struct Limits { int least, most; };

template <size_t N> bool list(const cJSON* m, const char* name, const Limits (&within)[N], int (&to)[N])        // all of its numbers, or none
{
    const cJSON* a = cJSON_GetObjectItemCaseSensitive(m, name);
    if (!cJSON_IsArray(a) || cJSON_GetArraySize(a) != int(N)) return false;
    int v[N];
    const cJSON* x = a->child;
    for (size_t i = 0; i < N; i++, x = x->next) {
        if (!cJSON_IsNumber(x) || !(x->valuedouble >= within[i].least && x->valuedouble <= within[i].most)) return false;
        v[i] = int(x->valuedouble);
    }
    memcpy(to, v, sizeof v);
    return true;
}

int number(const cJSON* m, const char* name, int least, int most)
{
    const cJSON* x = cJSON_GetObjectItemCaseSensitive(m, name);
    return !cJSON_IsNumber(x) || !(x->valuedouble > least) ? least : x->valuedouble < most ? int(x->valuedouble) : most;
}
}  // namespace

void Tune::take(const cJSON* m)                                                 // the same limits stand in robot/trials.py
{
    *this = {};
    int l[2];
    if (list(m, "light", {{5, 400}, {10, 1000}}, l) && l[1] >= 2 * l[0]) memcpy(light, l, sizeof l);
    list(m, "share", {{30, 80}, {20, 60}, {40, 95}}, share);
    list(m, "step", {{20, 100}, {15, 50}, {30, 200}}, step);
    list(m, "patience", {{300, 3000}, {0, 12}, {0, 1}}, patience);
}

bool Tune::differs() const
{
    const Tune t;
    return memcmp(light, t.light, sizeof light) || memcmp(share, t.share, sizeof share) || memcmp(step, t.step, sizeof step) || memcmp(patience, t.patience, sizeof patience);
}

int Tune::until_next(int busy, bool finger, bool talks, bool asleep, bool moves) const
{
    const int least = int(int64_t(busy) * 100 / share[talks ? 1 : moves ? 2 : 0]), beat = step[finger ? 1 : asleep && !moves ? 2 : 0] * 1000;
    return least > beat ? least : beat;
}

void closer(const cJSON* m, int& every, int& minutes) { every = number(m, "every", 5, 60), minutes = number(m, "minutes", 0, 15); }

}  // namespace boop
