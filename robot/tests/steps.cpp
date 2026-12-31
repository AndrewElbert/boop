// steps.cpp - does any part of the dancer ever jump? Built and run by test_steps.py. It looks at every moment in which a pose begins or ends, a hair before and a hair after: only there can something break.
#include "../boop/src/dance.cpp"

#include <algorithm>
#include <cstdio>
#include <vector>
using namespace boop;

static int bad = 0;
static void check(const char* dance, const char* what, bool ok, const char* more = "") { bad += !ok, printf("%s%s: %s%s%s%s\n", ok ? "ok    " : "WRONG ", dance, what, ok ? "" : " (", ok ? "" : more, ok ? "" : ")"); }

int main()
{
    static const char* const PARTS[] = {"left hand, across", "left hand, high", "left elbow", "left hand, turned", "right hand, across", "right hand, high", "right elbow", "right hand, turned", "hips", "knees", "body leans", "head leans",
                                        "he turns", "he bows", "left foot, across", "right foot, across", "left foot, high", "right foot, high", "in the air", "real head, to the side", "real head, up", "mouth"};
    for (int d = NO_DANCE + 1; d < DANCES; d++) {
        const Steps& s = of(Dance(d));
        std::string name(s.credit, strstr(s.credit, "   "));
        std::vector<float> moments;
        int order = 0, ways = 0;
        for (int i = 0; i < s.n; i++) {
            order += i && s.keys[i].at <= s.keys[i - 1].at, ways += i && s.keys[i].takes < 0.05f;
            moments.push_back(begins(s.keys[i])), moments.push_back(begins(s.keys[i]) + s.keys[i].takes);
        }
        for (int i = 1; i < s.m; i++) moments.push_back(s.parts[i].at);
        check(name.c_str(), "every pose has its own count, and time to get there", !order && !ways, (std::to_string(order) + ", " + std::to_string(ways)).c_str());
        const auto all = [&](float count) {
            const Pose p = moment(s, count);
            return std::vector<float>{p.a.x, p.a.y, p.a.bend * 10, p.a.turn, p.b.x, p.b.y, p.b.bend * 10, p.b.turn, p.stand.x, p.stand.down, p.stand.lean, p.stand.tilt, p.stand.turn * 10, p.stand.bow * 10,
                                      p.feet.a, p.feet.b, p.feet.up_a + p.lift_a, p.feet.up + p.lift_b, p.air, p.yaw, p.pitch, p.mouth * 10};
        };
        std::string jumps;
        int n = 0;
        for (const float at : moments) {
            const auto before = all(at - 0.0002f), after = all(at + 0.0002f);
            for (size_t i = 0; i < before.size(); i++) if (const float far = fabsf(after[i] - before[i]); far > 0.4f && n++ < 12) {
                char line[90];
                snprintf(line, sizeof line, "%s%s by %.1f at count %.2f", jumps.empty() ? "" : "; ", PARTS[i], far, at);
                jumps += line;
            }
        }
        check(name.c_str(), "no part of him ever jumps", !n, (std::to_string(n) + " times: " + jumps).c_str());
    }
    return bad != 0;
}
