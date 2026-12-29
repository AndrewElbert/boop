// words.mjs - the sunrise, the words for today, the goal and its star. A part of ../check.mjs, and it also runs alone
import { readFileSync } from "node:fs";
import { boop, check, NOW, song, STORMS, WORDS } from "./tool.mjs";

const HOUR = 3600, WAKE = 14.4 * HOUR, today = { ...WORDS, day: NOW + WAKE - 3.15 * HOUR, seen: 0 };               // the next morning, 7:09
const light = b => { const p = b.pixels(); let sum = 0, n = 0; for (let i = 0; i < p.length; i += 404) sum += p[i] + p[i + 1] + p[i + 2], n += 3; return sum / n; };
const at = (b, x, y) => [...b.pixels().slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)], part = (b, x0, y0, x1, y1) => { const p = b.pixels(); let s = ""; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) s += String.fromCharCode(p[(y * 320 + x) * 4], p[(y * 320 + x) * 4 + 1]); return s; };
const heard = b => { b.run(.2); return b.log.sent.splice(0).filter(m => m.do === "words"); };
const morning = async (words = today, hours = 0) => { const b = await boop(); b.message({ t: "plans", rows: [] }), b.later(WAKE + hours * HOUR), b.message(words), b.run(1), b.log.sent.length = b.log.sound.length = 0; return b; };
const rises = (b, seconds = 7.5) => { let dark = 255, day = 0; for (let i = 0; i < seconds * 10; i++) b.run(.1), dark = Math.min(dark, light(b)), day = light(b); return dark < 40 && day > 200; };                  // it gets dark, and then it is day
const gold = b => { const p = b.pixels(); let n = 0; for (let i = 0; i < 320 * 160 * 4; i += 4) n += p[i] > 240 && p[i + 1] > 200 && p[i + 1] < 240 && p[i + 2] < 175; return n; };
const GOAL = 10, DONE = 1, STAR = 200;

{
  const b = await morning(), plain = part(b, 60, 199, 260, 233);
  b.tap(160, 216); const page = b.page(), sun = rises(b), told = heard(b);
  check("in the morning the face has a sign for the words, and a tap lets the sun rise, once", page === "Words" && sun && told.length === 1 && told[0].act === "seen", [page, sun, told]);
  const quote = b.wasm.where(); b.run(14); const goal = b.wasm.where();
  check("first the words, and when somebody had time to read them, the goal comes by itself", quote === 0 && goal === GOAL && b.page() === "Words", [quote, goal]);
  b.run(46); const home = b.page(), chip = part(b, 60, 199, 260, 233) !== plain; b.tap(160, 216); const again = rises(b, 4);
  check("later the sign says that there is a goal, and the sun does not rise a second time", home === "Face" && chip && b.page() === "Words" && !again && !heard(b).length, [home, chip, b.page(), again]);
}
{
  const calls = [];
  for (const [name, words, hours] of [["morning", today, 0], ["seen already", { ...today, seen: 1 }, 0], ["afternoon", today, 8]]) {
    const b = await morning(words, hours); b.wasm.dark(1), b.run(14); const slept = b.feels() === "asleep"; b.wasm.dark(0), b.run(4); calls.push([name, slept, b.page()]);
  }
  check("the light goes on in the morning: the sun rises here, too. Not in the afternoon, and not twice", JSON.stringify(calls.map(c => c[2])) === '["Words","Face","Face"]' && calls.every(c => c[1]), calls);
  const b = await morning(); b.message({ t: "ring", id: "a", what: "", kind: "alarm" }), b.run(1), b.tap(236, 196), b.run(.5); const first = b.page(); b.run(2.5);
  check("an alarm that somebody stopped: the day begins with the words", first === "Face" && b.page() === "Words", [first, b.page()]);
  const c = await morning(); c.message({ t: "ring", id: "t", what: "Eggs", kind: "timer" }), c.run(1), c.tap(236, 196), c.run(4); check("a timer is no morning", c.page() === "Face", c.page());
  const d = await morning(); d.wasm.dark(1), d.run(14), d.wasm.dark(0), d.message(STORMS), d.run(4); const storm = d.wasm.busy(); d.tap(160, 214), d.run(4);
  check("a new storm warning comes first, then the sun", storm && !d.wasm.busy() && d.page() === "Words", [storm, d.page()]);
}
{
  const b = await morning({ ...today, seen: 1 }); b.message({ t: "mode", name: "speaking" }), b.message({ t: "show", page: "Words", to: "aloud" });
  b.message({ t: "says", text: "Good morning! Here is something for today." }), b.run(2); const early = light(b);
  b.message({ t: "says", text: "Do not say, it is morning, and dismiss it with a name of yesterday." }), b.run(3.5); const spoken = b.wasm.where(), day = light(b);
  b.message({ t: "says", text: "And your goal: do one thing as if it were the very first time." }), b.run(1);
  check("the screen follows the voice: the sun hurries up when the words begin, and the goal comes when it is named", early < 60 && spoken === 0 && day > 200 && b.wasm.where() === GOAL && !heard(b).length, [early, spoken, day, b.wasm.where()]);
  b.message({ t: "mode", name: "idle" }), b.run(36); const stays = b.page(); b.run(16); check("a goal wants to be read twice: it stays longer than other answers, then the face comes back", stays === "Words" && b.page() === "Face", [stays, b.page()]);
  b.message({ t: "show", page: "Words", to: "aloud" }); check("asked for once more: the words come, without a second sunrise", !rises(b, 4) && b.page() === "Words" && b.wasm.where() === 0, b.wasm.where());
  const c = await morning({ ...today, seen: 1 }, 12); c.message({ t: "show", page: "Words", to: "aloud" }); check("nor does the sun rise in the evening", !rises(c, 5) && c.page() === "Words", c.page());
}
{
  const b = await morning({ ...today, seen: 1 }, 5); b.open("Words"); const start = b.wasm.where();
  b.tap(160, 120), b.run(.6); const tapped = b.wasm.where(); b.tap(200, 58), b.run(.6); const closed = b.wasm.where();
  b.drag(160, 200, 160, 110), b.run(.6); const pulled = b.wasm.where(); b.drag(100, 212, 100, 150), b.run(.5); const button = [b.wasm.where(), heard(b).length]; b.drag(160, 90, 160, 190), b.run(.6); const pushed = b.wasm.where();
  check("a tap or a finger brings the goal up and down again, and a finger that slides presses nothing", `${[start, tapped, closed, pulled, button, pushed]}` === "0,10,0,10,10,0,0", [start, tapped, closed, pulled, button, pushed]);
  b.drag(200, 120, 90, 122); const next = b.page(); b.open("Words"), b.tap(30, 20); check("to the side there are the other screens, and the small face goes home", next === "Trains" && b.page() === "Face", [next, b.page()]);
}
{
  const b = await morning({ ...today, seen: 1 }, 12); b.open("Words"); const open = b.wasm.where(), few = gold(b);
  b.log.sound.length = 0, b.tap(100, 212); const sent = heard(b); b.run(3); const night = light(b), stars = gold(b), on = b.wasm.where(), sound = b.log.sound.join();
  check("in the evening the goal is open. I did it: it gets dark, and it becomes a star", open === GOAL && sent.length === 1 && sent[0].act === "did" && night < 60 && stars > few + 400 && on >= STAR && sound === "tick,pop", [open, sent, night, stars - few, on, sound]);
  b.message({ ...today, seen: 1, done: 1, stars: 13 }), b.tap(160, 80), b.run(1.5); const after = b.wasm.where(); b.tap(260, 212); const undo = heard(b);
  check("a tap brings the day back. Not yet: the star goes away again", after === GOAL + DONE && undo.length === 1 && undo[0].act === "undo" && b.wasm.where() === GOAL, [after, undo, b.wasm.where()]);
  const count = async n => { const c = await morning({ ...today, seen: 1, stars: n }, 12); c.open("Words"), c.tap(100, 212), c.run(3); return gold(c); }, sky = [await count(0), await count(6), await count(30), await count(60), await count(200)];
  check("every goal is a star, and none is ever lost: the sky gets richer and richer", sky.every((n, i) => !i || n > sky[i - 1] * 1.05), sky);
  check(`and the list of shapes has room for it (${b.wasm.work(2)} % full)`, b.wasm.work(2) < 98, b.wasm.work(2));
}
{
  const b = await morning({ ...today, seen: 1 }, 12); b.open("Words"), b.message({ t: "bye" }), b.run(9); const say = part(b, 14, 186, 188, 234);
  b.log.sent.length = 0, b.tap(100, 212), b.run(.3); const none = heard(b), asks = part(b, 14, 186, 188, 234) !== say, mood = b.feels(); b.run(3.5);
  check("without the Mac nobody can keep the star: it asks for the Mac, and promises nothing", !none.length && asks && mood === "sad" && b.wasm.where() === GOAL && part(b, 14, 186, 188, 234) === say, [none, asks, mood, b.wasm.where()]);
  const head = part(b, 66, 0, 290, 44); b.later(20 * HOUR), b.run(1); check("words of yesterday say so", part(b, 66, 0, 290, 44) !== head, 0);
}
{
  const b = await morning({ ...today, seen: 1 }); b.open("Words"), b.wasm.shake(); const other = heard(b), was = part(b, 0, 44, 320, 200);
  b.tap(160, 120), b.run(.5), b.message({ ...today, seen: 1, id: "other", say: "Only that day dawns to which we are awake.", by: "Henry David Thoreau", goal: "Do one ordinary thing wide awake." }), b.run(.1);
  const closed = b.wasm.where(); b.run(3); check("a shake asks for other words. When they come, one reads them first", other.length === 1 && other[0].act === "another" && closed === 0 && part(b, 0, 44, 320, 200) !== was, [other, closed]);
  b.message({ ...today, seen: 1, done: 1 }), b.run(.3), b.wasm.shake(); check("after the goal is done a shake only makes it dizzy", !heard(b).length && b.feels() === "woozy", b.feels());
}
{
  const b = await morning(); b.wasm.dark(1), b.run(14), b.tap(18, 120), b.run(.5), b.message({ t: "show", page: "Words", to: "aloud" }), b.run(4.2); const dim = [b.wasm.where(), light(b)];
  b.wasm.dark(0), b.run(.8); const bright = [b.wasm.where(), light(b)]; b.run(3); const end = [b.wasm.where(), light(b), b.page()];
  check("somebody switches the light on while the sun rises: the sky gets bright, and the sun goes on rising", dim[0] === 100 && bright[0] === 100 && bright[1] > dim[1] + 60 && end[0] === 0 && end[1] > 200 && end[2] === "Words" && heard(b).length === 1, [dim, bright, end]);
  const c = await morning({ ...today, seen: 1 }, 14); c.wasm.dark(1), c.run(14), c.tap(18, 120), c.run(.5), c.open("Words"), c.tap(200, 58), c.run(1); const was = c.wasm.where(); c.wasm.dark(0), c.run(.3);
  check("and a card that somebody closed stays closed", was === 0 && c.wasm.where() === 0 && c.bright(), [was, c.wasm.where()]);
}
{
  const signs = [], none = await morning({ ...today, id: "" }), empty = part(none, 60, 199, 260, 233);
  for (const [name, words, hours, want] of [["7 AM", { ...today, seen: 1 }, 0, 1], ["noon", { ...today, seen: 1 }, 6, 0], ["7 PM", { ...today, seen: 1 }, 12, 1], ["7 PM, done", { ...today, seen: 1, done: 1 }, 12, 0]]) { const b = await morning(words, hours); signs.push([name, (part(b, 60, 199, 260, 233) !== empty) == want]); }
  check("the sign on the face: the goal in the morning, \u201cHow did it go?\u201d in the evening until it is done", signs.every(s => s[1]), signs);
  none.open("Words"); check("no words yet: it says how to get some", none.page() === "Words" && !none.wasm.crowd(0) && !none.wasm.crowd(1), none.page());
  const b = await morning(); b.message(song(0)), b.run(1), b.tap(160, 216); check("unread words are more important than the name of a song", b.page() === "Words", b.page());
}
{
  const cost = async (words, go) => { const b = await morning(words, words.seen ? 12 : 0); let worst = 0, sum = 0, n = 0; go(b), b.wasm.work(0), b.wasm.work(1); for (let i = 0; i < 270; i++) { const px = b.run(.03) * 76800, ms = px * .00048 + b.wasm.work(0) * .0004 + b.wasm.work(1) * .00006; worst = Math.max(worst, ms), sum += ms, n++; } return [sum / n, worst]; };
  const sun = await cost({ ...today, stars: 60 }, b => b.tap(160, 216)), star = await cost({ ...today, seen: 1, stars: 60 }, b => (b.open("Words"), b.tap(100, 212)));
  check(`both pieces play at 15 pictures a second on the slow screen (sunrise ${sun[0].toFixed(0)} ms a picture and at most ${sun[1].toFixed(0)}, star ${star[0].toFixed(0)} and ${star[1].toFixed(0)})`, [sun, star].every(c => c[0] < 16 && c[1] < 60), [sun, star]);
}
{
  const { books, mornings } = JSON.parse(readFileSync(new URL("../../../content/mornings.json", import.meta.url), "utf8")), day = await boop(), night = await boop(), found = [];
  night.night();
  for (const b of [day, night]) b.message({ t: "timers", rows: [] }), b.later(3 * HOUR);
  mornings.forEach((m, i) => {
    const b = i % 6 ? day : night, book = books[m.book], w = { ...WORDS, id: "q" + i, say: m.say, by: book.by === "The Bible" ? m.from : book.by, note: book.note || m.from, goal: m.goal, good: m.for, why: i % 2 ? "Wednesday, a day to look closely" : "The first snow of this winter in the city" };
    for (const done of [1, 0]) {                                                // done: the card is closed, and one sees the words
      b.message({ t: "show", page: "Face" }), b.message({ ...w, done, stars: 113 }), b.message({ t: "show", page: "Words" }), b.run(.03);
      if (done) b.run(.03);
      const n = [0, 1, 2].map(b.wasm.crowd), where = b.wasm.where();
      if (n.some(Boolean) || where !== (done ? DONE : GOAL)) found.push([m.from, done ? "words" : "goal", where, ...n]);
    }
  });
  check(`all ${mornings.length} quotes and goals have room, by day and by night`, mornings.length > 400 && !found.length, found.slice(0, 12));
}
