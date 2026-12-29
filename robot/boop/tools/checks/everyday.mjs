// everyday.mjs - what a normal day and night with it needs: ringing without the Mac, old news, long names. A part of ../check.mjs, and it also runs alone
import { readFileSync } from "node:fs";
import { boop, check, NOW, PAGES, SAMPLE, STORMS, TIMERS, TROUBLE } from "./tool.mjs";

// ---------------------------------------------------------------- everyday use
const differ = (p, q, x0 = 0, y0 = 0, x1 = 320, y1 = 240) => { let n = 0; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * 320 + x) * 4; if (p[i] !== q[i] || p[i + 1] !== q[i + 1] || p[i + 2] !== q[i + 2]) n++; } return n; };
const picture = async (messages, steps, sample = true) => { const x = await boop(sample); for (const m of messages) x.message(m); steps(x); return x.pixels().slice(); };
const tells = async (one, other, steps, ...part) => differ(await picture([one], steps), await picture([other], steps), ...part);       // two days with one difference: can one see it? 0 is no
const plans = (...rows) => ({ t: "plans", rows: rows.map(([minutes, what]) => ({ at: NOW + minutes * 60, what, kind: "e", all: 0 })) });
const trains = (...rows) => ({ t: "trains", none: "", rows: rows.map(([to, ...seconds]) => ({ tag: "RL", ink: 0xda291c, to, stop: "Harvard", walk: 0, at: seconds.map(s => NOW + s) })) });
const sky = now => ({ ...SAMPLE.find(m => m.t === "sky"), now }), BYE = { t: "bye" }, PIZZA = "Take the pizza out of the oven";
{
  { const g = await boop(); g.open("Today"), g.run(2); let most = 0; for (let i = 0; i < 90; i++) most = Math.max(most, g.run(.033)); check("a second that goes by does not paint the rows of Today again", most < .1, most); }
  // fingers
  let x = await boop();
  x.buttons(), x.log.sent.length = 0, x.drag(160, 70, 162, 130); check("a finger that slides off a button does not press it", !x.log.sent.length && x.page() === "Timers", [x.log.sent, x.page()]);
  x.message({ t: "ring", id: "r", what: "Pasta", kind: "timer" }), x.run(.3), x.drag(240, 200, 240, 120); check("the same with an alarm: it goes on", x.wasm.busy() === 1 && !x.log.sent.length, x.log.sent);
  x.message({ t: "ring", id: "" }), x.open("Weather"), x.drag(160, 5, 160, 90), x.drag(160, 150, 162, 60); check("a swipe up closes the panel, also in its middle", !x.wasm.busy() && x.page() === "Weather", [x.wasm.busy(), x.page()]);
  x.open("Weather"), x.drag(160, 5, 160, 90), x.tap(230, 218); check("'Back' leads to the screen under the panel", !x.wasm.busy() && x.page() === "Weather", x.page());
  x.open("Face"), x.drag(250, 60, 90, 62, .55); check("a slow swipe counts too", x.page() === "Words", x.page());
  const late = [];
  for (let i = 0; i < 8; i++) {
    x = await boop(), x.run(.1 + i * .13), x.drag(250, 200, 90, 202, .15), x.drag(250, 200, 90, 202, .15);
    const px = x.pixels(); let ink = 0; for (let v = 10; v < 32; v++) for (let u = 262; u < 312; u++) if (px[(v * 320 + u) * 4] < 150) ink++;
    if (ink < 20) late.push(i);
  }
  check("after a swipe the small clock is there at once", !late.length, late);
  x = await boop(), x.message(plans(...Array.from({ length: 14 }, (_, i) => [i * 60 + 60, "Something number " + i]))), x.open("Today"), x.run(.5), x.drag(160, 200, 160, 90, .12);
  let moves = 0; for (let i = 1; i < 40; i++) if (x.run(.033) > .5) moves = i;
  check("a list that is thrown stops at its last row, and does not creep back", moves < 4, moves);
  const opens = async (u, v) => { const f = await boop(); f.tap(u, v), f.run(.3); return f.page() + (f.log.heard.length ? " and listens" : ""); }, spots = [await opens(160, 216), await opens(160, 238), await opens(30, 18), await opens(290, 18)];
  check("the words, the clock and the weather on the face open their screens, and nothing listens", spots.join() === "Today,Today,Today,Weather", spots);
  x = await boop(), x.message(TIMERS), x.open("Timers"), x.log.sent.length = 0, x.tap(256, 133); const [more, end] = x.log.sent;
  check("'+ 5 min' makes the running timer longer, and starts no second one", more?.do === "remind" && more.what === "Pasta" && parseInt(more.when) > 5 && end?.do === "cancel" && end.id === "t1", x.log.sent);

  // what one looks for must be there
  check("Today tells at what time tomorrow's plans are", await tells(plans([60, "Dentist"], [975, "Stand-up"]), plans([60, "Dentist"], [1095, "Stand-up"]), x => x.open("Today")) > 0);
  check("a long name never hides when it is, on the face", await tells(plans([25, PIZZA]), plans([26, PIZZA]), x => x.run(.3)) > 0);
  check("nor on Today", await tells(plans([25, PIZZA]), plans([26, PIZZA]), x => x.open("Today")) > 0);
  check("every direction of the trains can be reached", await tells(...["Wonderland", "Lechmere"].map(last => trains(["Alewife", 180], ["Ashmont", 300], ["Braintree", 400], ["Mattapan", 500], [last, 600])), x => (x.open("Trains"), x.drag(160, 215, 160, 90), x.run(.8))) > 0);
  check("2:50 to a train are 3 minutes, as the voice says it", await tells(trains(["Alewife", 172]), trains(["Alewife", 186]), x => x.open("Trains")) === 0);
  check("the ringing alarm tells the time", differ(...await Promise.all([0, 120].map(s => picture([], x => (x.later(s), x.message({ t: "ring", id: "r", what: "", kind: "alarm" }), x.run(.5)))))) > 0);
  x = await boop(), x.message({ t: "trains", rows: [], none: "Tell me your stops, and your trains show up here." }), x.open("Trains"); check("the first day: no cut sentence on Trains", !x.wasm.crowd(1), x.wasm.crowd(1));
  x = await boop(), x.message({ t: "mail", id: "e", to: "Sam", from: "Robin", text: "" }), x.run(.3), x.tap(160, 216), x.run(.5);
  let ink = 0; for (let v = 120; v < 190; v++) for (let u = 20; u < 300; u++) if (x.pixels()[(v * 320 + u) * 4] < 100) ink++;
  check("a message of which no letter is left is not an empty card", x.wasm.busy() === 1 && ink > 200, ink);

  // warnings
  const still = (x, ...part) => { const p = x.pixels().slice(); x.run(2.5); return !differ(p, x.pixels(), ...part); }, calm = [];
  x = await boop(), x.message(STORMS), x.run(2), calm.push(still(x, 10, 122, 310, 194)), x.tap(160, 214), x.open("Weather"), calm.push(still(x, 36, 146, 312, 171));
  x.message(TROUBLE), x.run(.4), x.tap(160, 214), x.open("Trains"), calm.push(still(x, 36, 196, 312, 234));
  check("a warning stands still: in the pop-up, on Weather and on Trains", calm.every(Boolean), calm);
  const again = [x.tap(160, 215), x.run(.3), x.wasm.busy()].at(-1), closed = [x.tap(160, 214), x.run(.3), x.page()].at(-1), other = [x.open("Weather"), x.tap(160, 160), x.run(.3), x.wasm.busy()].at(-1);
  check("a tap on it shows all of it, and 'Got it' leads back", again === 1 && closed === "Trains" && other === 1, [again, closed, other]);
  const news = title => picture([], x => (x.message(STORMS), x.run(1), x.tap(160, 214), x.run(.5), x.message({ ...STORMS, rows: [...STORMS.rows, { ...STORMS.rows[0], title }] }), x.run(1)));
  check("a new warning is the headline, also as the last one in the list", differ(await news("Blizzard Warning"), await news("Tornado Warning"), 0, 0, 320, 148) > 0);

  // the Mac is asleep
  const gone = p => x => (x.run(9), x.later(15 * 3600), x.open(p));
  const known = []; for (const p of ["Weather", "Face"]) known.push(differ(await picture([sky(36), BYE], gone(p)), await picture([sky(70), BYE], gone(p))));
  check("15 hours without news: the old weather is gone", !known.some(Boolean), known);
  const sign = async seconds => differ(...await Promise.all([true, false].map(off => picture([], x => (x.run(9), off && x.message(BYE), x.run(seconds), x.open("Trains"))))), 236, 8, 262, 34) > 0, signs = [await sign(3), await sign(9)];
  check("without a connection there is a sign beside the time, but not for a short drop", !signs[0] && signs[1], signs);
  check("before it knows the time zone, it shows no wrong time", !differ(...await Promise.all([0, 3].map(h => picture([], x => (x.run(9), x.later(h * 3600), x.open("Today")), false)))));
  x = await boop(), x.message(BYE), x.run(9), x.buttons(), x.log.sent.length = 0, x.tap(60, 80), x.run(.1); check("nobody there to set a timer: it does not smile about it", !x.log.sent.length && x.feels() === "sad", [x.log.sent, x.feels()]);

  // and nobody rings
  const timers = (...rows) => ({ t: "timers", rows: rows.map(([id, what, after, kind = "timer"]) => ({ id, what, at: NOW + after, made: NOW, kind })) }), HELLO = SAMPLE[0], rings = x => x.log.sound.filter(s => s === "ring").length;
  x = await boop(), x.message(timers(["7", "Pasta", 12])), x.message(BYE), x.run(16); const early = rings(x); x.run(4); const now = [x.wasm.busy(), rings(x)]; x.run(31);
  check("the Mac sleeps: a timer rings all the same, again and again", !early && now.join() === "1,1" && rings(x) === 3, [early, now, rings(x)]);
  x.tap(240, 196), x.run(20), x.log.sent.length = 0, x.message(HELLO); check("once stopped it is quiet, and the brain hears about it when it is back", !x.wasm.busy() && x.log.sent[0]?.do === "cancel" && x.log.sent[0].id === "7", [x.wasm.busy(), x.log.sent]);
  x = await boop(), x.message(timers(["8", "Alarm", 5, "alarm"])), x.message(BYE), x.run(14), x.tap(80, 196), x.run(20); const waits = !x.wasm.busy(); x.later(540), x.run(1);
  check("an alarm waits nine minutes and rings again", waits && x.wasm.busy() === 1, [waits, x.wasm.busy()]);
  x = await boop(), x.message(BYE), x.run(9), x.message(HELLO), x.message(timers(["4", "Pasta", -60])), x.run(5); const first = x.wasm.busy(); x.run(5);
  check("a brain that is just back gets a moment to ring by itself", !first && x.wasm.busy() === 1, [first, x.wasm.busy()]);
  x = await boop(), x.message(timers(["3", "Pasta", 10])), x.run(9), x.message({ t: "ring", id: "3", what: "Pasta", kind: "timer" }), x.message(timers()), x.run(2), x.tap(240, 196), x.message({ t: "ring", id: "" }), x.run(20);
  check("when the brain rings, nothing rings twice", !x.wasm.busy() && rings(x) === 1 && !x.log.sent.some(m => m.do === "cancel"), [rings(x), x.log.sent]);
  const long = async (kind, seconds) => { const y = await boop(); y.message({ t: "ring", id: "4", what: "", kind }), y.skip(seconds); return rings(y); }, [half, whole, timer] = await Promise.all([long("alarm", 60), long("alarm", 400), long("timer", 200)]);
  check("an alarm of the brain rings on Boop, too: every 15 seconds, for five minutes; a timer for one", half >= 4 && half <= 6 && whole >= 19 && whole <= 22 && timer >= 4 && timer <= 6, [half, whole, timer]);
  x = await boop(), x.message({ t: "ring", id: "4", what: "", kind: "alarm" }), x.run(2), x.log.sound.length = 0, x.tap(240, 196), x.run(20);
  check("Stop: not one more bell", x.log.sound.includes("hush") && !rings(x), x.log.sound);
  x = await boop(), x.message(timers(["5", "Pasta", 60])), x.message(BYE), x.run(9), x.open("Timers"), x.tap(256, 74), x.run(65), x.log.sent.length = 0, x.message(HELLO);
  check("a timer that was stopped without the brain stays quiet, and the brain hears about it", !rings(x) && x.log.sent[0]?.id === "5", [rings(x), x.log.sent]);
  x = await boop(), x.wasm.older(14 * 86400), x.run(1), x.message(BYE), x.run(9), x.buttons(), x.log.sent.length = 0, x.tap(60, 80), x.run(.1);
  check("two weeks without a restart: it still notices that the Mac is gone", !x.log.sent.length && x.feels() === "sad", [x.log.sent, x.feels()]);

  // at 3 AM
  x = await boop(), x.message(plans()), x.wasm.dark(1), x.run(22), x.log.light.length = 0, x.tap(290, 18), x.run(2);
  let clock = 0; for (let v = 200; v < 234; v++) for (let u = 90; u < 230; u++) if (x.pixels()[(v * 320 + u) * 4] > 120) clock++;
  check("a touch in the dark: no bright light, the clock stays big, and the first tap opens nothing", x.log.light.length && Math.max(...x.log.light) <= 40 && clock > 300 && x.page() === "Face", [x.log.light, clock, x.page()]);
  x.message({ t: "mail", id: "n", to: "Sam", from: "Robin", text: "Hi!" }), x.run(.3), x.tap(160, 216), x.run(.3); check("a message can be opened in the dark too", x.wasm.busy() === 1);

  // and all these screens have room for their words
  const found = [], see = (x, what) => { const n = [0, 1, 2].map(x.wasm.crowd); if (x.page() === "Weekend") n[1] = 0; if (n.some(Boolean)) found.push([what, ...n]); };          // a long title may end with dots in that list
  x = await boop(), x.message(STORMS), x.run(.4), see(x, "three warnings"), x.tap(160, 214), x.run(.3), see(x, "the face with a warning"), x.open("Weather"), see(x, "Weather with three warnings");
  x.message({ t: "ring", id: "r", what: "Wake up", kind: "alarm" }), x.run(.4), see(x, "the alarm"), x.message({ t: "ring", id: "" }), x.message(BYE), x.run(9);
  for (const h of [0, 3, 15]) { x.later(h * 3600); for (const p of PAGES) x.open(p), see(x, p + " without news for " + h + " h"); }
  x = await boop(false), x.run(9); for (const p of PAGES) x.open(p), see(x, p + " without a brain since the start");
  check("warnings, the alarm, no connection: nothing touches, nothing is cut off", !found.length, found);
}

// ---------------------------------------------------------------- nothing waits: a calm place instead of an empty screen
{
  const none = (calm, ...rows) => ({ t: "timers", calm, rows }), ALARM = { id: "a", what: "Alarm", at: NOW + 14 * 3600, made: NOW, kind: "alarm" }, x = await boop(), at = () => x.wasm.where();
  x.open("Timers"), x.run(1); const sits = at(), out = x.pixels().slice(); x.run(2); const moves = differ(out, x.pixels(), 72, 4, 248, 172), still = differ(out, x.pixels(), 0, 172, 320, 240); const much = x.run(20);
  check(`no timer runs: Boop sits there and breathes, the words stand still, and it costs little (${(much * 100).toFixed(1)} % of the screen a picture)`, sits === 0 && moves > 1500 && !still && much < .06, [sits, moves, still, much]);
  x.tap(290, 26), x.run(.3); const six = at(); x.run(16); const back = at(); x.tap(290, 26), x.run(.3), x.log.sent.length = 0, x.tap(260, 85);
  check("the small button brings the minutes, and they go again when nobody wants them", six === 1 && back === 0 && x.log.sent[0]?.when === "5 minutes", [six, back, x.log.sent]);
  x.message(TIMERS), x.run(.4); const runs = at(); x.message(none("Be here now.")), x.run(.4); check("a timer that runs has its ring, and after it the calm comes back", runs === 2 && at() === 0, [runs, at()]);
  const odd = []; for (const words of ["Be here now.", ...JSON.parse(readFileSync(new URL("../../../content/calm.json", import.meta.url), "utf8"))]) for (const [name, ...rows] of [["alone"], ["with an alarm", ALARM], ["beside the ring", TIMERS.rows[0]]]) {
    x.message(none(words, ...rows)), x.run(.1); const n = [0, 1, 2].map(x.wasm.crowd); if (n.some(Boolean)) odd.push([words, name, ...n]);
    if (name === "alone") { x.message(plans()), x.open("Today"), n.splice(0, 3, ...[0, 1, 2].map(x.wasm.crowd)), n.some(Boolean) && odd.push([words, "on Today", ...n]), x.open("Timers"); }
  }
  check("all calm words have room", !odd.length, odd);
  x.message(none("Be here now.")), x.open("Face"), x.open("Timers"), x.skip(170); const stays = x.page(); x.skip(70); check("it stays for three minutes, then the face comes back", stays === "Timers" && x.page() === "Face", [stays, x.page()]);
  const two = [none("Slow is fine."), none("Be here now.")], day = (...rows) => tells(...two, y => (y.message(plans(...rows)), y.open("Today")));
  check("Today has a few calm words, too, but only where nothing else needs the place", await day() > 0 && await day([60, "Dentist"], [90, "Gym"]) > 0 && await day([60, "Dentist"], [90, "Gym"], [120, "Laundry"], [150, "Call Sam"]) === 0, [await day(), await day([60, "Dentist"])]);
}
