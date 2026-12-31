// dance.mjs - he dances: the page opens, his clock follows the song, and everything that may end it does. And at every moment of every dance: the head, the lights and the hands stay within their limits.
// A part of ../check.mjs, and it also runs alone
import { boop, check, DANCES, STORMS } from "./tool.mjs";

const dance = (b, name, at) => b.message({ t: "dance", name, at }), sent = b => b.log.sent.filter(m => m.do === "danced"), at = b => b.wasm.danced(), near = (v, to, by) => Math.abs(v - to) <= by;
const starts = (b, name, from = -3) => { dance(b, name, -30), b.run(.3), dance(b, name, from), b.run(.2); }, mode = (b, name) => b.message({ t: "mode", name });
const on = async (name = DANCES[0], from = -3) => { const b = await boop(); starts(b, name, from); return b; };

let b = await boop(); b.message({ t: "mode", name: "listening" }), b.run(.5);
dance(b, "renegade", -30), b.run(.5);
check("the brain says dance: he goes on stage, and hangs up first, or the song would go into his ear", b.page() === "Dance" && b.log.heard.at(-1) === false, [b.page(), b.log.heard]);
dance(b, "renegade", -3), b.run(1);
check("the song begins: his clock is where the song is", near(at(b), -2, .06), at(b));
dance(b, "renegade", at(b) + .2), b.run(.6); const half = at(b); b.run(2.5);
check("he is a little behind: he catches up softly", near(half, -2 + .2 + .6 - .13, .06) && near(at(b), -2 + .2 + 3.1, .05), [half, at(b)]);
const before = at(b); for (let i = 0; i < 3; i++) dance(b, "renegade", at(b) - .15), b.run(.5);
check("a message that was slow on its way does not hold him back", near(at(b), before + 1.5, .05), at(b) - before);
for (let i = 0; i < 5; i++) dance(b, "renegade", at(b) - .15), b.run(.5);
check("but when all of them say it he waits for the song", at(b) - before < 4 - .1, at(b) - before);
dance(b, "renegade", 9), b.run(.1);
check("somebody has moved the song: he jumps there", near(at(b), 9.1, .06), at(b));
dance(b, "renegade", at(b) - .5), b.run(1);
check("one message that is half a second late does not throw him back", near(at(b), 10.1, .06), at(b));
dance(b, "renegade", at(b)), dance(b, "renegade", 2), b.run(.3); const one = at(b); dance(b, "renegade", 2.3), b.run(.1);
check("somebody has moved the song back: two messages say so, and he jumps there", near(one, 10.4, .06) && near(at(b), 2.4, .06), [one, at(b)]);

for (const name of DANCES) {
  b = await on(name, -2); let ends = 0; while (b.page() === "Dance" && ends < 90) b.run(.1), ends += .1;
  check(`${name}: it ends by itself, he is proud, and the brain hears that he has danced to the end`, ends > 10 && ends < 60 && b.page() === "Face" && b.feels() === "proud" && sent(b).length === 1 && sent(b)[0].all === 1, [ends, b.page(), b.feels(), sent(b)]);
}
for (const [what, does] of [["a finger", x => x.tap(200, 120)], ["a finger at the edge", x => x.drag(300, 230, 200, 230, .2)], ["his name", x => x.message({ t: "mode", name: "calling" })], ["the brain", x => dance(x, "", 0)], ["the end of the song", x => dance(x, "renegade", 500)],
  ["an alarm", x => x.message({ t: "ring", id: "r", what: "Tea", kind: "timer" })]]) {
  const x = await on(); does(x), x.run(.6);
  check(`${what} ends it, and the brain hears it`, x.page() === "Face" && sent(x).length === 1 && at(x) === -99, [x.page(), sent(x)]);
}
b = await on(); mode(b, "listening"), mode(b, "idle"), b.run(.5);
check("that he hangs up himself does not end it", b.page() === "Dance", b.page());
b.wasm.shake(), b.run(.5); check("nor does he shake himself off the stage", b.page() === "Dance" && !sent(b).length, b.page());
b.wasm.pet(1), b.run(.5); check("a hand on his head ends it", b.page() === "Face" && sent(b).length === 1, b.page());

// a message about the dance that was still on its way when he stopped. It would put him on the stage again, and hang up on whoever has just said his name
b = await on(); mode(b, "calling"), b.run(.2), mode(b, "listening"); const hung = b.log.heard.length;
for (let i = 0; i < 4; i++) dance(b, DANCES[0], i), b.run(.3);
check("a late message does not bring him back, and he goes on listening", b.page() === "Face" && b.log.heard.length === hung && sent(b).length === 1, [b.page(), b.log.heard, sent(b)]);
b = await on(DANCES[0], 14.5); b.run(2); dance(b, DANCES[0], 15.4), b.run(1);
check("nor after the last pose, and the brain hears only once that he is done", b.page() === "Face" && sent(b).length === 1 && sent(b)[0].all === 1, sent(b));
starts(b, DANCES[1]); check("but the next dance may begin right away", b.page() === "Dance", b.page());

// in the dark
b = await boop(); b.wasm.dark(1), b.run(40); const asleep = b.log.light.at(-1); b.log.light.length = 0;
dance(b, DANCES[0], -30), b.run(26), dance(b, DANCES[0], -3); let dances = 0; while (b.page() === "Dance" && dances < 40) b.run(.1), dances += .1;
check("in the middle of the night: he wakes up, and his screen stays on until the end", asleep < 10 && dances > 18 && dances < 19.5 && Math.min(...b.log.light) >= 30 && sent(b)[0]?.all === 1, [asleep, dances, b.log.light]);
b.run(40); check("and then he goes to sleep again", b.log.light.at(-1) < 10, b.log.light.at(-1));
b = await on(); b.wasm.dark(1), b.run(12); check("somebody switches the light off: he dances on", b.page() === "Dance", b.page());

// something is on his screen already
for (const [what, does] of [["the panel", x => x.drag(160, 5, 160, 90)], ["a warning", x => (x.message(STORMS), x.run(1))], ["the details of an idea", x => (x.open("Food"), x.row(0))], ["how he is", x => (x.message({ t: "self", battery: 84, plug: 1, wifi: 3, version: "Boop 1" }), x.drag(160, 5, 160, 90), x.run(.4), x.tap(277, 218), x.run(1))]]) {
  const x = await boop(); does(x); const open = x.wasm.busy(); starts(x, DANCES[0]);
  check(`${what} is open: it closes, he hangs up and dances`, open === 1 && !x.wasm.busy() && x.page() === "Dance" && x.log.heard.at(-1) === false, [open, x.wasm.busy(), x.page(), x.log.heard]);
}
b = await boop(); b.message({ t: "ring", id: "r", what: "Tea", kind: "timer" }), b.run(.5), starts(b, DANCES[0]);
check("something rings: that comes first, and the brain hears that he does not dance", b.wasm.busy() === 1 && b.page() !== "Dance" && sent(b).length > 0 && sent(b).every(m => m.all === 0), [b.page(), sent(b)]);
b = await boop(); mode(b, "listening"), b.message(STORMS), b.run(.5), starts(b, DANCES[0]), mode(b, "idle"), b.run(3); const through = b.page() === "Dance" && !b.wasm.busy();
dance(b, "", 0), b.run(3); check("a warning that waits until nobody talks waits for the end of the dance, too", through && b.wasm.busy() === 1, [through, b.page()]);
b = await boop(); mode(b, "listening"), b.run(.5), dance(b, DANCES[0], -30), b.run(.2);
check("he is still listening for a moment when the stage comes: no button to stop that lies over it", b.wasm.danced() < 0 && !b.tap(270, 20) && b.page() === "Face" && b.log.heard.filter(h => h === false).length === 1, b.log.heard);
b = await boop(); dance(b, "macarena", 0), b.run(.3); dance(b, "", 0), b.run(.3), b.message({ t: "dance" }), b.message({ t: "dance", name: 7, at: "x" }), b.run(.3);
check("a dance that he does not know changes nothing", b.page() === "Face" && !sent(b).length, b.page());
b = await boop(); for (let i = 0; i < 12; i++) b.drag(250, 120, 60, 120, .1), b.run(.6);
check("no finger finds the stage by turning the pages", !sent(b).length && b.page() !== "Dance", b.page());

// every moment of every dance, thirty in a second
// what the lamps on his body make of a color (shine() in firmware/robot/boop_robot.cc): a new one at most every 0.1 s, a third as bright or in the dark a tenth, in coarse steps. And how bright that is for an eye
const shown = (all, side, k) => { let now = 0, since = -9; return all.map(a => { const c = [16, 8, 0].map(s => (a[side] >> s & 255) * k & (s === 8 ? 252 : 248)); if (a.t - since >= .1 && `${c}` !== `${now}`) now = c, since = a.t; return { t: a.t, v: bright(now || [0, 0, 0]) / bright([255 * k, 255 * k, 255 * k]) }; }); };
const bright = c => [.2126, .7152, .0722].reduce((sum, part, i) => sum + part * (c[i] / 255) ** 2.2, 0);
for (const name of DANCES) {
  b = await on(name, -2); const all = [];
  while (b.page() === "Dance") b.run(.03), all.push({ t: at(b), yaw: b.wasm.yaw(), pitch: b.wasm.pitch(), left: b.wasm.lights(0), right: b.wasm.lights(1) });
  const real = all.filter(a => a.t > -29), most = k => Math.max(...real.map(a => Math.abs(a[k])));
  if (process.argv.includes("show")) console.log(name, "seconds", real.at(-1).t.toFixed(1), " head to the side", most("yaw").toFixed(1), " up", Math.max(...real.map(a => a.pitch)).toFixed(1), " down", Math.min(...real.map(a => a.pitch)).toFixed(1));
  check(`${name}: his head stays between 25 degrees left and right, 14 up and 8 down, and it uses them`, most("yaw") <= 25 && real.every(a => a.pitch <= 14 && a.pitch >= -8) && most("yaw") > 12, [most("yaw"), most("pitch")]);
  for (const side of ["left", "right"]) for (const k of [.3, .1]) {             // some people get ill from flashes: never more than three in a second. A flash is a light that gets much brighter and then darker again
    const seen = shown(real, side, k), marks = []; let low = seen[0].v, high = low, up = false;
    for (const { t, v } of seen) { if (up) { high = Math.max(high, v); if (v < high - .1) up = false, low = v; } else { low = Math.min(low, v); if (v > low + .1) up = true, high = v, marks.push(t); } }
    const most3 = Math.max(0, ...marks.map(t => marks.filter(m => m >= t && m < t + 1).length));
    if (process.argv.includes("show")) console.log(name, side, k, "flashes", marks.length, " in one second at most", most3);
    check(`${name}: the lights on the ${side} never flash more than three times in a second${k < .2 ? ", in the dark, too" : ""}`, most3 <= 3, most3);
  }
}
