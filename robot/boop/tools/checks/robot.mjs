// robot.mjs - what only the real robot tells: how it starts, its battery, its Wi-Fi, and the way to M5Stack's menu. A part of ../check.mjs, and it also runs alone
import { boop, check, NOW, PAGES } from "./tool.mjs";

const differ = (p, q, x0, y0, x1, y1) => { let n = 0; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * 320 + x) * 4; if (p[i] !== q[i] || p[i + 1] !== q[i + 1] || p[i + 2] !== q[i + 2]) n++; } return n; };
const self = (battery, plug = 1, wifi = 3) => ({ t: "self", battery, plug, wifi, version: "Boop 1" });
const panel = x => (x.drag(160, 5, 160, 90), x.run(.5));
const card = async (...messages) => { const x = await boop(); for (const m of messages) x.message(m); panel(x), x.tap(277, 218), x.run(.8); return x; };
const shows = async (one, other, ...part) => { const [a, b] = await Promise.all([card(...one), card(...other)]); return differ(a.pixels(), b.pixels(), ...part); };

// before it knows itself (in the browser) there is no third button, and nothing behind the place
let x = await boop();
panel(x), x.tap(277, 218), x.run(.5);
check("without a robot around it, the panel has two buttons: 'Back' is where the battery would be", !x.wasm.busy() && !x.log.menu, x.wasm.busy());

// the card "how I am"
x = await card(self(84));
check("the battery in the panel opens the card about itself", x.wasm.busy() === 1, x.wasm.busy());
check("no text is cut on it", !x.wasm.crowd(1), x.wasm.crowd(1));
x.tap(250, 216), x.run(.6);
check("'Got it' closes it, and nothing was sent", !x.wasm.busy() && !x.log.sent.length && !x.log.menu, x.log);
x = await card(self(84));
x.tap(100, 216), x.run(.3);
check("'M5Stack menu' asks the robot for its menu, once", x.log.menu === 1, x.log.menu);
x = await card(self(84)), x.run(26);
check("it closes by itself", !x.wasm.busy(), x.wasm.busy());
check("one can see the battery", await shows([self(84)], [self(83)], 70, 90, 310, 118) > 0);
check("and if it is plugged in", await shows([self(84)], [self(84, 0)], 36, 90, 310, 118) > 0);
check("and the Wi-Fi", await shows([self(84)], [self(84, 1, 0)], 36, 120, 310, 148) > 0);
check("and if the Mac is there", await shows([self(84)], [self(84), { t: "bye" }], 36, 150, 310, 180) > 0);
for (const odd of [self(-1), self(100, 0, 99), self(1000, 1, -5), { t: "self" }, { ...self(5), version: "x".repeat(300) }]) { x = await card(odd); if (x.wasm.busy() !== 1) check("strange numbers do no harm", false, odd); }
check("strange numbers do no harm", true);

// the battery on the face
const face = async (...m) => { const f = await boop(false); f.message({ t: "hello", zone: -18000 }); for (const y of m) f.message(y); f.run(1.2); return f; };
x = await face(self(12, 0));
x.tap(160, 215), x.run(.8);
check("an almost empty battery is on the face, and a tap on it opens the card", x.wasm.busy() === 1 && !x.log.heard.length, [x.wasm.busy(), x.log.heard]);
x = await face(self(12, 1)), x.tap(160, 215), x.run(.8);
check("but not when it is plugged in", !x.wasm.busy(), x.wasm.busy());

// on battery it switches itself off after ten minutes, so an alarm for tomorrow would find nobody
const soon = (h, kind = "alarm") => ({ t: "timers", rows: [{ id: "9", what: "", at: NOW + h * 3600, made: NOW, kind }] });
const asks = async (plug, ...m) => { const [f, g] = await Promise.all([face(self(84, plug), ...m), face(...m)]); return differ(f.pixels(), g.pixels(), 30, 196, 290, 236) > 200; };          // compared with a robot that knows nothing about its battery
check("on battery with an alarm for the morning: it asks to be plugged in", await asks(0, soon(8)));
x = await face(soon(8), self(84, 0)), x.tap(160, 215), x.run(.8);
check("and a tap there opens the card about itself", x.wasm.busy() === 1 && !x.log.heard.length, [x.wasm.busy(), x.log.heard]);
check("without an alarm it does not", !await asks(0));
check("and not days before", !await asks(0, soon(30)));
check("plugged in it says nothing either", !await asks(1, soon(8)));

// a power chip that says nothing: the way to M5Stack's menu is there all the same
x = await card(self(-1)), x.tap(100, 216), x.run(.3);
check("a battery that nobody can feel: the card opens, and so does M5Stack's menu", x.log.menu === 1, x.log.menu);
x = await face(self(-1, 0)), x.tap(160, 215), x.run(.8);
check("and it is no empty battery", !x.wasm.busy(), x.wasm.busy());

// a reminder of the robot itself: the Mac knows nothing about it
x = await boop(), x.message({ t: "ring", id: "robot", what: "Tea", kind: "reminder" }), x.run(.5), x.message({ t: "ring", id: "" }), x.run(.3);
check("the Mac says that nothing rings: the robot's own reminder stays", x.wasm.busy() === 1, x.wasm.busy());
x.tap(80, 196), x.run(.5);
check("snoozing it says which one is meant", x.log.sent.at(-1)?.do === "snooze" && x.log.sent.at(-1).id === "robot" && !x.wasm.busy(), x.log.sent.at(-1));
x.message({ t: "ring", id: "12", what: "", kind: "alarm" }), x.run(.5), x.tap(240, 196), x.run(.3);
check("and the next alarm of the Mac is stopped under its own name", x.log.sent.at(-1)?.do === "heard" && x.log.sent.at(-1).id === "12", x.log.sent.at(-1));

// the words while it starts, and why it can't talk
const quiet = await face(self(84)), busy = await face(self(84), { t: "state", text: "Looking for the Wi-Fi" });
check("while it starts, it says what it is busy with", differ(quiet.pixels(), busy.pixels(), 0, 184, 320, 232) > 100);
busy.message({ t: "says", text: "Good morning!" }), busy.run(1), busy.message({ t: "state", text: "" }), busy.run(.5);
check("its own words go first", busy.page() === "Face");
busy.run(30); quiet.run(31.5);
check("and afterwards the place is empty again", differ(quiet.pixels(), busy.pixels(), 20, 200, 300, 232) === 0, differ(quiet.pixels(), busy.pixels(), 20, 200, 300, 232));
x = await face(self(84), { t: "state", text: "W".repeat(500) });
check("a long one does no harm", x.page() === "Face");

// somebody says the wake words
x = await boop(), x.wasm.dark(1), x.run(30);
const slept = x.feels();
x.message({ t: "mode", name: "calling" }), x.run(.4);
check("the wake words wake it up at once, before the cloud has answered", slept === "asleep" && x.feels() !== "asleep", [slept, x.feels()]);
x = await boop(), x.open("Weather"), x.message({ t: "feel", name: "banana" }), x.run(.3);
check("a feeling that nobody knows changes nothing", x.page() === "Weather" && x.feels() === (await boop()).feels(), x.feels());
