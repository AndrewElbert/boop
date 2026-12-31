// day.mjs - a day of Boop's in two minutes, as a tape for the simulated chip: he looks around, talks, somebody turns the pages, he dances, he draws, he sleeps. In the rhythm of the
// real robot (a picture every 53 ms, 57 in a talk, 82 asleep), because what a picture costs depends on how much has moved since the last one.
//   node tools/day.mjs <folder>        writes tape.txt. firmware/simulate.sh slow plays it. BOOP_DANCE=crank in front: with another dance than the Renegade
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { load, PAGES } from "../web/boop.js";
import { DRAWING, NOW, QUIET, SAMPLE } from "./sample.mjs";

const here = dirname(fileURLToPath(import.meta.url)), folder = process.argv[2], tape = ["day", "start 7 " + NOW], AWAKE = 53.4, TALK = 57, ASLEEP = 82;
const b = await load(readFileSync(join(here, "../web/boop.wasm"))), strips = {};
let ms = 1000, what = "start";
const run = (seconds, step = AWAKE, before) => {
  for (let i = 0; i < seconds * 1000 / step; i++) {
    before?.(i), ms += step, tape.push("frame " + step), b.wasm.frame(ms, NOW + (ms - 1000) / 1000);
    const s = strips[what] ??= [0, 0];
    s[0]++, s[1] += b.wasm.work(3);
  }
};
const say = m => (tape.push("message " + JSON.stringify(m)), b.message(m));
const call = (name, ...a) => (tape.push([name, ...a].join(" ")), b.wasm[name](...a));
const drag = (x0, y0, x1, y1, n) => { for (let i = 0; i <= n; i++) call("touch", Math.round(x0 + (x1 - x0) * i / n), Math.round(y0 + (y1 - y0) * i / n), 1), run(.03, 30); call("touch", x1, y1, 0), run(.03, 30); };
const voice = i => { const k = i % 23; call("loud", k > 19 ? 0 : +(.25 + .7 * Math.abs(Math.sin(i * 1.7)) * (k % 4 ? 1 : .3)).toFixed(2)); };        // words, and a pause for breath after each sentence

run(2);
for (const m of [...SAMPLE.filter(m => m.t !== "timers"), QUIET, { t: "timers", rows: [] }]) say(m);
run(2), what = "awake", run(40);

what = "talk", say({ t: "mode", name: "listening" }), run(3, TALK, i => call("loud", +(.1 + .5 * Math.abs(Math.sin(i))).toFixed(2)));
say({ t: "heard", text: "When is the next train to Alewife?" }), say({ t: "mode", name: "thinking" }), run(1.5, TALK);
say({ t: "mode", name: "speaking" }), say({ t: "feel", name: "happy" });
for (const text of ["The next Red Line train to Alewife leaves Harvard in three minutes, and then there is one in eleven minutes.", "Take the umbrella with you, because it rains until about eight.", "Is there anything else that you would like to know?"])
  say({ t: "says", text }), run(6, TALK, voice);
say({ t: "mode", name: "idle" }), call("loud", -1), what = "after the talk", run(8);

for (const name of PAGES.slice(1)) what = name, drag(250, 120, 110, 120, 4), run(2.5);
what = "back to the face", drag(250, 120, 110, 120, 4), run(3);
what = "dance", say({ t: "dance", name: process.env.BOOP_DANCE ?? "renegade", at: -1 }), run(12, 38), say({ t: "dance", name: "", at: 0 }), run(1);
what = "drawing", say({ t: "drawing", lines: DRAWING }), run(12, 40), say({ t: "show", page: "Face" }), run(1);
what = "panel", drag(160, 5, 160, 90, 4), run(1.5), drag(160, 200, 160, 120, 4), run(1.5);
what = "falls asleep", call("dark", 1), run(16, AWAKE), what = "asleep", run(50, ASLEEP);
mkdirSync(folder, { recursive: true }), writeFileSync(join(folder, "tape.txt"), tape.join("\n") + "\n");
for (const [name, [n, all]] of Object.entries(strips)) console.log(`${name.padEnd(18)} ${String(n).padStart(5)} pictures  ${(all / n).toFixed(2)} strips each`);
