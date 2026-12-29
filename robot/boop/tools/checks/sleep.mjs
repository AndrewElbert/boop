// sleep.mjs - lights off, dreams, waking up. A part of ../check.mjs, and it also runs alone
import { boop, check, DREAMS, NOW } from "./tool.mjs";

// ---------------------------------------------------------------- night
let b = await boop();
b.open("Trains"), b.wasm.dark(1), b.run(6.6);
check("lights off: back to the face soon, still bright", b.page() === "Face" && b.bright(), [b.page(), b.pixels()[0]]);
b.run(30);
check("in the dark it falls asleep and dims the screen", b.feels() === "asleep" && b.log.light.at(-1) === 4, [b.feels(), b.log.light.at(-1)]);
check("the bright screen turns dark while it sleeps", !b.bright(), b.pixels()[0]);
b.tap(18, 120), b.run(.2); check("the first tap only wakes it", b.feels() === "surprised" && b.log.heard.length === 0, [b.feels(), b.log.heard]);
b.run(3), b.open("Trains"); check("a look at the trains at 3 AM stays dark", !b.bright() && b.page() === "Trains", [b.pixels()[0], b.page()]);
b.wasm.dark(0), b.run(.2); check("in the morning it is bright again", b.bright(), b.pixels()[0]);

// ---------------------------------------------------------------- asleep: a blanket, a bubble, dreams
{
  const s = await boop(), dreamed = () => s.log.sent.filter(m => m.do === "dreamed").map(m => m.what), spot = (x, y) => [...s.pixels().slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)].join(" ");
  s.message({ t: "timers", rows: [{ id: "w", what: "alarm", at: NOW + 14.25 * 3600, made: NOW, kind: "alarm" }] }), s.wasm.dark(1), s.run(13);
  check("in the dark it falls asleep", s.feels() === "asleep" && !dreamed().length, [s.feels(), dreamed()]);
  const empty = spot(304, 60);                                                  // here the cloud will be, and never the face
  let words = 0, sent = 0;
  for (let i = 0; i < 9; i++) sent += s.run(3) / 9, words += s.wasm.crowd(0) + s.wasm.crowd(1);
  check(`dreaming sends little to the screen (${(sent * 100).toFixed(1)} % a picture), and the clock and the alarm have room`, dreamed().length && sent < .16 && !words, [sent, words]);
  s.skip(210); check("in the first four minutes it has every dream once", dreamed().length === 5 && DREAMS.every(d => dreamed().includes(d)), dreamed());
  check("the list of shapes is never full", s.wasm.work(2) < 97, s.wasm.work(2));
  s.skip(300); check("deep in the night there is a dream now and then: one in five minutes", dreamed().length === 6, dreamed());
  check("no dream comes twice in a row", dreamed().every((d, i, all) => d !== all[i - 1]), dreamed());
  s.wasm.dream(3), s.run(6); const cloudy = spot(304, 60);
  s.tap(160, 100), s.run(1.5); check("a touch wakes it up, and the dream is gone", cloudy !== empty && spot(304, 60) === empty && s.feels() !== "asleep", [empty, cloudy, spot(304, 60), s.feels()]);
  s.wasm.dream(1), s.run(4), s.message({ t: "ring", id: "w", what: "", kind: "alarm" }), s.run(.5); check("an alarm rings into a dream", s.wasm.busy() === 1 && s.feels() !== "asleep", [s.wasm.busy(), s.feels()]);
  s.message({ t: "ring", id: "" }), s.wasm.dark(0), s.run(3); check("good morning: bright, and no blanket", s.bright() && spot(20, 236) === spot(20, 100), [spot(20, 236), spot(20, 100)]);
}

// ---------------------------------------------------------------- deep in the night: only the breath, a Z and the bubble
{
  const s = await boop(); s.message({ t: "plans", rows: [] }), s.wasm.dark(1), s.run(14), s.skip(420), s.wasm.work(3);
  const before = s.log.sent.length, sent = s.skip(40), strips = s.wasm.work(3) / 400;
  check(`in deep sleep there is little to paint (${(sent * 100).toFixed(1)} % of the glass in ${strips.toFixed(1)} strips a picture)`, sent < .18 && strips < 7.5 && s.log.sent.length === before && s.feels() === "asleep", [sent, strips, s.log.sent.slice(before)]);
}

// ---------------------------------------------------------------- going to sleep and waking up
{
  const hang = [];
  for (const later of [0, .3, .6]) {                                            // somebody switches the light on: the clock and the blanket leave together, whatever moment of the second it is
    const t = await boop(), row = () => t.pixels().slice(320 * 212 * 4, 320 * 238 * 4), ink = p => { let n = 0; for (let i = 0; i < p.length; i += 4) n += Math.abs(p[i] - p[0]) + Math.abs(p[i + 1] - p[1]) > 60; return n; };
    t.message({ t: "plans", rows: [] }), t.wasm.dark(1), t.run(12 + later);
    const lies = ink(row()); t.wasm.dark(0), t.run(.5);
    if (lies < 200 || ink(row())) hang.push([later, lies, ink(row())]);
  }
  check("the big clock lies on the blanket, and goes with it", !hang.length, hang);
  const t = await boop(); t.log.light.length = 0, t.wasm.dark(1), t.run(12);
  const lamp = [80, ...t.log.light], steps = lamp.slice(1).map((v, i) => lamp[i] - v);
  check("lights off: the lamp goes down slowly while it yawns, and is low when it sleeps", Math.max(...steps) <= 4 && lamp.at(-1) === 4 && t.feels() === "asleep", [Math.max(...steps), lamp.at(-1), t.feels()]);
  t.log.light.length = 0, t.wasm.touch(160, 100, 1), t.run(.03); check("a touch brings the light back at once, half as strong as by day", t.log.light[0] === 40, t.log.light);
}
