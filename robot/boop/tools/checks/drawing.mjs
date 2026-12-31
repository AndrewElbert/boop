// drawing.mjs - he draws somebody (src/drawing.cpp)
// A part of ../check.mjs, and it also runs alone. The lines come from robot/portrait.py, and tests/test_portrait.py looks after those
import { boop, check, DRAWING, TIMERS } from "./tool.mjs";

const draw = (b, lines = DRAWING) => b.message({ t: "drawing", lines }), lines = DRAWING.replace(/[a-g]/g, m => "|" + m).split("|").length - 1, blank = { t: "timers", rows: [] };
const ink = b => { const p = b.pixels(); let n = 0; for (let i = 0; i < p.length; i += 4) n += p[i] < 120 && p[i + 1] < 120; return n; };
const point = (x, y) => { const n = y * 320 + x; return String.fromCharCode(35 + Math.floor(n / 3249), 35 + Math.floor(n / 57) % 57, 35 + n % 57); };

let b = await boop(); b.message(blank), b.message({ t: "body", yaw: 0, pitch: 0, looks: 1, covered: 0 }), b.message({ t: "sees", n: 1, next: 500, want: [0, 0, 0], yaw: 12, pitch: 10 }), b.run(1);
draw(b), b.run(.5);
check("draw me: he takes a new paper, and nothing is on it yet", b.page() === "Drawing" && b.wasm.where() === 0 && ink(b) < 900, [b.page(), b.wasm.where(), ink(b)]);
const steps = []; let most = 0, full = 0; for (let i = 0; i < 110; i++) most = Math.max(most, b.run(.1)), full = Math.max(full, b.wasm.work(2)), steps.push([b.wasm.where(), b.wasm.pitch(), b.wasm.yaw()]);
const done = steps.findIndex(([n]) => n === lines);
check(`one line after the other, all ${lines} of them, in ${((done + 1) / 10 + .5).toFixed(1)} seconds`, done > 45 && done < 100 && steps.every(([n], i) => !i || n >= steps[i - 1][0]) && new Set(steps.map(([n]) => n)).size > 20, [done, steps.map(([n]) => n).join(" ")]);
check(`it stays cheap: at most ${Math.round(100 * most)} % of the glass in one picture, and the list for it at most ${full} % full`, most < .17 && full < 90, [most, full]);
const up = steps.slice(2, done).filter(([, p]) => Math.abs(p - 10) < 1).length / (done - 2), down = steps.slice(2, done).filter(([, p]) => Math.abs(p - 2) < 1).length / (done - 2);
check(`his head goes to the one he draws and down to his paper, in turn (${Math.round(100 * up)} % and ${Math.round(100 * down)} % of the time)`, up > .25 && down > .25 && up + down > .9 && steps.every(([, , y]) => Math.abs(y - 12) < 1.5), steps.map(([, p]) => Math.round(p)).join(" "));
b.run(2); const still = b.run(3), drawn = ink(b);
check("then he is finished: nothing moves any more, and nothing is painted", still === 0 && drawn > 2500, [still, drawn]);
b.run(28); const long = b.page(); b.run(20);
check("the drawing stays for a while, and then his face comes back by itself", long === "Drawing" && b.page() === "Face", [long, b.page()]);

b = await boop(); b.message(blank), draw(b), b.run(4); const half = b.wasm.where(); b.tap(200, 150), b.run(.5);
check("a finger ends it, wherever it lands", half > 3 && b.page() === "Face", [half, b.page()]);
draw(b), b.run(.6); check("and the next drawing begins on an empty paper", b.page() === "Drawing" && b.wasm.where() === 0 && ink(b) < 900, [b.page(), b.wasm.where(), ink(b)]);
b.run(3); draw(b), b.run(.6); check("the same when he is asked once more while he draws", b.page() === "Drawing" && b.wasm.where() === 0, b.wasm.where());
b.drag(260, 120, 60, 120), b.run(.6); check("nobody swipes from it to a page beside it", b.page() === "Face", b.page());

b = await boop(); b.message(blank), draw(b), b.run(2), b.wasm.dark(1), b.run(9.5);
check("the light goes off: he goes on until he is finished", b.page() === "Drawing" && b.wasm.where() === lines, [b.page(), b.wasm.where()]);
b = await boop(); b.message(blank), b.night(), draw(b), b.run(4); const before = b.wasm.where(), paper = b.bright(); b.wasm.dark(0), b.run(.2);
check("at night his paper is dark. The light goes on: another paper, and he goes on where he was", !paper && b.bright() && b.wasm.where() >= before && b.wasm.where() < before + 12, [paper, b.bright(), before, b.wasm.where()]);
b = await boop(); draw(b), b.run(3), b.message({ t: "ring", kind: "timer", id: "a", what: "pasta" }), b.run(1); const ringing = b.wasm.where(); b.run(2);
check("a timer that rings comes first, and he waits with his pencil", b.wasm.where() === ringing || b.page() !== "Drawing", [ringing, b.wasm.where()]);
for (const [what, page] of [["the weather", "Weather"], ["his face", "Face"]]) { b = await boop(); draw(b), b.run(3), b.open(page); check(`somebody asks for ${what} meanwhile`, b.page() === page, b.page()); }

b = await boop(); b.message(blank); const was = b.page();
const wrong = ["", "a", "zz", "a#", "a##", "h###", "aZZZZ", "a###!", "###", "a[[[", "a" + point(0, 0) + "~~~", 7, null, {}, "a" + "é".repeat(30), "g".repeat(101).replace(/g/g, "g" + point(9, 9))];
check("nonsense is not a drawing", wrong.every(w => { draw(b, w), b.run(.1); return b.page() === was; }), wrong.find(w => { draw(b, w), b.run(.1); const bad = b.page() !== was; b.open("Face"); return bad; }));
let seed = 5; const dice = n => (seed = (seed * 1103515245 + 12345) % 2147483648) % n;
for (let i = 0; i < 60; i++) { draw(b, Array.from({ length: 1 + dice(120) }, () => (dice(4) ? "" : "abcdefg"[dice(7)]) + point(dice(320), dice(240))).join("").replace(/^(?![a-g])/, "a")), b.run(.3 + dice(20) / 10); }
draw(b, "a" + Array.from({ length: 700 }, (_, i) => point(i % 320, i % 240)).join("")), b.run(12);
check("any lines at all, also far too many: he draws what he has room for", b.page() === "Drawing" && b.wasm.where() === 1 && b.wasm.work(2) < 100, [b.page(), b.wasm.where(), b.wasm.work(2)]);
