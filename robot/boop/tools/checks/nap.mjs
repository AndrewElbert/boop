// nap.mjs - by day he takes a nap when nobody has been there for ten minutes. A part of ../check.mjs, and it also runs alone
import { boop, check, NOW, song, STORMS } from "./tool.mjs";

const nap = async (...news) => { const d = await boop(); d.message({ t: "timers", rows: [] }), news.forEach(m => d.message(m)), d.skip(603); return d; }, naps = d => d.wasm.naps() === 1 && d.feels() === "relaxed", up = d => !d.wasm.naps() && d.feels() !== "relaxed" && d.log.light.at(-1) === 80;
const d = await boop(); d.message({ t: "timers", rows: [] }), d.skip(585); const before = [d.wasm.naps(), d.log.light.join()], yaws = new Set();
d.skip(18), d.run(6); const lamp = [80, ...d.log.light], steps = lamp.slice(1).map((v, i) => lamp[i] - v);
check("ten quiet minutes by day: it yawns and shuts its eyes, and the lamp goes down slowly, to a third", !before[0] && before[1] === "80" && naps(d) && lamp.at(-1) === 27 && Math.max(...steps) <= 3, [before, d.feels(), lamp]);
check("  and the screen stays as it is: bright colors, the time, the weather", d.bright() && d.page() === "Face" && !d.wasm.busy(), [d.pixels()[0], d.page()]);
for (let i = 0; i < 1800; i++) d.skip(.1), yaws.add(d.wasm.yaw());
check("  its head stands still for as long as it naps", yaws.size === 1 && yaws.has(0) && naps(d), [...yaws].slice(0, 5));
d.wasm.hears(), d.run(.04); check("somebody comes in: the light is back with the next picture, and it opens its eyes", up(d), [d.wasm.naps(), d.feels(), d.log.light.at(-1)]);
d.skip(110); const alone = d.wasm.naps(); d.skip(20); check("  but nothing else is to be heard, so it was only a neighbor: after two minutes it naps again", !alone && naps(d), [alone, d.wasm.naps()]);
for (let i = 0; i < 10; i++) d.wasm.hears(), d.skip(1);
d.skip(585); const awake = d.wasm.naps(); d.skip(20); check("  somebody who talks for a while is really there: then it takes ten quiet minutes again", !awake && naps(d), [awake, d.wasm.naps()]);
const share = async every => { const s = await boop(); s.message({ t: "timers", rows: [] }); let n = 0; for (let i = 0; i < 3600; i++) { if (i % every === 0) s.wasm.hears(); s.skip(1), n += s.wasm.naps(); } return n / 3600; };
const rare = await share(300), often = await share(40);
check(`a noise from the street every five minutes: it naps for ${Math.round(100 * rare)} % of an hour all the same, and with a sound every 40 seconds never`, rare > .4 && often === 0, [rare, often]);
const talk = await nap(); talk.message({ t: "mode", name: "calling" }), talk.run(.04); check("its name wakes it at once", up(talk) && talk.feels() === "surprised", [talk.feels(), talk.log.light.at(-1)]);
const hand = await nap(); hand.tap(160, 30); check("a tap wakes it and begins a talk, as always by day", up(hand) && hand.log.heard.at(-1) === true, [hand.feels(), hand.log.light.at(-1), hand.log.heard]);
const pat = await nap(); pat.wasm.pet(1), pat.run(.3); check("a hand on its head does, too", up(pat) && pat.feels() === "bliss", [pat.feels(), pat.log.light.at(-1)]);
const storm = await nap(); storm.message(STORMS), storm.run(.5); check("a warning wakes it, or nobody would see it", storm.wasm.busy() === 1 && up(storm), [storm.wasm.busy(), storm.feels(), storm.log.light.at(-1)]);
const timer = await nap({ t: "timers", rows: [{ id: "a", what: "pasta", at: NOW + 1200, made: NOW, kind: "timer" }] }); check("no nap while a timer runs: somebody looks at it from across the room", up({ ...timer, log: { light: [80, ...timer.log.light] } }), [timer.wasm.naps(), timer.log.light]);
const tune = await nap({ t: "music", ...song(0) }); check("and none with music", !tune.wasm.naps(), tune.feels());
const late = await nap(); late.wasm.dark(1), late.run(1); const yawns = late.feels(); late.run(14); const bed = [yawns, late.feels(), late.log.light.at(-1)]; late.wasm.hears(), late.run(1);
check("the light goes off while it naps: it goes to bed as always, and there a noise does not wake it", bed.join() === "yawning,asleep,4" && late.feels() === "asleep", [bed, late.feels()]);
