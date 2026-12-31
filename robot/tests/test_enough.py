"""Tests which words make him stop speaking (enough.py): many ways to say it, and many sentences that only have such a word in them. What the brain does then is in test_remote.py. Silent.
Run: .venv/bin/python tests/test_enough.py"""
import time
from pretend import check, done
from enough import MOST, enough

STOP = """stop | Stop. | Stop! | STOP STOP STOP | stop it | stop that | stop talking | Stop talking, please. | please stop | please stop talking | okay stop | OK, stop. | stop now | just stop | stop speaking | can you stop talking | no, stop
quiet | Quiet! | be quiet | Be quiet, please. | quiet please | Quite. | be quite | keep quiet | quiet down | could you please be quiet | you can be quiet now | will you be quiet | silence | Silence! | silence please | be silent | silent | be still
hush | shh | Shhh. | shush | shut up | Shut up! | shut it | enough | that's enough | That’s enough, thanks. | okay that's enough | alright, that's enough for now | enough already | enough talking | no more | no more talking | zip it | pipe down
never mind | Nevermind. | that's all | that's all, thanks | that'll be all | don't talk | don't say anything | don't say another word | oh my, stop | Oh my god, stop talking! | knock it off | give it a rest | stop the conversation | end the conversation
stop, Boop | Boop, stop! | Stack Chan, stop | Chan. Stop. | hey boop stop talking | Hi, Stack Chan, stop! | Stack-chan, be quiet. | quiet, boop | you can stop now | stop please thank you | I said stop | okay okay stop | Stop, stop. | No stop talking | bye, stop talking"""
BYE = """bye | Bye. | Bye! | bye bye | Bye-bye. | goodbye | Good bye! | Goodbye, Boop. | bye boop | okay bye | OK, bye! | bye for now | bye now | good bye now | bye bye bye | by | Buy. | Bye, Stack Chan. | goodbye my friend | bye everybody | Well, goodbye. | okay goodbye then
see you | see you later | See ya! | see you soon | see you tomorrow | talk to you later | catch you later | I'll see you later | later | farewell | take care | so long | ciao | adios | peace out | tschüss
thanks, bye | thank you, bye bye | okay thanks bye | alright bye | gotta go, bye | I have to go. Bye! | I'm off, bye | bye, have a good day | have a good one, bye | love you bye | Bye, see you later."""
NOT = """stop the music | don't stop | please don't stop | next stop | which stop is next | what is the next stop on the red line | stop at Park Street | when does the bus stop here | can you stop by | remind me to stop by the bank | stop dancing | stop looking at me
stop the alarm | stop the timer | cancel | cancel the timer | snooze | pause | stop, what time is it | never mind the timer, what time is it | wait | hold on | turn it down | louder | quieter | a bit quieter | more quiet
quiet music please | play something quiet | play the sound of silence | silence the phone | is it quiet outside | remember that I like quiet mornings | enough about me, how are you | is that enough | how much is enough | I had enough water | quite good | it's quite cold
I'm leaving, bye | I'm leaving | good night | good night, bye | say goodbye to Robin | say bye | how do you say goodbye in French | I want to buy milk | buy milk | by the way | play see you again | later today | remind me later | do it later | take care of the dishes
that's all I want for Christmas is you | thank you | thanks | okay | yes | no | no thanks | hello | hi | good morning | done | I'm done | I did the dishes | go to sleep | close your eyes | hit em with it | dance | tell me a joke | what's the weather | never | over"""

for want, text in (("stop", STOP), ("bye", BYE), ("", NOT)):
    said = [t.strip() for line in text.split("\n") for t in line.split("|")]
    wrong = {t: enough(t) for t in said if enough(t) != want}
    check("%d ways to say %s" % (len(said), {"stop": "stop", "bye": "goodbye"}.get(want, "something else")), len(said) > 45 and not wrong, wrong)
check("nothing, and nothing but signs, is no word", not any(enough(t) for t in ("", None, "...", "?!", "   ")))
check("whoever says a lot wants something else", not enough("stop " * (MOST // 5 + 1)))
began = time.perf_counter()
for text in ("stop " * 17, "okay so well now then please " * 3, "please stop please bye now then ok " * 2 + "x", "you can stop now okay thank you so much " * 2):
    enough(text)
took = 1000 * (time.perf_counter() - began)
check("it takes no time, whatever they say: %.2f ms" % took, took < 20)
done()
