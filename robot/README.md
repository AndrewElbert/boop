# The robot's brain

This folder makes the StackChan robot smarter. The robot talks through its own free cloud (XiaoZhi). When it needs
something real, such as a reminder, the weather or a joke, that cloud asks this Mac, and this Mac answers.

```
you ── voice ──> robot ── Wi-Fi ──> XiaoZhi cloud ── asks for a tool ──> this Mac (service.py)
                   ^                                                        │
                   ├── USB cable or Wi-Fi: its screen, and when it talks <──┤
                   └── Bluetooth: head, face, lights, only in DANCE     <───┘── loudspeaker, phone page, big screen
```

## Every day

Everything goes through one command:

```bash
~/homelab/robot/robot status
```

| Word | What it does |
| --- | --- |
| `start`, `stop`, `restart` | The brain itself |
| `status` | Is everything connected? |
| `calendar` | Connects your calendar, so the robot knows your dates. It only reads. `calendar off` forgets it |
| `phone-alerts` | Lets the robot send messages to your phone, through the free app ntfy. `phone-alerts off` stops it |
| `phone` | Shows the code for the phone page. Scan it, then add the page to the home screen |
| `screen` | Opens the big screen on this Mac: subtitles, timers, weather |
| `preview` | Opens the robot's own new face and its nine screens in the browser, to try them out. Nothing on the robot changes (see `boop/`) |
| `boop look` | Which programs are on the robot, and which one starts. Needs the USB cable. `boop copy /Volumes/STICK` makes a second copy of its backup (`boop copy here`: on this Mac), `boop put` installs Boop's own program (first it only checks; see `boop/firmware/`) |
| `original` | M5Stack's original program on the robot again. A few seconds, nothing is lost |
| `monitor` | How is he, and do I have to do something? A small colored widget that stays on this Mac's screen, with his eyes in the menu bar. A click opens it or makes it small, a drag moves it. It can't be closed by accident: right click on the eyes, "Close ...", then type bye. It opens again at every login, and `monitor off` ends that |
| `health` | How he is, part by part. `health page` shows all numbers and curves in the browser |
| `trial` | The changes that are being tried out on him: which one is open, what stayed, what went back. `trial undo --why "..."` takes the open one back |
| `eyes` | May he look, and what does it cost? `eyes open` and `eyes close` are the same switch as on the phone page. `eyes practice` lets a drawn person walk in front of him for a minute, without a real picture |
| `pulse` | How Boop's own program feels on the robot: how fast it draws, how much memory is free, whether it crashed |
| `log` | The last things that happened |
| `test` | All tests, less than a minute. `test quiet` leaves out the one that opens the loudspeaker |
| `quotes` | Are the morning quotes real? Compares every one, word by word, with the old book it comes from |
| `safe-to-commit` | Looks for passwords, keys, mail and home addresses in the files that Git would take. It says where, never what |
| `autostart on` or `off` | Start by itself when you log in |
| `setup` | Build everything again, for example on a new Mac or after deleting `.venv` |

Lost a phone? `cd ~/homelab/robot && .venv/bin/python remote.py newkey`, then `robot restart` and scan again.

## Things to say

Wake the robot with **"Hi, Stack Chan"**. The question may follow in the same breath: "Hi, Stack Chan, what time is it?" Say only his name, and he answers with a soft ding and listens. That also works while he is talking: he stops at once and listens. When he doesn't hear it, say it once more, or tap him. Everything else is normal talking, for example:

| You want | Say |
| --- | --- |
| Your day | "What's my day like?" "I'm leaving, what do I need?" "Good night." It puts together what matters: storm warnings, weather, your trains, dates, reminders, chores. |
| Words for the day | "Good morning." "What's my quote?" "What does it mean?" "What's my goal today?" "Another one." "I did it!" "How many stars do I have?" One deep, real sentence from an old book that fits this day (the weather, the moon, a holiday, your plans), and one goal that grows out of it. It comes with the first hello of the morning and after the alarm. |
| Trouble or an emergency | "I burned my hand." "It smells like gas." "The power is out." "The smoke alarm chirps." It reads checked steps from the Red Cross, the CDC and others, and never makes them up. **In an emergency call 911 first**: the robot can't call anybody. |
| Tell me when | "Tell me when the rain stops." "Tell me when to leave for the 8:15." "Tell me when there is trouble on the Orange Line." "Warn me about storms." "Tell me when GitHub works again." The Mac keeps looking and speaks up by itself. |
| Did I ...? | "I took my pills." "Did I take my pills today?" "I spent 45 dollars on groceries." "How much this month?" "The trash goes out every 7 days." |
| What is around | "Is there a pharmacy open near me?" "Where can I get a bike?" "Free docks at Kendall?" "A hardware store near Harvard." |
| Reminders | "Remind me in 20 minutes to check the oven." "Set a pasta timer for 9 minutes." "Wake me up at 7 every weekday." "Every other Friday at 6 pm: water the plants." "Remind me at sunset to close the blinds." When a time could mean two things, it asks. |
| Talks it starts itself | "Every weekday at 8, wake up and tell us the weather and one good thing about today." |
| Boston's trains | "When's the next train?" "When's the next Orange Line to Forest Hills?" "How do I get to Harvard?" "I have to be at Davis by 9, when do I leave?" "Any MBTA alerts?" It knows your own stops: "Save my stop: Davis, Red Line towards Alewife. I walk six minutes." Then it leaves out trains you can't catch. In Boston, the weather comes with the alerts of your lines. |
| Going out | "What's going on this weekend?" "Any parties on New Year's Eve?" "Jazz on Saturday?" "Something free in Cambridge." "What's at House of Blues?" Then: "More." "Tell me about the second one." "When's the last train home from Davis?" Real events with price and age limit, picked for people in their 20s. Only for Boston. On Boop's screen Weekend they are a list: tap one for the details. The links are on the phone page (Time, Going out). |
| The must-try restaurant | "Where should we eat this weekend?" "Another one." "Send me the restaurant." One small, lowkey place in or around Boston for every weekend, with the dish to order, the price, the hours, the way, and what is good to know (cash only, no sign on the door). Every one is looked up on the city's own list of licenses, once a week, so a place that closed drops out. It has a screen of its own, Food. |
| Memory | "Remember that the spare key is in the blue bowl." "Where is the spare key?" "What did we do yesterday?" |
| Secrets | "Remember a secret: ..." It keeps it, and never tells it. |
| Messages | "Tell Mom that I'll be late." It tells her when she says hello. |
| Lists | "Put milk on the shopping list." "What's on the packing list?" |
| The world | "What's in the news?" "Will it rain tomorrow?" "How did the Celtics do?" "Who was Nikola Tesla?" "Are there delays at Logan?" |
| Exact numbers | "18 percent tip on 64 dollars split three ways." "How many days until July 4?" "Roll two dice." |
| Languages | "How do you say good night, dear mom, in Russian?" The laptop says it with a Russian voice. 18 languages. |
| Music, from your Spotify app | "Play Espresso by Sabrina Carpenter." "Something for cooking." "Play my gym playlist." "More like this." "Something like Coldplay." "Next." "Play it again." "What song is this?" "Louder." "Stop in 30 minutes." "Wake me up at 7 with jazz." Needs the Spotify app on the Mac, somebody logged in there, and one click on Allow. |
| Three dances | "Dance the Renegade." "Do Corvette Corvette." "Do the Soulja Boy", or just "Hit em with it!" The song comes from Spotify and begins about five seconds before the first step. On his screen he has arms and legs, and his real head and his lights dance along. A finger on the screen or his name ends it, and the music from before comes back. The phone page has a button for each, under Sounds. |
| His eyes | "Open your eyes." "Do you see me?" "Which color is this?" "Draw me!" "Close your eyes." Until you say so, he looks at nobody. With open eyes he looks at whoever is there, says hello when you come back, smiles back, waves back, and an open hand stops an alarm, the music, or himself. A small green dot on his screen shows when he looks. The Mac looks at his pictures and forgets them at once: none is saved, none leaves your home. A photo is something else: "What do you see?" takes one, with closed eyes, too, shows it on his whole screen, and it goes to the voice cloud. |
| Quiet, please | "Stop." "Quiet." "That's enough." "Bye!" "See you later." He says nothing more, and the talk is over. "Stop" also ends an alarm or the music, "bye" lets it play. While he is speaking, call him first: "Hi, Stack Chan ... stop!" |
| Sounds | "Play rain." "A fireplace, please." "Stop it in 30 minutes." "Give me a drumroll." |
| Beep, its big brother | "Ask Beep what he thinks of you." "Argue with Beep about pizza." |
| Stories | "Tell a story with a giant and a mouse, with their voices." |
| About itself | "How do you feel?" "What did you dream?" "What level are you?" |
| On your phone | "Send the shopping list to my phone." "Ring my phone, I can't find it." After `robot phone-alerts`. |
| This house | "Is everything working in the home lab?" "Is GitHub down, or is it me?" "How fast is the internet?" "How much space is left on the laptop?" |

## For whoever changes something

People and coding agents start with [AGENTS.md](AGENTS.md): which file does what, how to test, and what never to do. The tests make no noise and need no robot: `robot test quiet`, one minute.

## If it fails

| What you see | What to do |
| --- | --- |
| The robot talks, but knows nothing about reminders or the weather | Is the brain running? `robot status` |
| The log says the address is no longer valid | Get a new access point address in the phone app and save it with `voice/receive_address.py`. Never paste it anywhere else. |
| It mishears words or stops in the middle | Weak Wi-Fi. Move the robot closer to the router. |
| After a power cut it does not react at all | It stands on its home screen and cannot hear. Tap AI.AGENT. For good: Setup, AI.Agent, General, turn on "Start AI Agent on boot". Boop's own program always opens its face by itself. |
| It does not know a new power | Tell it a second time, or `robot restart`: its cloud reads the list of powers only when the line is new. |
| The phone page can't move the head | Robot: swipe up from the bottom and open DANCE (with Boop's own program: pull down, tap the battery, then "M5Stack menu"). Mac: System Settings, Privacy & Security, Bluetooth, allow "Beep Robot". The phone app must not be connected to the robot. |
| After DANCE it stays in the menu | On the robot: Setup, AI.Agent, General, turn on "Start AI Agent on boot". With Boop's own program: tap AI.AGENT, or wait five minutes, then it comes back by itself. |
| The phone page does not open | Same Wi-Fi? Run `robot phone` and scan again, the Mac's address may have changed. |
| The Mac gets slow and Activity Monitor shows `coreaudiod` near 100 % | The Mac's sound system is behind, this happened once while many tests ran at the same time. It recovers by itself. Faster: open Audio MIDI Setup, change the speaker's format to another one and back. |
