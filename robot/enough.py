"""enough.py - does somebody want him to be quiet, or do they say goodbye?

  enough("Okay, stop talking please.")  -> "stop"    he falls silent, and what rings or plays stops with him
  enough("Bye bye, Boop!")              -> "bye"     he falls silent, and waves
  enough("Stop the music.")             -> ""        a wish like any other: the cloud knows what to do

It counts only when they say nothing else. "Don't stop", "next stop" and "I'm leaving, bye" (what shall I take along?) are no reason to be quiet. What the cloud understands comes from its own
listener, so the words that it often writes for these stand here, too: "quite" for quiet, "by" for bye.
"""
import re

STOP = (r"(?:please )?stop(?: (?:it|that|this|talking|speaking|saying that|the talking|rambling|yapping|blabbing|babbling|chatting|right there|already))?", r"quit (?:it|that|talking)",
        r"(?:(?:be|keep|stay|go|get|remain) )?(?:very |really )?(?:quiet|quite|silent|silence|still|hushed)(?: down)?", r"quiet down", r"silence", r"hush(?: up)?", r"(?:s+h+|shush|shoosh)(?: up)?",
        r"shut (?:up|it|your mouth)", r"(?:that is |that's |thats |it's |i've had )?(?:quite )?enough(?: (?:talking|already|of that|for now))?", r"no more(?: talking| words)?", r"zip it", r"button it", r"pipe down",
        r"cut it out", r"knock it off", r"give it a rest", r"never ?mind", r"(?:that is|that's|thats|that will be|that'll be) all", r"don't (?:talk|speak|say (?:anything|a word|another word))(?: anymore| any more)?",
        r"(?:stop|end|finish) (?:the |this |our )?(?:talk|conversation|chat)")
BYE = (r"(?:good|buh|ba|bye) ?(?:bye|by|buy)", r"bye(?: for now)?", r"(?<!stop )(?:by|buy)", r"goodby", r"see (?:you|ya|u)(?: (?:later|soon|around|again|tomorrow|tonight|then|next time|in a bit|in the morning))?",
       r"(?:catch|talk to|speak to) (?:you|ya) (?:later|soon|tomorrow)", r"(?:i'll|i will) (?:see|catch|talk to) (?:you|ya) (?:later|soon|tomorrow|around)", r"later|laters|later gator|see you later alligator",
       r"farewell", r"so long", r"take care", r"cheerio", r"ciao(?: ciao)?", r"adios", r"au revoir", r"hasta (?:la vista|luego)", r"sayonara", r"auf wiedersehen", r"tsch[uü]ss", r"peace out", r"over and out",
       r"until (?:next time|later|tomorrow|then)")
# What may stand around them without changing anything. The first ones are his name, and what the cloud makes of it when only its end comes through
AROUND = (r"(?:hi |hey |ok |okay )?(?:stack|stock|stuck|stag|steck) ?-?(?:chan|chen|jan|john|shan|sean|chon|chun)", r"stackchan", r"chan|chen|jan|john|shan|sean|chun", r"boo?p(?:s|y|ie)?|boo|boot|boob|poop|bob",
          r"hi|hey|hello|yo|oh(?: my(?: god)?)?|ah|uh|um|er|hm+|well|so|and|now|then|just|please|pls|right|alright|all right|ok|okay|okey|yes|yeah|yep|no|nope|man|dude|buddy|my friend|little (?:one|guy|buddy|robot)|robot|everybody|everyone",
          r"(?:can|could|would|will) you(?: please)?|you (?:can|may|should)|i said|i say|i want you to|i need you to|for (?:now|today|a (?:moment|minute|second|while))|a (?:moment|minute|second)|right now|immediately|at once",
          r"thanks?(?: you)?(?: (?:so|very) much| a lot)?|thx|love you|(?:i )?(?:gotta|got to|have to|need to|must) (?:go|run)(?: now)?|i'm (?:going|off)|have a (?:good|nice|great|lovely) (?:one|day|evening|night|weekend|time)")
ONE = lambda words: "(?:%s)" % "|".join(words)
ALL, STOPS = re.compile(r"(?:%s )+" % ONE((ONE(STOP), ONE(BYE), ONE(AROUND)))), re.compile(r"(?<!\S)%s(?= )" % ONE(STOP))
ENDS = re.compile(r"(?<!\S)%s(?= )" % ONE(BYE))
MOST = 90                                                      # letters. Whoever says more than that wants something else, too


def enough(text):
    """What they want: "stop", "bye", or "" when it is anything else."""
    low = " ".join(re.sub(r"[^\w' ]+", " ", (text or "").lower().replace("\u2019", "'").replace("-", " ")).split()) + " "
    if len(low) > MOST or not ALL.fullmatch(low):
        return ""
    return "stop" if STOPS.search(low) else "bye" if ENDS.search(low) else ""
