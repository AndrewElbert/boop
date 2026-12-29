// poster.mjs - the pictures for the documents: faces and screens, with made-up data only.   node tools/poster.mjs <folder>   (tools/poster.py puts them together)
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { DREAMS, FEELINGS, load, PAGES } from "../web/boop.js";
import { cover, NOW, SAMPLE, song, TIMERS, TROUBLE } from "./sample.mjs";

const folder = process.argv[2], bytes = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../web/boop.wasm"));

async function boop(night = false) {
  const b = await load(bytes);
  let ms = 1000;
  const run = seconds => { for (let i = 0; i < seconds * 30; i++) ms += 33.4, b.wasm.frame(ms, NOW + (ms - 1000) / 1000); };
  b.message({ t: "hello", zone: -18000 }), run(1.5);
  if (night) b.wasm.dark(1), run(14);
  const tap = (x, y) => { b.wasm.touch(x, y, 1), run(0.07), b.wasm.touch(x, y, 0), run(0.07); };
  const pull = () => { for (let i = 0; i <= 6; i++) b.wasm.touch(160, 5 + 14 * i, 1), run(0.034); b.wasm.touch(160, 89, 0), run(0.034); };
  return { ...b, run, tap, pull, feel: (name, wait) => { b.wasm.act(FEELINGS.indexOf(name), 9), run(wait); }, tell: m => { if (!b.message(m)) throw new Error("not understood: " + m.t); } };
}

function album(name) {
  const names = [];
  mkdirSync(join(folder, name), { recursive: true });
  return { add(label, b) { writeFileSync(join(folder, name, String(names.length).padStart(2, "0") + ".rgba"), b.pixels()), names.push(label); }, close() { writeFileSync(join(folder, name, "names.json"), JSON.stringify(names)); } };
}

const faces = album("faces");
for (const [feeling, label, wait] of [["happy", "happy", 1], ["laughing", "laughing", 0.6], ["loving", "in love", 1.5], ["winking", "winking", 0.8], ["surprised", "surprised", 0.95], ["thinking", "thinking", 1.1], ["cool", "cool", 1.2], ["crying", "crying", 1.3], ["bliss", "stroked on the head", 1], ["booped", "a boop on the nose", 0.3]]) {
  const b = await boop();
  b.feel(feeling, wait), faces.add(label, b);
}
const party = await boop(), bed = await boop(true);
party.tell({ t: "wear", hat: "party" }), party.feel("happy", 1.4), faces.add("a birthday", party);
bed.run(3), faces.add("asleep, in night colors", bed);
faces.close();

const dreams = album("dreams");
for (const [name, label, wait] of [["train", "one sheep is late for the train", 7.5], ["sheep", "the third sheep falls asleep", 13.5], ["duck", "a duck goes surfing", 4], ["pizza", "a pizza with wings", 5.4], ["space", "a sheep in a flying saucer", 9.4]]) {
  const b = await boop(true);
  b.tell({ t: "timers", rows: [{ id: "a", what: "alarm", at: NOW + 14.25 * 3600, made: NOW, kind: "alarm" }] });
  b.wasm.dream(DREAMS.indexOf(name)), b.run(wait), dreams.add(label, b);
  if (name === "space") b.run(15.2 - wait + 0.75), dreams.add("pop! Who was that?", b);
}
dreams.close();

const screens = album("screens"), b = await boop();
for (const m of SAMPLE) b.tell(m);
b.run(0.3), screens.add("the face, with what comes next", b);
const about = { Words: "words for today", Trains: "your trains", Weather: "the weather", Today: "your day", Timers: "a timer", Weekend: "ideas for the weekend", Food: "the restaurant of the week", Music: "music" };
b.tell(TIMERS);
for (const p of PAGES.slice(1)) {
  if (p === "Music") b.tell(cover(1)), b.tell(song(1));
  b.tell({ t: "show", page: p }), b.run(p === "Food" ? 4.2 : 1), screens.add(about[p], b);
  if (p === "Music") b.tell({ t: "music", name: "" }), b.run(1);
}
b.tell({ t: "timers", rows: [], calm: "Be here now." }), b.tell({ t: "show", page: "Timers" }), b.run(3.4), screens.add("no timer: a calm place", b);
b.tell({ t: "show", page: "Face" }), b.run(1);
b.tell({ t: "ring", id: "t1", what: "Pasta", kind: "timer" }), b.run(0.9), screens.add("a timer rings", b), b.tell({ t: "ring", id: "" }), b.run(1);
b.tell(TROUBLE), b.run(0.9), screens.add("a storm is coming", b), b.tell({ t: "notices", rows: [] }), b.run(1);
b.tell({ t: "show", page: "Face" }), b.tell({ t: "mail", id: "1", to: "Sam", from: "Robin", text: "Dinner is in the oven, I'm back at eight. Save me some popcorn!" }), b.run(0.8);
b.tap(160, 215), b.run(1.2), screens.add("somebody left a message", b), b.tell({ t: "mail", id: "" }), b.run(3);
b.tell({ t: "mode", name: "listening" }), b.run(0.8), screens.add("I'm listening", b), b.tell({ t: "mode", name: "idle" }), b.run(5);
b.pull(), b.run(0.5), screens.add("pull down: all screens", b);
screens.close();

const weekend = album("weekend"), w = await boop();
for (const m of SAMPLE) w.tell(m);
const ideas = SAMPLE.find(m => m.t === "out"), list = (...kinds) => (w.tell({ ...ideas, rows: ideas.rows.filter(r => kinds.includes(r.kind)) }), w.tell({ t: "show", page: "Face" }), w.tell({ t: "show", page: "Weekend" }), w.run(1));
w.tell({ t: "show", page: "Weekend" }), w.run(1), weekend.add("a list of ideas", w);
w.tap(160, 130), w.run(0.9), weekend.add("tap one: all about it", w), w.tap(90, 212), w.run(0.8), w.tap(290, 26), w.run(0.8), weekend.add("I'm in? It gets a check", w);
list("comedy", "music", "sports"), weekend.add("every kind has its own picture", w), w.tell(ideas);
w.tell({ t: "show", page: "Food" }), w.run(4.1), weekend.add("the restaurant of the week", w), w.tap(160, 200), w.run(0.9), weekend.add("what to order, and the way", w), w.tap(290, 26), w.run(0.6);
w.tell({ t: "show", page: "Face" }), w.run(0.5);
weekend.close();

const morning = album("morning");
w.wasm.sunrise();
for (const [wait, label] of [[2.4, "a star for every goal you lived"], [1.9, "Boop rises as the sun"], [1, "good morning!"], [6, "the words for today"], [9, "and a goal that fits them"]]) w.run(wait), morning.add(label, w);
w.tap(100, 212), w.run(4.4), morning.add("I did it: a new star", w);
morning.close();
