// tool.mjs - what every part of the check uses: a pretend Boop with fingers, a clock of its own, and a list of what it says, sends and plays
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { DANCES, DREAMS, FEELINGS, HIDDEN, load, PAGES } from "../../web/boop.js";
import { calm, cover, DRAWING, NOW, QUIET, SAMPLE, song, SONGS, SPOTS, TIMERS, TROUBLE, WORDS } from "../sample.mjs";

export { calm, cover, DANCES, DRAWING, DREAMS, FEELINGS, NOW, PAGES, QUIET, SAMPLE, song, SONGS, SPOTS, TIMERS, TROUBLE, WORDS };
export const STORMS = { t: "notices", rows: ["High Wind Warning", "Coastal Flood Warning", "Flood Watch"].map(title => ({ kind: "weather", title, text: "tomorrow from 10 AM to 10 PM", bad: 1 })) };
export const PICKS = SAMPLE.find(m => m.t === "out");

const bytes = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../../web/boop.wasm"));

export function check(name, ok, note = "")
{
  if (!ok) process.exitCode = 1;
  console.log((ok ? "ok    " : "WRONG ") + name + (ok ? "" : " -> " + JSON.stringify(note)));
}

export async function boop(sample = true, seed = 7) {
  const log = { sent: [], heard: [], light: [], sound: [], kept: {}, menu: 0 };
  const b = await load(bytes, { send: m => log.sent.push(m), listen: on => log.heard.push(on), light: p => log.light.push(p), sound: n => log.sound.push(n), keep: (n, v) => log.kept[n] = v, menu: () => log.menu++ }, seed);
  let ms = 1000, start = NOW;
  const o = {
    ...b, log,
    run(seconds) { let sent = 0, n = 0; for (let i = 0; i < Math.max(1, Math.round(seconds * 30)); i++) ms += 33.4, n++, sent += b.wasm.frame(ms, start + (ms - 1000) / 1000); return sent / n / 76800; },
    skip(seconds) { let sent = 0, n = 0; for (let i = 0; i < seconds * 10; i++) ms += 100, n++, sent += b.wasm.frame(ms, start + (ms - 1000) / 1000); return sent / n / 76800; },        // the same with fewer pictures, for long times. The real one sleeps in this rhythm
    shares(seconds, step) { return Array.from({ length: Math.round(seconds * 1000 / step) }, () => (ms += step, b.wasm.frame(ms, start + (ms - 1000) / 1000) / 76800)); },         // the part of the glass that each of the pictures paints, with one every "step" ms
    later(seconds) { start += seconds, o.run(.3); },                            // only the clock moves on
    tap(x, y) { b.wasm.touch(x, y, 1), o.run(.07), b.wasm.touch(x, y, 0), o.run(.07); },
    drag(x0, y0, x1, y1, s = .2) { const n = Math.max(2, Math.round(s * 30)); for (let i = 0; i <= n; i++) b.wasm.touch(Math.round(x0 + (x1 - x0) * i / n), Math.round(y0 + (y1 - y0) * i / n), 1), o.run(.03); b.wasm.touch(x1, y1, 0), o.run(.03); },
    page: () => [...PAGES, ...HIDDEN][b.wasm.page()] ?? "no page", feels: () => FEELINGS[b.wasm.shows()],
    open(p) { b.message({ t: "show", page: p }), o.run(.4); },
    buttons() { o.open("Timers"), o.tap(290, 26), o.run(.3); },                 // the six for a new timer. While none runs, that screen is a calm place
    row(n) { b.wasm.touch(160, 68 + n * 59, 1), o.run(.07), b.wasm.touch(160, 68 + n * 59, 0), o.run(.8); },                    // a tap on the first, second, third idea that one can see
    shut() { o.tap(290, 26), o.run(.6); },                                      // the X of the details
    flick(up = true) { o.drag(160, up ? 190 : 70, 160, up ? 70 : 190, .12), o.run(.6); },
    night() { b.wasm.dark(1), o.run(14), o.tap(18, 120), o.run(3); },           // it fell asleep in the dark, and somebody woke it
    bright: () => b.pixels()[0] > 200,
  };
  if (sample) for (const m of SAMPLE) b.message(m);
  o.run(1.5);
  return o;
}
