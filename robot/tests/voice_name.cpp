// voice_name.cpp - somebody has called him by his name: do they wait for his "ding", or do they ask in the same breath? called.h finds that out from how loud it is. Built and judged by
// test_voice.py. The voices in here are the Mac's, mixed with a room, and a simulated chip said when he was sure of his name (docs/tried.md). Only their loudness is left: one letter for
// each piece of 32 ms, and the next letter is 2 dB louder. The last 27 letters came after he was sure.
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

#include "called.h"

using boop_robot::Called;

namespace {
constexpr int ALONE = -1, PIECE = Called::PIECE, AFTER = 27;
struct Call { const char *room, *who; int gap, name, ask; std::string loud; };              // gap: silence before the question. name: the last sound of his name, ask: the first of the question, ms from then
const Call CALLS[] = {
    {"still", "Karen", ALONE, -469, 0, "AAAAAAAAAAAAABCFIOOOOONNONONMIGFECBAEEEDCBKPPNNJIGKLKONOOOOOOONNIHGFDBAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"},
    {"still", "Kathy", ALONE, -252, 0, "AAAAAAAAAAAAAAAAIKKNPOPOONNNMNOJIECBBAAAHKKGEJNOPOPNJGFEEGGNOOMNNOOOMMMMHHEDBBAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"},
    {"still", "Eddy", ALONE, -26, 0, "AAAAAAAAAAAAAAAAAAAAAAAAAFFFOPPPPONONMIFDCCBBGIGDBJNOOOMHGGDEHIIMONNONNNMMMMLKIEBBBBAAAAAAAAAAAAAAAAAAAAAAA"},
    {"still", "Tessa", ALONE, 3, 0, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACGNQQRPONOMNMIHDCBABAGKKIEFPQPMLJFIMKQQPOONNNOMMKGDBBBAAAAAAAAAAAAAAAAAAAAAA"},
    {"still", "Shelley", ALONE, 11, 0, "AAAAAAAAAAAAAAAAAAAAAAAAAACDCOQPOOOOOONKHEDCBBEHECAKOOOOLHIFCDGHJPOPPOOMOOONNNNMIFDBBAAAAAAAAAAAAAAAAAAAAAA"},
    {"still", "Kathy", 0, -284, -284, "AAAAAAAAAAAAAAAIKKOOOOPONOOONNLHFCCCAAAHKKGEJPPPOOMJIFDFGGNPOOOONMNNNMMKOPPPNMIGEJIMOONNMMNMMLLMNNNLEGGDBBA"},
    {"still", "Sandy", 0, -215, -215, "AAAAAABAAAAAAAAAAAABBBMMMOMNMOOOKIGDBBBDFDBAKMLNNMFFFCCEFJNOOONNNNOOQRQNNLIIFDKMMLLJGDDBBBLNMMOJHFMPPPRQMLG"},
    {"still", "Flo", 0, -26, -26, "AAAAAAAAAAAAAAAAAAAAAAAAACCCOPPPPONONMIGFCBBBDGDBBKOPONLHFECCFGIOOOPONNNONNMMLLFELLLJJLMMKIMONNMGHFOPOOOONN"},
    {"still", "Tessa", 0, 35, 35, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADGNQQPOONONNLIEBBBBAAGKKIEGPPONKHEILKPPPOOOONMMKHEFONNNOLIIINNNOPQQQQPPOLKL"},
    {"still", "Daniel", 0, 63, 63, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEGIPPOOMMLKJJIHDCBBAAAGJJFDJPPPNIGHLNNPNMLKKIIHHHGEFGNPOONLMOPPPONKJKNMMKJHH"},
    {"still", "Kathy", 150, -220, -70, "AAAAAAAAAAAAAAAAAHKKNOOOOONNNNONLHFDBBBAAHKKHDJNOOOOMIHFDEHGNOPNNMMMOONNMHDCBDMPPNOOJHEFKHNNOMMMLLMNMMMNNOL"},
    {"still", "Eddy", 150, -26, 124, "AAAAAAAAAAAAAAAAAAAAAAAAAFFFPPPPPOOONMIGFCBBBGIGDBJNOOOMHFGDEHIJMOOONNMNMMLLKKJFDBBBEELPOONNMNMMLLNMKGFJNPO"},
    {"still", "Tessa", 150, 67, 217, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADGNQQRPOONONNHECDBBAAGKKIEFPQPNIFEIMKQQOOOOONNMLIEDBBADJPONPOLIIJOOPPPPPPP"},
    {"still", "Sandy", 300, -311, -11, "AAAAAAAAAAAAAAAABBBNOONONOONNLHGECABDFDBALONNMLGFFBDEFKPNNOONOOOOQQQQOIGFEDAAAABDECAIMMLNJFGBBCBJOOONLIGIPP"},
    {"still", "Eddy", 300, -26, 274, "AABAAAAAAAAAAAAAAAAAAAAAAFFFPPPPPONNNMJGECBABGIHDBJNOONLIGGDEHIIMOOOONMMMMLLLKJEDCBBAAAADDEOPPOOONNMMMNNNIG"},
    {"still", "Tessa", 300, 35, 335, "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADGMPQPOOONNNLHDFBBAAAGKKIEFOOOMHGGIMKOOOOONOOONMGEDCBBAAAABDLNNNNMJIILNMNOO"},
    {"chat", "Sandy", ALONE, -300, 0, "JLLLJFAAAAAAAAAABBBLNNNNNNOOPNIEDBBACEECBCONMNMGEFFCDFEONONNNOOOPPRRMMMJGCBABBBAAAAAAAAAAAAAAAAAAAAAAAAAAAA"},
    {"chat", "Shelley", ALONE, 8, 0, "MMLMGBHNMMMLKLJJIEAAAAAAAADDDPPQPPOONLMJJGDCBBFGECBLOPONLGEFCDGHKPOOPPOOOMMNONNMJFDBAAAAAAAAAAAAAAAAAAAAAAA"},
    {"chat", "Tessa", ALONE, 28, 0, "AABNNNONNNMKKKKKHBAAAAAAAAAAAAAAEHNPPPOOOPPNLFFEAABABIKKHDHPOOMGFDJLLPOPPPONNMLKFCCBBBAAAAAAAAAAAAAAAAAAAAA"},
    {"chat", "Rocko", 0, -212, -212, "BAABAAAAAAAAAAAAAAAFEFOPPPPOONMMKHFDCBBFGGCBJOOOOMIHGEEGIHNOOONMMMMLLMKKJHEEOPPOOOPQOMLMMMIFGMOONNLNHGFDDCB"},
    {"chat", "Moira", 0, -29, -29, "MJCCJNNMMNMGHHKKKJJGCAAAAAAAAGLOOONOOOOPMKGDDDBBAABGJIDIOPOOKHFDDILKONNNOPPONLGKNNNJGGJMNNNNNOPONLLONNMJHGD"},
    {"chat", "Tessa", 0, 17, 17, "LKKAABNNNONNNMKKKKKHBAAAAAAAAAABFJOPPPONNNNMIGDCBAAADJKKFDLPPNKGEDLLNPPOOOPNMMLIFEIMMMNNMMNNNNNPOPPLIEDHOOO"},
    {"chat", "Sandy", 300, -382, -82, "FAAAAAAAAAAAAABBGNNNONNNOOOIIFDCABDFDBAMMNNNLHHFBCEFMOONNNNNNOPRRRQMIFFGDBAABLOONPJIGEBGKKJLLLNPONOMIPPONHH"},
    {"chat", "Reed", 300, -21, 279, "GADKLKNNMMLHKKIJHBAAAAAAAFFFOQPQPOONNMKGECBBBFIHDBINOPNMHFGEEHIIMOONNNMMNMMMLKJGDCBBAAAABGHFBGNPPOKGFECFEKP"},
    {"chat", "Tessa", 300, 22, 322, "NLLKKBABNNNONNNMKKKKKHBAAAAAAAAAEINPPOOMNONLJFECBBAACIKKGDKOONIFFDKLLOONOONNMMMKHFCBBAAAAABFLNOMMPMMNNNNMNO"},
    {"music", "Karen", ALONE, -661, 0, "GGGGGGGGGHJOOOONOPOOOPOKGGHJHGGFFEDDKPPNNIJIKLKOOPPPPOPPQPLIHGGGGGGGGHHHHIJIHHHGGGGGGFFFEIIHFEDDDCCCCBCBEJH"},
    {"music", "Flo", ALONE, -26, 0, "GGGFFFGJHGFEDDDCCCCBCBIIGFEEOPPQOOOONMKIHGGGGHHHHGLOOPOMJIIGHHHJOPPOONNNONNONLLFDCCBEJHGEDDCCCDDEEEEIIHGGGF"},
    {"music", "Tessa", ALONE, 99, 0, "EJHGEDDDDDDDDEEEIIHGGGFGGGGHHGHHJIIINPPPPPOOOOLIJIGFEDDGKKIEGOPPNIHFILKPQPONMONNMKJHHGGGGGHHHHIJIHHHGGGGGGG"},
    {"music", "Fred", 0, -124, -124, "FFFJIGFEEDDCCCCCCBEIIJINONOOOOOPNOOKLHHGGGGGHIIHGJOOONOLJHHGHIINOONOOOPOMLLKIGJOOOOOOIIHFLHGEFGOOOOPONNLMKI"},
    {"music", "Reed", 0, -24, -24, "GGGGGGFFFFFJIHFEDDDCCCBBCFGJPPQPPONNNMIGFFIIHHJIGGKNPOOMIHJIIIJKMOOONNNNNMMMLKJGELONNNOMIJMMLMNMKMPPPPNLKLL"},
    {"music", "Tessa", 0, 131, 131, "FEEDCDCCCBCBEJHGEDCCDDDDDDEEHIHGGGGGIMQQPOOOOOOLJHHGGGGGHKKJJIPOOLJFEIMKPPOOOOONNNNLIINNNONLJJJNMNOOONNONNM"},
    {"fan", "Karen", ALONE, -469, 0, "FGFFFFFGGFGGFFFHJOPPPPPOONONMIGGFGFFGGGGGFKPPOOKHGKLKPOOOOOPOOONIGFFGFFGFGFFGFFFGFFFFFGFFFFGFGFFGGGFFGFFFGF"},
    {"fan", "Reed", ALONE, -24, 0, "FGGGFFGGGFFFFGGFGFFFFGGFGHGHPQPPPOONMMIHGFFFGHIHGGKNOONMIHHGGIJJMOOONNNNMMMMMKJHGGGFFFGFFGFFFGFFGFFGGGGFFFF"},
    {"fan", "Tessa", ALONE, 99, 0, "FFGFFFFFGGFFGEGFFFGFFGFHGGFFFGFGFFFHNPPQPOOOOOMHGGGGGGFHKKJHHOPPNIHGJMKPPPONNNNNNMHGFGFGFFFFFFFGGFFFFFFFFGF"},
    {"fan", "Kathy", 0, -284, -284, "FFGFFFFGFFFFFFFIKKNPPPONNMNNOLJHHFGFFFFIKKIFJOPPOPOIHHGGIHOONONMMLMNMNNKNOOPONJHGKJMOMNLLLMMLKKMMMMLHIHGFGF"},
    {"fan", "Eddy", 0, -26, -26, "FFGFGFFFGFFGFFGGFFFFFGFFFHGHPPPQPOOONNJGGGGGGHIHGGKNOPOMIHHGGHJJMOOOONNNNMLKJJIGGIPOONOMNNMMLNOMIHINOOONNMK"},
    {"fan", "Tessa", 0, 131, 131, "FFGFGFFFGFGFFFGFFFFFFGFGFFGGFFFFFFFGHLOPPONOOONKHGFFFGGFHKKJGHNOOMHHGJMKOOOPPPNNMMLHHIMNMNNLJIJLMMMNOONNNNM"},
};

int bad = 0;
void check(const std::string& name, bool ok, const std::string& note = "")
{
    printf("%s %s%s\n", ok ? "ok   " : "WRONG", name.c_str(), note.empty() ? "" : ("  " + note).c_str()), bad += !ok;
}
std::string ms(int n) { return std::to_string(n) + " ms"; }

struct Ear {                                                                    // a microphone that brings letters
    std::vector<int16_t> memory = std::vector<int16_t>(Called::ROOM), all;
    Called called{memory.data()};
    int name = 0;                                                               // then he was sure of it, in samples
    static int16_t sample(int level, size_t i) { return int16_t(i * 2654435761u >> 16 & 1 ? level : -level); }                       // no two places in it are the same
    void hears(char letter)
    {
        const int level = std::lround(std::pow(10, (letter - 'A' + 14) / 10.)) - 1;
        const size_t at = all.size();
        for (size_t i = 0; i < size_t(PIECE); i++) all.push_back(sample(level, at + i));
        called.hears(all.data() + at, PIECE);
    }
    void sure() { called.name(), name = int(all.size()); }
    int since(int samples) const { return (samples - name) / 16; }              // ms after he was sure
    int first() const { return int(all.size()) - called.waits() * 16; }         // from there on the cloud gets it
    // so many letters after a name of which he was sure at once, until he is really sure how they go on. How often he changed his mind stands in front of the answer
    std::pair<int, Called::Answer> ends(const std::string& before, const std::string& after)
    {
        for (const char c : before) hears(c);
        sure();
        int answers = 0;
        for (const char c : after) {
            const auto last = called.how();
            hears(c);
            if (last == Called::NOT_YET || called.doubts()) answers += called.after() != last;
        }
        return {answers, called.how()};
    }
    // so many letters before he is sure, then the others until he knows
    Called::Answer goes(const std::string& loud, int after = AFTER)
    {
        const size_t sure_at = loud.size() - size_t(after);
        for (size_t i = 0; i < loud.size(); i++) {
            hears(loud[i]);
            if (i + 1 == sure_at) sure();
            else if (i + 1 > sure_at) if (const auto how = called.after(); how != Called::NOT_YET) return how;
        }
        return Called::NOT_YET;
    }
    bool whole()                                                                // everything from there on, once and in its order
    {
        size_t at = size_t(first());
        std::vector<int16_t> piece(960);
        while (called.take(piece.data(), int(piece.size()))) for (const int16_t v : piece) if (v != all[at++]) return false;
        return all.size() - at < piece.size();
    }
};
std::string times(char c, int n) { return std::string(size_t(n), c); }
}  // namespace

int main()
{
    // ---- the Mac's voices
    for (const std::string room : {"still", "chat", "fan", "music"}) {
        int all = 0, right = 0, latest = 0, asks = 0, goes_on = 0, late = 0, early = 0, whole = 0;
        std::string who;
        for (const Call& c : CALLS) if (room == c.room) {
            Ear ear;
            const auto how = ear.goes(c.loud);
            const int knew = ear.since(int(ear.all.size())) - c.name, first = ear.since(ear.first());
            whole += ear.whole();
            if (c.gap == ALONE) all++, right += how == Called::THEY_WAIT, latest = std::max(latest, knew), who += how == Called::THEY_WAIT ? "" : std::string(" ") + c.who;
            else asks++, goes_on += how == Called::THEY_GO_ON, late += first > c.ask, early = std::max(early, c.ask - first), who += how == Called::THEY_GO_ON && first <= c.ask ? "" : std::string(" ") + c.who + " " + std::to_string(c.gap);
        }
        const std::string in = room == "still" ? "in a quiet room" : room == "chat" ? "somebody talked just before" : room == "fan" ? "next to a fan" : "with music";
        if (room == "music") check("only his name, " + in + ": sometimes he believes that they go on. Then there is no sound, but he listens all the same", latest <= 900, std::to_string(right) + " of " + std::to_string(all));
        else check("only his name, " + in + ": he knows that they wait for him", right == all && latest <= 620, std::to_string(right) + " of " + std::to_string(all) + ", at the latest " + ms(latest) + " after it" + who);
        check("  a question in the same breath, or after a third of a second: he knows that, and the cloud gets it from before its first sound", goes_on == asks && !late, std::to_string(goes_on) + " of " + std::to_string(asks) + who);
        check("  and not much more than that, whole and in its order", early <= 600 && whole == all + asks, "at the most " + ms(early) + " before it");
    }
    // ---- what those voices do not do
    const std::string room = times('A', 50), name = "LOPPOONMJFCCBDGGBIOOONLHFGHKNOOOONNNM";      // it ends with its last letter
    const auto pieces = [](const Ear& e, int more) { return e.since(int(e.all.size())) / 32 - more; };
    {
        Ear e;
        const auto how = e.goes(room + name + "KJIHGFEDCBB" + times('A', 30), 41);
        check("he is sure at once, and his name dies away in the room for a third of a second: that is no question", how == Called::THEY_WAIT, "after " + ms(32 * pieces(e, 0)));
    }
    {
        Ear e;
        const auto how = e.goes(room + name + times('A', 10) + times('A', 27));
        check("he is sure as late as he can be: then he knows the rest soon", how == Called::THEY_WAIT && pieces(e, 0) <= 6, ms(32 * pieces(e, 0)));
    }
    {
        Ear e;
        const auto how = e.goes(room + name + times('A', 6) + "P" + times('A', 30), 31);
        check("something falls on the table: that is no question either", how == Called::THEY_WAIT);
    }
    {
        bool waits = true, whole = true;
        int latest = 0;
        for (const char* noise : {"NP", "KPN", "NOON", "MNOPN", "NPAAN", "PAAAPAAANO"}) for (int gap = 6; gap < 14; gap++) {
            Ear e;
            const std::string after = times('B', gap) + noise;
            const auto [answers, how] = e.ends(room + name, after + times('A', 14));
            waits &= answers == 2 && how == Called::THEY_WAIT, latest = std::max(latest, int(after.size()) + 14 - gap), whole &= e.whole();
        }
        check("a cough or a chair after his name, and then nothing: he looks once more, and they do wait for him", waits && whole, "at the latest " + ms(latest * 32) + " after the noise began");
    }
    {
        bool goes_on = true;
        for (const char* word : {"NOPPON", "KNOPONMK", "NPAANOPPN"}) for (int gap = Called::BREAK; gap < 14; gap++) {
            Ear e;
            const auto [answers, how] = e.ends(room + name, times('B', gap) + word + times('A', 40));
            goes_on &= answers == 1 && how == Called::THEY_GO_ON;
        }
        check("  but the shortest word is a question, however quiet it is afterwards", goes_on);
    }
    {
        Ear e;
        const auto how = e.goes(room + name + times('A', 7) + "NOON" + times('A', 9) + "NOPPOONN", 23);
        const int word = 7 * 32 - 5 * 32 - e.since(e.first());                  // he is sure five letters after his name, and the word begins two letters later
        check("a short word, and a pause after it: the cloud gets that word, too", how == Called::THEY_GO_ON && word >= 0 && word < 300, "from " + ms(word) + " before it");
    }
    {
        Ear e;
        const auto how = e.goes(room + name + times('A', 25) + "NOPPOONN", 33);
        check("they wait for most of a second, and then they speak: he has made his sound by then", how == Called::THEY_WAIT);
        const int first = e.since(e.first());
        check("  and nothing of it is lost", first < 25 * 32 && e.whole(), ms(first));
    }
    {
        Ear e;
        const auto how = e.goes(times('N', 90) + times('N', 27));
        check("a room as loud as whoever calls him: he does not think about it for ever", how != Called::NOT_YET && pieces(e, 0) <= Called::MOST, ms(32 * pieces(e, 0)));
    }
    {
        Ear e;
        const auto how = e.goes(name.substr(name.size() - 12) + times('A', 27));
        check("he has just begun to listen, and hears only the end of his name", how == Called::THEY_WAIT);
    }
    {
        Ear e;
        e.goes(room + name + "NOOPPOON" + times('N', 19));
        const auto how = e.called.after();
        for (int i = 0; i < 200; i++) e.hears("NOPKM"[i % 5]), e.called.after();
        const int waits = e.called.waits();
        check("nobody comes for it: he keeps the last two seconds, and stays with his answer", how == Called::THEY_GO_ON && e.called.after() == how && waits == Called::ROOM / 16 && e.whole(), ms(waits));
        for (int i = 0; i < 40; i++) e.hears('D');
        e.called.begins(PIECE);
        check("  without a name the cloud gets everything from now on, and nothing twice", e.called.waits() == 32 && e.whole());
    }
    return bad != 0;
}
