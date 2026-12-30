// voice_chip.cpp - the audio service that really runs on the chip, with a pretend cloud, loudspeaker and microphone (voice_chip.h). Built and judged by
// test_voice.py. voice_net.cpp asks whether the idea is good; this one asks whether the program does it: is everything heard, once and in the right order?
// Is it silent as soon as somebody taps? Does a caption come together with its words? And does it ever get stuck, whatever happens at the same moment?
#include <cstring>
#include <random>

#include "audio_service.h"
#include "hal/boop/breath.h"
#include "hal/boop/voice.h"

namespace {
thread_local unsigned seed = 0;                                                 // the dice of this round
double now() { return double(esp_timer_get_time()) / 1000; }                    // ms
void rest(double ms) { sleep_us(int64_t(ms * 1000)); }
void until(double ms) { if (ms > now()) rest(ms - now()); }

struct Sound { int kind, number; double at, ms; };
std::atomic<int> rough{0};                                                      // so many pieces of his voice came to the loudspeaker as they were
struct Speaker : AudioCodec {
    std::mutex door;
    std::vector<Sound> heard;
    double dry = 0;
    void OutputData(std::vector<int16_t>& pcm) override
    {
        const double ms = double(pcm.size()) / 24, t = now();
        double left;
        {
            std::lock_guard<std::mutex> l(door);
            const double from = std::max(dry, t);
            size_t told = 0;                                                    // up to here it is known what it was
            for (size_t i = MARK; i < pcm.size(); i++) {
                const Label is = label(pcm, i);
                if (!is.kind) continue;
                rough += is.number < 0x7000 && pcm[i + 3] != GENTLE;
                if (i - MARK > told) heard.push_back({MADE_UP, 0, from + double(told) / 24, double(i - MARK - told) / 24});             // what stands before a piece is a bridge
                heard.push_back({is.kind, is.number, from + double(i - MARK) / 24, 60}), told = i - MARK + 1440;
            }
            if (pcm.size() > told) heard.push_back({MADE_UP, 0, from + double(told) / 24, double(pcm.size() - told) / 24});
            dry = from + ms, left = dry - 80, sounds(dry);
        }
        until(left);
    }
    std::vector<Sound> all() { std::lock_guard<std::mutex> l(door); return heard; }
};

std::mutex book_door;
std::vector<int> spared;                                                        // which pieces were made gentle for the loudspeaker. -1: at a wrong volume
std::vector<boop_robot::Answer> answers;                                        // the numbers for the Mac
std::string face;                                                               // what it was told while somebody talked to him
boop_robot::Breath* lungs = nullptr;                                            // only one test takes his breath away

struct Check { std::string what, note; int good = 0, bad = 0; unsigned seed = 0; };
std::vector<Check> checks;
void check(const char* what, bool ok, const std::string& note = "")
{
    std::lock_guard<std::mutex> l(book_door);
    auto c = std::find_if(checks.begin(), checks.end(), [&](const Check& c) { return c.what == what; });
    if (c == checks.end()) checks.push_back({what, "", 0, 0, 0}), c = checks.end() - 1;
    if (!c->bad) c->note = note, c->seed = seed;                                // the first one that went wrong is the interesting one
    (ok ? c->good : c->bad)++;
}

struct Robot {                                                                  // one of them, with its own tasks
    Speaker speaker;
    AudioService service;
    std::mutex door;
    std::vector<std::pair<std::string, double>> diary;                          // what the main task was told, and when
    std::atomic<int> to_send{0}, names{0}, voices{0};                           // names: so often he has heard his. voices: so often somebody began to speak

    Robot()
    {
        service.Initialize(&speaker);
        AudioServiceCallbacks c;
        c.on_send_queue_available = [this] { to_send++; };
        c.on_wake_word_detected = [this](const std::string&) { names++; };
        c.on_vad_change = [this](bool speaks) { voices += speaks; };
        service.SetCallbacks(c);
        service.Start();
    }
    void note(const std::string& s) { std::lock_guard<std::mutex> l(door); diary.push_back({s, now()}); }
    std::function<void()> says(const std::string& s) { return [this, s] { note(s); }; }
    std::string order() { std::lock_guard<std::mutex> l(door); std::string s; for (auto& d : diary) s += d.first + " "; return s; }
    double when(const std::string& s) { std::lock_guard<std::mutex> l(door); for (auto& d : diary) if (d.first == s) return d.second; return -1; }

    // ---- what the cloud does
    bool start() { return service.BeginAnswer() && (service.WhenHeard(says("speaks"), true), true); }
    void sentence(const std::string& s) { if (service.BeginSentence()) service.WhenHeard(says(s), false); }
    void stop() { service.EndAnswer(), service.WhenHeard(says("listens"), true); }
    void close() { service.EndAnswer(), service.WhenHeard(says("idle"), true); }
    bool piece(int number, int kind = LOUD, bool wait = true, uint32_t missing = UINT32_MAX)
    {
        auto p = std::make_unique<AudioStreamPacket>();
        p->sample_rate = 24000, p->frame_duration = 60, p->answer = true, p->missing_before = missing;
        p->payload = {uint8_t(kind), uint8_t(number >> 8), uint8_t(number)};
        return service.PushPacketToDecodeQueue(std::move(p), wait);
    }
    bool silent(double most = 8000) { const double end = now() + most; while (!service.IsPlaybackIdle()) { if (now() > end) return false; rest(5); } return true; }
    std::vector<int> numbers() { std::vector<int> n; for (auto& s : speaker.all()) if (s.kind == LOUD) n.push_back(s.number); return n; }
    int length(int kind = 0) { double n = 0; for (auto& s : speaker.all()) if (!kind || s.kind == kind) n += s.ms; return int(n + .5); }             // ms
    double end() { const auto all = speaker.all(); return all.empty() ? 0 : all.back().at + all.back().ms; }
    double begin(int number) { for (auto& s : speaker.all()) if (s.kind == LOUD && s.number == number) return s.at; return 0; }
    double longest_hole() { double most = 0, dry = 0; for (auto& s : speaker.all()) { if (dry) most = std::max(most, s.at - dry); dry = s.at + s.ms; } return most; }
    ~Robot() { service.Stop(); while (tasks_of(&service)) rest(5); rest(50), service.IsIdle(); }           // a moment later his ear has nothing more to look at
};

std::vector<int> row(int a, int b) { std::vector<int> r; for (int i = a; i < b; i++) r.push_back(i); return r; }
std::string ms(double v) { return std::to_string(int(v)) + " ms"; }
std::string tell(const boop_robot::Answer& a)
{
    char t[300];
    snprintf(t, sizeof t, "pieces %d, missing %d, spoke %d, holes %d, silent %d, longest %d, hidden %d, stretched %d, waited %d, late %d, held %d", a.pieces, a.missing, a.spoke, a.holes, a.silent, a.longest, a.hidden, a.stretched, a.waited, a.late, a.held);
    return t;
}

// ---------------------------------------------------------------- what may never go wrong
int whole_ms = 0;                                                               // so long the first answer sounded, for a look at the numbers that the Mac gets

void whole_answer()
{
    Robot r;
    const double t = now();
    r.start(), r.sentence("one");
    for (int i = 0; i < 60; i++) {                                              // two sentences. The net stands still for 0.4 seconds in the middle of the first one, and for 0.25 in the second one
        if (i == 30) r.sentence("two");
        until(t + std::max(0, i - 5) * 60 + (i >= 17 && i < 24 ? std::max(0, 400 - (i - 17) * 60) : i >= 45 && i < 50 ? std::max(0, 250 - (i - 45) * 60) : 0));
        r.piece(i, i % 30 > 26 ? QUIET : LOUD);
    }
    const bool early = r.length() < 60 * 60;
    r.stop();
    check("he still speaks when the cloud has finished, and nobody calls that listening", early && r.when("listens") < 0);
    check("  and then it is over", r.silent(), r.order());
    std::vector<int> want;
    for (int i : row(0, 60)) if (i % 30 <= 26) want.push_back(i);
    check("every piece is heard once, in its order", r.numbers() == want, std::to_string(r.numbers().size()));
    check("the second caption comes with its first word", std::abs(r.when("two") - r.begin(30)) <= 81, ms(r.when("two") - r.begin(30)));
    check("he listens when the last word is out, not before", std::abs(r.when("listens") - r.end()) <= 81, ms(r.when("listens") - r.end()));
    check("in this order", r.order() == "speaks one two listens ", r.order());
    check("two halts of the net, and no hole that anybody hears", r.longest_hole() < 10, ms(r.longest_hole()));
    whole_ms = r.length();
}

void late_net()
{
    Robot r;
    const double t = now();
    r.start(), r.sentence("one");
    for (int i = 0; i < 20; i++) until(t + i * 60 + (i < 8 ? 0 : 700)), r.piece(i);          // nothing comes ahead, and then a halt that is too long to hide
    r.stop();
    check("a long halt: it goes on where it stopped", r.silent() && r.numbers() == row(0, 20));
    check("  a bridge goes over the first tenth of a second, and then it is silent", r.length(MADE_UP) >= 120 && r.length(MADE_UP) < 125, ms(r.length(MADE_UP)));
    check("  and the hole is no longer than the halt", r.longest_hole() < 700, ms(r.longest_hole()));
}

void a_little_late()
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 3; i++) r.piece(i);
    while (r.speaker.all().empty()) rest(1);
    until(r.speaker.all()[0].at + 180 + seed % 60);                             // when he has said three pieces, the fourth one is not there yet
    for (int i = 3; i < 8; i++) r.piece(i);
    r.stop();
    check("a piece comes some moments too late: nobody hears a hole", r.silent() && r.numbers() == row(0, 8) && r.longest_hole() < 1, ms(r.longest_hole()));
    check("  and the bridge is no longer than it has to be", r.length(MADE_UP) >= int(seed % 60) && r.length(MADE_UP) <= int(seed % 60) + 60, ms(r.length(MADE_UP)) + " for " + std::to_string(seed % 60));
}

void breath()                                                                   // between two sentences the cloud thinks
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 8; i++) r.piece(i, i < 6 ? LOUD : QUIET);
    rest(1100);
    r.sentence("two");
    for (int i = 8; i < 14; i++) r.piece(i);
    r.stop();
    check("he is silent between two sentences: that needs no bridge", r.silent() && r.numbers().size() == 12 && !r.length(MADE_UP), ms(r.length(MADE_UP)));
}

void lost_pieces()
{
    Robot r;
    const double t = now();
    r.start(), r.sentence("one");
    int n = 0;
    for (int i = 0; i < 40; i++) {                                              // over UDP: the first one says that nine are missing, but those belong to the answer before
        if (i == 10 || (i >= 20 && i < 24)) continue;
        until(t + std::max(0, i - 6) * 60);
        r.piece(i, LOUD, false, i == 0 ? 9 : i == 11 ? 1 : i == 24 ? 4 : 0), n++;
    }
    r.stop();
    check("lost pieces: the rest comes in its order", r.silent() && int(r.numbers().size()) == n, std::to_string(r.numbers().size()));
    check("  one hole of one piece and one of four: a bridge over the first one, and over the first half of the other", r.length(MADE_UP) >= 180 && r.length(MADE_UP) < 190, ms(r.length(MADE_UP)));
}

void tap()
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 45; i++) r.piece(i);                                    // the cloud is far ahead
    r.sentence("two");
    for (int i = 45; i < 49; i++) r.piece(i);
    rest(600);
    const double t = now();
    r.service.CutAnswer();
    const bool more = r.piece(49), shown = r.service.BeginSentence();
    check("somebody taps: what still comes of that answer is not taken", !more && !shown);
    r.stop(), rest(100);
    check("  nor its next part, which was on its way already", !r.start() && !r.piece(50));
    r.stop(), rest(450);
    check("  he is silent at once", r.end() - t < 201, ms(r.end() - t));
    check("  the caption that nobody will hear does not come, and he listens", r.order() == "speaks one listens listens ", r.order());
    r.start(), r.sentence("three");
    for (int i = 100; i < 110; i++) r.piece(i);
    r.stop();
    r.silent();
    const auto n = r.numbers();
    check("  the next answer is whole", n.size() > 10 && std::vector<int>(n.end() - 10, n.end()) == row(100, 110), r.order());
}

void tap_at_the_end()
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 30; i++) r.piece(i);
    r.stop();                                                                   // the cloud has said everything, he has not
    rest(300);
    r.service.CutAnswer();
    rest(200);
    check("a tap after the cloud's last word: he listens at once", r.order() == "speaks one listens ", r.order());
}

void two_in_a_row()
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 20; i++) r.piece(i);
    r.stop(), r.start(), r.sentence("two");                                     // "let me look" and then the answer
    r.service.EnableVoiceProcessing(true);                                      // the main task may be a step behind, and gets the microphone ready
    for (int i = 20; i < 40; i++) r.piece(i);
    r.service.EnableVoiceProcessing(false);
    r.stop();
    check("two answers in a row: both are whole", r.silent() && r.numbers() == row(0, 40), std::to_string(r.numbers().size()));
    check("  and at the end he listens", r.order() == "speaks one listens speaks two listens ", r.order());
}

void goodbye()
{
    Robot r;
    r.start(), r.sentence("one");
    for (int i = 0; i < 25; i++) r.piece(i);
    r.stop(), r.close();                                                        // and the cloud hangs up at once
    check("the cloud hangs up: he says his last words first", r.silent() && r.numbers() == row(0, 25) && r.order() == "speaks one listens idle ", r.order());
    check("  nothing was held back at the end", r.longest_hole() < 1);
}

void short_answer()                                                             // "Yes!"
{
    Robot r;
    r.start(), r.sentence("one");
    r.piece(0), r.piece(1);
    const double t = now();
    r.stop();
    check("a very short answer does not wait for more", r.silent() && r.numbers() == row(0, 2) && r.begin(0) - t < 30, ms(r.begin(0) - t));
    r.start(), r.stop();
    rest(50);
    check("  and one without any sound is over at once", r.order() == "speaks one listens speaks listens ", r.order());
}

void too_fast()
{
    Robot r;
    r.start(), r.sentence("one");
    std::atomic<int> sent{0};
    std::atomic<double> over{0};
    start_task(&r, [&] { for (int i = 0; i < 120; i++) sent += r.piece(i); over = now(); });          // seven seconds of sound at once
    rest(1500);
    check("the cloud is too fast: it has to wait, and nothing is lost", sent > 40 && sent < 90, std::to_string(sent));
    r.service.CutAnswer();
    const double t = now();
    while (tasks_of(&r)) rest(1);
    check("  a tap frees it", over - t < 5, ms(over - t));
    Robot old;                                                                  // the old way has nobody who could wait
    old.start(), old.sentence("one");
    for (int i = 0; i < 100; i++) old.piece(i, LOUD, false);
    old.stop();
    check("  on the old way it can not be asked to wait, so there is room for more", old.silent() && old.numbers() == row(0, 100), std::to_string(old.numbers().size()));
}

void own_sounds()
{
    { std::lock_guard<std::mutex> l(book_door); spared.clear(); }
    const int before = rough;
    Robot r;
    const char six[] = "123456";
    r.service.PlaySound(std::string_view(six, 6));
    r.start(), r.sentence("one");
    for (int i = 0; i < 10; i++) r.piece(i);
    r.stop();
    check("a sound of his own, and then an answer: first the one, then the other", r.silent() && r.numbers().size() == 16 && r.numbers()[0] == 0x7000 && r.numbers()[6] == 0, std::to_string(r.numbers().size()));
    const auto his = [] { std::lock_guard<std::mutex> l(book_door); return spared; }();
    check("  his voice is made gentle for the loudspeaker, every piece of it. A sound that has to wake somebody is not", his == row(0, 10) && rough == before, std::to_string(his.size()) + ", and " + std::to_string(rough - before) + " came as they were");
}

void his_name()                                                                 // the sound that says "I listen", and what of the first words gets to the cloud
{
    struct Told { double first = 0, last = 0; int jumps = 0, twice = 0, own = 0, busy = 0; };                    // ms. busy: so many pieces were packed in a tenth of a second at the most
    const auto for_the_cloud = [](Robot& r) {
        Told told;
        std::vector<uint32_t> packed;
        while (const auto p = r.service.PopPacketFromSendQueue()) {
            const Heard h = heard(p->payload.data());
            if (!told.first) told.first = h.first * 2;
            else told.jumps += h.first * 2 > told.last + 2, told.twice += h.first * 2 < told.last + 2;
            told.jumps += h.jumps, told.own += h.own, told.last = h.last * 2, packed.push_back(h.at);
            told.busy = std::max(told.busy, int(std::count_if(packed.begin(), packed.end(), [&](uint32_t t) { return h.at - t < 100; })));
        }
        return told;
    };
    const auto call = [&](Robot& r, double late, double said, double pause, double then, double busy, bool wants_ding = true) {
        { std::lock_guard<std::mutex> l(book_door); face.clear(); }
        r.service.EnableWakeWordDetection(true);
        rest(700 + double(seed * 37 % 300));
        person.speaks = true, rest(said), person.speaks = false;                // his name
        const double end = now();
        double said_it = 0, named = 0, asked = 0, ready = 0;
        for (;; rest(1)) {
            const double t = now() - end;
            if (!said_it && t >= late) said_it = now(), ear.hears_its_name();
            if (!named && r.names) named = now();
            if (named && !ready && now() - named >= busy) {                     // so long the main task has something else to do. Then it does what ListenAtOnce() does
                ready = now(), r.service.EnableWakeWordDetection(false), r.service.EnableVoiceProcessing(true, true);
                if (wants_ding) r.service.DingWhenQuiet();
            }
            if (then && !asked && t >= pause) asked = now(), person.speaks = true;
            if (asked && now() - asked >= then) person.speaks = false;
            if (t > 3500) break;
        }
        const Told told = for_the_cloud(r);
        r.service.EnableVoiceProcessing(false);
        return std::tuple(told, told.first - (asked ? asked : end), told.last - now());
    };
    const double busy = seed % 4 * 230;                                         // up to 0.7 seconds
    {
        Robot r;
        const auto [told, begins, ends] = call(r, 30 + seed % 5 * 60, 900, 0, 0, busy);
        check("his name and nothing more: he knows that they wait for him, and then there is the sound", face == " waits ding", face);
        check("  the cloud gets everything from then on, once and in its order", begins < 700 && ends > -200 && !told.jumps && !told.twice, ms(begins) + " after his name, until " + ms(ends));
    }
    {
        Robot r;
        const double pause = seed % 6 * 60;
        const auto [told, begins, ends] = call(r, 30 + seed % 5 * 60, 900, pause, 1500, busy);
        check("a question in the same breath: no sound that drowns it", face.find("ding") == face.npos && face.find("goes-on") != face.npos, face);
        check("  the cloud gets it from its first word on, however late the main task is", begins <= 0 && begins > -700, ms(begins) + " after its beginning, main task " + ms(busy) + " late");
        check("  and everything of it, once and in its order", ends > -200 && !told.jumps && !told.twice, std::to_string(told.jumps) + " jumps, " + std::to_string(told.twice) + " twice");
        check("  and while all that is packed, his face gets a turn, too", told.busy > 1 && told.busy < 5, std::to_string(told.busy) + " pieces in a tenth of a second");
    }
    {
        Robot r;
        call(r, 30 + seed % 5 * 60, 900, seed % 6 * 60, 600, 0);
        check("  a short one counts from its first word, not from when he knows of it: his face shows that he has noticed", face == " goes-on thinks", face);
    }
    {
        Robot r;
        const auto [told, begins, ends] = call(r, 30 + seed % 5 * 60, 900, 330 + seed % 3 * 32, 70 + seed % 2 * 60, busy);
        const bool ding = face.ends_with(" ding") && face.find("ding") == face.size() - 4 && face.find("waits") != face.npos;
        check("a cough after his name, and then nothing: the sound comes after all, once, however late the main task is", ding, face);
        check("  and his face does not think about the cough", face.find("thinks") == face.npos, face);
        check("  the cloud hears nothing twice", !told.twice && ends > -200, std::to_string(told.twice) + " twice, until " + ms(ends));
    }
    {
        Robot r;
        esp_afe_sr_data_t::vad_needs = 4;                                       // two short noises, and none of them is a voice
        const auto noise = [](double t) { person.speaks = true, rest(t), person.speaks = false; };
        { std::lock_guard<std::mutex> l(book_door); face.clear(); }
        r.service.EnableWakeWordDetection(true), rest(700);
        noise(900), rest(60), ear.hears_its_name(), rest(20);
        r.service.EnableWakeWordDetection(false), r.service.EnableVoiceProcessing(true, true), r.service.DingWhenQuiet();
        rest(345), noise(66), rest(390), noise(34), rest(900);
        check("  the same when the cough comes back", face == " goes-on waits ding", face);
        esp_afe_sr_data_t::vad_needs = 1;
        r.service.EnableVoiceProcessing(false);
    }
    {
        Robot r;
        r.service.EnableWakeWordDetection(true), rest(700);
        person.speaks = true, rest(900), person.speaks = false, rest(60), ear.hears_its_name(), rest(20);
        r.service.EnableWakeWordDetection(false), r.service.EnableVoiceProcessing(true, true), r.service.DingWhenQuiet();
        rest(300), person.speaks = true, rest(100), person.speaks = false, rest(100);
        r.service.EnableVoiceProcessing(false), rest(50);
        { std::lock_guard<std::mutex> l(book_door); face.clear(); }
        r.service.EnableVoiceProcessing(true), rest(1500);
        check("  and when somebody taps right after the cough, that has nothing to do with it any more", face.empty(), face);
        r.service.EnableVoiceProcessing(false);
    }
    {
        Robot r;
        r.service.EnableWakeWordDetection(true), rest(300);
        { std::lock_guard<std::mutex> l(book_door); face.clear(); }
        r.service.PlaySound(std::string(40, 'x')), rest(500);
        person.speaks = true, rest(900), person.speaks = false, rest(30 + seed % 5 * 60), ear.hears_its_name();
        for (const double t = now(); !r.names && now() - t < 200;) rest(1);
        rest(busy), r.service.CutAnswer(), r.service.EnableWakeWordDetection(false), r.service.EnableVoiceProcessing(true, true), r.service.DingWhenQuiet(), rest(1500);
        check("somebody calls him while he speaks, and it takes him a moment to stop: his own voice is no question", face == " waits ding", face);
        r.service.EnableVoiceProcessing(false);
    }
    {
        Robot r;
        r.service.EnableWakeWordDetection(true), rest(300);
        const auto hears = [&] { const int before = r.names; ear.hears_its_name(), rest(60); return r.names > before; };
        r.start(), r.service.BeginSentence("My name is Boop."), r.piece(0);
        for (int i = 1; i < 12; i++) r.piece(i);
        r.service.BeginSentence("But you have to say: Hi, Stack Chan!");
        for (int i = 12; i < 40; i++) r.piece(i);
        r.service.BeginSentence("Then I wake up.");
        for (int i = 40; i < 90; i++) r.piece(i);
        r.stop();
        const auto at = [&](int piece) { for (const double t = now(); now() - t < 9000; rest(5)) if (const auto n = r.numbers(); !n.empty() && n.back() >= piece) return; };
        at(15 + int(seed % 5));
        const bool first = hears();
        at(34 + int(seed % 5));
        const bool second = hears();
        at(62);
        const bool then = hears();
        check("he says the words himself that wake him: nobody has called him", !first && !second);
        check("  but a sentence later somebody may", then);
        r.service.CutAnswer(), r.service.EnableWakeWordDetection(true), rest(800);
        r.start(), r.service.BeginSentence("Say Stack Chan!"), r.piece(0), r.piece(1), r.piece(2), rest(300), r.service.CutAnswer(), rest(1000);
        check("  and also when somebody has stopped him in the middle of them", hears());
        r.service.EnableWakeWordDetection(true), r.start(), r.service.BeginSentence("Say Stack Chan!"), r.piece(0), r.piece(1), r.piece(2), r.stop(), r.silent(), rest(1000);
        check("  or when they were the last thing that he said", hears());
        r.service.EnableWakeWordDetection(false);
    }
    {
        Robot r;
        person.speaks = true;
        for (int i = 0; i < 20; i++) r.service.EnableVoiceProcessing(true, true), rest(100 + (seed * 13 + i * 7) % 60), r.service.EnableVoiceProcessing(false);
        person.speaks = false, rest(100);
        const Told told = for_the_cloud(r);
        check("the microphone goes off and on again: the cloud hears nothing twice", told.first && !told.twice, std::to_string(told.twice));
    }
    {
        Robot r;
        const auto [told, begins, ends] = call(r, 30, 900, 0, 0, 2600);
        check("nobody wants to know what he hears, for more than two seconds: then he forgets the name, and later he listens as always", told.first && begins > 2500 && ends > -200 && !told.jumps && !told.twice, ms(begins));
    }
    {
        Robot r;
        r.service.EnableVoiceProcessing(true, true), r.service.DingWhenQuiet(), rest(100);
        const bool at_once = [] { std::lock_guard<std::mutex> l(book_door); return face.ends_with("ding"); }();
        check("nobody has said his name: the sound comes at once", at_once, face);
        r.service.PlaySound(std::string_view("1234", 4), 2, true);
        r.silent();
        std::vector<int> soft;
        for (const auto& s : r.speaker.all()) if (s.kind == SOFT) soft.push_back(s.number);
        check("  it is half as loud, and begins without the silence in front of it", soft.size() == 2 && soft[0] == 0x7002 && r.numbers().empty(), std::to_string(soft.size()) + " pieces");
        const Told told = for_the_cloud(r);
        check("  and it is in his ear only: the cloud hears whoever speaks meanwhile, and not the sound", told.last - told.first > 100 && !told.own, std::to_string(told.own / 16) + " ms of it, in " + ms(told.last - told.first));
        r.service.EnableVoiceProcessing(false);
    }
}

void microphone()
{
    Robot r;
    const double t = now();
    vad_asked = ns_asked = 0;
    r.service.EnableVoiceProcessing(true, true);
    r.service.PlaySound(std::string_view("123", 3));
    while (!r.to_send && now() - t < 2000) rest(1);
    check("somebody calls him: the first piece of what he hears is there after", now() - t < 100, ms(now() - t));
    rest(2500);                                                                 // the line opens slowly
    int n = 0;
    while (r.service.PopPacketFromSendQueue()) n++;
    check("  and while the line opens, everything waits", n >= 42, std::to_string(n));
    check("  his own sound was not cut off", r.numbers().size() == 3);
    r.service.EnableVoiceProcessing(false), rest(100);
    while (r.service.PopPacketFromSendQueue()) n++;
    check("  all of it went through the noise filter once, and the detector of voices has heard the same", ns_asked >= 6 * n && ns_asked <= 6 * n + 12 && ns_asked == 3 * vad_asked,
          std::to_string(n) + " pieces of 60 ms, " + std::to_string(ns_asked) + " times 10 ms filtered, " + std::to_string(vad_asked) + " times 30 ms looked at");
    const auto speaks_in = [&](bool nothing_left) {                             // somebody speaks, and the noise filter lets it through or takes everything. Is he told that somebody speaks?
        ns_takes_all = nothing_left, r.voices = 0, vad_forgot = 0;
        r.service.EnableVoiceProcessing(true), rest(100), person.speaks = true, rest(400), person.speaks = false, rest(300);
        r.service.EnableVoiceProcessing(false), rest(100), ns_takes_all = false;
        return r.voices == 1;
    };
    const bool as_always = speaks_in(false), forgets = vad_forgot == 1, taken_out = speaks_in(true);
    check("  each time he begins to listen the detector forgets who has spoken", forgets, std::to_string(vad_forgot));
    check("  what the noise filter takes out nobody has said: his face goes by what the cloud gets", as_always && !taken_out);
}

void patience()                                                                 // when has somebody finished? Only the rules of voice.h, with made-up times
{
    using Times = std::vector<std::pair<int, int>>;
    std::string face;                                                           // what it shows meanwhile
    const auto listen = [&](boop_robot::Voice& v, const Times& words, int end, int known = 0) {              // somebody speaks from, to (ms), and then the cloud knows the words. When does he
        Times sent;                                                             // send silence in advance, and how many pieces?
        v.listens(), face = "listens";
        for (int t = 1, on = 0; t < end; t++) {
            const int speaks = std::any_of(words.begin(), words.end(), [&](auto& w) { return t >= w.first && t < w.second; });
            if (speaks != on) { if (on = speaks; !on) v.silence(t * 1000); else if (v.speaks(t * 1000)) face += " listens"; }
            if (t % 60 == 0 && v.finished(t * 1000)) { face += " thinks"; if (v.ahead()) sent.push_back({t, v.ahead()}); }
            if (t == known) v.understood(t * 1000);
        }
        return sent;
    };
    const auto went_on = [](boop_robot::Voice& v) { v.begins(); return v.done().paused; };
    const auto at = [](const Times& sent, size_t i, int end) { return sent.size() > i && sent[i].second == 8 && sent[i].first >= end + 600 && sent[i].first < end + 660; };
    boop_robot::Voice as_built, v;
    check("as he is built, the cloud finds out by itself when somebody has finished", listen(as_built, {{200, 1500}, {2400, 3000}}, 6000).empty());
    check("  but he counts who only took a breath, once for every answer", went_on(as_built) == 1 && went_on(as_built) == 0);
    check("  and his face shows what he believes", face == "listens thinks listens thinks", face);
    listen(as_built, {{200, 1500}, {2400, 3000}}, 2900, 2200);
    check("  as soon as the cloud knows the words he thinks, whatever he still hears", face == "listens thinks" && went_on(as_built) == 1, face);
    v.patience(600, 8, false);
    Times s = listen(v, {{200, 1500}}, 6000);
    check("with patience: silence goes ahead once, 0.6 seconds after the last word", s.size() == 1 && at(s, 0, 1500), std::to_string(s.size()));
    check("  and nobody has gone on", went_on(v) == 0);
    s = listen(v, {{200, 1500}, {1900, 3000}}, 6000);
    check("  a short breath in between does not count", s.size() == 1 && at(s, 0, 3000) && went_on(v) == 0, std::to_string(s.size()));
    s = listen(v, {{200, 1500}, {2400, 2600}}, 6000);
    check("  after a long one he was too quick, and he knows it", s.size() == 2 && at(s, 0, 1500) && at(s, 1, 2600) && went_on(v) == 1, std::to_string(s.size()));
    s = listen(v, {{100, 400}}, 6000);
    check("  a cough is no question", s.empty() && went_on(v) == 0 && face == "listens", face);
    listen(v, {{200, 1500}}, 1900), s = listen(v, {}, 6000);
    check("  and what was before the next question is forgotten", s.empty());

    const auto tells = [](boop_robot::Voice& v, const Times& words, int end, int known = 0) {               // what he tells the cloud in words, and when
        std::string said;
        v.listens();
        for (int t = 1, on = 0; t < end; t++) {
            const int speaks = std::any_of(words.begin(), words.end(), [&](auto& w) { return t >= w.first && t < w.second; });
            if (speaks != on) { if (on = speaks; !on) v.silence(t * 1000); else v.speaks(t * 1000); }
            if (t == known) v.understood(t * 1000);
            if (t % 60) continue;
            v.finished(t * 1000);
            if (const auto w = v.tells(t * 1000)) said += (w == boop_robot::Voice::THAT_WAS_ALL ? " all " : " listens ") + std::to_string(t);
        }
        return said;
    };
    check("in words he says nothing, unless somebody wants it", tells(as_built, {{200, 1500}}, 9000).empty() && tells(v, {{200, 1500}}, 9000).empty());
    v.patience(600, 0, true);
    std::string said;
    check("with that switch he says once that this was all", (said = tells(v, {{200, 1500}}, 9000, 2700)) == " all 2100", said);
    check("  the cloud says nothing to that for five seconds: he tells it that he listens again", (said = tells(v, {{200, 1500}}, 20000)) == " all 2100 listens 7140", said);
    check("  somebody goes on: he says so at once, and then again that this was all", (said = tells(v, {{200, 1500}, {2400, 3000}}, 5000, 4500)) == " all 2100 listens 2400 all 3600", said);
    check("  and never when the cloud knows the words already", (said = tells(v, {{200, 1500}}, 9000, 1900)).empty(), said);
    check("  it knows them, and then nothing more comes: after twenty seconds he says that he listens", (said = tells(v, {{200, 1500}}, 30000, 2700)) == " all 2100 listens 22140", said);
    Times noises;
    for (int t = 1000; t < 60000; t += 3000) noises.push_back({t, t + 150});
    check("  a small noise every three seconds is never a question", (said = tells(v, noises, 60000)).empty(), said);
}

void silence_ahead()                                                            // the same through the real audio service: what goes to the cloud, and what his face is told
{
    for (const int pieces : {0, 8}) {
        Robot r;
        int silent = 0;
        double first = 0, last = 0;
        const auto listen = [&](double most) {                                  // the cloud. What the microphone brings is never quite silent
            for (const double end = now() + most; now() < end; rest(5))
                while (const auto p = r.service.PopPacketFromSendQueue()) {
                    if (!heard(p->payload.data()).first) last = now(), first = silent++ ? first : last;
                }
        };
        { std::lock_guard<std::mutex> l(book_door); face.clear(); }
        r.service.Patience(600, pieces, false);
        r.service.EnableVoiceProcessing(true, true);
        listen(300), person.speaks = true, listen(1000), person.speaks = false;
        const double t = now();
        listen(2000);
        const std::string saw = face;
        if (!pieces) {
            check("nobody has asked for it: only what he hears goes to the cloud, but his face shows that he has noticed", !silent && saw == " thinks", std::to_string(silent) + saw);
            continue;
        }
        check("with patience, eight pieces of silence really go to the cloud, all at once", silent == 8 && last - first < 100, std::to_string(silent) + " in " + ms(last - first));
        check("  as soon as nobody has said a word for 0.6 seconds", first - t >= 600 && first - t < 720, ms(first - t));
        person.speaks = true, listen(500), person.speaks = false, listen(1000);
        check("  somebody goes on: he listens again at once, and the next pause counts like the first one", silent == 16 && face == " thinks listens thinks", std::to_string(silent) + face);
        r.service.EnableVoiceProcessing(false);
    }
}

using boop_robot::told;
void no_echo()                                                                  // to take his own voice out of what he hears costs a quarter of a core, so that only works while there can be an echo
{
    Robot r;
    if (seed % 2) r.speaker.EnableInput(true);                                  // one of M5Stack's other apps has left it on
    r.service.EnableWakeWordDetection(true);
    vad_asked = ns_asked = 0, rest(300);
    const int asked = vad_asked + ns_asked;
    const bool before = echo;
    const float sure = how_sure();
    told = 0;
    check("the microphone stands lower than in M5Stack's program, or his own voice does not fit in", r.speaker.heard_with == boop_robot::OwnVoice::GAIN, std::to_string(r.speaker.heard_with) + " dB");
    const double t = now();
    r.service.PlaySound(std::string_view("123", 3));
    while (!echo && now() - t < 1000) rest(1);
    const double first = r.speaker.all().empty() ? 0 : r.speaker.all()[0].at, on = now() - first;
    rest(70);
    const float sure_then = how_sure();
    check("while he only waits for his name, the noise filter and the detector of voices rest", !asked, std::to_string(asked) + " times in 0.3 s");
    check("  and one detector of voices is enough: the one in Espressif's front end has nothing to do", !vad_twice());
    check("while he is silent, nobody looks for an echo", !before);
    check("  but as soon as he makes a sound: the loudspeaker holds it for 80 ms, and it begins before that", first && on < 60, ms(on));
    r.silent();
    rest(400);
    const bool still = echo;
    rest(500);
    check("  and a moment longer, because a room rings", still && !echo);
    check("  and how sure he has to be of his name is the same all the time: not as much as Espressif wants", sure == boop_robot::OwnVoice::KEEN && sure_then == sure && how_sure() == sure, std::to_string(sure) + ", " + std::to_string(how_sure()));
    check("  then the log gets to know how loud he was in his own ear", told > 20 && told < 60, std::to_string(told * 32) + " ms");
}

void line_opens()                                                               // seen on the real robot on 2026-12-29: the keys for the line had 85 % of a half second, the microphone 9. He did not hear his name in his own sentences for a minute after that, for nothing
{
    boop_robot::Breath breath;
    uint32_t has[boop_robot::Breath::WHO] = {1000000, 100000, 100000, 1000, 1000, 1000, 1000, 1000};
    int64_t t = 100000000;
    const auto half_second = [&](int nobody, int ears, int keys, int listener = 0) { has[0] += nobody * 5000, has[1] += ears * 5000, has[2] += keys * 5000, has[7] += listener * 5000; return breath.out(t += 500000, has); };
    half_second(80, 10, 5);
    const bool cried = half_second(0, 9, 85) || breath.rests(t);
    const auto m = breath.tell();
    check("while a line opens, its keys need that half of the chip for a second. His ears are not to blame, so nothing is left out", !cried && !m.out);
    check("  but the Mac gets to know it", m.tight[0] == 0 && m.tight[1] == 9 && m.tight[2] == 85);
    check("  and when it is his ears, the heavy part of them rests", half_second(1, 93, 0) && breath.rests(t) && breath.tell().out == 1);
    t += boop_robot::Breath::REST, half_second(80, 10, 5), half_second(80, 10, 5);
    int nights = 0;
    for (int i = 0; i < 3; i++) nights += half_second(0, 44, 3, 47);
    check("the listener for his name works there, too, and after a line has opened he catches up for a second: nobody is to blame", !nights && !half_second(20, 44, 3, 25) && !breath.rests(t));
    for (int i = 0; i < 4; i++) nights += half_second(0, 44, 3, 47);
    check("  but when the two of them take all of it for two seconds, the heavy part rests", nights == 1 && breath.rests(t) && breath.tell().out == 1);
}

void out_of_breath()                                                            // taking his own voice out of what he hears takes longer than the sound itself. On 2026-12-29 the watchdog started him anew for that, in the middle of a sentence
{
    double longest[2];
    for (const bool guarded : {false, true}) {
        boop_robot::Breath breath;
        lungs = guarded ? &breath : nullptr, work = {}, work.step = 38000 + int(seed % 5) * 1000;
        {
            Robot r;
            r.service.EnableWakeWordDetection(true);
            rest(1500);
            double t = now();
            r.start(), r.sentence("one");
            for (int i = 0; i < 200; i++) until(t + std::max(0, i - 5) * 60), r.piece(i);
            const bool quiet_ears = !echo;
            r.stop();
            const bool whole = r.silent() && r.numbers() == row(0, 200) && r.longest_hole() < 10;
            longest[guarded] = double(work.longest) / 1000;
            if (guarded) {
                check("his ears get too slow while he speaks: after a second at the most, others get a turn again", longest[0] > 10000 && longest[1] < 1100, ms(longest[1]) + ", and without the look at it " + ms(longest[0]));
                check("  because the heavy part of it rests for as long as he speaks. Nobody hears that", quiet_ears && whole, (quiet_ears ? "it rests, longest hole " : "it works on, longest hole ") + ms(r.longest_hole()) + ", pieces " + std::to_string(r.numbers().size()));
                const auto m = breath.tell();
                check("  the Mac gets to know it, and who had that half of the chip", m.out == 1 && m.tight[0] < 2 && m.tight[1] > 97, std::to_string(m.out) + " time, nobody " + std::to_string(m.tight[0]) + " %, his ears " + std::to_string(m.tight[1]) + " %");
                work.step = 20000, rest(50000);                                 // whatever made it so slow is over
                t = now(), r.start(), r.sentence("two");
                bool again = false;
                for (int i = 200; i < 220; i++) until(t + std::max(0, i - 205) * 60), r.piece(i), again |= echo;
                r.stop(), r.silent();
                check("  and in an answer a minute later he takes his voice out again, and has time enough", again && breath.tell().out == 0);
            }
        }
        lungs = nullptr, work = {};
    }
}

void everything_at_once()                                                       // nobody knows what comes at the same moment. It may never get stuck, and it may never stay deaf
{
    Robot r;
    std::atomic<bool> over{false};
    const unsigned mine = seed;
    const auto run = [&](unsigned who, auto f) { start_task(&r, [&, mine, who, f] { std::mt19937 dice(mine * 10 + who); while (!over) f(dice); }); };
    run(0, [&](std::mt19937& d) {                                               // the cloud
        const int what = int(d() % 40);
        if (what == 0) r.stop();
        else if (what == 1) r.start();
        else if (what == 2) r.sentence("x");
        else if (what == 3) r.close();
        else if (what == 4) rest(double(d() % 300));
        else r.piece(int(d() % 1000), d() % 5 ? LOUD : QUIET, d() % 3 != 0, d() % 10 ? UINT32_MAX : d() % 5), rest(double(d() % 50));
    });
    run(1, [&](std::mt19937& d) {                                               // the main task
        const int what = int(d() % 6);
        if (what == 0) r.service.CutAnswer();
        else if (what == 1) r.service.EnableVoiceProcessing(true, d() % 2);
        else if (what == 2) r.service.EnableVoiceProcessing(false);
        else if (what == 3) r.service.ResetDecoder();
        else if (what == 4) while (r.service.PopPacketFromSendQueue()) {}
        rest(double(d() % 90));
    });
    run(2, [&](std::mt19937& d) { r.service.PlaySound(std::string_view("1234567", 1 + d() % 6)), rest(double(d() % 700)); });
    run(3, [&](std::mt19937& d) { r.service.Understood(), r.service.IsIdle(), rest(double(d() % 60)); });
#ifdef REAL_TIME
    rest(5000);
#else
    rest(9000);
#endif
    over = true;
    const double t = now();
    while (tasks_of(&r) && now() - t < 8000) rest(5);
    if (tasks_of(&r)) std::printf("WRONG everything at the same time: somebody waits for ever, seed %u\n", mine), std::fflush(stdout), std::_Exit(3);
    r.service.CutAnswer(), r.silent(), rest(500);
    const size_t before = r.numbers().size();
    r.start(), r.sentence("last");
    for (int i = 500; i < 512; i++) r.piece(i);
    r.stop();
    const bool quiet = r.silent();
    const auto n = r.numbers();
    check("everything at the same time: nobody waits for ever, and afterwards he speaks as always", quiet && n.size() >= before + 12 && std::vector<int>(n.end() - 12, n.end()) == row(500, 512), ms(now() - t));
}
}  // namespace

namespace boop_robot {
void voice(const int16_t*, int, int) {}
void gentle(int16_t* pcm, int n, int volume)
{
    const std::vector<int16_t> it(pcm, pcm + n);
    std::lock_guard<std::mutex> l(book_door);
    for (size_t i = MARK; i < it.size(); i++) if (const Label is = label(it, i); is.kind) spared.push_back(volume == 70 ? is.number : -1), pcm[i + 3] = GENTLE;
}
void room(const int16_t*, int, int) {}
void answered(const Answer& a) { std::lock_guard<std::mutex> l(book_door); answers.push_back(a); }
void called(bool they_go_on, int) { std::lock_guard<std::mutex> l(book_door); face += they_go_on ? " goes-on" : " waits"; }
void ding() { std::lock_guard<std::mutex> l(book_door); face += " ding"; }
void finished(bool yes) { std::lock_guard<std::mutex> l(book_door); face += yes ? " thinks" : " listens"; }
bool breathless()                                                               // as boop_robot.cc does it
{
    if (!lungs) return false;
    const int64_t t = esp_timer_get_time();
    if (lungs->due(t) && lungs->out(t, {uint32_t(t - work.all), uint32_t(work.all)})) vTaskDelay(1);
    return lungs->rests(t);
}
}  // namespace boop_robot

int main(int n, char** words)                                                   // chip 40: every part with 40 seeds. chip 1 tap 7: only that part, only the seed 7
{
    const unsigned rounds = n > 1 ? unsigned(atoi(words[1])) : 1, only = n > 3 ? unsigned(atoi(words[3])) : 0;
#ifdef REAL_TIME
    std::vector<std::thread> all;
    for (unsigned mine = 1; mine <= rounds; mine++) all.emplace_back([mine] { seed = mine, everything_at_once(); });
    for (auto& t : all) t.join();
#else
    const std::pair<const char*, void (*)()> ALL[] = {{"whole", whole_answer}, {"late", late_net}, {"little", a_little_late}, {"breath", breath}, {"lost", lost_pieces}, {"tap", tap}, {"tap_at_the_end", tap_at_the_end}, {"two", two_in_a_row}, {"goodbye", goodbye},
                                                      {"short", short_answer}, {"fast", too_fast}, {"own", own_sounds}, {"name", his_name}, {"microphone", microphone}, {"patience", patience}, {"silence", silence_ahead}, {"echo", no_echo}, {"line_opens", line_opens}, {"out_of_breath", out_of_breath}, {"everything", everything_at_once}};
    for (auto& [name, f] : ALL) {
        if (n > 2 && strcmp(name, words[2])) continue;
        for (seed = only ? only : 1; seed <= (only ? only : rounds); seed++) { World world(seed); f(); }
    }
    if (n < 3) {
        const bool found = std::any_of(answers.begin(), answers.end(), [](const auto& a) { return a.pieces == 60 && !a.holes && !a.missing && a.late == 250 && std::abs(a.spoke - whole_ms) <= 3; });
        check("the numbers for the Mac tell the same", found, tell(answers.empty() ? boop_robot::Answer{} : answers[0]) + ", heard " + ms(whole_ms));
    }
#endif
    int bad = 0;
    for (const Check& c : checks) {
        bad += c.bad;
        std::printf("%s%s%s%s", c.bad ? "WRONG " : "ok    ", c.what.c_str(), c.note.empty() ? "" : "  ", c.note.c_str());
        if (c.bad) std::printf("  (seed %u, and %d of %d)", c.seed, c.bad, c.bad + c.good);
        std::printf("\n");
    }
    return bad != 0;
}
