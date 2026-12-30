// voice_talk.cpp - whole talks. The real application.cc, its real lines to the cloud and the real audio service work together here, with a pretend cloud and a pretend net (voice_talk.h),
// and with somebody who taps and calls at the worst moments. voice_chip.cpp asks whether the audio service does its work. This one asks what people would notice: is he ever deaf, mute or
// stuck? Built and judged by test_voice.py.
//     talk                all scenes and all rounds, two at a time
//     talk bad 17         only round 17 with a bad net, and its whole diary. What goes wrong once goes wrong again
//     talk bad 1 2000     many rounds, for a night when nobody needs the Mac
//     talk edge           a mistake on purpose, to see whether the watchdog for the memory is awake
#include <malloc/malloc.h>
#include <signal.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#include <bit>
#include <random>

#include "application.h"
#include "audio_engine.h"

bool offers_mqtt = true, offers_websocket = true;

// ---------------------------------------------------------------- so many bytes of memory are in use
std::atomic<int64_t> bytes{0}, blocks{0};                                       // blocks: a queue works with pieces of about 4 kB, and it keeps one or two for later as it likes. So they are counted on their own
void count(void* p, int one) { const auto n = int64_t(malloc_size(p)); if (n > 4000 && n <= 4096) blocks += one; else bytes += one * n; }
void* take(size_t n) { void* p = std::malloc(n); return count(p, 1), p; }
void give(void* p) { count(p, -1), std::free(p); }
void* operator new(size_t n) { return take(n); }
void operator delete(void* p) noexcept { give(p); }
void operator delete(void* p, size_t) noexcept { give(p); }

namespace {
double now() { return double(esp_timer_get_time()) / 1000; }                    // ms
void rest(double ms) { sleep_us(int64_t(ms * 1000)); }
std::mt19937 dice;
int D(int n) { return int(dice() % unsigned(n)); }                              // 0 to n - 1
bool chance(int percent) { return D(100) < percent; }

struct Bell {                                                                   // somebody waits here until it rings, or until his time has come
    Mutex door;
    Condition bell;
    unsigned rung = 0;
    void ring() { std::lock_guard<Mutex> l(door); rung++, bell.notify_all(); }
    void wait(unsigned seen, double until)                                      // seen: what "rung" was before he looked around. It may have rung since then
    {
        std::unique_lock<Mutex> l(door);
        while (rung == seen && now() < until) bell.wait_for(l, std::chrono::microseconds(int64_t((until - now()) * 1000) + 1));
    }
};

// ---------------------------------------------------------------- the diary, and how a round ends
struct Result { bool over, bad; int talks, answers; char why[200]; };           // lies in memory that the first process sees, too. answers: he said them from the first piece to the last
Result* result;
bool aloud = false;
double show = 10000;                                                            // so much of the diary is shown when something goes wrong, ms
std::vector<std::pair<double, std::string>> diary;
Bell something;                                                                 // rings when something happens
[[noreturn]] void finish()
{
    if (aloud) for (auto& [t, s] : diary) if (t >= diary.back().first - show) std::printf("      %8.2f s  %s\n", t / 1000, s.c_str());
    result->over = true, std::fflush(stdout), std::_Exit(0);
}
[[noreturn]] void ends_badly(double t, const char* why) { result->bad = true, snprintf(result->why, sizeof result->why, "%s", why), diary.push_back({t, std::string("WRONG: ") + why}), finish(); }
void wrong(const std::string& why) { ends_badly(now(), why.c_str()); }
void last_word(const char* why) { ends_badly(diary.empty() ? 0 : diary.back().first, why); }  // when nothing works any more, not even the clock

// ---------------------------------------------------------------- the loudspeaker. It holds 80 ms, as the real one
void look_at_piece(int piece, double at);
void he_dings();
struct Speaker : AudioCodec {
    double dry = 0;                                                             // until then it has something to play
    std::set<int> heard;                                                        // these pieces
    std::function<void()> on_bridge;                                            // something without a word of the cloud in it begins
    void OutputData(std::vector<int16_t>& pcm) override
    {
        const double from = std::max(dry, now());
        bool any = false;
        for (size_t i = MARK; i < pcm.size();) {
            const Label is = label(pcm, i);
            if (is.kind == LOUD) heard.insert(is.number), look_at_piece(is.number, from + double(i - MARK) / 24);
            if (is.kind == SOFT) he_dings();
            any = any || is.kind, i += is.kind ? 1440 : 1;
        }
        dry = from + double(pcm.size()) / 24;
        if (any) sounds(dry);
        if (!any && on_bridge) std::exchange(on_bridge, nullptr)();
        rest(std::max(.7, dry - 80 - now()));                                   // .7: copying takes a moment, too
    }
} speaker;
}  // namespace

// ---------------------------------------------------------------- one line to the cloud: one talk
enum Way { WEBSOCKET, OLD_WAY };                                                // the old way: the words go over MQTT, the sound goes over UDP
enum What { NOTHING, START, SENTENCE, PIECE, PAUSE, STOP, HEARD, HANG_UP };     // what the cloud says. PAUSE: a piece without a sound in it
struct Message { double at; std::string text; What what = NOTHING; int piece = 0, answer = 0; Heard heard = {}; };   // at: then it is there. heard: of what he hears
struct Step { double at; What what; };
struct Line {
    Way way;
    int number;
    bool open = true;                                                           // nobody has hung up
    bool gone = false;                                                          // the cloud has hung up, or the line broke
    bool failed = false;                                                        // something could not be sent
    bool left = false;                                                          // he does not want it any more
    bool says_hello = true, listens = false;                                    // the cloud
    bool looked = false;                                                        // the watcher has seen how much of the beginning got there
    int sounds = 0, enough = 0, all_sounds = 0;                                 // so many pieces of what he hears are there, so many the cloud wants before it answers, and so many since the call
    double first = 0, last = 0;                                                 // the first and the last moment that it has heard
    int jumps = 0;                                                              // so often something was missing in there
    bool answered = false;                                                      // from its answer on nobody counts that any more: after his own words the microphone rests for a moment
    double last_sound = 0, thinks = 0, breaks = 0;                              // when the last piece came, when the cloud will have thought enough, and when the line will break. 0: not at all
    double called = 0, told = 0;                                                // since when he hears what somebody says, and when the cloud was told for the first time that he listens
    double stuck = 0;                                                           // until then nothing gets from here to the cloud, though the other direction works
    int stops = 0, heard_then = 0;                                              // so often he has told the cloud that this was all, and so many pieces of what he heard were there the last time
    int kept = 0;                                                               // so many bytes wait here for that
    double due[2] = {0, 0};                                                     // on one way nothing overtakes
    std::deque<Message> up, down[2];                                            // on the old way the sound has a way of its own: down[1]
    std::deque<Step> script;                                                    // what the cloud is going to say
    Bell bell;
};

namespace {
struct Plan {                                                                   // what kind of day it is, in percent
    int fails = 0;                                                              // a line does not open
    int breaks = 0;                                                             // a line breaks in the middle of a talk
    int halts = 0;                                                              // a piece of an answer comes up to 0.9 seconds late
    int refused = 0;                                                            // a message can not be sent, and the line stays there all the same
    int hangs_up = 15, more = 20, empty = 5;                                    // after an answer the cloud hangs up; an answer has two or three parts; a part has no sound
    bool away = false;                                                          // the Wi-Fi goes away again and again
    bool websocket = true, mqtt = true;                                         // the ways that the cloud offers
} plan;
enum Opening { GOOD, NO_DNS, NO_ANSWER, NO_KEYS, NO_WEBSOCKET, NO_HELLO };      // how it goes when he opens a line
std::deque<Opening> openings;                                                   // a scene says so. Otherwise the dice do
std::function<void(Line&)> next_answer;                                         // so does a scene with what the cloud says
bool mqtt_fails = false, mqtt_breaks_at_the_end = false, refuse = false;        // refuse: the next message can not be sent
double deaf_for = 7500;                                                         // so long it may be deaf after he has told it that this was all
double slowly = 0;                                                              // a line needs so much longer to open
bool in_words = false, only_then = false;                                       // he tells the cloud when somebody has finished (the third number of "patience"); and it waits for that
enum Opinion { IGNORES_IT, ANSWERS, FINDS_NO_WORDS } opinion = IGNORES_IT;      // what the cloud does then. Nobody knows that of the real one, so he has to get along with all three
int mqtt_calls = 0;
std::vector<std::shared_ptr<Line>> lines;
Line* line() { return lines.empty() ? nullptr : lines.back().get(); }           // the one that he has now, or had last
Bell for_cloud;
double away = 0, offline = 0;                                                   // until then there is no Wi-Fi, and when the chip noticed that the last time
double wanted = 0, stopped = 0;                                                 // when somebody last wanted something from him (0: he has done it), and when somebody interrupted him
struct Answer { std::vector<int> pieces; double begins = 0, over = 0; bool done = false; };   // when he heard that it begins, and that this was all. done: nobody has to look at it any more
std::map<int, Answer> answers;                                                  // those that he has heard of
struct Came { double at; int answer; };
std::map<int, Came> came;                                                       // when a piece got to the chip, and what it belongs to
int pieces = 0, all_answers = 0;                                                // of the cloud. From 0x7000 on there are the numbers of his own beeps
void forget_answers() { for (auto& [n, a] : answers) a.done = true; }           // somebody has interrupted him, so he need not say them
bool halt() { return now() < std::max(away, line() ? line()->stuck : 0) + 1500; }        // the net stands still, or did a moment ago. The main task may wait for it, up to ten seconds

double named = 0;                                                               // when he last heard his name
double microphone_since()                                                       // and since when he hears for the cloud
{
    return Application::GetInstance().GetAudioService().IsAudioProcessorRunning() ? double(asked->since[std::countr_zero(unsigned(AS_EVENT_AUDIO_PROCESSOR_RUNNING))]) / 1000 : now();
}
int numbers = 0;                                                                // of the talks
std::shared_ptr<Line> new_line(Way way)
{
    if (!lines.empty()) lines.back()->left = true, lines.back()->bell.ring();
    lines.push_back(std::make_shared<Line>());
    Line& l = *lines.back();
    l.way = way, l.number = ++numbers;
    l.called = microphone_since(), l.called += named > l.called - 1000 ? 850 : 0;                           // after his name he waits at first how they go on, for 0.8 seconds at the most
    if (way == WEBSOCKET && chance(plan.breaks)) l.breaks = now() + 500 + D(12000);
    for_cloud.ring();
    return lines.back();
}

void tell(Line& l, std::string text, What what = NOTHING)                       // the cloud says something. In front of its words stands the number of the talk
{
    if (text[0] == '{') text.insert(1, "\"session_id\":\"" + std::to_string(l.number) + "\",");
    const bool sound = what == PIECE || what == PAUSE, other = sound && l.way == OLD_WAY;
    double& due = l.due[other];
    due = std::max(due, std::max(now(), away) + 20 + D(30));
    if (other && (now() < away || chance(2))) return;                           // UDP loses some, and nobody notices
    l.down[other].push_back({due, text, what, pieces, all_answers}), l.bell.ring();
}

// As esp_ssl.cc does it: the chip keeps 5760 bytes that have not got there yet, and what does not fit waits ten seconds at the most
bool sends(Line& l, const std::atomic<bool>& up, const std::string& text, size_t size, const Heard& heard = {})
{
    const int bytes = int(size) + 35;                                           // the keys and the envelope
    const double end = now() + 10000;
    const auto free = [&] { return std::max(away, l.stuck); };
    if (!text.empty() && l.told && (std::exchange(refuse, false) || chance(plan.refused))) return note("  a message can not be sent, but the line stays there"), l.failed = true, false;
    while (now() < free() && l.kept + bytes > 5760) {
        if (!up || now() >= end) return note("  a message can not be sent"), l.failed = true, false;
        rest(20);
    }
    l.kept = now() < free() ? l.kept + bytes : 0;
    l.up.push_back({std::max(l.up.empty() ? 0 : l.up.back().at, std::max(now(), free()) + 20 + D(40)), text, NOTHING, 0, 0, heard}), for_cloud.ring();
    return true;
}

bool next(Line& l, int way, const std::atomic<bool>& up, Message& m)            // whoever receives waits here. false: there will never be more
{
    while (up) {
        const unsigned seen = l.bell.rung;
        auto& all = l.down[way];
        const double at = all.empty() ? now() + 5000 : std::max(all.front().at, away);
        if (l.way == WEBSOCKET ? all.empty() && !l.open : l.left && all.empty()) return false;              // on the old way all talks share one line, and the last words of a talk still come when the next one is there
        if (!all.empty() && at <= now()) {
            m = all.front(), all.pop_front();
            if (m.what == START) answers[m.answer].begins = now(), answers[m.answer].done = now() < stopped + 650, wanted = 0;                // perhaps the cloud did not know yet that somebody has interrupted him. Then nobody has to hear it: see look_at_piece()
            if (m.what == PIECE) came[m.piece] = {now(), m.answer};
            // On the old way the words and the sound go different ways, and one can overtake the other. That is how it is there, so what comes together with "start" or later than "stop" does not count
            const double early = l.way == OLD_WAY ? 20 : 0;
            if (const auto a = answers.find(m.answer); a != answers.end() && !a->second.over) {
                if (m.what == PIECE && now() >= a->second.begins + early) a->second.pieces.push_back(m.piece);
                if (m.what == STOP) a->second.over = now(), std::erase_if(a->second.pieces, [&](int n) { return now() < came[n].at + early; });
            }
            return true;
        }
        l.bell.wait(seen, at);
    }
    return false;
}

// ---------------------------------------------------------------- the cloud
void answer(Line& l)                                                            // makes up what it will say, and when
{
    double t = now() + 50 + D(400);
    l.script.push_back({now(), HEARD});
    for (int parts = chance(plan.more) ? 2 + D(2) : 1; parts; parts--) {
        const int n = chance(plan.empty) ? 0 : D(3) ? 3 + D(40) : 3 + D(110);
        const double ahead = l.way == OLD_WAY ? D(1500) : D(3) ? D(1500) : D(4500);              // so far it runs ahead of his voice
        l.script.push_back({t, START});
        if (l.way == OLD_WAY) t += 100 + D(300);                                // or the first sound would overtake the word "start". In truth the cloud needs longer to make it
        const double begin = t;
        for (int i = 0; i < n; i++) {
            if (!i || !D(20)) l.script.push_back({t, SENTENCE});
            t = std::max(t, begin + i * 60 - ahead) + (chance(plan.halts) ? D(900) : 0);
            l.script.push_back({t, i % 15 > 12 ? PAUSE : PIECE});
        }
        l.script.push_back({t, STOP});
        t += D(3) ? 0 : D(700);
    }
    if (chance(plan.hangs_up)) l.script.push_back({t, HANG_UP});
}

void hears(Line& l, const Message& m)                                           // the cloud, one message
{
    const std::string& text = m.text;
    const auto has = [&](const char* s) { return text.find(s) != text.npos; };
    if (text.empty()) {
        l.all_sounds++, l.sounds++, l.last_sound = now();
        const double first = m.heard.first * 2., last = m.heard.last * 2.;
        if (!m.heard.first) return;                                             // silence that he has made up
        if (l.last && first <= l.last) wrong("the cloud hears something twice");
        if (!l.answered) l.jumps += (l.last && first > l.last + 2) + m.heard.jumps;
        l.first = l.first ? l.first : first, l.last = last;
    }
    else if (has("\"hello\"")) {
        const std::string sound = R"("audio_params":{"sample_rate":24000,"frame_duration":60})";
        const std::string way = R"(,"udp":{"server":"cloud","port":1,"key":"00000000000000000000000000000000","nonce":"01000000000000000000000000000000"}})";
        if (l.says_hello) tell(l, l.way == WEBSOCKET ? R"({"type":"hello","transport":"websocket",)" + sound + "}" : R"({"type":"hello","transport":"udp",)" + sound + way);
    } else if (has("\"state\":\"start\"")) {
        l.listens = true, l.sounds = 0, l.enough = only_then ? INT_MAX : 8 + D(50), l.thinks = 0, l.last_sound = now(), l.told = l.told ? l.told : now(), note("  cloud: he listens");
    } else if (has("\"listen\"") && has("\"state\":\"stop\"")) {
        note("  cloud: he says that this was all"), l.stops++, l.heard_then = l.all_sounds;
        if (opinion == ANSWERS && l.listens && !l.thinks) l.thinks = now() + 200 + D(700);
        if (opinion == FINDS_NO_WORDS && !l.thinks) l.listens = false;          // and it does not listen any more until he says that he does
    } else if (has("\"abort\"")) {
        note("  cloud: somebody has interrupted him");
        l.script.clear();
        tell(l, R"({"type":"tts","state":"stop"})", STOP);
    } else if (has("\"goodbye\"")) l.open = false, l.script.clear(), note("  cloud: he has hung up");
}

void says(Line& l, What what)                                                   // the cloud, one step of its script
{
    const std::string tts = R"({"type":"tts","state":")";
    if (what == START) all_answers++, l.answered = true, note("  cloud: an answer begins"), tell(l, tts + "start\"}", START);
    else if (what == SENTENCE) tell(l, tts + R"(sentence_start","text":"a sentence"})");
    else if (what == PIECE || what == PAUSE) pieces = (pieces + 1) % 0x7000, tell(l, {char(what == PIECE ? LOUD : QUIET), char(pieces >> 8), char(pieces)}, what);
    else if (what == STOP) note("  cloud: that was the answer"), tell(l, tts + "stop\"}", STOP);
    else if (what == HEARD) tell(l, R"({"type":"stt","text":"what somebody said"})"), tell(l, R"({"type":"llm","emotion":"happy"})");
    else if (what == HANG_UP) {
        note("  cloud: goodbye");
        if (l.way == OLD_WAY) tell(l, R"({"type":"goodbye"})");
        l.open = false, l.gone = true, l.bell.ring();
    }
}

double serve(Line& l)                                                           // does what is to do now, and says when there will be more
{
    if (!l.open) return now() + 5000;
    while (l.open && !l.up.empty() && l.up.front().at <= now()) { const Message m = l.up.front(); l.up.pop_front(), hears(l, m); }
    if (l.listens && l.sounds >= l.enough && !l.thinks) l.thinks = now() + 200 + D(1500);
    if (l.thinks && now() >= l.thinks) l.listens = false, l.thinks = 0, next_answer ? next_answer(l) : answer(l);
    while (l.open && !l.script.empty() && l.script.front().at <= now()) { const What what = l.script.front().what; l.script.pop_front(), says(l, what); }
    if (l.open && l.breaks && now() >= l.breaks) note("  the line breaks"), l.open = false, l.gone = true, l.down[0].clear(), l.bell.ring();
    double t = now() + 5000;
    if (!l.up.empty()) t = std::min(t, l.up.front().at);
    if (!l.script.empty()) t = std::min(t, l.script.front().at);
    if (l.thinks) t = std::min(t, l.thinks);
    if (l.breaks) t = std::min(t, l.breaks);
    return t;
}

void cloud()
{
    for (;;) {
        const unsigned seen = for_cloud.rung;
        double t = now() + 5000;
        for (size_t i = 0; i < lines.size(); i++) { const auto l = lines[i]; t = std::min(t, serve(*l)); }
        for_cloud.wait(seen, t);
    }
}

void wifi()                                                                     // goes away now and then
{
    for (;;) {
        rest(8000 + D(25000));
        const double most = 500 + D(14000);
        away = now() + most, note("  the Wi-Fi is away for " + std::to_string(int(most)) + " ms");
        if (most > 6000 && D(2)) {
            rest(5000), note("  the chip notices that"), offline = now(), Board::GetInstance().tell(NetworkEvent::Disconnected, "");
            rest(away - now() + 100), Board::GetInstance().tell(NetworkEvent::Connected, "home");
        }
        rest(away - now());
    }
}

// ---------------------------------------------------------------- he and the people
Application& he() { return Application::GetInstance(); }
DeviceState state() { return he().GetDeviceState(); }
double calls = 0, opened = 0, tapped = 0;                                       // when he last called the cloud, when his last line opened, and when somebody tapped to stop him or to hang up
bool enough = false;                                                            // somebody wants to hang up
int changes = 0, changes_then = 0;                                              // so often he has begun something else, and so often when somebody wanted something from him

void wants(const char* what)
{
    note(what), wanted = now(), changes_then = changes;
    if (state() != kDeviceStateIdle) forget_answers();
    if (state() == kDeviceStateSpeaking) stopped = now();
}
void tap()
{
    const DeviceState s = state();
    wants("SOMEBODY TAPS");
    if (s != kDeviceStateIdle) tapped = now();
    if (s == kDeviceStateListening) stopped = now();
    if (s == kDeviceStateConnecting || s == kDeviceStateListening) enough = true;
    if (s == kDeviceStateConnecting) wanted = 0;                                // he hangs up when the line is open
    he().ToggleChatState();
}
bool hears_names() { return he().GetAudioService().IsWakeWordRunning() && ear.hears_names(); }
bool call()                                                                     // in this moment he is sure that it was his name
{
    if (!hears_names()) return false;
    const double t = now();
    for (ear.hears_its_name(); named < t; rest(1)) if (now() > t + 100) return false;                       // he listens for it no more, because he has just finished speaking
    return true;
}
bool microphone_on() { return he().GetAudioService().IsAudioProcessorRunning(); }

double question = 0;                                                            // when it began
bool says_his_name(double late, double pause = 0, double then = 0)              // aloud. So much later he is sure, and after a pause they go on for so long, or they say nothing more
{
    person.speaks = true, rest(900), person.speaks = false;
    const double end = now();
    for (bool sure = false, asked = false;; rest(1)) {
        const double t = now() - end;
        if (!sure && t >= late && !std::exchange(sure, true) && !call()) return person.speaks = false;
        if (then && !asked && t >= pause) asked = person.speaks = true, question = now();
        if (asked && t >= pause + then) person.speaks = false;
        if (sure && t >= pause + then) return true;
    }
}

// The sound that says "I listen": when they wait for him, and never into a question. boop_robot.cc plays it in a task of its own
std::atomic<bool> pop{false};
int dings = 0;
double knew = 0, waits = 0;                                                     // when he knew how they go on after his name, and since when they wait for the sound
bool goes_on = false;
void small_sounds()
{
    for (;; rest(20)) if (const DeviceState s = state(); pop && s != kDeviceStateIdle && pop.exchange(false) && s != kDeviceStateSpeaking) he().GetAudioService().PlaySound(Lang::Sounds::OGG_POPUP, 2, true);
}
void he_dings()
{
    dings++, waits = 0, note("  the sound that says \"I listen\"");
    if (goes_on && now() < knew + 3000) wrong("somebody asks him something, and he makes a sound");
}

void speaks_to_him(double ms) { person.speaks = true, rest(ms), person.speaks = false; }
void words()                                                                    // somebody speaks to him, and falls silent, and goes on
{
    for (;;) if (rest(100 + D(D(3) ? 900 : 4000)); microphone_on()) speaks_to_him(50 + D(2500));
}
void tells_in_words(bool silence = false) { in_words = true, he().GetAudioService().Patience(600, silence ? 8 : 0, true); }

void somebody()                                                                 // as often as not he taps or calls right after something has happened: that is when things go wrong
{
    for (;;) {
        if (D(2)) rest(200 + D(4000));
        else something.wait(something.rung, now() + 8000), rest(D(3) ? D(40) : D(300));
        const DeviceState s = state();
        const int what = D(10);
        if (s != kDeviceStateIdle && what > (s == kDeviceStateSpeaking ? 1 : 0)) continue;                 // mostly he lets him talk
        if (s == kDeviceStateIdle ? what < 3 : s != kDeviceStateSpeaking || what) tap();
        else if (D(2)) call();
        else D(2) ? says_his_name(D(300)) : says_his_name(D(300), D(500), 200 + D(2000));
    }
}

// ---------------------------------------------------------------- what may never happen
double patience = 2500;                                                         // so long may he talk to a line that is gone
struct Since {
    double t = 0;
    bool longer(bool is, double most) { t = !is ? 0 : t ? t : now(); return is && now() - t > most; }
};

bool thrown_away(double call)                                                    // the microphone had been off for a moment, or he begins to speak: he threw away what was left in it, with his name
{
    return call && call == named && std::abs(double(esp_afe_sr_data_t::here.load()->began) / 1000 - named) < 5;
}

void look_at_piece(int piece, double at)
{
    const auto c = came.find(piece);
    if (c == came.end() || at < stopped + 300 || halt() || thrown_away(stopped)) return;
    // On the old way the last sound of an answer can come so late that he takes it for a part of the next one. And what comes right after somebody has stopped him was on its way already
    const bool old = (line()->way == OLD_WAY ? c->second.at : answers[c->second.answer].begins) < stopped + 400;
    if (old) wrong("somebody has interrupted him, and he goes on");
}
void look_at_answers()
{
    for (auto& [number, a] : answers) {
        if (a.done || !a.over || now() < std::max(a.over, speaker.dry) + 1500) continue;
        a.done = true;
        const auto lost = std::find_if(a.pieces.begin(), a.pieces.end(), [](int p) { return !speaker.heard.count(p); });
        if (lost != a.pieces.end()) wrong("piece " + std::to_string(lost - a.pieces.begin() + 1) + " of an answer was never heard, and it had " + std::to_string(a.pieces.size()));
        result->answers += !a.pieces.empty();
    }
}

void watch()
{
    Since deaf, tied, off, himself, spies, secret, unheard, mute, alone, sleepy, sleepless;
    for (;; rest(50)) {
        const DeviceState s = state();
        const bool rests = s == kDeviceStateIdle, listens = s == kDeviceStateListening, speaks = s == kDeviceStateSpeaking;
        const bool names = hears_names(), hears = microphone_on();
        const PowerSaveLevel power = Board::GetInstance().power;
        Line* l = line();
        const bool on = l && l->open, busy = on && (!l->script.empty() || l->thinks || !l->down[0].empty() || !l->down[1].empty());
        const bool silent = now() > speaker.dry;
        if (deaf.longer(rests && !names, 2500)) wrong("he rests, and nobody can wake him");
        if (tied.longer(speaks && !names && !halt(), 2000)) wrong("he speaks, and nobody can stop him by calling him");
        if (off.longer(listens && !(hears && esp_afe_sr_data_t::here.load()->works()), 2500)) wrong("he listens, but the microphone is off");
        if (himself.longer(speaks && hears && !halt(), 1000)) wrong("he speaks, and the microphone is on, so he answers himself");
        if (spies.longer(rests && hears, 1000)) wrong("he rests, but the microphone is on");
        if (waits && now() > waits + 1500 && !halt()) wrong("somebody calls him and waits, and there is no sound");
        if (secret.longer(listens && on && !l->listens && !busy && !halt(), l && l->stops ? deaf_for : 2500)) wrong("he listens, but the cloud does not know it");
        if (l && l->stops && !in_words) wrong("he tells the cloud that this was all, and nobody wants that from him");
        if (unheard.longer(listens && on && l->listens && now() - l->last_sound > 500 && !halt(), 2500)) wrong("he listens, but nothing of it gets to the cloud");
        if (mute.longer(speaks && on && !busy && silent && !halt(), 2500)) wrong("he speaks without a sound");
        if (alone.longer((listens || speaks) && !on && silent && !halt(), patience)) wrong("he talks to nobody, because the line is gone");
        if (s == kDeviceStateConnecting && now() > microphone_since() + 50000) wrong("he calls the cloud and never stops");
        if (sleepy.longer((listens || speaks) && on && power != PowerSaveLevel::PERFORMANCE && !halt(), 1000)) wrong("he talks, but the Wi-Fi sleeps between the words");
        if (sleepless.longer(rests && power == PowerSaveLevel::PERFORMANCE, 2500)) wrong("he rests, but the Wi-Fi never does");
        // He has done something else since then, or he had just finished speaking, so he listens already
        if (wanted && (changes != changes_then || knew > wanted || thrown_away(wanted))) wanted = 0;
        if (wanted && now() > wanted + 2500 && !halt()) wrong("somebody taps or calls, and nothing happens");
        if (l && l->told && now() > l->told + 700 && !std::exchange(l->looked, true) && on && !halt())
            if (const int want = std::min(78, int((l->told - l->called) / 60) - 5); l->all_sounds < want)                      // 4.8 seconds, not more: then the queue is full
                wrong("somebody spoke while the line opened: " + std::to_string(want) + " pieces of it should be there, and only " + std::to_string(l->all_sounds) + " are");
        look_at_answers();
    }
}
}  // namespace

void note(const std::string& s) { diary.push_back({now(), s}), something.ring(); }

void new_state()
{
    static DeviceState was = kDeviceStateUnknown;
    const DeviceState s = state();
    if (s == was) return;
    const bool talked = was == kDeviceStateListening || was == kDeviceStateSpeaking || was == kDeviceStateConnecting;
    was = s, changes++;
    if (s == kDeviceStateIdle || s == kDeviceStateSpeaking) waits = 0;
    note(s == kDeviceStateIdle ? "he rests" : s == kDeviceStateConnecting ? "he calls the cloud" : s == kDeviceStateListening ? "he listens" : s == kDeviceStateSpeaking ? "he speaks" : "he starts");
    if (s == kDeviceStateConnecting) calls = now(), enough = false;
    if (s == kDeviceStateIdle && talked && opened > calls && !enough && now() > tapped + 3000 && !line()->gone && !line()->failed && offline < opened && !halt()) wrong("a talk ends all by itself");
}

namespace boop_robot {
void voice(const int16_t*, int, int) {}
void gentle(int16_t*, int, int) {}
void room(const int16_t*, int, int) {}
void answered(const Answer&) {}
void finished(bool) {}
void called(bool they_go_on, int ms)
{
    note("  after " + std::to_string(ms) + " ms he knows that they " + (they_go_on ? "go on" : "wait for him")), goes_on = they_go_on, knew = now();
    waits = !they_go_on && (state() == kDeviceStateConnecting || state() == kDeviceStateListening) ? now() : 0;
}
void ding() { pop = true; }
bool breathless() { return false; }
bool stranger() { return true; }
void line_open(int ms, bool websocket)
{
    note(ms < 0 ? "  no line" : "  the line is open after " + std::to_string(ms) + " ms: " + (websocket ? "WebSocket" : "the old way"));
    if (ms >= 0) opened = now(), result->talks++;
}
}  // namespace boop_robot

// ---------------------------------------------------------------- the WebSocket, as web_socket.cc and esp_ssl.cc do it
NetworkResult<> WebSocket::Connect(const char*)
{
    const Opening how = !openings.empty() ? openings.front() : now() < away ? NO_DNS : chance(plan.fails) ? Opening(1 + D(5)) : GOOD;
    if (!openings.empty()) openings.pop_front();
    if (how == NO_DNS) return rest(8000 + D(3000)), std::unexpected(NetworkError::DnsFailed());
    if (how == NO_ANSWER) return rest(6000), std::unexpected(NetworkError::ConnectFailed());
    if (how == NO_KEYS) return rest(300 + D(500)), std::unexpected(NetworkError::TlsFailed());
    rest(300 + D(700) + slowly);
    line_ = new_line(WEBSOCKET), line_->says_hello = how != NO_HELLO, up_ = works_ = true;
    start_task(this, [this] { receive(), xEventGroupSetBits(over_, 1); });
    if (how == NO_WEBSOCKET) return rest(10000), hang_up(), std::unexpected(NetworkError::Timeout());
    rest(60 + D(100)), talks_ = true;
    return {};
}
void WebSocket::receive()
{
    Message m;
    while (next(*line_, 0, up_, m)) on_data_(m.text.data(), m.text.size(), m.what == PIECE || m.what == PAUSE);
    if (up_.exchange(false)) gone();                                            // the cloud has hung up, or the line broke
}
void WebSocket::hang_up()                                                       // first the task that receives has to end. Then whoever wants to know it is told
{
    const bool was = up_.exchange(false);
    if (line_) line_->bell.ring();
    if (std::exchange(works_, false) && !xEventGroupWaitBits(over_, 1, 0, 0, pdMS_TO_TICKS(10000))) give_up("the task that receives never ends");
    if (line_) line_->open = false;
    if (was) gone();
}
bool WebSocket::Send(const void* data, size_t size, bool sound, bool) 
{
    return up_ && sends(*line_, up_, sound ? "" : std::string(static_cast<const char*>(data), size), size, sound ? heard(static_cast<const char*>(data) + size - 60) : Heard{});
}

// ---------------------------------------------------------------- the old way
struct OldWords;
OldWords* words_now = nullptr;
struct OldWords : Mqtt {
    std::atomic<bool> up{false};
    bool works = false;
    EventGroupHandle_t over = xEventGroupCreate();
    std::shared_ptr<Line> talk;
    Bell bell;
    ~OldWords() override
    {
        if (up && mqtt_breaks_at_the_end) on_disconnected_callback_();          // the line breaks just when he ends it
        Disconnect(), vEventGroupDelete(over);
    }
    void breaks() { up = false, bell.ring(), note("  the line for the words breaks"), on_disconnected_callback_(); }
    NetworkResult<> Connect(const std::string, int, const std::string, const std::string, const std::string) override
    {
        words_now = this, Disconnect(), mqtt_calls++;
        if (now() < away || mqtt_fails) return rest(10000), std::unexpected(NetworkError::Timeout());
        rest(300 + D(500)), up = works = true;
        if (on_connected_callback_) on_connected_callback_();
        start_task(this, [this] {
            Message m;
            while (up) {
                const unsigned seen = bell.rung;
                const auto with = talk;
                if (with && next(*with, 0, up, m)) on_message_callback_("", m.text);
                else if (with == talk) bell.wait(seen, now() + 5000);
            }
            xEventGroupSetBits(over, 1);
        });
        return {};
    }
    void Disconnect() override
    {
        up = false, bell.ring();
        if (talk) talk->bell.ring();
        if (std::exchange(works, false)) xEventGroupWaitBits(over, 1, 1, 0, portMAX_DELAY);
    }
    bool Publish(const std::string, const std::string text, int) override
    {
        if (!up) return false;
        if (text.find("\"hello\"") != text.npos) talk = new_line(OLD_WAY), bell.ring();
        return talk && sends(*talk, up, text, text.size());
    }
    bool Subscribe(const std::string, int) override { return true; }
    bool Unsubscribe(const std::string) override { return true; }
    bool IsConnected() override { return up; }
};
struct OldSound : Udp {
    std::atomic<bool> up{false};
    bool works = false;
    EventGroupHandle_t over = xEventGroupCreate();
    std::shared_ptr<Line> talk;
    ~OldSound() override { Disconnect(), vEventGroupDelete(over); }
    NetworkResult<> Connect(const std::string&, int) override
    {
        talk = lines.back(), connected_ = up = works = true;
        start_task(this, [this] {
            Message m;
            for (uint32_t n = 1; next(*talk, 1, up, m); n++) {                  // sixteen bytes stand before the sound: among them its length and its number
                std::string p(16, 0);
                const uint16_t size = htons(uint16_t(m.text.size()));
                const uint32_t number = htonl(n);
                p[0] = 1, memcpy(&p[2], &size, 2), memcpy(&p[12], &number, 4);
                message_callback_(p + m.text);
            }
            xEventGroupSetBits(over, 1);
        });
        return {};
    }
    void Disconnect() override
    {
        connected_ = up = false;
        if (talk) talk->left = true, talk->bell.ring();
        if (std::exchange(works, false) && !xEventGroupWaitBits(over, 1, 1, 0, pdMS_TO_TICKS(10000))) give_up("the task that receives never ends");
    }
    int Send(const std::string& p) override                                     // without the Wi-Fi it is lost, and UDP does not say so
    {
        if (up && now() >= away) talk->up.push_back({now() + 20 + D(40), "", NOTHING, 0, 0, heard(p.data() + p.size() - 60)}), for_cloud.ring();
        return up ? int(p.size()) : -1;
    }
};
std::unique_ptr<Mqtt> NetworkInterface::CreateMqtt(int) { return std::make_unique<OldWords>(); }
std::unique_ptr<Udp> NetworkInterface::CreateUdp(int) { return std::make_unique<OldSound>(); }

// ---------------------------------------------------------------- scenes: moments that the dice find too rarely
namespace {
bool until(const std::function<bool()>& so, double most = 20000)
{
    for (const double end = now() + most; now() < end; rest(5)) if (so()) return true;
    return false;
}
bool rests() { return state() == kDeviceStateIdle; }
bool listens() { return state() == kDeviceStateListening; }
bool speaks() { return state() == kDeviceStateSpeaking; }
void must(bool ok, const char* or_else) { if (!ok) wrong(or_else); }
void somebody_calls()
{
    const int n = changes;
    must(until([] { return says_his_name(30 + D(280)); }, 6000), "he does not hear his name"), until([&] { return changes != n; }, 1000);
}
void a_talk_begins() { must(until([] { return listens() && line()->told; }, 45000), "he does not begin to listen"); }
void answers_with(std::vector<std::pair<What, int>> all, double pause = 0)      // the cloud says so many of each at once, and with a PAUSE it waits
{
    next_answer = [all, pause](Line& l) {
        double t = now() + 100;
        for (auto& [what, n] : all) {
            if (what == PAUSE) t += pause;
            else for (int i = 0; i < n; i++) l.script.push_back({t, what});
        }
    };
}

void no_hello()                                                                 // the first line stays there half open. It has to go before the next talk, or it ends that one when it goes
{
    openings = {NO_HELLO};
    somebody_calls(), must(until(rests, 15000), "he waits for ever"), rest(1000);
    somebody_calls(), a_talk_begins(), rest(6000);
    must(!rests(), "the second talk is over at once");
}
void no_sound()                                                                 // an answer that begins and ends in the same moment: then the cloud has to hear once more that he listens
{
    answers_with({{START, 1}, {STOP, 1}});
    somebody_calls(), a_talk_begins(), rest(20000);
    must(answers.size() > 3, "the cloud does not hear him any more");
}
void stuck_at_the_end()                                                         // the word "I listen" does not get away for six seconds. The microphone has to be on all the same
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 20}, {STOP, 1}});
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(500);
    line()->stuck = now() + 7000, line()->kept = 5760;
    must(until(listens, 3000), "he does not listen after his answer");
    rest(line()->stuck - now()), line()->sounds = 0, rest(1500);
    must(line()->sounds > 60, "what somebody said meanwhile is lost");
}
void two_answers_waiting()                                                      // somebody calls while the next answer is there already. It belongs to the one that he should stop
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 40}, {STOP, 1}, {START, 1}, {SENTENCE, 1}, {PIECE, 40}});
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(1000);
    line()->stuck = now() + 1500;                                               // so long the cloud does not know that somebody has called
    somebody_calls(), rest(50), must(!until(speaks, 1300), "he begins an answer that somebody has stopped");
    must(listens(), "he does not listen when somebody calls him");
}
void more_on_its_way()                                                          // somebody stops him, and the next part of the answer is already on its way: the cloud did not know that yet
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 60}});
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(1000 + D(500));
    const int how = D(3);                                                       // he taps once, or twice, or calls him
    only_then = true;                                                           // and there is no answer to anything else
    if (how < 2) tap(); else must(call(), "he does not hear his name");
    for (const What what : {STOP, START, SENTENCE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, STOP}) says(*line(), what);
    if (how == 1) rest(30 + D(60)), tap();
    rest(300);
    const size_t n = speaker.heard.size();
    rest(1200), must(speaker.heard.size() == n, "somebody has stopped him, and he goes on");
    must(how == 1 ? rests() : listens(), how == 1 ? "he does not hang up" : "he does not listen when somebody has stopped him");
}
void as_it_comes()                                                              // the cloud thinks for a long time. Somebody hangs up, in the moment in which the answer comes
{
    only_then = true;
    somebody_calls(), a_talk_begins(), rest(500);
    for (const What what : {HEARD, START, SENTENCE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE, PIECE}) says(*line(), what);
    if (D(2)) he().Schedule([] { rest(100); });                                 // sometimes he has something else to do for a moment, and finds both at once
    rest(D(100)), tap(), rest(400), must(!speaks(), "somebody has tapped, and he looks as if he speaks");            // when he speaks already, a tap only stops him
    const size_t n = speaker.heard.size();
    rest(1200), must(speaker.heard.size() == n && !speaks(), "somebody has tapped, and he speaks all the same");
}
void wifi_comes_back()                                                          // the chip has lost the Wi-Fi and found it again while the line opens. Nothing is wrong with this new line
{
    somebody_calls(), rest(150), offline = now();
    Board::GetInstance().tell(NetworkEvent::Disconnected, ""), rest(20), Board::GetInstance().tell(NetworkEvent::Connected, "home");
    a_talk_begins(), rest(4000);
    must(!rests(), "the talk is over at once");
}
void a_new_question() { Line& l = *line(); l.first = l.last = l.jumps = 0, l.answered = false; }
void hears_all_of_it(double from)                                               // the cloud: from that moment on
{
    must(line()->first <= from, "the first word does not get to the cloud"), must(line()->first > from - 750, "the cloud hears much that came before it");
    must(!line()->jumps, "something in the middle is lost");
}
void one_breath()                                                               // "Hi, Stack Chan, what time is it?"
{
    answers_with({{START, 1}, {PAUSE, 1}, {SENTENCE, 1}, {PIECE, 20}, {STOP, 1}}, 300), slowly = D(3) * 1000;
    if (D(2)) he().Schedule([n = 900 + D(900)] { rest(n); });                   // he has something else to do in this moment
    must(says_his_name(30 + D(280), D(350), 1500), "he does not hear his name");
    a_talk_begins(), must(until(speaks, 9000), "there is no answer"), must(!dings, "a sound drowns the question"), hears_all_of_it(question);
}
void waits_for_him()                                                            // "Hi, Stack Chan!" The sound comes although the line needs long to open
{
    only_then = true, slowly = D(3) * 1500;
    must(says_his_name(30 + D(280)), "he does not hear his name"), must(until([] { return dings; }, 900), "there is no sound");
    rest(D(300)), question = now(), speaks_to_him(1000), a_talk_begins(), rest(500);
    must(dings == 1, "there is more than one sound"), hears_all_of_it(question);
}
void asked_while_he_speaks()                                                    // "Hi, Stack Chan, stop that and tell me the time"
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 100}, {STOP, 1}});
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(500 + D(1500)), only_then = true;
    a_new_question(), dings = 0;
    const bool asks = D(2);
    must(asks ? says_his_name(30 + D(280), D(350), 1500) : says_his_name(30 + D(280)), "he does not hear his name");
    must(until(listens, 500), "he does not listen when somebody calls him");
    if (!asks) must(until([] { return dings; }, 900), "there is no sound"), question = now(), speaks_to_him(1000);
    rest(500), must(dings == !asks, "a sound drowns the question"), hears_all_of_it(question);
}
void called_as_he_ends()                                                         // on the old way the cloud's last word can overtake its last sound. Then he listens already, but the microphone is not on yet
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PAUSE, 1}, {PIECE, 12}, {PAUSE, 1}, {PIECE, 2}, {STOP, 1}}, 200);
    somebody_calls(), a_talk_begins();
    for (int i = 0;; i++) {                                                     // it does not always overtake it, and that moment is short. So it may take some answers
        must(i < 60, "nobody finds that moment"), must(until(speaks, 9000), "there is no answer"), person.speaks = true;
        must(until(listens, 4000), "he never ends"), person.speaks = false, dings = 0;
        if (a_new_question(); !microphone_on() && call()) break;
    }
    only_then = true, line()->enough = INT_MAX;
    must(until([] { return dings; }, 900), "there is no sound"), question = now(), speaks_to_him(1000), rest(500), hears_all_of_it(question);
    must(listens() && line()->listens, "he does not listen");
}
void called_when_he_is_busy()                                                   // the same, but it takes the main task a moment to switch on the microphone, and only then it gets to know that somebody has called
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 20}, {STOP, 1}});
    somebody_calls(), a_talk_begins();
    const size_t n = speaker.heard.size() + 20;
    must(until([&] { return speaker.heard.size() >= n; }, 9000), "there is no answer"), only_then = true;
    he().Schedule([] { rest(250); }), rest(200), he().Schedule([] { rest(70); });                                   // in between he learns that he has said everything
    must(until(listens, 500), "he never ends"), must(!microphone_on(), "that moment is over already");
    dings = 0, a_new_question(), must(call(), "he does not hear his name");
    must(until([] { return dings; }, 900), "there is no sound"), rest(200), question = now(), speaks_to_him(1000), rest(500), hears_all_of_it(question);
}
void called_in_a_hole()                                                         // the net stops in the middle of an answer. While he fills the hole, somebody calls him
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 15}, {PAUSE, 1}, {PIECE, 15}, {STOP, 1}}, 3000);
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(300);
    bool called = false;
    speaker.on_bridge = [&] { called = call(); };
    must(until([&] { return called; }), "there is no hole"), must(until(listens, 500), "he does not listen when somebody calls him");
    must(until(microphone_on, 1500), "he listens, but the microphone is off");
}
void a_word_that_fails()                                                        // "stop" can not be sent. So he calls the cloud again, and the news about the old line must not end the new talk
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PIECE, 60}, {STOP, 1}});
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(500);
    refuse = true, somebody_calls(), rest(200);
    a_talk_begins(), must(lines.size() == 2, "he does not call the cloud again"), rest(2000);
}
void that_was_all()                                                             // somebody has finished, and he tells the cloud, 0.6 seconds after the last word
{
    tells_in_words(), opinion = ANSWERS, only_then = true;
    somebody_calls(), a_talk_begins(), rest(200), speaks_to_him(1000);
    const double t = now();
    must(until([] { return line()->stops; }, 1500), "he does not tell the cloud that this was all"), must(now() - t > 590 && now() - t < 900, "he says it at the wrong moment");
    must(until(speaks, 3000), "there is no answer"), must(until(listens), "he does not listen after his answer");
    must(until([] { return line()->listens; }, 2000), "the cloud does not know that he listens again"), must(line()->stops == 1, "he says it more than once");
}
void while_it_opens()                                                           // somebody has finished before the line is open. First the cloud gets everything, and then the words
{
    tells_in_words(), opinion = ANSWERS, only_then = true, slowly = 1500;
    somebody_calls(), rest(50), speaks_to_him(500);
    const double t = now();
    a_talk_begins(), must(until([] { return line()->stops; }, 1500), "he does not tell the cloud that this was all");
    must(line()->heard_then > (t - line()->called) / 60 - 5, "he says it before the cloud has heard everything"), must(until(speaks, 3000), "there is no answer");
}
void no_words_in_it()                                                           // it was only a noise. The cloud says nothing, and nobody knows whether it still listens: so he says that he does
{
    tells_in_words(), opinion = FINDS_NO_WORDS, only_then = true;
    somebody_calls(), a_talk_begins(), rest(200), speaks_to_him(1000);
    must(until([] { return line()->stops; }, 1500), "he does not tell the cloud that this was all"), must(!line()->listens, "the pretend cloud is wrong");
    must(until([] { return line()->listens; }, 6000), "the cloud does not listen any more, and he waits"), rest(500);
    speaks_to_him(1000), must(until([] { return line()->stops == 2; }, 1500), "he does not say it a second time"), rest(300);
    speaks_to_him(300), must(line()->listens, "somebody goes on, and the cloud does not listen");
}
void heard_and_silent()                                                         // the cloud has stopped listening, because he told it that this was all. It knows the words, but there is no answer to them
{
    tells_in_words(), opinion = FINDS_NO_WORDS, only_then = true, deaf_for = 25000;
    somebody_calls(), a_talk_begins(), rest(200), speaks_to_him(1000);
    must(until([] { return line()->stops; }, 1500), "he does not tell the cloud that this was all"), says(*line(), HEARD);
    must(until([] { return line()->listens; }, 24000), "the cloud does not listen any more, and nobody tells it to");
}
void switched_off()                                                             // the Mac takes the switch back just after he has said that this was all
{
    tells_in_words(), opinion = FINDS_NO_WORDS, only_then = true;
    somebody_calls(), a_talk_begins(), rest(200), speaks_to_him(1000);
    must(until([] { return line()->stops; }, 1500), "he does not tell the cloud that this was all"), rest(300);
    he().GetAudioService().Patience(600, 0, false);
    must(until([] { return line()->listens; }, 6000), "the cloud does not listen any more, and nobody tells it to");
}
void something_fails()                                                          // while he speaks: a message can not be sent, so the talk is over. Seconds of his answer are here already
{
    answers_with({{START, 1}, {SENTENCE, 1}, {PAUSE, 1}, {PIECE, 140}, {PAUSE, 1}, {STOP, 1}}, 300);
    somebody_calls(), a_talk_begins(), must(until(speaks), "there is no answer"), rest(1500);
    next_answer = [](Line&) {}, refuse = true, he().SendMcpMessage("{}"), rest(100);
    std::atomic<bool> free{false};
    he().Schedule([&] { free = true; }), must(until([&] { return free.load(); }, 1000), "he does nothing else until the rest of his answer is over");
    must(!line()->open || line()->way == OLD_WAY, "he does not hang up");          // on the old way the cloud can not see it
}
void he_finishes()                                                              // nobody disturbs him: he says what he has, then he rests, and the screen says what went wrong
{
    something_fails();
    const double at = now();
    must(until(rests, 12000), "he never ends"), must(now() > at + 1000 && now() > speaker.dry - 100, "he leaves out what is here already");
    rest(500), must(!screen.empty(), "nobody can read what went wrong"), must(until(hears_names, 1500), "nobody can call him");
}
void called_after_that()                                                        // somebody calls him while he still says the rest
{
    something_fails(), rest(200), somebody_calls(), stopped = now();
    must(until(microphone_on, 1500), "somebody calls him, and he does not listen"), a_talk_begins(), rest(2000);
    must(!rests(), "the new talk is over because of the old error");
}
void an_old_error()                                                             // the line for the words is gone. Just when he finds out that he can't get it back, somebody calls him, and then it opens
{
    next_answer = [](Line&) {};
    somebody_calls(), a_talk_begins(), rest(1500), tap(), must(until(rests, 5000), "he does not hang up"), rest(3000);
    const double broke = now();
    mqtt_fails = true, words_now->breaks(), rest(59995), he().Schedule([] { rest(60); }), rest(10);                 // he tries again after a minute, and has something else to do for 60 ms then. So long he needs to know his name
    const size_t n = lines.size();
    call(), wanted = 0, rest(5000), mqtt_fails = false;                         // for ten seconds he only waits for the old line, and nothing happens
    if (!until([&] { return lines.size() > n && opened > broke; }, 40000)) return;                                  // the dice let him call too early: then there is no talk that could end
    rest(2000), must(!rests(), "a talk that has just begun is over because of an old error");
}
void late_words()                                                               // on the old way all talks share the line for the words, so what the cloud still says about the last one may come when the next one has begun
{
    const auto late = [](const std::string& number) { line()->down[0].push_front({now(), "{" + number + R"("type":"tts","state":"start"})"}), line()->bell.ring(); };
    only_then = true;                                                           // the cloud only listens
    somebody_calls(), a_talk_begins(), rest(1000), tap(), must(until(rests, 5000), "he does not hang up"), rest(1000);
    somebody_calls(), must(until([] { return lines.size() == 2; }, 3000), "he does not call the cloud"), late("");  // this line is not open yet, and a cloud may leave out the number of the talk
    a_talk_begins(), rest(500), late(R"("session_id":"1",)"), rest(3000);
    must(listens(), "he waits for an answer that belongs to the last talk");
}
void dies_without_a_word()                                                      // that is how it is on the old way: nobody tells him. But he may not talk to nobody for ever
{
    patience = 125000, somebody_calls(), a_talk_begins();
    line()->open = false, line()->gone = true, note("  the line is dead, and nobody says so");
    must(until(rests, patience), "he does not notice it");
}
void after_ten_minutes()                                                        // the WebSocket did not open, so he took the old way. Later he tries the better one again
{
    openings = {NO_KEYS}, mqtt_breaks_at_the_end = true, next_answer = [](Line&) {};
    somebody_calls(), a_talk_begins(), must(line()->way == OLD_WAY, "he does not take the old way"), rest(1000);
    tap(), must(until(rests, 3000), "he does not hang up"), World::here->leap(600 * 1000000LL), rest(3000);
    somebody_calls(), a_talk_begins(), must(line()->way == WEBSOCKET, "he does not try the better way again");
}
void no_internet()                                                              // nothing opens. He says so, and he can be called again
{
    openings = {NO_DNS}, mqtt_fails = true, mqtt_calls = 0;
    somebody_calls(), must(until(rests, 30000), "he calls the cloud for more than half a minute");
    must(mqtt_calls == 1, "he waits for the old way more than once"), rest(3000);
    mqtt_fails = false, somebody_calls(), a_talk_begins();
}
void many_talks()                                                               // a hundred, one after the other. When he rests, he needs as much memory as before. Otherwise he would break down after some weeks, and nobody would know why
{
    const bool bad = plan.fails;                                                // lines do not open, and lines break: a leak likes to hide where something goes wrong
    struct Least { int64_t bytes = INT64_MAX, blocks = INT64_MAX; } before, after;
    alarm(120);
    for (int n = 1; n <= 100; n++) {
        if (bad) until(call, 5000);
        else somebody_calls(), a_talk_begins();
        rest(3000 + D(9000));
        if (!bad && D(4) == 0) line()->open = false, line()->gone = true, line()->bell.ring();   // the cloud hangs up
        for (int i = 0; i < 20 && !until(rests, bad || (line()->way == WEBSOCKET && line()->gone) ? 6000 : 500); i++) tap();              // the first tap stops him, the next one ends the talk
        must(until(rests, 5000), "he does not hang up"), rest(3000);
        const auto forget = [](auto&... all) { ((void)std::exchange(all, std::decay_t<decltype(all)>()), ...); };           // a list that is only emptied keeps its memory
        if (line()) lines = {lines.back()}, forget(line()->up, line()->down[0], line()->down[1], line()->script);
        forget(diary, answers, came, speaker.heard);                            // all this is what only the test remembers
        if (Least* l = n > 90 ? &after : n > 10 && n <= 20 ? &before : nullptr) l->bytes = std::min(l->bytes, bytes.load()), l->blocks = std::min(l->blocks, blocks.load());
    }
    note(std::to_string(before.bytes) + " bytes and " + std::to_string(before.blocks) + " blocks, later " + std::to_string(after.bytes) + " and " + std::to_string(after.blocks));
    must(after.bytes < before.bytes + 300 && after.blocks <= before.blocks + 1, "eighty talks later he needs more memory than before");           // 300: some lines of text keep the room that the longest one needed
}

// ---------------------------------------------------------------- all rounds
struct Kind { const char* name; int rounds; Plan plan; const char* tells; };
const Kind KINDS[] = {
    {"good", 30, {}, "somebody taps and calls at the worst moments, and he is never deaf, never mute, never stuck"},
    {"two", 30, {.more = 90, .empty = 30}, "the same when his answers come in two or three parts, and some of them without a sound"},
    {"websocket", 40, {.fails = 25, .breaks = 60, .halts = 3, .refused = 2, .away = true, .mqtt = false}, "the same on a bad net: lines do not open, lines break, the Wi-Fi goes away"},
    {"bad", 40, {.fails = 25, .breaks = 60, .halts = 3, .refused = 2, .away = true}, "the same on a bad net, when he may take the old way to the cloud"},
    {"mqtt", 30, {.halts = 2, .websocket = false}, "the same when there is only the old way"},
};
const Plan BOTH{.hangs_up = 0, .more = 0, .empty = 0}, NEW{.hangs_up = 0, .more = 0, .empty = 0, .mqtt = false}, OLD{.hangs_up = 0, .more = 0, .empty = 0, .websocket = false};
const struct Scene { const char* name; Plan plan; void (*play)(); const char* tells; } SCENES[] = {
    {"no_hello", NEW, no_hello, "the cloud does not say hello: the next talk is a good one all the same"},
    {"no_sound", NEW, no_sound, "an answer without a sound: he listens again, and the cloud knows it"},
    {"stuck_at_the_end", NEW, stuck_at_the_end, "the net stands still when he has finished: he hears what somebody says, and it gets there later"},
    {"two_answers_waiting", NEW, two_answers_waiting, "somebody calls him while the next answer waits: he does not begin it"},
    {"more_on_its_way", NEW, more_on_its_way, "somebody stops him, and the next part of his answer comes a moment later: he does not say it"},
    {"more_on_its_way_old", OLD, more_on_its_way, "the same on the old way"},
    {"as_it_comes", NEW, as_it_comes, "somebody taps in the moment in which an answer comes: he is silent"},
    {"as_it_comes_old", OLD, as_it_comes, "the same on the old way"},
    {"wifi_comes_back", NEW, wifi_comes_back, "the Wi-Fi was away while the line opened: the talk goes on"},
    {"one_breath", NEW, one_breath, "his name and a question in one breath: the cloud gets it from its first word on, and no sound drowns it"},
    {"one_breath_old", OLD, one_breath, "the same on the old way"},
    {"waits_for_him", NEW, waits_for_him, "his name and nothing more: there is the sound, while the line still opens"},
    {"asked_while_he_speaks", NEW, asked_while_he_speaks, "the same while he speaks: he falls silent, and the first word counts"},
    {"called_as_he_ends", OLD, called_as_he_ends, "the same just when he has said his last word"},
    {"called_when_he_is_busy", NEW, called_when_he_is_busy, "the same when he has something else to do in that moment"},
    {"called_in_a_hole", NEW, called_in_a_hole, "somebody calls him while he fills a hole: he listens"},
    {"a_word_that_fails", NEW, a_word_that_fails, "the word \"stop\" can not be sent: he calls the cloud again, and the talk goes on"},
    {"that_was_all", NEW, that_was_all, "with the switch for it: somebody has finished, and he tells the cloud so"},
    {"that_was_all_old", OLD, that_was_all, "the same on the old way"},
    {"while_it_opens", NEW, while_it_opens, "the same while the line opens: first the cloud gets everything that he has heard"},
    {"no_words_in_it", NEW, no_words_in_it, "it was only a noise, or somebody goes on: the cloud listens again"},
    {"heard_and_silent", NEW, heard_and_silent, "the cloud knows the words and has no answer: after a while it listens again"},
    {"switched_off", NEW, switched_off, "the switch goes off in the middle of that: the cloud listens again"},
    {"he_finishes", NEW, he_finishes, "something fails while he speaks: he says what he has, and then that something is wrong"},
    {"he_finishes_old", OLD, he_finishes, "the same on the old way, where he has more in stock"},
    {"called_after_that", NEW, called_after_that, "and somebody calls him meanwhile: he listens at once"},
    {"called_after_that_old", OLD, called_after_that, "the same on the old way"},
    {"an_old_error", OLD, an_old_error, "an error from before the talk does not end it"},
    {"late_words", OLD, late_words, "the cloud still says something about the last talk: he does not take it for the new one"},
    {"dies_without_a_word", OLD, dies_without_a_word, "a line of the old way dies without a word: after two minutes he knows it"},
    {"after_ten_minutes", BOTH, after_ten_minutes, "after ten minutes on the old way he tries the better one again"},
    {"many_talks", NEW, many_talks, "a hundred talks, one after the other: then he needs as much memory as before"},
    {"many_talks_old", OLD, many_talks, "the same on the old way"},
    {"many_talks_bad", {.fails = 60, .breaks = 60, .halts = 3, .refused = 2, .mqtt = false}, many_talks, "the same on a bad net: lines do not open, and lines break"},
    {"many_talks_both", {.fails = 60, .breaks = 60, .halts = 3, .refused = 2}, many_talks, "the same on a bad net, when he may take the old way to the cloud"},
    {"no_internet", BOTH, no_internet, "no internet at all: he says so, and he can be called again"},
};
constexpr unsigned TIMES = 3;                                                   // each scene, with other dice
struct Job { const Kind* kind; const Scene* scene; unsigned seed; };

[[noreturn]] void play(const Job& job)                                          // in a process of its own, because he can not be started twice
{
    plan = job.kind ? job.kind->plan : job.scene->plan, offers_websocket = plan.websocket, offers_mqtt = plan.mqtt, last_words = last_word;
    for (int s : {SIGSEGV, SIGBUS, SIGABRT, SIGILL, SIGTRAP, SIGALRM})          // he crashes, or a round takes more than a minute
        signal(s, [](int what) { signal(SIGALRM, SIG_DFL), alarm(5), last_word(what == SIGALRM ? "he works and works and never gets on" : "the program breaks down"); });
    cJSON_Hooks memory{take, give};
    cJSON_InitHooks(&memory);
    alarm(60), dice.seed(job.seed * 7919 + 13), new World(job.seed), timers.ring = true;
    Board::GetInstance().codec = &speaker, he();                              // before two tasks want to be the first who wakes him
    start_task(&timers, [] { timers.work(); });
    start_task(&speaker, [] { he().Initialize(), he().Run(); });
    start_task(&lines, cloud);
    start_task(&dings, small_sounds);
    person.heard = [] { if (he().GetAudioService().IsWakeWordRunning()) wants("SOMEBODY CALLS HIM"), named = now(); };
    must(until(rests), "he does not start"), rest(1000);
    start_task(&answers, watch);
    if (job.scene) job.scene->play(), finish();
    if (plan.away) start_task(&away, wifi);
    if (job.seed % 3 == 0) tells_in_words(D(2)), opinion = Opinion(D(3));       // in every third round the switch is on
    start_task(&in_words, words);
    start_task(&dice, somebody), rest(45000), finish();
}
}  // namespace

int main(int n, char** words)
{
    if (n == 2 && !strcmp(words[1], "edge")) { volatile char* p = new char[8]; p[n + 6] = 0; }     // a mistake on purpose: the watchdog has to find it
    std::vector<Job> jobs;
    for (const Scene& s : SCENES) for (unsigned i = 1; i <= TIMES; i++) jobs.push_back({nullptr, &s, i});
    for (const Kind& k : KINDS) for (int i = 1; i <= k.rounds; i++) jobs.push_back({&k, nullptr, unsigned(i)});
    if (n > 1) {                                                                // only one kind or one scene
        const std::vector<Job> all = std::exchange(jobs, {});
        const unsigned from = n > 2 ? unsigned(atoi(words[2])) : 1, to = n > 3 ? unsigned(atoi(words[3])) : n > 2 ? from : 20;
        for (const Job& j : all) if (j.seed == 1 && !strcmp(j.kind ? j.kind->name : j.scene->name, words[1])) for (unsigned i = from; i <= to; i++) jobs.push_back({j.kind, j.scene, i});
        if (jobs.empty()) return std::printf("WRONG there are no rounds of that name\n"), 1;
        aloud = n == 3, show = 1e9;
    }
    Result* results = static_cast<Result*>(mmap(nullptr, sizeof(Result) * (jobs.size() + 1), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0));
    const auto begin = [&](size_t i, const Job& job) {
        std::fflush(stdout), std::fflush(stderr);
        const pid_t p = fork();
        if (!p) result = &results[i], play(job);
        return p;
    };
    std::map<pid_t, size_t> work;
    for (size_t next = 0; next < jobs.size() || !work.empty();) {               // two at a time
        while (work.size() < 2 && next < jobs.size()) work[begin(next, jobs[next])] = next, next++;
        int how;
        const pid_t p = wait(&how);
        Result& r = results[work[p]];
        if (!r.over) r.bad = true, snprintf(r.why, sizeof r.why, "the program breaks down, and it can not even say why");
        work.erase(p);
    }
    int bad = 0;
    for (size_t i = 0; i < jobs.size();) {                                      // one line for each scene and each kind
        const Job& job = jobs[i];
        const char* name = job.kind ? job.kind->name : job.scene->name;
        int talks = 0, answers = 0;
        std::vector<size_t> wrongs;
        const size_t from = i;
        for (; i < jobs.size() && jobs[i].kind == job.kind && jobs[i].scene == job.scene; i++) {
            talks += results[i].talks, answers += results[i].answers;
            if (results[i].bad) wrongs.push_back(i);
        }
        std::printf("%s%s", wrongs.empty() ? "ok    " : "WRONG ", job.kind ? job.kind->tells : job.scene->tells);
        if (job.kind) std::printf("  (%d talks, and %d answers from the first word to the last)", talks, answers);
        std::printf("\n");
        if (wrongs.empty()) continue;
        bad++, std::printf("      %d of %d rounds went wrong. With its whole diary: test_voice.py talk %s NUMBER\n", int(wrongs.size()), int(i - from), name);
        for (size_t j = 0; j < wrongs.size() && j < 50; j++) std::printf("      number %u: %s\n", jobs[wrongs[j]].seed, results[wrongs[j]].why);
        if (aloud) continue;
        std::printf("      the last ten seconds of number %u:\n", jobs[wrongs[0]].seed), std::fflush(stdout);
        aloud = true, waitpid(begin(jobs.size(), jobs[wrongs[0]]), nullptr, 0), aloud = false;
    }
    return bad != 0;
}
