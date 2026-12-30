// tune.h - numbers that the Mac may change while Boop runs
//
// It reads the pulse, tries another number for a while, and looks whether that was better. They live only in the memory, so a restart always brings
// back the ones that stand here. And they have hard limits, so a Mac that is wrong can make Boop slower, but never deaf or dead.
#pragma once
struct cJSON;

namespace boop {

struct Tune {
    int light[2] = {50, 150};                               // the light sensor: below the first it is dark, above the second it is not. (A room without a lamp says 10 to 25, a lamp 350 to 600)
    int share[3] = {62, 45, 85};                            // so many percent of the time the screen may take at the most: usually; in a talk; while a page moves
    int step[3] = {30, 20, 66};                             // so many milliseconds are at least between two pictures: usually; under a finger; asleep (a sleeping face needs no more than 15 a second)
    int patience[3] = {600, 0, 0};                          // after so many milliseconds without a word he believes that somebody has finished; and then he sends the cloud so many
                                                            // pieces of silence in advance (60 ms each), so that it believes it, too; or tells it so in words (1). 0: it finds out by itself

    // {"t":"tune","light":[50,150],"share":[62,45,85],"step":[30,20,66],"patience":[600,0,0]}. A field that is missing, or that has a number outside of its limits, goes back to
    // what stands above. So {"t":"tune"} brings everything back
    void take(const cJSON* m);
    bool differs() const;                                   // from what stands above
    int until_next(int busy, bool finger, bool talks, bool asleep, bool moves) const;            // a picture took so many microseconds. So long after its beginning the next one may begin
};

// {"t":"closer","every":10,"minutes":10}: the pulse comes more often for a while. Whatever it says, this makes 5 to 60 seconds and 0 to 15 minutes out of it
void closer(const cJSON* m, int& every, int& minutes);

}  // namespace boop
