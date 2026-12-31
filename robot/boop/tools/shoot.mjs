// shoot.mjs - takes pictures of Boop's screens without a browser.   node tools/shoot.mjs <folder> [night]
// Every picture is a raw file with 320 x 240 x 4 bytes; tools/sheet.py puts them together. tape.txt is everything that happened to the program,
// call by call: firmware/simulator plays the same tape on the simulated chip of the robot.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { FEELINGS, load, PAGES } from "../web/boop.js";
import { calm, cover, DRAWING, NOW, QUIET, SAMPLE, song, TIMERS, TROUBLE, WORDS } from "./sample.mjs";

const here = dirname(fileURLToPath(import.meta.url)), folder = process.argv[2], night = process.argv[3] === "night";
mkdirSync(folder, { recursive: true });
const bytes = readFileSync(join(here, "../web/boop.wasm")), names = [], tape = [];
const note = line => { const [last, n] = tape.at(-1) ?? []; if (line === last && line.startsWith("frame")) tape.at(-1)[1] = n + 1; else tape.push([line, 1]); };     // the same picture step again and again is one line

async function fresh() {
  const sent = [], real = await load(bytes, { send: m => sent.push(m) });
  const b = { ...real, message: m => (note("message " + JSON.stringify(m)), real.message(m)), wasm: new Proxy({}, { get: (_, name) => (...a) => (["pixels", "kilobytes"].includes(name) || note([name, ...a].join(" ")), real.wasm[name](...a)) }) };
  let ms = 1000;
  note("start 7 " + NOW);
  const run = seconds => { for (let i = 0; i < seconds * 30; i++) ms += 33.4, note("frame 33.4"), real.wasm.frame(ms, NOW + (ms - 1000) / 1000); };
  const shot = name => { writeFileSync(join(folder, String(names.length).padStart(2, "0") + ".rgba"), b.pixels()); names.push(name), note("picture " + name); };
  const drag = (x0, y0, x1, y1, seconds = 0.2) => { const n = Math.max(2, seconds * 30); for (let i = 0; i <= n; i++) b.wasm.touch(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, 1), run(0.034); b.wasm.touch(x1, y1, 0), run(0.034); };
  const tap = (x, y) => { b.wasm.touch(x, y, 1), run(0.07), b.wasm.touch(x, y, 0), run(0.07); };
  run(1.2);
  if (night) b.wasm.dark(1), run(14), tap(18, 120), run(3);                      // it slept in the dark and somebody woke it
  return { ...b, sent, run, shot, drag, tap, page: p => { b.message({ t: "show", page: p }), run(0.6); } };
}

const b = await fresh();
b.shot("face, nothing known");
b.message({ t: "state", text: "Looking for the Wi-Fi" }), b.run(0.6), b.shot("it starts"), b.message({ t: "state", text: "" }), b.run(0.6);
for (const m of SAMPLE) if (!b.message(m)) console.log("not understood:", m.t);
b.run(0.3), b.shot("face, plan soon");
for (const p of PAGES.slice(1)) b.page(p), b.shot(p);
b.page("Weekend"), b.tap(160, 130), b.run(0.8), b.shot("an idea, its details"), b.tap(90, 212), b.run(0.6), b.shot("I'm in"), b.tap(290, 26), b.run(0.8), b.shot("it has a check now");
b.drag(160, 200, 160, 70, 0.3), b.run(0.06), b.shot("the list moves"), b.run(1.2), b.shot("further down");
const out = SAMPLE.find(m => m.t === "out"), kinds = ["party", "music", "comedy", "market", "drinks", "quiz", "movie", "theater", "art", "sports", "fireworks", "karaoke"];
for (let i = 0; i < 12; i += 3) b.message({ ...out, rows: kinds.slice(i, i + 3).map((kind, n) => ({ ...out.rows[n + 1], kind, title: kind })) }), b.page("Face"), b.page("Weekend"), b.shot("ideas " + (i / 3 + 1));
b.message(out), b.page("Food"), b.run(3.6), b.shot("the restaurant"), b.tap(160, 200), b.run(0.8), b.shot("the restaurant, details"), b.tap(290, 26), b.run(0.6);
b.page("Timers"), b.run(3.4), b.shot("nothing waits: breathe in"), b.run(6), b.shot("and out"), b.tap(290, 26), b.run(0.4), b.shot("a new timer");
b.message({ t: "plans", rows: [] }), b.page("Today"), b.shot("nothing planned"), b.message(SAMPLE.find(m => m.t === "plans"));
b.message({ t: "timers", rows: [] }), b.page("Face"), b.wasm.sunrise(), b.run(2.4), b.shot("a new morning"), b.run(1.9), b.shot("Boop is the sun"), b.run(1), b.shot("good morning"), b.run(6), b.shot("the words for today"), b.run(9), b.shot("and the goal");
b.tap(100, 212), b.run(1), b.shot("I did it"), b.run(4), b.shot("a new star"), b.tap(160, 80), b.run(2.5), b.shot("well lived"), b.message(WORDS);
if (night) b.page("Face"), b.wasm.dark(1), b.run(14), b.tap(18, 120), b.run(3);                             // the sun was only a guest
b.message(TIMERS), b.page("Timers"), b.shot("Timers running");
b.message(cover(0)), b.message(song(0)), b.page("Music"), b.run(1), b.shot("a song");
b.message(cover(1)), b.message(song(1, 0, 131)), b.run(1), b.shot("paused");
b.message(cover(2)), b.message(song(2)), b.run(1), b.tap(286, 206), b.run(.2), b.shot("louder"), b.run(2);
b.message({ ...song(0), name: "A Name That Goes On and On and Then Some More (Live)", by: "Somebody with a Long Name and the Whole Orchestra", cover: "" }), b.run(1), b.shot("no picture, long name");
b.message(calm("Rain")), b.run(1), b.shot("a calm sound");
b.message({ ...QUIET, hint: "Songs come from the Spotify app. Install it on the Mac and log in." }), b.run(1), b.shot("no Spotify yet");
b.message(cover(0)), b.message(song(0)), b.run(1);
b.page("Face"), b.run(0.6), b.shot("face, music and timer");
b.drag(160, 5, 160, 90), b.run(0.4), b.shot("panel");
b.tap(230, 218), b.run(0.5), b.shot("back");
b.message(QUIET), b.message({ t: "timers", rows: [] });
b.message(TROUBLE), b.run(0.9), b.shot("pop-up: storm");
b.tap(160, 214), b.run(0.7), b.shot("face, storm chip");
b.page("Weather"), b.shot("Weather, warning");
b.page("Trains"), b.run(0.2), b.shot("Trains, trouble");
b.message({ t: "ring", id: "t1", what: "Pasta", kind: "timer" }), b.run(0.9), b.shot("ringing");
b.message({ t: "ring", id: "" }), b.message({ t: "notices", rows: [] });
b.page("Face"), b.message({ t: "mail", id: "2026", to: "Sam", from: "Robin", text: "Dinner is in the oven, I'm back at eight. Save me some popcorn!" }), b.run(0.6), b.shot("chip: a message");
b.tap(160, 215), b.run(1.2), b.shot("the message");
b.tap(80, 216), b.run(0.6), b.shot("heart back");
b.message({ t: "mail", id: "" }), b.run(2);
b.message({ t: "mode", name: "listening" }), b.run(0.8), b.shot("listening");
b.message({ t: "heard", text: "When is the next train to Alewife?" }), b.message({ t: "mode", name: "thinking" }), b.run(0.7), b.shot("thinking");
b.message({ t: "show", page: "Trains" }), b.message({ t: "mode", name: "speaking" }), b.message({ t: "feel", name: "happy" }), b.message({ t: "says", text: "The next Red Line train to Alewife leaves Harvard in three minutes, and then there is one in eleven minutes." }), b.run(0.8), b.shot("answer with its screen");
b.message({ t: "show", page: "Face" }), b.run(0.7), b.shot("speaking");
b.run(4), b.shot("speaking, further on");
b.message({ t: "mode", name: "idle" }), b.run(5);
b.message({ t: "self", battery: 84, plug: 1, wifi: 3, version: "Boop 1" }), b.drag(160, 5, 160, 90), b.run(0.4), b.shot("panel on the robot");
b.tap(277, 218), b.run(1), b.shot("how I am"), b.tap(250, 216), b.run(1);
b.message({ t: "self", battery: 12, plug: 0, wifi: 1, version: "Boop 1" }), b.run(0.6), b.shot("low battery"), b.tap(160, 215), b.run(1), b.shot("how I am, low battery"), b.tap(250, 216), b.run(1);
b.message({ t: "self", battery: 84, plug: 1, wifi: 3, version: "Boop 1" });
b.message({ t: "dance", name: "renegade", at: 8.8 }), b.run(0.15), b.shot("the Renegade"), b.message({ t: "dance", name: "", at: 0 }), b.run(1);
b.message({ t: "dance", name: "corvette", at: -30 });
b.message({ t: "dance", name: "corvette", at: 11.6 }), b.run(0.15), b.shot("Corvette Corvette"), b.message({ t: "dance", name: "", at: 0 }), b.run(1);
b.message({ t: "dance", name: "crank", at: -30 });
b.message({ t: "dance", name: "crank", at: 6.4 }), b.run(0.15), b.shot("Crank That"), b.message({ t: "dance", name: "", at: 0 }), b.run(4);
b.message({ t: "body", yaw: 0, pitch: 8, looks: 1, covered: 0 }), b.message({ t: "drawing", lines: DRAWING }), b.run(5.2), b.shot("he draws somebody"), b.run(7), b.shot("the drawing"), b.page("Face"), b.message({ t: "sees", n: 1, next: 500, want: [0, 0, 0], yaw: 0, pitch: 8 });
b.message({ t: "sign", name: "heart" }), b.run(0.8), b.shot("a heart with two hands"), b.message({ t: "eyes", on: 0 }), b.message({ t: "body", yaw: 0, pitch: 8, looks: 0, covered: 0 }), b.run(4);
b.wasm.dark(1), b.run(16), b.shot("night");
console.log(names.length + " pictures, " + b.sent.length + " commands sent: " + JSON.stringify(b.sent), b.wasm.kilobytes() + " kB memory");
writeFileSync(join(folder, "names.json"), JSON.stringify(names));
writeFileSync(join(folder, "tape.txt"), tape.map(([line, n]) => n > 1 ? line + " x" + n : line).join("\n") + "\n");
