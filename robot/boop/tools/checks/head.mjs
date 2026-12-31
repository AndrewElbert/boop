// head.mjs - what the face asks of the neck: gestures in a talk, and long looks when it is quiet. When the neck really turns is up to firmware/robot/neck.h. A part of ../check.mjs, and it also runs alone
import { boop, check, FEELINGS, NOW, song } from "./tool.mjs";

const mode = (b, name) => b.message({ t: "mode", name }), at = b => [b.wasm.yaw(), b.wasm.pitch()], near = (v, to, by = 1) => Math.abs(v - to) <= by;
const during = (b, seconds) => { const all = []; for (let i = 0; i < seconds * 30; i++) b.run(.03), all.push(at(b)); return all; };             // every picture of so many seconds

let b = await boop();
mode(b, "listening"), b.run(1); const listens = during(b, 20);
check("he listens: his head looks straight at whoever talks", listens.every(([y, p]) => Math.abs(y) < 2 && Math.abs(p) < 2), listens.slice(0, 3));
mode(b, "thinking"), b.run(.3); const thinks = during(b, 5);
check("he thinks: to the side and up, and it stays there", thinks.every(([y, p]) => near(y, 7.3) && near(p, 5.5)), thinks[0]);

const pose = async name => {                                                    // the middle of what a feeling does to the head while he speaks
  const x = await boop(); mode(x, "speaking"), x.message({ t: "feel", name }), x.wasm.loud(.5), x.run(.5); const all = during(x, 12), mid = i => all.map(a => a[i]).sort((p, q) => p - q)[all.length >> 1];
  return { name, yaw: mid(0), pitch: mid(1), most: Math.max(...all.flat().map(Math.abs)), shake: Math.max(...all.slice(5).map((a, i) => Math.abs(a[1] - all[i][1]))) };
};
const all = await Promise.all(FEELINGS.slice(0, 21).map(pose)), of = Object.fromEntries(all.map(p => [p.name, p]));
if (process.argv.includes("show")) for (const p of all) console.log(p.name.padEnd(12), "side", p.yaw.toFixed(1).padStart(5), " up", p.pitch.toFixed(1).padStart(5), " most", p.most.toFixed(1));
check("a sad answer: down. A happy or a proud one: up. A neutral one: straight ahead", of.sad.pitch < -6 && of.crying.pitch < -4 && of.happy.pitch > 3 && of.confident.pitch > 2 && near(of.neutral.pitch, 0) && near(of.neutral.yaw, 0), [of.sad, of.happy, of.neutral]);
check("he does not understand, or he is shy: to the side", of.confused.yaw < -5 && of.embarrassed.yaw > 4, [of.confused, of.embarrassed]);
check("no feeling asks for more than 11 degrees", all.every(p => p.most < 11), all.filter(p => p.most >= 11));
check("and none shakes his head, not even laughter", all.every(p => p.shake < 2), all.filter(p => p.shake >= 2));                 // from 2 degrees on the neck follows

// nods: his voice as the loudspeaker plays it, sentence after sentence. When does his head go down, how deep, and for how long?
const talks = async (sentences, says, pause, seed) => {
  const x = await boop(true, seed), nods = []; mode(x, "speaking"); let t = 0, from = -1, deep = 0, begins = 0;
  const go = (seconds, loud) => { for (let i = 0; i < Math.round(seconds * 30); i++) { x.wasm.loud(loud && .35 + .3 * Math.sin(t * 25)), x.run(.03), t += 1 / 30; const p = x.wasm.pitch();
    if (p < -2 && from < 0) from = t, deep = 0; if (from >= 0) { deep = Math.min(deep, p); if (p > -2) nods.push({ at: from, after: from - begins, deep, long: t - from }), from = -1; } } };
  for (let i = 0; i < sentences; i++) begins = t, go(says, 1), go(pause, 0);
  return { nods, seconds: t };
};
const long = await Promise.all([1, 2, 3, 4].map(s => talks(20, 1.8, .45, s))), nods = long.flatMap(l => l.nods);
if (process.argv.includes("show")) console.log("nods in", long.length, "talks of", long[0].seconds.toFixed(0), "s:", long.map(l => l.nods.length).join(" "), " deepest", Math.min(...nods.map(n => n.deep)).toFixed(1), " longest", Math.max(...nods.map(n => n.long)).toFixed(2), " after the first sound, at the latest", Math.max(...nods.map(n => n.after)).toFixed(2));
check("he nods with his sentences: with many of them, but not with every one", long.every(l => l.nods.length >= 6 && l.nods.length <= 15), long.map(l => l.nods.length));
check("  as his voice begins, a few degrees, and not for long", nods.every(n => n.after < .2 && n.deep > -5.8 && n.long > .6 && n.long < 1), nods.filter(n => !(n.after < .2 && n.deep > -5.8 && n.long > .6 && n.long < 1)));
check("  and never like a clock", new Set(nods.map(n => n.deep.toFixed(1))).size > 5, nods.length);
check("a short answer needs none: his head comes back from thinking, and that is enough", (await Promise.all([1, 2, 3, 4].map(s => talks(1, 2, .1, s)))).every(l => !l.nods.length));
check("and one long sentence without a pause has none", (await Promise.all([1, 2, 3].map(s => talks(1, 12, .1, s)))).every(l => !l.nods.length));

// long looks: a quiet quarter of an hour, with a sound now and then so that he does not nap. One look is a time in which the head wants to be farther away than for any glance
const far = ([y, p]) => Math.abs(y) > 9 || Math.abs(p) > 6;
const evening = async (seed, minutes, before = () => {}, each = () => {}) => {
  const x = await boop(true, seed), looks = []; x.message({ t: "timers", rows: [] }), before(x); let from = -1, most = [0, 0];
  for (let i = 0; i < minutes * 600; i++) { each(x, i / 10), x.skip(.1); const a = at(x); if (far(a)) { from = from < 0 ? i / 10 : from, most = a; } else if (from >= 0) looks.push({ at: from, long: i / 10 - from, to: most }), from = -1; }
  return { x, looks };
};
const quiet = await Promise.all([1, 2, 3].map(s => evening(s, 15, () => {}, (x, t) => t % 400 === 0 && x.wasm.hears()))), looks = quiet.flatMap(q => q.looks);
if (process.argv.includes("show")) console.log("long looks in 15 quiet minutes:", quiet.map(q => q.looks.length).join(" "), " to the side", looks.filter(l => Math.abs(l.to[0]) > 9).length, " up", looks.filter(l => l.to[1] > 6).length, " down", looks.filter(l => l.to[1] < -6).length);
check("nobody says anything for a while: about once a minute he takes a long look around", quiet.every(q => q.looks.length >= 9 && q.looks.length <= 17), quiet.map(q => q.looks.length));
check("  to both sides, up and down, for some seconds, and never farther than 14 degrees", looks.every(l => l.long >= 4.3 && l.long <= 7.2 && Math.abs(l.to[0]) <= 14 && Math.abs(l.to[1]) <= 9) && [l => l.to[0] > 9, l => l.to[0] < -9, l => l.to[1] > 6, l => l.to[1] < -6].every(f => looks.some(f)), looks.find(l => l.long < 4.3 || l.long > 7.2));
let heard = false; const cut = await evening(1, 4, () => {}, x => { if (far(at(x)) && !heard) x.wasm.hears(), heard = true; });
check("  a sound in the room ends it at once, and the next one waits", cut.looks[0].long <= .2 && cut.looks[1].at - cut.looks[0].at > 19, cut.looks);
for (const [what, before, each] of [["somebody moves about in the room", () => {}, (x, t) => t % 10 === 0 && x.wasm.hears()], ["music plays", x => x.message({ t: "music", ...song(0) })], ["a timer runs: people look at it from across the room", x => x.message({ t: "timers", rows: [{ id: "a", what: "pasta", at: NOW + 1200, made: NOW, kind: "timer" }] })], ["another screen is open", () => {}, (x, t) => t % 20 === 0 && x.open("Weather")], ["it is dark", x => x.wasm.dark(1)], ["he listens", x => mode(x, "listening")], ["he speaks", x => mode(x, "speaking")]])
  check(`none while ${what}`, !(await evening(2, 4, before, each)).looks.some(l => Math.abs(l.to[0]) > 9), what);

b = await boop(), b.wasm.act(FEELINGS.indexOf("happy"), 5), b.run(1); const alone = during(b, 3);
check("the small faces that he makes when he is alone leave his neck alone", alone.every(([, p]) => p < 3), alone[0]);
