// music.mjs - a song with its cover, a calm sound, a wish, and what happens without the Mac. A part of ../check.mjs, and it also runs alone
import { boop, calm, check, cover, FEELINGS, NOW, QUIET, song } from "./tool.mjs";

const at = (b, x, y) => [...b.pixels().slice((y * 320 + x) * 4, (y * 320 + x) * 4 + 3)], like = (a, b, far = 12) => a.every((v, i) => Math.abs(v - b[i]) <= far);
const part = (b, x0, y0, x1, y1) => { const p = b.pixels(), out = []; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) out.push(p[(y * 320 + x) * 4], p[(y * 320 + x) * 4 + 1], p[(y * 320 + x) * 4 + 2]); return out; };
const same = (a, b) => a.every((v, i) => v === b[i]), CREAM = [255, 240, 221], PINK = [255, 127, 178], TEAL = [63, 217, 176];
const filled = (b, ink) => { let n = 0; for (let x = 122; x < 310; x++) n += like(at(b, x, 143), ink, 24); return n; };                // how long the bar is
const heard = b => { b.run(.2); return b.log.sent.splice(0); };
const open = async (...messages) => { const b = await boop(); b.open("Music"); for (const m of messages) b.message(m); b.run(1), b.log.sent.length = 0; return b; };

{
  const b = await open(cover(0), song(0)), KEYS = { back: 95, pause: 161, next: 226 };
  const did = Object.entries(KEYS).map(([act, x]) => (b.tap(x, 206), [act, heard(b)]));
  check("back, pause and next: one command each", did.every(([act, sent]) => sent.length === 1 && sent[0].do === "music" && sent[0].act === act), did);
  b.tap(286, 206), b.tap(286, 206), b.tap(286, 206), b.tap(33, 206); const loud = heard(b);
  check("three quick taps on plus are three steps, and minus takes one back", JSON.stringify(loud.map(m => m.level)) === "[0.6,0.7,0.8,0.7]" && loud.every(m => m.do === "volume"), loud);
  const level = filled(b, TEAL); b.run(2);
  check("the bar shows how loud it is, and then the song again", Math.abs(level - 188 * .7) < 6 && filled(b, TEAL) === 0 && filled(b, PINK) > 40, [level, filled(b, TEAL), filled(b, PINK)]);
  b.tap(60, 120); const on = heard(b); b.message(song(0, 0)), b.run(.3), b.tap(60, 120); const off = heard(b);
  check("the cover is a button: it stops the song, and lets it go on", on[0]?.act === "pause" && off[0]?.act === "play", [on, off]);
  b.drag(60, 120, 60, 170), b.drag(161, 206, 161, 150); check("a finger that slides off presses nothing", !heard(b).length && b.page() === "Music", b.page());
  const sent = b.run(8); check(`a song costs little: ${(sent * 100).toFixed(1)} % of the screen a picture`, sent < .06 && b.page() === "Music", sent);
  b.tap(60, 25), b.run(.4); check("the face over the cover goes home, like everywhere", b.page() === "Face", b.page());
}
{
  const b = await open(cover(0), song(0, 1, 47)), first = filled(b, PINK);
  b.later(60); const later = filled(b, PINK); b.later(900); const end = filled(b, PINK);
  check("the bar grows with the song, and never past its end", Math.abs(first - 188 * 48 / 163) < 6 && Math.abs(later - 188 * 108 / 163) < 6 && end > 183, [first, later, end]);
  b.message(song(0, 0, 80)), b.run(1); const still = filled(b, PINK); b.later(300);
  check("paused: the bar waits", Math.abs(still - 188 * 80 / 163) < 6 && filled(b, PINK) === still, [still, filled(b, PINK)]);
}
{
  const b = await open(song(0)), black = [35, 40, 69];
  const record = like(at(b, 25, 110), black, 40) && like(at(b, 48, 110), PINK, 40), seen = [at(b, 25, 110), at(b, 48, 110)];
  b.message(cover(1)), b.run(.5); const other = like(at(b, 25, 110), black, 40);
  b.message(cover(0)), b.message(song(0)), b.run(1); const gold = at(b, 61, 88), corner = at(b, 14, 63);
  check("no picture yet: a record turns. The picture of another song does not count", record && other, seen);
  check("then the cover is there, with round corners", like(gold, [255, 210, 87], 14) && like(corner, CREAM), [gold, corner]);
  b.message({ ...cover(0), px: "AAAA" }), b.run(.3); check("a broken picture is no picture", like(at(b, 25, 110), black, 40), at(b, 25, 110));
  b.message(cover(0)), b.run(1); const before = part(b, 122, 40, 300, 130); b.message(song(1)), b.run(.3);
  check("the next song: its name is there at once, and the old cover is gone", !same(before, part(b, 122, 40, 300, 130)) && !like(at(b, 61, 88), gold), at(b, 61, 88));
}
{
  const b = await open(QUIET), words = () => part(b, 0, 86, 320, 126), question = words();
  b.tap(60, 150); const sent = heard(b), thinks = b.feels(), looking = words();
  check("a wish: it asks for it, thinks, and says that it looks", sent.length === 1 && sent[0].what === "my gym mix" && thinks === "thinking" && !same(question, looking), [sent, thinks]);
  b.message({ t: "note", text: "I can't find that on Spotify." }), b.run(.3); const sorry = words(), feels = b.feels(); b.run(7);
  check("it did not work: it says why, looks sad, and then asks again", !same(sorry, looking) && !same(sorry, question) && feels === "sad" && same(words(), question), feels);
  b.tap(60, 150), b.message(song(0)), b.run(.4); check("it worked: a happy face", b.feels() === "happy", b.feels());
  b.log.sent.length = 0, b.wasm.shake(); const next = heard(b); b.message(QUIET), b.run(.4), b.wasm.shake(); const any = heard(b);
  check("a shake is the next song. When nothing plays, Boop picks something", next[0]?.act === "next" && ["my gym mix", "dinner", "jazz", "throwback", "rain", "fireplace"].includes(any[0]?.what), [next, any]);
  b.message(calm("Rain")), b.run(2), b.wasm.shake(); check("rain has no next one: a shake makes it dizzy, as always", !heard(b).length && b.feels() === "woozy", b.feels());
  b.run(4), b.open("Music"), b.log.sent.length = 0, b.tap(160, 206); const stop = heard(b); check("a calm sound: one button stops it", stop.length === 1 && stop[0].act === "stop", stop);
}
{
  const b = await boop(), chip = () => at(b, 160, 202), nods = () => { let n = 0; for (let i = 0; i < 480; i++) n += b.run(.03) > .6; return n; };             // in 16 seconds: eight beats of nodding, eight of listening
  b.message({ t: "plans", rows: [] }), b.run(.3); const none = chip(), signs = [], moves = [];
  for (const m of [song(0, 0), song(0), calm("Rain")]) b.message(m), b.run(1), signs.push(!same(chip(), none)), moves.push(nods());
  check("on the face: a song has a sign and makes it nod, a paused one does neither, and nobody nods to the rain", `${signs}` === "false,true,true" && moves[0] === 0 && moves[1] > 120 && moves[2] < moves[1] / 2, [signs, moves]);
  b.open("Music"), b.message(song(0)), b.message({ t: "bye" }); const old = part(b, 122, 40, 300, 130);
  for (let i = 0; i < 6; i++) b.run(2), b.wasm.touch(5, 236, 1), b.run(.05), b.wasm.touch(5, 236, 0);
  b.log.sent.length = 0; for (const x of [33, 95, 161, 226, 286]) b.tap(x, 206); b.tap(60, 120);
  const gone = [b.page(), !same(old, part(b, 122, 40, 300, 130)), heard(b), nods()];                       // the one big change is the way back to the face
  check("without the Mac the song is gone, and no button promises anything", gone[0] === "Music" && gone[1] && !gone[2].length && gone[3] < 20, gone);
}
