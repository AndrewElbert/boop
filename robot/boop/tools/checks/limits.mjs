// limits.mjs - speed, memory, room for every text, broken messages. A part of ../check.mjs, and it also runs alone
import { readFileSync } from "node:fs";
import { boop, calm, check, cover, NOW, PICKS, PAGES, QUIET, SAMPLE, song, TIMERS, TROUBLE } from "./tool.mjs";

// ---------------------------------------------------------------- speed and memory
let b = await boop();
b.message({ t: "plans", rows: [] }), b.run(1);
const rest = b.run(30), alive = (b.wasm.pet(1), b.run(3)), talk = (b.wasm.pet(0), b.run(3), b.message({ t: "mode", name: "speaking" }), b.run(5));
check(`a face at rest sends little to the screen (${(rest * 100).toFixed(1)} % a picture; petting ${(alive * 100).toFixed(0)} %, speaking ${(talk * 100).toFixed(0)} %)`, rest < .12 && alive < .3 && talk < .06, [rest, alive, talk]);     // close to what it is today: a generous limit would not notice when it gets four times worse
b.message({ t: "mode", name: "idle" }), b.message(TIMERS), b.message(TROUBLE), b.run(.3), b.tap(160, 214);
for (let round = 0; round < 3; round++) for (const p of PAGES) b.open(p);
b.open("Face"), b.run(1);
const before = [b.wasm.kilobytes(), b.wasm.chunks()];
for (let round = 0; round < 44; round++) for (const p of PAGES) b.message({ t: "show", page: p }), b.run(.05);
b.open("Face"), b.run(1);
check("400 screen changes leave nothing behind", b.wasm.kilobytes() === before[0] && b.wasm.chunks() === before[1], [before, b.wasm.kilobytes(), b.wasm.chunks()]);

// ---------------------------------------------------------------- nobody is there, and nothing happens
// The page about Boop's health looks at the worst picture of every minute. In a quiet one that is a picture in which he breathes: this moves all of his face by half a
// pixel, and the clock may have a new minute as well. The real one takes a picture every 55 ms awake and every 77 ms asleep
{
  const q = await boop(), most = list => list.reduce((a, b) => Math.max(a, b)), big = list => list.filter(s => s > 1 / 3).length / list.length;
  for (const m of [QUIET, ...["timers", "plans", "notices"].map(t => ({ t, rows: [] }))]) q.message(m);
  q.run(9);
  const day = q.shares(600, 55);
  q.wasm.dark(1), q.shares(30, 77);
  const night = q.shares(600, 77);
  const p = v => (v * 100).toFixed(1) + " %", found = [big(day), big(night), most(day), most(night)];
  check(`in ten quiet minutes hardly any picture paints a third of the glass (${p(found[0])} of them awake, ${p(found[1])} asleep), and none the half of it (${p(found[2])} and ${p(found[3])} at the most)`, found[0] < .06 && found[1] < .01 && found[2] < .5 && found[3] < .5, found);
}

// ---------------------------------------------------------------- what moves by a pixel at the most may wait for its turn
// A shape that waits stays where it was, as a whole. An eye once was cut in two for half a second, because the cheek below it was painted earlier. So all of the glass is
// painted once more after every picture, and no point may change. The other Boop is told to wait for nothing: what waits is there soon if the two mostly look the same
{
  const q = await boop(), hasty = await boop(), look = b => new Uint32Array(b.pixels().slice().buffer), same = (a, b) => a.every((v, i) => v === b[i]);
  let pictures = 0, equal = 0, waited = 0, longest = 0, cut = [];
  const go = (what, seconds, step, before = () => {}) => {
    const others = pictures - equal;
    for (let i = 0; i < seconds * 1000 / step; i++) {
      for (const x of [q, hasty]) before(x, i), x.shares(step / 1000, step);
      const was = look(q), alike = same(was, look(hasty));
      q.wasm.again(), pictures++, equal += alike, waited = alike ? 0 : waited + 1, longest = Math.max(longest, waited);
      if (!same(was, look(q))) cut.push([what, i]);
    }
    return pictures - equal - others;
  };
  hasty.wasm.patience(0);
  for (const x of [q, hasty]) for (const m of [QUIET, ...["timers", "plans", "notices"].map(t => ({ t, rows: [] }))]) x.message(m);
  go("awake", 30, 55);
  go("listens", 4, 57, (x, i) => i || x.message({ t: "mode", name: "listening" }));
  go("speaks", 8, 57, (x, i) => (i || x.message({ t: "mode", name: "speaking" }), x.wasm.loud(i % 23 > 19 ? 0 : .3 + .6 * Math.abs(Math.sin(i * 1.7)))));
  go("falls asleep", 45, 77, (x, i) => i || (x.message({ t: "mode", name: "idle" }), x.wasm.dark(1)));
  check(`whatever waits, no shape is ever half old and half new (all of the glass was painted once more after each of ${pictures} pictures)`, !cut.length, cut.slice(0, 9));
  for (const x of [q, hasty]) x.wasm.dark(0), x.open("Timers");
  const alone = go("breathes with somebody", 10, 40);
  check("a big circle that moves by a pixel does not wait when nothing else moves", !alone, alone);
  check(`and it is painted soon: in ${(equal / pictures * 100).toFixed(0)} % of the pictures nothing waits, and never longer than ${longest} pictures`, equal / pictures > .5 && longest < 25, [equal / pictures, longest]);
}

// ---------------------------------------------------------------- every text has room: none touches another one, and what matters is never cut off
{
  const r = await boop(), dark = await boop(), at = h => NOW + h * 3600, L = "Dinner with the whole family and half of the neighborhood", found = [], sky = SAMPLE.find(m => m.t === "sky");
  const look = (name, cut = true) => { const n = [r.wasm.crowd(0), cut ? r.wasm.crowd(1) : 0]; if (n[0] || n[1]) found.push([name, ...n]); };
  const all = (name, cut) => { for (const p of PAGES) r.open(p), look(name + p, cut); };
  const result = name => { check(name, !found.length, found.splice(0)); };
  dark.night();
  for (const [x, name] of [[r, "by day "], [dark, "by night "]]) {
    const see = (what, n = [0, 1, 2].map(x.wasm.crowd)) => { if (n.some(Boolean)) found.push([name + what, ...n]); };
    see("Face"), x.open("Music"), see("Music, off"), x.message({ t: "timers", rows: [] }), x.open("Timers"), see("Timers, none"), x.buttons(), see("Timers, the buttons");
    x.message(TIMERS), x.message(song(0)), x.message(cover(0));
    x.open("Music"), x.message(song(0, 0)), x.run(1), see("a song waits"), x.tap(286, 206), x.run(.2), see("how loud"), x.message(calm("Purring cat")), x.run(1), see("a calm sound");
    for (const name of ["Up", "Don't Stop Me Now, Please", "Everything We Never Said on the Way Home (Acoustic)"]) x.message({ ...song(1), name }), x.run(.3), see(name);
    x.message({ ...QUIET, hint: "The Mac has to allow it: System Settings, Privacy, Automation." }), x.run(.3), see("not allowed");
    x.message(QUIET), x.run(.2), x.tap(60, 150), x.run(.2), see("it looks for a wish"), x.message({ t: "note", text: "Nothing plays. Is Spotify logged in? Or does the Mac ask something?" }), x.run(.2), see("why nothing plays");
    x.message(song(0));
    for (const p of PAGES) x.open(p), see(p, p === "Weekend" ? [x.wasm.crowd(0), 0, x.wasm.crowd(2)] : undefined);            // in that list a long title may end with dots: the details have all of it
    for (const r of PICKS.rows) x.message({ ...PICKS, rows: [r] }), x.open("Face"), x.open("Weekend"), x.row(0), see("details of " + r.title), x.shut();
    x.message(PICKS), x.open("Food"), x.tap(160, 200), x.run(.6), see("details of the restaurant"), x.shut();
    x.message({ t: "ring", id: "r", what: "Pasta", kind: "timer" }), x.run(.3), see("ringing"), x.message({ t: "ring", id: "" }), x.run(.2);
    x.open("Face"), x.message({ t: "timers", rows: [] }), x.message({ t: "mail", id: "a", to: "Sam", from: "Robin", text: "See you at eight!" }), x.run(.3), see("a message waits"), x.tap(160, 215), x.run(.3), see("the message"), x.tap(250, 216), x.message({ t: "mail", id: "" }), x.run(.3);
    x.message(TROUBLE), x.run(.4), see("a warning"), x.tap(160, 214), x.run(.3);
    for (const p of ["Weather", "Trains"]) x.open(p), see(p + " with a warning");
    x.drag(160, 5, 160, 90), see("the panel"), x.tap(230, 218), x.message({ t: "notices", rows: [] }), x.message(TIMERS), x.run(.3);
  }
  check("the night colors are really dark", r.bright() && !dark.bright(), [r.pixels()[0], dark.pixels()[0]]);
  result("a normal day, bright and dark: no text touches another one, none is cut off, none is too pale to read");
  for (const now of [-20, -9, 0, 45, 100, 110]) r.message({ ...sky, now, high: now + 3, low: now - 9 }), r.open("Weather"), look(now), r.open("Face"), look(now);
  result("temperatures from -20 to 110 are complete");
  const list = JSON.parse(readFileSync(new URL("../../../content/spots.json", import.meta.url), "utf8")), out = SAMPLE.find(m => m.t === "out");
  const until = (hours, d) => {                                                 // the same words as in spots.py
    const rule = hours.split("; ").map(h => h.match(/^(\w\w)(?:-(\w\w))? .*-(\d\d):(\d\d)$/)).find(m => m && "FrSaSu".indexOf(m[1]) <= d * 2 && d * 2 <= "FrSaSu".indexOf(m[2] ?? m[1]));
    return !rule ? "" : `${["Fri", "Sat", "Sun"][d]} until ` + (+rule[3] || +rule[4] ? `${(+rule[3] + 11) % 12 + 1}${+rule[4] ? ":" + rule[4] : ""}\u00a0${rule[3] < 12 ? "AM" : "PM"}` : "midnight");
  };
  for (const p of list) {
    const when = [0, 1, 2].map(d => until(p.hours, d)).sort((a, b) => b.length - a.length)[0];
    r.message({ ...out, spot: { ...p, when: when + (/cash only/i.test(p.tip) ? ", cash only" : ""), way: `${p.station}, ${p.walk}\u00a0min`, link: "https://example.com/" + p.name.length } });
    r.open("Face"), r.open("Food"), look(p.name), r.tap(160, 200), r.run(.6), look(p.name + ", details"), r.shut();
  }
  r.message(out), r.open("Face"), result(`all ${list.length} real restaurants fit on their screen and into the details`);
  for (const title of ["Winter Storm Warning", "Blizzard Warning", "Severe Thunderstorm Warning", "Hurricane Force Wind Warning", "Extreme Cold Warning", "Coastal Flood Advisory", "Special Weather Statement", "Hazardous Weather Outlook", "Tornado Watch"])
    r.message({ t: "notices", rows: [] }), r.message({ t: "notices", rows: [{ kind: "weather", title, text: "Tomorrow 11:30 PM until Wednesday noon", bad: 1 }] }), r.run(.4), r.wasm.busy() ? look(title) : found.push([title, "no pop-up"]), r.tap(160, 214), r.run(.3);
  result("the names of real weather warnings are complete");
  r.message({ t: "notices", rows: [] });
  for (const what of ["Pasta", "Take the pizza out of the oven", "Call the dentist about Tuesday morning at 9", "Take the lasagna out of the oven, turn it off and put on the garlic bread", "Wäsche aufhängen, bevor Besuch da ist"]) r.message({ t: "ring", id: "r", what, kind: "reminder" }), r.run(.3), look(what), r.message({ t: "ring", id: "" }), r.run(.2);
  result("a reminder shows all of its words");
  for (const n of [1, 2, 3, 4]) {
    r.message({ t: "timers", rows: [] }), r.open("Face"), r.message({ t: "mail", id: "m" + n, to: "Sam", from: "Robin", text: ("Dinner is in the oven, I'm back at eight, call me! ").repeat(n) }), r.run(.4), r.tap(160, 215), r.run(.4);
    r.wasm.busy() ? look("message " + n) : found.push(["message " + n, "did not open"]), r.message({ t: "mail", id: "" }), r.run(.2);
  }
  r.message({ t: "mail", id: "m9", to: "Sam", from: "Robin", text: "The key is under the third flower pot. ".repeat(10) + "END" }), r.run(.4), r.tap(160, 215), r.run(.4), look("a very long message");
  const top = r.pixels().slice(); r.drag(160, 180, 160, 40), r.run(.5);
  if (!r.wasm.busy() || top.every((v, i) => v === r.pixels()[i])) found.push(["a very long message", "does not move"]);
  r.tap(250, 216), r.run(.3), r.message({ t: "mail", id: "" }), r.run(.2);
  result("a message from a person is never cut off");
  for (const m of [
    { ...sky, now: -12, more: "feels like -29°, windy", high: 101, low: -14, text: "thunderstorm with hail", say: "On and off freezing rain tomorrow from 11 AM into the night", brief: "Freezing rain from 11 AM", code: 95 },
    { t: "trains", rows: [["39", "Back Bay Station via Copley", 23.4, 58], ["SL1", "Logan Airport Terminals", 45, 98], ["E", "Medford/Tufts", 55, 99]].map(([tag, to, a, b]) => ({ tag, ink: 0xffc72c, to, stop: "Massachusetts Avenue", walk: 12, at: [NOW + a * 60, NOW + b * 60] })) },
    { t: "plans", rows: [.6, 1.2, 2.2, 3.1, 28, 50].map((h, i) => ({ at: at(h), what: i + " " + L, kind: "erabce"[i], all: i === 4 ? 1 : 0 })) },
    { t: "timers", rows: [[1.4, "Grandma's famous apple pie"], [2, L], [11.5, L], [.6, L]].map(([h, what], i) => ({ id: "t" + i, what, at: at(h), made: NOW - 60, kind: "timer" })) },
    { ...song(0), name: L + " and an orchestra", by: L, picks: [L, L, L, L, L, L].map((l, i) => ({ say: "x", name: l.slice(0, 20), calm: i % 2 })) },
    { t: "out", title: "Something free next weekend in Jamaica Plain",
      spot: { name: "The Original Grandmother's Dumpling and Noodle House", area: "Jamaica Plain", food: "Northern Chinese dumplings", dish: "dumplings", price: "$$$", order: L + " and a scallion pancake", when: "Sat until 11:30 PM", way: "Massachusetts Avenue, 12 min", link: "https://example.com/" + "x".repeat(80) },
      rows: [["$1,250.00 and up", "all ages"], ["free with ticket", "age?"], ["$5", "18+"], ["", "21+"]].map(([price, ages], i) => ({ kind: "party", title: L + " and an orchestra", at: at(30 + i), place: "The Concert Hall of the Conservatory", address: "1234 Massachusetts Avenue, Cambridge", way: "Massachusetts Avenue, 12 min", link: "https://example.com/" + "y".repeat(84), price, ages })) },
  ]) r.message(m);
  r.run(.3), all("long ", false);
  for (const [page, y] of [["Weekend", 68], ["Weekend", 127], ["Weekend", 186], ["Food", 200]]) r.open(page), r.tap(160, y), r.run(.8), look("long details, " + page + " " + y, false), r.shut();
  result("overlong texts do not touch their neighbors either");
}

// ---------------------------------------------------------------- too much, too little, nonsense
const long = "Lorem ipsum dolor sit amet, “consétetur” Привет ".repeat(12), many = n => Array.from({ length: n });
const FULL = [
  { t: "sky", now: -108, high: 1000, low: -1000, rain: 900, code: 99, night: 1, text: long, place: long, more: long, say: long, take: long, rows: many(40).map((_, i) => ({ at: NOW + i * 3600, temp: -100, rain: 1000, code: i * 7, night: i % 2 })) },
  { t: "trains", none: long, rows: many(30).map((_, i) => ({ tag: long, ink: i * 700001, to: long, stop: long, walk: 999, at: many(20).map((_, j) => NOW + j * 100000) })) },
  { t: "plans", rows: many(30).map((_, i) => ({ at: NOW + i * 5000, what: long, kind: "eracb"[i % 5], all: i % 3 === 0 })) },
  { t: "timers", rows: many(20).map((_, i) => ({ id: long, what: long, at: NOW + 1 + i * 90000, made: NOW + 99999999, kind: i % 2 ? "alarm" : "timer" })) },
  { t: "out", title: long, spot: { name: long, area: long, food: long, dish: long, price: long, order: long, when: long, way: long, link: long },
    rows: many(40).map((_, i) => ({ kind: i % 3 ? long : "fireworks", title: long, at: NOW + i * 900000, place: long, address: long, price: long, ages: long, way: long, link: long, map: 7, going: i })) },
  { t: "music", kind: "song", name: long, by: long, cover: long, hint: long, playing: 9, began: 1e12, at: -1e9, length: 1e12, volume: 99999, picks: many(40).map((_, i) => ({ say: long, name: long, calm: i })) },
  { t: "cover", id: long, px: "A".repeat(99999) }, { t: "cover", id: "x", px: long }, { t: "note", text: long }, { t: "notices", rows: many(9).map((_, i) => ({ kind: i % 2 ? "trains" : "weather", title: long, text: long, bad: 1 })) },
  { t: "mail", id: long, to: long, from: long, text: long }, { t: "heard", text: long }, { t: "says", text: long }, { t: "ring", id: long, what: long, kind: "alarm" },
];
for (const night of [false, true]) {
  const x = await boop(false, 1 + night);
  if (night) x.night();
  for (const p of PAGES) x.open(p);
  for (const m of FULL) x.message(m), x.run(.2);
  x.message({ t: "ring", id: "" }), x.run(.1), x.tap(160, 214);
  for (const p of PAGES) x.open(p), x.drag(160, 200, 160, 60), x.run(.1), x.tap(160, 190), x.run(.5);
  check("empty and overflowing data on every screen, " + (night ? "by night" : "by day"), x.wasm.page() === PAGES.length - 1 && x.bright() !== night, [x.page(), x.pixels()[0]]);
}
b = await boop();
let seed = 5;
const dice = n => (seed = (seed * 1103515245 + 12345) % 2147483648, Math.floor(seed / 65536) % n);
const NAMES = [...SAMPLE, ...FULL, TROUBLE, TIMERS].map(m => m.t).concat(["show", "mode", "feel", "wear", "set", "bye", "zzz"]);
let refused = 0;
for (let i = 0; i < 2500; i++) {
  const m = { t: NAMES[dice(NAMES.length)] };
  for (const f of ["rows", "id", "name", "text", "at", "page", "light", "title", "now", "code", "volume", "what", "kind", "to", "playing", "length", "cover", "px", "picks"]) if (dice(3) === 0) m[f] = [null, -1, 1e12, "", "x", [], {}, [1, "a", null, {}], true, PAGES[dice(PAGES.length)], dice(300)][dice(11)];
  if (!b.message(m)) refused++;
  if (dice(4) === 0) b.wasm.touch(dice(340) - 10, dice(260) - 10, dice(2));
  if (dice(40) === 0) [() => b.wasm.pet(dice(2)), b.wasm.shake, b.wasm.lift, () => b.wasm.dark(dice(2)), () => b.wasm.loud(dice(30) / 10 - 1)][dice(5)]();
  if (dice(2)) b.run(.03);
}
b.message({ t: "ring", id: "" }), b.wasm.touch(1, 1, 0), b.wasm.pet(0), b.run(1);
check("2500 nonsense messages and wild fingers: still alive", PAGES.includes(b.page()) && refused > 20, refused);

// ---------------------------------------------------------------- messages as the brain sends them
if (process.argv[2]) {
  const real = JSON.parse(readFileSync(process.argv[2], "utf8")), x = await boop(false);
  const lost = real.filter(m => !x.message(m)).map(m => m.t);
  for (const p of PAGES) x.open(p);
  check(`the screen understands all ${real.length} messages of the brain`, real.length > 8 && !lost.length, lost);
}
