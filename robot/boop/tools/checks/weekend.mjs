// weekend.mjs - the ideas for the weekend in their list, their details, and the screen of the restaurant. A part of ../check.mjs, and it also runs alone
import { boop, check, NOW, PICKS, SPOTS } from "./tool.mjs";

const E = PICKS.rows, KINDS = ["party", "music", "comedy", "market", "drinks", "quiz", "movie", "theater", "art", "sports", "fireworks", "karaoke"];
const same = (a, b) => a.every((v, i) => v === b[i]), cut = w => [0, 1, 2].map(i => w.wasm.crowd(i)).join() !== "0,0,0";
const part = (w, x0, y0, x1, y1) => { const p = w.pixels(), all = []; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) all.push(...p.slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)); return all; };
const count = (w, x0, y0, x1, y1, is) => { const p = part(w, x0, y0, x1, y1); let n = 0; for (let i = 0; i < p.length; i += 3) n += is(p[i], p[i + 1], p[i + 2]); return n; };
// how long the robot needs for a picture (see README): every second one is nearly free, so two together have to be in time
const cost = w => { const sent = w.run(.034) * 76800; return sent * .00048 + w.wasm.work(0) * .0004 + w.wasm.work(1) * .00006; };

// ---------------------------------------------------------------- the list under a finger
{
  const w = await boop(), here = () => w.wasm.where();
  w.open("Weekend"); const first = here(); w.drag(160, 200, 160, 82, .4), w.run(1); const moved = here();
  check("a finger moves the list, and opens nothing", first === 0 && moved >= 2 && moved < 5 && w.page() === "Weekend", [first, moved]);
  w.drag(160, 200, 160, 60, .1), w.run(2); w.drag(160, 200, 160, 60, .1), w.run(2); const end = here(); w.drag(160, 200, 160, 60, .1), w.run(1.5);
  check("at its end it stops", end === here() && end < 100, [end, here()]);
  w.open("Face"), w.open("Weekend"), w.row(1); check("a tap on an idea opens its details", here() === 101, here());
  w.drag(250, 120, 90, 122), w.run(.5); check("a swipe to the side does not lose them", here() === 101 && w.page() === "Weekend", [here(), w.page()]);
  w.shut(); check("the X closes them, and the list is where it was", here() === 0, here());
  w.row(2), w.drag(160, 60, 162, 170, .2), w.run(.6); check("so does a flick down", here() === 0 && w.page() === "Weekend" && !w.wasm.busy(), [here(), w.page()]);
  const rest = part(w, 72, 44, 304, 90); w.wasm.touch(160, 68, 1), w.run(.07); const under = part(w, 72, 44, 304, 90); w.wasm.touch(300, 236, 1), w.run(.04), w.wasm.touch(300, 236, 0), w.run(.4);
  check("a row shows the finger, and a finger that slides away takes it back", !same(rest, under) && same(rest, part(w, 72, 44, 304, 90)) && here() === 0, here());

  w.message({ ...PICKS, rows: E.map((r, i) => i ? r : { ...r, title: 'Ice "Dragons" \\ and fireworks' }) }), w.run(1.1), w.row(0), w.log.sent.length = 0, w.tap(90, 212), w.run(.3);
  check("I'm in: the brain gets the idea, with difficult letters", w.log.sent.length === 1 && w.log.sent[0].do === "going" && w.log.sent[0].on === 1 && w.log.sent[0].at === E[0].at && w.log.sent[0].title === 'Ice "Dragons" \\ and fireworks', w.log.sent);
  const plain = part(w, 280, 54, 306, 80); w.shut(); const pink = count(w, 280, 54, 306, 80, (r, g, b) => r - g > 90); w.row(0), w.tap(90, 212), w.run(.3);
  check("and another tap takes it back", w.log.sent.at(-1).on === 0 && w.log.sent.length === 2, w.log.sent);
  w.shut(); check("in the list it has a check while somebody goes there", pink > 15 && !count(w, 280, 54, 306, 80, (r, g, b) => r - g > 90) && plain.length > 0, pink);
}

// ---------------------------------------------------------------- the list changes, the time goes by, the brain is away
{
  const w = await boop(), here = () => w.wasm.where(), start = (msg = PICKS) => { w.message(msg), w.open("Face"), w.open("Weekend"), w.log.sent.length = 0; };
  start(), w.row(2), w.message({ ...PICKS, rows: E.slice(1) }), w.run(1.2), w.tap(90, 212), w.run(.3);
  check("new ideas while the details are open: I'm in means the one that is written there", w.log.sent.length === 1 && w.log.sent[0].title === E[2].title && here() === 101, [w.log.sent, here()]);
  start(), w.drag(160, 200, 160, 82, .4), w.run(1); const at = here(); w.message({ ...PICKS, rows: E.map(r => ({ ...r, way: "" })) }), w.run(1.2); check("news from the brain does not move the list", here() === at && at > 0, [at, here()]);
  start(); const still = () => part(w, 72, 160, 304, 230), was = still(); w.wasm.touch(160, 200, 1), w.run(.03), w.message({ ...PICKS, rows: E.slice(3) }), w.run(1.2); const held = same(was, still()) || here() === 0 && w.wasm.busy() === 0;
  w.wasm.touch(160, 200, 0), w.run(1.3); check("nor does it swap the list under a finger", held && !same(was, still()), held);

  start(), w.message({ t: "mode", name: "speaking" }); const marks = [], violet = n => { const p = part(w, 292, 60 + n * 59, 296, 64 + n * 59); return p[2] - p[1] > 12; };
  w.message({ t: "says", text: "The Late Night Laughs are on Saturday at 8." }), w.run(1.6); const seen = [0, 1, 2].map(violet); marks.push(here() > 0 && [0, 1, 2, 3].some(n => 60 + n * 59 < 236 && count(w, 292, 44, 296, 236, (r, g, b) => b - g > 12) > 60));
  const stays = here(); w.message({ t: "says", text: "Have a great time, whatever you do tonight!" }), w.run(.8); marks.push(here() === stays);
  w.message({ t: "says", text: "For dinner try Mama Lin's Back Room in Chinatown." }), w.run(.8); marks.push(w.page() === "Weekend" && here() === stays);
  check("the idea that Boop talks about comes into sight and is marked, and nothing else moves the list", marks.every(Boolean), [marks, seen, stays]);
  w.message({ t: "mode", name: "idle" });

  const won = []; for (let i = 0; i < 9; i++) w.open("Face"), w.open("Weekend"), w.wasm.shake(), w.run(1.2), won.push(here()), w.shut();
  check("shake it, and it chooses an idea", new Set(won).size > 3 && won.every(n => n >= 100 && n < 100 + E.length) && w.page() === "Weekend", won);
  const other = []; w.wasm.shake(), w.run(1.2); for (let i = 0; i < 9; i++) { const n = here(); w.shut(), w.wasm.shake(), w.run(1.2), other.push(here() !== n); } check("shaken again it is another one", other.every(Boolean), other); w.shut();
  start({ ...PICKS, rows: [] }), w.wasm.shake(), w.run(.5); check("nothing to choose from: only dizzy", w.page() === "Face" && w.feels() === "woozy", [w.page(), w.feels()]); w.run(4);

  start(), w.drag(160, 200, 160, 82, .4), w.skip(30); const reads = w.page(); w.skip(25); check("Boop showed the list, and a finger moved it: it stays while they read", reads === "Weekend" && w.page() === "Face", [reads, w.page()]);
  start(), w.skip(18); check("nobody touched it: soon the face is back", w.page() === "Face", w.page());
  start(), w.row(1), w.skip(60); check("the details stay for a minute, somebody gets the phone", here() === 101, here()); w.skip(50); check("then it goes home", w.page() === "Face" && !w.wasm.busy(), w.page());
  start(), w.row(1), w.wasm.dark(1), w.run(14); check("lights off: it goes to bed soon, open details or not", w.page() === "Face" && !w.wasm.busy(), w.page()); w.wasm.dark(0), w.run(1);
  start(), w.row(1), w.message({ t: "show", page: "Trains" }), w.run(.8); check("a question about the trains: the details make way", w.page() === "Trains" && !w.wasm.busy(), [w.page(), w.wasm.busy()]);
  start(), w.row(1), w.message({ t: "ring", id: "r", what: "Pasta", kind: "timer" }), w.run(.6), w.message({ t: "ring", id: "" }), w.run(.6); check("an alarm comes first", w.page() === "Weekend" && !w.wasm.busy(), [w.page(), w.wasm.busy()]);

  const one = change => ({ ...PICKS, rows: E.map((r, k) => k === 1 ? { ...r, ...change } : r) }), facts = () => part(w, 0, 58, 180, 190), walk = n => { start(one({ way: `Hynes Convention Center, ${n}\u00a0min` })), w.row(1); return facts(); };
  check("a long name of a station does not cut off the minutes", !same(walk(5), walk(19)) && !w.wasm.crowd(0)); w.shut();
  const price = p => { start(one({ price: p, address: "1234 Massachusetts Avenue, Cambridge", way: "Hynes Convention Center, 12\u00a0min" })), w.row(1); return facts(); };
  check("a long address goes before the price does", !same(price("$5"), price("$9")) && !w.wasm.crowd(0)); w.shut();
}

// ---------------------------------------------------------------- Thursday evening, half an hour after the first one has begun. Then the brain goes away
{
  const w = await boop(), here = () => w.wasm.where(), again = () => { w.open("Face"), w.open("Weekend"), w.run(.3), w.log.sent.length = 0; }, rows = () => { let n = 0; for (let i = 0; i < 3; i++) n += count(w, 296, 46 + i * 59, 300, 94 + i * 59, (r, g, b) => r > 250 && g > 250 && b > 250) > 60; return n; };
  w.later(E[0].at + 1800 - NOW), again(), w.row(0), w.tap(90, 212), w.run(.3); check("it has begun: nobody promises a reminder any more", !w.log.sent.length && here() === 100 && !cut(w), w.log.sent); w.shut();
  again(), w.message({ t: "bye" }), w.run(10), again(), w.row(1), w.tap(90, 212), w.run(.3); check("without the brain nothing is promised", !w.log.sent.length && here() === 101 && !cut(w) && w.feels() === "sad", [w.log.sent, here(), w.feels()]); w.shut();
  w.later(1.6 * 86400), again(), w.row(0); check("Saturday morning, still no brain: what is over is gone", here() === 100 && !w.wasm.crowd(0), here()); w.shut();
  w.open("Face"), w.open("Food"), w.tap(160, 200), w.run(.8), w.log.sent.length = 0, w.tap(90, 212), w.run(.3); check("nor is there another restaurant", !w.log.sent.length && here() === 100 && !cut(w), w.log.sent); w.shut();
  const some = (again(), rows()); w.later(4 * 86400), again(); check("all of it is over: it says why nothing is there", some === 3 && rows() === 0 && !cut(w) && count(w, 20, 90, 300, 170, (r, g, b) => r < 130) > 150, [some, rows()]);
}

// ---------------------------------------------------------------- the pictures
{
  const w = await boop(), odd = [], face = (r, g, b) => r > 245 && Math.abs(g - 241) < 9 && Math.abs(b - 221) < 12;
  for (const night of [false, true]) {
    if (night) w.night();
    for (const kind of KINDS) {
      w.message({ ...PICKS, rows: [{ ...E[1], kind }] }), w.open("Face"), w.open("Weekend");
      const big = night ? 999 : count(w, 12, 46, 70, 92, face), corners = [[12, 46], [69, 46], [12, 91], [69, 91]].map(([x, y]) => part(w, x, y, x + 1, y + 1).join()), row = part(w, 290, 60, 291, 61).join();
      if (big < 120 || corners.some(c => c !== row)) odd.push([kind, night, big, corners, row]);
    }
  }
  check("beside every kind of idea Boop does it in a small picture with round corners", !odd.length, odd);
}
{
  const w = await boop(); w.open("Weekend"), w.run(1); let still = 0, worst = 0, last = 0; for (let i = 0; i < 60; i++) still = Math.max(still, w.run(.034));
  w.wasm.touch(160, 200, 1); for (let i = 0; i < 24; i++) { w.wasm.touch(160, 200 - i * 6, 1); const ms = cost(w); if (i > 1) worst = Math.max(worst, (ms + last) / 2); last = ms; } w.wasm.touch(160, 56, 0);
  check("a list that stands still costs nothing, and one that moves is in time", still < .03 && worst < 40, [still, worst]);
}

// ---------------------------------------------------------------- the restaurant has a screen of its own
{
  const w = await boop(), here = () => w.wasm.where(), text = () => part(w, 0, 142, 320, 238);
  w.open("Food"), w.run(3); check("the restaurant has a screen of its own", w.page() === "Food" && here() === 0 && !cut(w), [w.page(), here()]);
  w.tap(160, 200), w.run(.8), w.log.sent.length = 0; check("a tap opens the details", here() === 100 && !cut(w), here());
  w.tap(90, 212), w.run(.8); check("another restaurant", w.log.sent.length === 1 && w.log.sent[0].do === "spot" && here() === 0, [w.log.sent, here()]);
  const before = text(); w.message({ ...PICKS, spot: SPOTS[1] }), w.run(.5); check("it comes at once", here() === 0 && !same(before, text()));
  w.message({ ...PICKS, spot: {} }), w.run(1.2), w.tap(160, 200), w.run(.6); check("no tip yet: it says how to get one, and nothing opens", here() === 0 && !cut(w) && !w.wasm.busy(), here());
  w.message(PICKS), w.open("Face"), w.open("Food"); let worst = 0, last = 0; for (let i = 0; i < 330; i++) { const ms = cost(w); if (i > 8) worst = Math.max(worst, (ms + last) / 2); last = ms; }
  check("its scene is not too much for the robot, and the list of shapes is never full", worst < 33.4 && w.wasm.work(2) < 97, [worst, w.wasm.work(2)]);
  const lids = [], first = [];
  for (const dish of ["noodles", "dumplings", "pizza", "sandwich", "taco", "seafood", "sushi", "stew", "grill"]) {
    const t = await boop(); t.message({ ...PICKS, spot: { ...SPOTS[0], dish } }), t.open("Food");
    for (let i = 0; i < 12; i++) { t.run(.1); const p = t.pixels().slice(0, 320 * 125 * 4); first[i] ??= p; if (p.some((v, k) => k % 1280 > 248 && v !== first[i][k])) lids.push([dish, i]); }
  }
  check("nobody can see what is under the lid", !lids.length, lids);
}

// ---------------------------------------------------------------- the light goes on while somebody looks
{
  const n = await boop(); n.night(), n.open("Weekend"), n.drag(160, 200, 160, 82, .4), n.run(1); const dim = [n.wasm.where(), n.bright()];
  n.wasm.dark(0), n.run(.5); const bright = [n.wasm.where(), n.bright()];
  check("the light goes on: the same place in the list, in day colors", dim[0] > 1 && !dim[1] && bright[0] === dim[0] && bright[1], [dim, bright]);
  n.night(), n.open("Weekend"), n.row(1); const was = n.wasm.where(); n.log.sound.length = 0, n.wasm.dark(0), n.run(.3);
  check("and the code to scan stays open, without a sound", was === 101 && n.wasm.where() === 101 && n.bright() && !n.log.sound.length, [was, n.wasm.where(), n.log.sound]);
}
