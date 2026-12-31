// eyes.mjs - he looks at whoever is there, and answers a hand
// So: his camera, as far as his screen has to do with it. A green dot says that the camera is on. A part of ../check.mjs, and it also runs alone
// What the Mac makes of the pictures is in robot/eyes.py, and when the camera really looks in ../../firmware/robot/eyes.h
import { boop, check, FEELINGS, PAGES } from "./tool.mjs";

const mode = (b, name) => b.message({ t: "mode", name }), eyes = b => [b.wasm.eyes(0), b.wasm.eyes(1)], neck = b => [b.wasm.yaw(), b.wasm.pitch()], near = (v, to, by) => Math.abs(v - to) <= by;
const body = (b, yaw, pitch, looks = 1, covered = 0) => b.message({ t: "body", yaw, pitch, looks, covered }), sees = (b, n, yaw, pitch) => b.message({ t: "sees", n, next: 500, want: [0, 0, 0], ...yaw === undefined ? {} : { yaw, pitch } });
const during = (b, seconds, what) => { const all = []; for (let i = 0; i < seconds * 30; i++) b.run(.03), all.push(what(b)); return all; };
const green = b => { const p = b.pixels(), i = (7 * 320 + 160) * 4; return p[i] < 90 && p[i + 1] > 160 && p[i + 2] < 120; };

// ---- somebody is there
let b = await boop(); b.message({ t: "timers", rows: [] }), body(b, 0, 0), b.run(1), sees(b, 1, -20, 12); b.run(.4);
const first = eyes(b), wish = neck(b); body(b, -20, 12); const later = during(b, 5, eyes).slice(75);
check("somebody sits on the left: his eyes are there before his head is", first[0] < -.5 && near(wish[0], -20, 3) && near(wish[1], 12, 3), [first, wish]);
check("  and when his head has come after them, they look straight ahead again", later.some(([x]) => Math.abs(x) < .12), later.slice(0, 3));

const spells = (all, dt) => { const out = []; let at = null, n = 0; for (const [x] of all) { const on = Math.abs(x) < .16; if (on === at) n++; else { if (at !== null) out.push({ on: at, long: n * dt }); at = on, n = 1; } } return out.slice(1).filter(s => s.long > .3); };
const watch = async (name, seed, seconds = 90) => { const x = await boop(true, seed); x.message({ t: "timers", rows: [] }), body(x, 10, 8), sees(x, 1, 10, 8), x.run(1), name && mode(x, name); const all = [], necks = [];
  for (let i = 0; i < seconds * 30; i++) { if (i % 150 === 0) sees(x, 1, 10, 8); x.run(.03), all.push(eyes(x)), necks.push(neck(x)); } return { spells: spells(all, .0334), share: all.filter(([a]) => Math.abs(a) < .16).length / all.length, necks }; };
const quiet = await Promise.all([1, 2, 3].map(s => watch("", s))), at = quiet.flatMap(q => q.spells).filter(s => s.on).map(s => s.long), away = quiet.flatMap(q => q.spells).filter(s => !s.on).map(s => s.long), mid = v => v.toSorted((p, q) => p - q)[v.length >> 1];
if (process.argv.includes("show")) console.log("at them", at.map(v => v.toFixed(1)).join(" "), "\naway", away.map(v => v.toFixed(1)).join(" "), "\nshare", quiet.map(q => q.share.toFixed(2)).join(" "));
check(`he looks at somebody for about three seconds, then somewhere else, and comes back (${mid(at).toFixed(1)} s and ${mid(away).toFixed(1)} s)`, near(mid(at), 3.3, .8) && near(mid(away), 2.6, .9) && Math.max(...at) < 6 && at.length > 20, [mid(at), mid(away), Math.max(...at)]);
check("  only his eyes do that: his head stays with them", quiet.every(q => q.necks.every(([y, p]) => near(y, 10, 3) && near(p, 8, 4))), quiet.map(q => q.necks.find(([y, p]) => !near(y, 10, 3) || !near(p, 8, 4))));                    // a proud little face lifts it by 3.5 degrees, as it does when he is alone
const talk = await watch("listening", 4);
check(`and he looks away less while they talk to him (${Math.round(100 * talk.share)} % of the time at them, otherwise ${Math.round(100 * quiet[0].share)} %)`, talk.share > .72 && talk.share > quiet[0].share + .12, [talk.share, quiet[0].share]);

// ---- hands and mouths
const says = async (name, m, seconds = .5) => { const x = await boop(); body(x, 0, 0), sees(x, 1, 0, 0), x.run(1); if (m) mode(x, m), x.run(.5); const was = x.feels(); x.message({ t: "sign", name }), x.run(seconds); return [x.feels(), was]; };
for (const [sign, feels] of [["hello", "happy"], ["wave", "happy"], ["smile", "happy"], ["heart", "loving"], ["victory", "winking"], ["rock", "cool"]]) { const [now] = await says(sign); check(`${sign}: he is ${feels}`, now === feels, now); }
const [talks, was] = await says("up", "speaking"); check("in a talk his face belongs to what he says", talks === was, [talks, was]);
b = await boop(), body(b, 0, 0), sees(b, 1, 0, 0), b.run(1.5), b.message({ t: "sign", name: "hello" }); let shut = 0, closed = false;
for (let i = 0; i < 60; i++) { b.run(.03); const c = b.wasm.eyes(2) < .45; shut += c && !closed, closed = c; }
check("hello is three quick blinks", shut === 3, shut);
body(b, 0, 0, 1, 1), b.run(.8); const dark = b.wasm.eyes(2); body(b, 0, 0, 1, 0), b.run(.5);
check("a hand over his camera: he shuts his eyes, and is happy when it is gone", dark < .3 && b.feels() === "happy", [dark, b.feels()]);

// ---- the green dot
b = await boop(); body(b, 0, 0, 0); b.run(.3); const without = green(b); body(b, 0, 0, 1); b.run(.3);
const missing = PAGES.filter(p => { b.open(p), b.run(.5); return !green(b); }); b.open("Weekend"), b.row(1); const details = green(b); b.shut();
check("the green dot is there on every screen while his camera is on", !without && !missing.length && details, [without, missing, details]);
body(b, 0, 0, 0), b.run(.3); check("and goes out with it", PAGES.every(p => { b.open(p), b.run(.4); return !green(b); }));
const cost = async news => { const x = await boop(); body(x, 0, 0), x.open("Weather"), x.run(1.5); let n = 0; for (let i = 0; i < 40; i++) { if (news) sees(x, 1, i % 2, 8); n += x.run(.13); } return n; };
const [still, busy] = [await cost(false), await cost(true)]; check("four looks a second don't make a screen paint anything", busy < still * 1.03 + .01, [still, busy]);

// ---- naps
b = await boop(), b.message({ t: "timers", rows: [] }), body(b, 0, 0); for (let i = 0; i < 120; i++) sees(b, 1, 5, 8), b.skip(10);
const awake = !b.wasm.naps(); sees(b, 0, 5, 8); b.skip(150); const soon = b.wasm.naps(); b.skip(500);
check("he does not nap while somebody is there, not even after twenty quiet minutes, nor right after they have left", awake && !soon && b.wasm.naps() === 1, [awake, soon, b.wasm.naps()]);
let peeks = 0, open = false; for (let i = 0; i < 1800; i++) { b.skip(.1); const o = b.wasm.eyes(3) > 0; peeks += o && !open, open = o; }
check(`in a nap he opens one eye now and then to see if somebody is there (${peeks} times in 3 minutes)`, peeks >= 5 && peeks <= 16 && b.wasm.naps() === 1, peeks);
sees(b, 1, -10, 8), b.run(.5); check("  and then he is awake", !b.wasm.naps() && FEELINGS.includes(b.feels()) && b.feels() !== "asleep", b.feels());

// ---- the Mac is gone, or somebody says: don't look
for (const m of [{ t: "eyes", on: 0 }, { t: "bye" }]) { const x = await boop(); body(x, 20, 10), sees(x, 1, 20, 10), x.run(3); const there = x.wasm.yaw(); x.message(m), x.run(1); check(`${m.t}: he looks straight ahead again`, near(there, 20, 3) && near(x.wasm.yaw(), 0, 9), [there, x.wasm.yaw()]); }
b = await boop(); check("nonsense about his camera changes nothing", [{ t: "sees" }, { t: "sees", n: "x", yaw: "y" }, { t: "sees", n: 1, yaw: 1e9, pitch: -1e9 }, { t: "sign" }, { t: "sign", name: "nonsense" }, { t: "body" }].every(m => (b.message(m), b.run(.2), Number.isFinite(b.wasm.yaw()) && Math.abs(b.wasm.yaw()) < 60)), neck(b));
