// hands.mjs - fingers, petting, moving around, pop-ups, one ruler for all screens. A part of ../check.mjs, and it also runs alone
import { boop, check, FEELINGS, NOW, PAGES, SAMPLE, song, STORMS, TIMERS, TROUBLE } from "./tool.mjs";

// ---------------------------------------------------------------- the face and hands
let b = await boop();
check("it starts with the face", b.page() === "Face" && b.feels() === "neutral", [b.page(), b.feels()]);
b.tap(162, 150);
check("a tap on the nose is a boop", b.feels() === "booped" && b.log.heard.length === 0, b.feels());
b.run(1); check("then it laughs", b.feels() === "laughing", b.feels());
b.run(2); for (let i = 0; i < 3; i++) b.tap(102, 108), b.run(.3);
check("three pokes in the eye: it pouts", b.feels() === "angry", b.feels());
b.run(6); b.tap(18, 120);
check("a tap beside the face: it listens", b.log.heard.at(-1) === true, b.log.heard);
b.message({ t: "mode", name: "listening" }), b.run(.1); check("listening shows", b.feels() === "listening", b.feels());
b.message({ t: "mode", name: "thinking" }), b.run(.1); check("thinking shows", b.feels() === "thinking", b.feels());
b.message({ t: "mode", name: "speaking" }), b.message({ t: "feel", name: "sad" }), b.run(.1); check("the feeling of the AI shows while it speaks", b.feels() === "sad", b.feels());
b.message({ t: "mode", name: "idle" }), b.run(9); check("and goes away afterwards", b.feels() !== "sad", b.feels());
b.wasm.pet(1), b.run(.4); check("petting", b.feels() === "bliss", b.feels());
b.message({ t: "mode", name: "listening" }), b.wasm.pet(0), b.run(.1); check("a talk is more important than the smile after petting", b.feels() === "listening", b.feels());
b.message({ t: "mode", name: "idle" }), b.run(1);
b.wasm.shake(), b.run(.2); check("shaking makes it dizzy", b.feels() === "woozy", b.feels());
b.run(5);
for (let i = 0; i < 6; i++) b.wasm.touch(i % 2 ? 200 : 120, 60, 1), b.run(.07);
check("a tickle makes it laugh, and does not change the screen", b.feels() === "laughing" && b.page() === "Face", [b.feels(), b.page()]);
b.wasm.touch(120, 60, 0), b.run(3);

const seam = async name => {                                                    // the lightest spot between a lid and the pupil under it, where everything is dark
  const t = await boop(); t.wasm.act(FEELINGS.indexOf(name), 5), t.run(1);      // a new one every time, so that its eyes look straight ahead: a lid that cuts the big light in half is no seam
  const px = t.pixels(), light = (x, y) => { const i = (y * 320 + x) * 4; return px[i] * .299 + px[i + 1] * .587 + px[i + 2] * .114; };
  const column = x => {
    let y = 40; while (y < 130 && light(x, y) > 60) y++;
    const below = Array.from({ length: 12 }, (_, i) => light(x, y + 1 + i));
    return y < 130 && Math.max(...below) < 130 && below.at(-1) < 32 ? Math.max(...below) : -1;                       // -1: here is the white of the eye, or the spark
  };
  const all = Array.from({ length: 320 }, (_, x) => x < 40 || x > 280 ? -1 : column(x)), inner = all.filter((v, x) => v >= 0 && [1, 2, 3].every(d => all[x - d] >= 0 && all[x + d] >= 0));
  return [name, inner.length, Math.round(Math.max(...inner))];
};
const seams = [await seam("confident"), await seam("sleepy")];
check("no light seam between a lid and the pupil under it", seams[0][1] + seams[1][1] > 40 && seams.every(([, , most]) => most < 50), seams);
b.run(3);

// ---------------------------------------------------------------- moving around
b.drag(250, 60, 90, 62); check("the first swipe leads to the words for the day", b.page() === "Words", b.page());
b.drag(250, 200, 90, 202); check("and again", b.page() === "Trains", b.page());
b.drag(90, 200, 250, 202); check("swipe right: back", b.page() === "Words", b.page());
b.tap(24, 18); check("a tap on the little Boop: home", b.page() === "Face", b.page());
b.drag(90, 60, 250, 62); check("swipe right on the face: the last screen", b.page() === "Music", b.page());
b.open("Weather"), b.run(47); check("it goes back to the face by itself", b.page() === "Face", b.page());
b.drag(160, 5, 160, 90); check("pull down from the top: the panel", b.wasm.busy() === 1);
b.tap(120, 122); check("the panel opens a screen", b.page() === "Trains" && !b.wasm.busy(), b.page());
b.drag(160, 5, 160, 90), b.drag(100, 28, 240, 28); check("sliders do not change the screen", b.wasm.busy() === 1 && b.log.kept.light > 60 && b.page() === "Trains", [b.log.kept, b.page()]);
b.run(13); check("the panel closes by itself", !b.wasm.busy());
b.log.heard.length = 0, b.drag(160, 5, 160, 90), b.tap(80, 218); check("the panel has a button to talk", b.log.heard.at(-1) === true && b.page() === "Face" && !b.wasm.busy(), [b.log.heard, b.page()]);

// ---------------------------------------------------------------- useful things
b = await boop();
b.log.sent.length = 0;
b.buttons(), b.tap(260, 85); check("a timer for 5 minutes by touch", b.log.sent[0]?.do === "remind" && b.log.sent[0].when === "5 minutes", b.log.sent);
b.message(TIMERS), b.run(.5), b.log.sent.length = 0, b.tap(256, 74); check("stop a running timer", b.log.sent[0]?.do === "cancel" && b.log.sent[0].id === "t1", b.log.sent);
b.message({ t: "ring", id: "t1", what: "Pasta", kind: "timer" }), b.run(.5); check("an alarm covers the screen and is bright", b.wasm.busy() === 1 && b.log.light.at(-1) === 100 && b.log.sound.includes("ring"), b.log.light);
b.wasm.pet(1), b.run(.3), b.wasm.pet(0); check("petting its head stops the alarm", b.log.sent.at(-1)?.do === "heard" && !b.wasm.busy(), b.log.sent);
b.message({ t: "ring", id: "" }), b.message({ t: "ring", id: "t2", what: "", kind: "alarm" }), b.run(.3), b.tap(80, 196); check("snooze an alarm: nine minutes", b.log.sent.at(-1)?.do === "snooze" && b.log.sent.at(-1).minutes === 9, b.log.sent.at(-1));
b.message({ t: "ring", id: "" }), b.message({ t: "ring", id: "t3", what: "x", kind: "timer" }), b.run(.3), b.message({ t: "ring", id: "" }), b.run(.2); check("stopped somewhere else: it closes", !b.wasm.busy());
b.message({ t: "show", page: "Trains", to: "Wonderland" }), b.run(.3);
b.message({ t: "mode", name: "speaking" }), b.run(20), b.message({ t: "mode", name: "idle" }), b.run(10); check("the screen of an answer stays while it speaks", b.page() === "Trains", b.page());
b.run(6); check("and goes away soon after", b.page() === "Face", b.page());
{
  const t = await boop(), close = {};                                             // names and minutes in the small train rows: is there always air between them?
  for (const to of ["Medford/Tufts", "Boston College", "Cleveland Circle", "Government Center", "Heath Street", "Wonderland", "A name longer than any station has"]) {
    t.message({ t: "trains", rows: [["RL", "Alewife", 3, 11], ["B", to, 10.4, 19], ["BL", to, 55, 59]].map(([tag, to, a, b]) => ({ tag, ink: 0x00843d, to, stop: "x", walk: 0, at: [NOW + a * 60, NOW + b * 60] })) });
    t.open("Trains");
    const px = t.pixels(), lit = (x, y) => px[(y * 320 + x) * 4 + 1] < 150;               // dark letters on a white card
    for (const top of [157, 203]) {
      let air = 0, most = 0;
      for (let x = 60; x < 302; x++) { let any = false; for (let y = top; y < top + 26 && !any; y++) any = lit(x, y); air = any ? 0 : air + 1, most = Math.max(most, air); }
      if (most < 12) (close[to] ??= []).push(most);                                 // the space inside "10, 19 min" is 9 wide
    }
  }
  check("a long name never runs into the minutes of a train", !Object.keys(close).length, close);
}
b.message({ t: "timers", rows: [] }), b.message({ t: "mail", id: "m1", to: "Sam", from: "Robin", text: "Hi!" }), b.run(.3), b.log.sent.length = 0;
b.tap(160, 216), b.run(.3); check("a message opens only by a tap", b.wasm.busy() === 1);
b.tap(80, 216), b.run(.3); check("a heart back, and the message counts as read", b.log.sent.map(m => m.do).join() === "message,read" && b.log.sent[0].to === "Robin" && b.log.sent[0].sender === "Sam", b.log.sent);
b.message(TROUBLE), b.run(.3); check("a storm warning pops up once", b.wasm.busy() === 1);
b.tap(160, 214), b.run(.2), b.message(TROUBLE), b.run(.3); check("and not again for the same storm", !b.wasm.busy());

b = await boop();
b.message({ t: "mode", name: "listening" }), b.message(STORMS), b.run(1); check("a warning does not interrupt a talk", !b.wasm.busy());
b.message({ t: "mode", name: "speaking" }), b.run(1), b.message({ t: "mode", name: "idle" }), b.run(3); check("it comes afterwards", b.wasm.busy() === 1);
b.tap(160, 214), b.run(1); check("three warnings are one pop-up", !b.wasm.busy());
b.message({ t: "notices", rows: [] }), b.run(60), b.message({ ...STORMS, rows: STORMS.rows.slice(1) }), b.run(1); check("they do not come back when the brain starts again", !b.wasm.busy());
b.message({ t: "notices", rows: [{ kind: "weather", title: "Blizzard Warning", text: "tonight", bad: 1 }, ...STORMS.rows] }), b.run(1); check("but a new one does", b.wasm.busy() === 1);

b = await boop();
const black = () => { const px = b.pixels(); let n = 0; for (let i = 0; i < 320 * 110; i++) if (!px[i * 4] && !px[i * 4 + 1] && !px[i * 4 + 2]) n++; return n; };
let holes = 0;
for (const m of [{ t: "ring", id: "r", what: "x", kind: "timer" }, STORMS, ...PAGES.map(page => ({ t: "show", page }))]) b.message({ t: "ring", id: "" }), b.message(m), b.run(.01), holes += black() > 900;
check("no black hole in the first picture of a new screen", holes === 0, holes);

// ---------------------------------------------------------------- hands, looked at closely
const hold = (b, x, y, pictures) => { for (let i = 0; i < pictures; i++) b.wasm.touch(x, y, 1), b.run(.03); b.wasm.touch(x, y, 0), b.run(.1); };      // a finger as the glass on the robot reports it: again and again
{
  const wrong = [];
  for (const [x, y] of [[160, 216], [160, 194], [160, 237]]) { const t = await boop(); t.tap(x, y), t.run(.2); if (t.page() !== "Today" || t.log.heard.length) wrong.push([x, y, t.page(), t.log.heard]); }
  check("a tap on the pill under the face, or just beside it, opens its screen and leaves the microphone off", !wrong.length, wrong.splice(0));
  for (const [x, y, n] of [[18, 120, 3], [18, 120, 10], [160, 150, 10]]) { const t = await boop(); t.wasm.dark(1), t.run(20), hold(t, x, y, n); if (t.feels() !== "surprised" || t.log.heard.length) wrong.push([x, y, n, t.feels(), t.log.heard]); }
  for (const x of [18, 160, 290]) for (const y of [18, 216]) { const t = await boop(); t.wasm.dark(1), t.run(20), hold(t, x, y, 14); if (t.page() !== "Face" || t.wasm.busy() || t.log.heard.length) wrong.push([x, y, t.page(), t.log.heard]); }
  check("the first touch only wakes it, also a slow one, and presses nothing that appears under it", !wrong.length, wrong.splice(0));

  const spot = (t, x, y) => [...t.pixels().slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)], bright = c => .2126 * (c[0] / 255) ** 2.2 + .7152 * (c[1] / 255) ** 2.2 + .0722 * (c[2] / 255) ** 2.2 + .05;
  const step = (a, b) => Math.max(bright(a) / bright(b), bright(b) / bright(a));                                         // 1: the same color
  for (const night of [false, true]) {
    const t = await boop();
    if (night) t.night();
    for (const [page, x, y, sx, sy] of [["Weekend", 200, 68, 295, 60], ["Trains", 160, 168, 170, 154], ["Timers", 260, 85, 220, 60]]) {                  // (sx, sy): a place on the button without letters
      page === "Timers" ? t.buttons() : t.open(page);
      const was = spot(t, sx, sy);
      t.wasm.touch(x, y, 1), t.run(.03);
      if (step(was, spot(t, sx, sy)) < 1.2) wrong.push([night ? "night" : "day", page, was, spot(t, sx, sy)]);
      t.wasm.touch(300, 236, 1), t.run(.03), t.wasm.touch(300, 236, 0), t.run(.1);
    }
    for (const page of ["Weather", "Food"]) {
      t.open(page); const was = spot(t, 3, 20);
      t.wasm.touch(24, 18, 1), t.run(.07); if (step(was, spot(t, 3, 20)) > 1.05) wrong.push([night ? "night" : "day", page, "a box around the little Boop", was, spot(t, 3, 20)]);
      t.wasm.touch(300, 236, 1), t.run(.03), t.wasm.touch(300, 236, 0), t.run(.1);
    }
  }
  check("a button shows the finger in the next picture, and nothing flashes in the dark", !wrong.length, wrong.splice(0));
  const t = await boop();
  t.message({ t: "ring", id: "r", what: "x", kind: "timer" }), t.run(.5), t.log.sent.length = 0, t.drag(236, 196, 60, 60), t.run(.2);
  check("a finger that slides off a button takes the tap back", !t.log.sent.length && t.wasm.busy() === 1, t.log.sent);

  const s = await boop(), below = () => s.pixels().slice(320 * 44 * 4), same = (a, b) => a.every((v, i) => v === b[i]);
  s.buttons(), s.log.sent.length = 0;
  const still = below();
  for (let x = 270; x >= 240; x -= 5) s.wasm.touch(x, 85, 1), s.run(.03);
  const along = !same(still, below());
  s.wasm.touch(240, 85, 0), s.run(.4);
  check("a swipe that stops too early: the screen came along, goes back, and no button was pressed", along && same(still, below()) && s.page() === "Timers" && !s.log.sent.length, [along, same(still, below()), s.page(), s.log.sent]);
  s.open("Face"), s.run(.3), s.drag(180, 216, 150, 217), s.run(.3); check("nor the pill under the face", s.page() === "Face", s.page());
}
{
  const t = await boop();
  t.message(song(0)), t.run(1), t.drag(160, 5, 160, 90), t.run(1);
  const panel = t.run(3); check(`the panel covers a dancing face, so there is nothing to send (${(panel * 100).toFixed(1)} % of the screen a picture)`, panel < .005, panel);
}
{
  const t = await boop(), lower = () => t.pixels().slice(320 * 130 * 4), same = (a, b) => a.every((v, i) => v === b[i]);
  const steps = () => { let n = 0; for (let i = 0; i < 8; i++) n += t.run(.03) > .1; return n; };       // in how many pictures a part of it came
  t.message({ t: "plans", rows: [] }), t.open("Trains"), t.message({ t: "ring", id: "r", what: "x", kind: "timer" });
  const comes = steps(); t.run(.5), t.message({ t: "ring", id: "" }); const goes = steps();
  check("a pop-up comes and goes in several steps, not all at once", comes > 3 && goes > 3, [comes, goes]);
  // what is new is uncovered from one side: no piece of it is there before, also not where a row was pressed or the page under it has news
  const g = await boop(), early = []; let was;
  const still = (x1, y1) => { const now = g.pixels(); for (let y = 45; y < y1; y++) for (let x = 0; x < x1; x++) if (now[(y * 320 + x) * 4] !== was[(y * 320 + x) * 4]) return false; return true; };
  g.open("Weekend"), g.run(1), g.wasm.touch(160, 142, 1), g.run(.07), was = g.pixels().slice(), g.message({ t: "show", page: "Music" }), g.run(.06), g.wasm.touch(160, 142, 0), early.push(still(165, 240), still(320, 240));
  g.open("Trains"), g.run(1), was = g.pixels().slice(), g.message(TROUBLE), g.run(.06), early.push(still(320, 130), still(320, 240));
  check("a new page and a pop-up are uncovered from their side, and no piece of them is there before", early.join() === "true,false,true,false", early);
  // to make a screen takes the robot as long as to paint the half of it, so one picture never does both, and none of those after it gets a whole page to paint
  const v = await boop(), heavy = [], see = (name, parts, most = .4) => { const at = parts.findIndex(p => p > (most < 1 ? .2 : .9)); if (at < 1 || parts[at - 1] > .001 || Math.max(...parts) > most) heavy.push([name, at, ...parts.slice(at < 1 ? 0 : at - 1, at + 6).map(p => +p.toFixed(3))]); v.run(1); };
  for (const page of [...PAGES.slice(1), "Face"]) v.message({ t: "show", page }), see(page, v.shares(.3, 33));
  v.wasm.touch(40, 18, 1), v.run(.07), v.wasm.touch(40, 18, 0), see("a tap on the clock", v.shares(.3, 33));
  v.message(TROUBLE), see("a warning", v.shares(.3, 33)), v.tap(160, 214), v.open("Face"), v.message({ t: "notices", rows: [] }), v.run(1);
  v.message({ t: "ring", id: "r", what: "x", kind: "timer" }), see("over the big face", v.shares(.3, 33), 1), v.message({ t: "ring", id: "" }), v.run(9);
  v.wasm.dark(1), see("the night colors", v.shares(16, 33), 1), v.wasm.dark(0), see("and those of the day", v.shares(2, 33), 1);
  check("a screen is made in one picture, and only the next one begins to paint it", !heavy.length, heavy);
  // two things at once: the page changes while a pop-up is still coming, and a finger pulls a page that is still coming
  const RING = { t: "ring", id: "r", what: "Pasta", kind: "timer" }, under = (b, y) => b.pixels().slice(320 * y * 4), calm = await boop(), left = [];
  calm.open("Trains"), calm.run(1.5); const page = under(calm, 45); calm.message(RING), calm.run(.9); const pop = under(calm, 130);
  for (const from of ["Face", "Weather"]) for (const wait of [0, .034, .07, .1, .134]) {
    const b = await boop(); b.open(from), b.run(.6), b.message(RING), wait && b.run(wait), b.message({ t: "show", page: "Trains" }), b.run(.8);
    if (!b.wasm.busy() || !same(under(b, 130), pop)) left.push(`${from}, ${wait * 1000} ms`);
  }
  check("a page that changes while a pop-up is still coming does not stop it halfway", !left.length, left);
  for (const wait of [.001, .034, .07, .1]) {
    const b = await boop(); b.open("Today"), b.run(.6), b.message({ t: "show", page: "Trains" }), b.run(wait);
    for (const [x, down, s] of [[200, 1, .034], [180, 1, .2], [176, 1, .3], [176, 0, .6]]) b.wasm.touch(x, 200, down), b.run(s);
    if (b.page() !== "Trains" || !same(under(b, 45), page)) left.push(wait * 1000 + " ms");
  }
  check("a finger that pulls a page which is still coming gets all of it", !left.length, left);
  t.open("Face"), t.message(TROUBLE), t.run(1), t.tap(160, 214), t.tap(160, 214), t.run(.3);
  check("two quick taps on Got it: the second one does not open what appears behind it", t.page() === "Face" && !t.wasm.busy(), t.page());
  t.drag(160, 5, 160, 90), t.run(.3), t.drag(120, 180, 118, 90), t.run(.3);
  check("the panel goes away when it is pushed up, wherever the finger starts", !t.wasm.busy() && t.page() === "Face", [t.wasm.busy(), t.page()]);
}

{
  const t = await boop(), row = () => t.pixels().slice(320 * 145 * 4, 320 * 171 * 4), same = (a, b) => a.every((v, i) => v === b[i]);
  t.message({ ...SAMPLE.find(m => m.t === "sky"), say: "Rain until about 8 PM, then it clears up, and by tomorrow morning the streets are dry again" }), t.open("Weather");
  const start = row(); t.run(1); const still = same(start, row()); t.run(2);
  check("a long text rests before it starts to run, so its beginning can be read", still && !same(start, row()), still);
}

{
  const look = async finger => { const t = await boop(); if (finger) t.wasm.touch(18, 200, 1); t.run(.03); return t.pixels().slice(); }, a = await look(false), c = await look(true);
  let n = 0; for (let i = 0; i < a.length; i += 4) n += a[i] !== c[i];
  check("the eyes go to a finger in the very next picture", n > 400, n);
}
{
  const t = await boop(), mute = [], ticks = (name, f) => { t.log.sound.length = 0, f(), t.run(.3); if (t.log.sound.filter(s => s === "tick").length !== 1) mute.push([name, ...t.log.sound]); };
  ticks("the clock in the corner", () => t.tap(40, 18)), t.open("Face"), ticks("the weather in the corner", () => t.tap(290, 18)), t.open("Face");
  ticks("the pill under the face", () => t.tap(160, 215)), t.open("Weekend"), ticks("an idea for the weekend", () => t.tap(160, 141)), ticks("the X", () => t.tap(290, 26));
  t.open("Trains"), ticks("a row of Trains", () => t.tap(160, 157)), ticks("the little face", () => t.tap(20, 20)), t.buttons(), ticks("a timer", () => t.tap(260, 85));
  t.drag(160, 5, 160, 90), t.run(.3), ticks("the panel", () => t.tap(120, 122));
  check("every button makes the same small sound", !mute.length, mute);
}
{                                                                              // a trackpad presses and lets go within the same thousandth of a second
  const quick = (t, x, y) => (t.wasm.touch(x, y, 1), t.wasm.touch(x, y, 0), t.run(.2)), lost = [];
  const t = await boop(); t.message({ t: "ring", id: "x", what: "Pasta", kind: "timer" }), t.run(1), quick(t, 236, 196);
  if (t.log.sent.at(-1)?.do !== "heard" || t.wasm.busy()) lost.push("Stop");
  t.run(1), t.buttons(), quick(t, 260, 85); if (t.log.sent.at(-1)?.do !== "remind") lost.push("5 minutes");
  t.open("Weekend"), quick(t, 160, 141), t.run(.5); if (t.wasm.where() !== 101) lost.push(["an idea", t.wasm.where()]);
  t.open("Face"), t.open("Food"), quick(t, 160, 200), t.run(.5); if (t.wasm.where() !== 100) lost.push(["the restaurant", t.wasm.where()]);
  t.open("Face"), t.log.sound.length = 0, quick(t, 160, 150); if (t.log.sound.join() !== "pop") lost.push(["the nose", ...t.log.sound]);
  check("a tap that is shorter than one picture counts, too", !lost.length, lost);
}
{
  const t = await boop(); t.message({ t: "plans", rows: [] }), t.message(song(0)), t.run(6);
  let big = 0; for (let i = 0; i < 300; i++) big += t.run(.03) > .4;            // a nod repaints four fifths of the screen
  check("music on the face: it nods, and it also rests", big > 60 && big < 150, big);
}

{
  const t = await boop(), over = [], sky = () => t.pixels().slice(320 * 4 * 4, 320 * 32 * 4).filter((_, i) => i / 4 % 320 > 210), clear = sky();
  for (const f of ["confused", "surprised"]) { t.wasm.act(FEELINGS.indexOf(f), 3); let n = 0; for (let i = 0; i < 60; i++) t.run(.03), n += !sky().every((v, i) => v === clear[i]); if (n) over.push([f, n]); }
  check("the ? and the ! never fly into the temperature", !over.length, over);
}
{
  const t = await boop(), violet = () => {                                      // in the corners with the clock and the temperature
    const p = t.pixels(); let n = 0;
    for (let y = 4; y < 31; y++) for (let x = 0; x < 320; x++) if (x < 58 || x > 248) { const i = (y * 320 + x) * 4; n += p[i + 2] - p[i + 1] > 60; }
    return n;
  };
  t.message({ t: "plans", rows: [] }), t.message(song(0)), t.run(.5);          // the headphones are on
  let hit = 0; for (let i = 0; i < 600; i++) t.run(.03), hit += violet() > 0;
  check("the notes of the music never fly into the clock or the temperature", !hit, hit);
}

// ---------------------------------------------------------------- "how do I make him stop listening?"
{
  const x = await boop(), listens = on => (x.message({ t: "mode", name: on ? "listening" : "idle" }), x.run(on ? .6 : 2)), wrong = [], room = [];
  const corner = () => { const p = x.pixels(); let n = 0; for (let v = 6; v < 36; v++) for (let u = 262; u < 304; u++) if (Math.max(p[(v * 320 + u) * 4], p[(v * 320 + u) * 4 + 1]) < 90) n++; return n; };         // the dark letters of "Stop"
  for (const p of PAGES) {
    x.open(p), x.run(1); const before = x.pixels().slice(); listens(1); const crowd = [0, 2].map(x.wasm.crowd); if (crowd.some(Boolean)) room.push([p, ...crowd]);
    if (p !== "Face" && corner() < 60) wrong.push([p, "no word there", corner()]);
    x.log.heard.length = 0, p === "Face" ? x.tap(200, 214) : x.tap(272, 20); if (`${x.log.heard}` !== "false" || x.page() !== p) wrong.push([p, [...x.log.heard], x.page()]);
    listens(0); if (p === "Trains" && x.page() === p) { let n = 0; const now = x.pixels(); for (let v = 4; v < 40; v++) for (let u = 236; u < 316; u++) if (now[(v * 320 + u) * 4] !== before[(v * 320 + u) * 4]) n++; if (n) wrong.push([p, "the clock did not come back", n]); }
  }
  check("while he listens, every screen has a button that ends it, and afterwards it is gone", !wrong.length, wrong);
  check("and it has room everywhere", !room.length, room);
  x.open("Face"), listens(1); const much = x.run(4), now = () => { const p = x.pixels(); let n = 0; for (let v = 198; v < 230; v++) for (let u = 66; u < 132; u++) if (p[(v * 320 + u) * 4 + 2] - p[(v * 320 + u) * 4] > 60) n++; return n; };
  const heights = new Set(); for (let i = 0; i < 12; i++) x.run(.13), heights.add(now()); check(`the bars in it move, so one sees that he hears (${(much * 100).toFixed(1)} % of the screen a picture)`, heights.size > 3 && much < .25, [[...heights], much]);
}

// ---------------------------------------------------------------- one ruler for all screens
{
  const t = await boop(), off = [];
  // the first and the last column, and the lowest line, of what is drawn in a part of the screen (its first pixel is the paper)
  const ink = (x0, y0, x1, y1, much = 9) => {
    const p = t.pixels(), at = (x, y) => (y * 320 + x) * 4, paper = at(x0, y0), r = [999, -1, -1];
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) if (Math.max(...[0, 1, 2].map(i => Math.abs(p[at(x, y) + i] - p[paper + i]))) > much) r[0] = Math.min(r[0], x), r[1] = Math.max(r[1], x), r[2] = Math.max(r[2], y);
    return r;
  };
  const edges = name => { const [l, r] = ink(0, 100, 314, 230); if (l !== 8 || r !== 311) off.push([name, l, 319 - r]); };        // from 314 on there is the scroll bar
  for (const p of ["Trains", "Weather", "Today", "Weekend"]) t.open(p), edges(p);
  t.buttons(), edges("Timers");
  t.open("Face"), t.drag(160, 5, 160, 90), t.run(.5), edges("panel");
  check("the cards of all screens begin and end 8 pixels from the edge", !off.length, off);
  t.open("Trains");
  const title = ink(64, 4, 200, 38, 60)[2], clock = ink(240, 4, 318, 38, 60)[2]; check("the title and the clock beside it stand on one line", title === clock, [title, clock]);
  t.message({ t: "trains", rows: [{ tag: "B", ink: 0x00843d, to: "Boston College", stop: "Park Street", walk: 0, at: [NOW + 7200] }] }), t.run(1.1);
  t.message({ t: "trains", rows: [{ tag: "B", ink: 0x00843d, to: "Boston College", stop: "Park Street", walk: 0, at: [NOW + 47 * 60 + 40] }] }), t.run(.3);
  const number = ink(204, 64, 268, 112, 120)[2], unit = ink(270, 64, 306, 112, 120)[2]; check("so do the minutes and the word behind them", number === unit, [number, unit]);
}

// ---------------------------------------------------------------- the clock
let wrong = 0;
for (let i = 0; i < 4000; i++) {
  const t = 86400 + Math.floor(i * 1025583.7) % 4102300000, zone = [-18000, -14400, 0, 19800, 46800][i % 5], d = new Date((t + zone) * 1000);
  if (b.wasm.calendar(t, zone) !== d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate()) wrong++;
}
check("4000 dates between 1970 and 2099 are right", wrong === 0, wrong);
