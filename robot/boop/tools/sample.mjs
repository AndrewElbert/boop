// sample.mjs - a made-up afternoon in Boston, to look at all screens without the brain and for the tests. Nothing in here is real.
export const NOW = Date.UTC(2026, 11, 29, 21, 45, 12) / 1000;                      // Tuesday, December 29, 4:45 PM in Boston
const HOUR = 3600, min = m => NOW + m * 60, at = (days, h, m = 0) => Date.UTC(2026, 11, 29 + days, h + 5, m) / 1000;

export const SPOTS = [
  ["Mama Lin's Back Room", "Chinatown", "Hand-pulled noodles", "noodles", "$", "Cumin lamb noodles, extra chili oil", "Fri until 11 PM", "Chinatown, 3\u00a0min"],
  ["The Taco Basement", "East Boston", "Tacos", "taco", "$", "Three al pastor and a green salsa", "Sat until 10 PM", "Maverick, 4\u00a0min"],
  ["Uncle Joe's Counter", "Dorchester", "Roast beef sandwiches", "sandwich", "$$", "A three-way on an onion roll", "Sat until 9 PM", "Fields Corner, 6\u00a0min"],
].map(([name, area, food, dish, price, order, when, way]) => ({ name, area, food, dish, price, order, when, way, link: "https://maps.google.com/?q=" + name.replace(/[^A-Za-z]+/g, "+") + "+Boston" }));

// ---------------------------------------------------------------- three made-up songs. Their album covers are drawn here, point by point
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * Math.max(0, Math.min(1, t))), hex = n => [n >> 16, n >> 8 & 255, n & 255];
const disc = (x, y, cx, cy, rx, ry = rx, turn = 0) => { const dx = x - cx, dy = y - cy, c = Math.cos(turn), s = Math.sin(turn); return Math.hypot((dx * c + dy * s) / rx, (dy * c - dx * s) / ry) < 1; };
const ART = [
  (x, y) => {                                                                       // a dog in the sun
    let c = Math.floor((Math.atan2(y - 52, x - 48) / Math.PI + 1) * 9) % 2 ? hex(0xff8f5a) : hex(0xffa968);
    for (const [cx, cy, rx, ry, turn, ink] of [[48, 54, 33, 33, 0, 0xffd257], [19, 50, 10, 24, .25, 0xd98a2b], [77, 50, 10, 24, -.25, 0xd98a2b], [48, 66, 17, 14, 0, 0xfff0dd], [48, 78, 6, 9, 0, 0xff7fb2], [48, 70, 12, 5, 0, 0xfff0dd],
      [35, 47, 5, 6, 0, 0x232845], [61, 47, 5, 6, 0, 0x232845], [37, 45, 1.8, 1.8, 0, 0xffffff], [63, 45, 1.8, 1.8, 0, 0xffffff], [48, 60, 6.5, 4.6, 0, 0x232845]]) if (disc(x, y, cx, cy, rx, ry, turn)) c = hex(ink);
    return c;
  },
  (x, y) => {                                                                       // a paper boat under the moon
    let c = mix(hex(0x161b45), hex(0x5a3a8e), y / 70);
    if (disc(x, y, 70, 24, 13)) c = hex(0xf4e9b8);
    if (disc(x, y, 64, 20, 11)) c = mix(hex(0x161b45), hex(0x5a3a8e), y / 70);
    if (y < 62 && y > 62 - 26 * (1 - Math.abs(x - 40) / 14)) c = x < 40 ? hex(0xffffff) : hex(0xc4d1ff);
    if (y >= 56 && y < 70 && Math.abs(x - 40) < 26 - (y - 56) * .8) c = hex(0xdce3f5);
    [[64, .13, 0x2f8f9e], [74, .17, 0x24708a], [84, .11, 0x1a5273]].forEach(([at, w, ink], i) => { if (y > at + 3 * Math.sin(x * w + i * 2)) c = hex(ink); });
    return c;
  },
  (x, y) => {                                                                       // circles and stripes
    let c = hex(0x3fd9b0);
    if (disc(x, y, 0, 96, 70)) c = Math.floor(Math.hypot(x, y - 96) / 10) % 2 ? hex(0xfff0dd) : hex(0xff6666);
    if (disc(x, y, 68, 28, 18)) c = hex(0x232845);
    if (disc(x, y, 68, 28, 8)) c = hex(0xffd257);
    return c;
  },
];
export const SONGS = [["Golden Retriever Energy", "The Zoomies", 163], ["Window Seat", "Paper Boats", 214], ["Socks on the Radiator", "Moth Committee and Friends", 187]];
export function cover(n) {
  const px = new Uint8Array(96 * 96 * 2);
  for (let y = 0; y < 96; y++) for (let x = 0; x < 96; x++) {
    const c = [0, 0, 0];
    for (const dx of [.17, .5, .83]) for (const dy of [.17, .5, .83]) ART[n](x + dx, y + dy).forEach((v, i) => c[i] += v / 9);
    const v = Math.round(c[0] * 31 / 255) << 11 | Math.round(c[1] * 63 / 255) << 5 | Math.round(c[2] * 31 / 255);
    px[(y * 96 + x) * 2] = v & 255, px[(y * 96 + x) * 2 + 1] = v >> 8;
  }
  let text = "";
  for (let i = 0; i < px.length; i += 4096) text += String.fromCharCode(...px.subarray(i, i + 4096));
  return { t: "cover", id: "cover" + n, px: btoa(text) };
}
const CHOICE = [["my gym mix", "Gym mix", 0], ["dinner", "Dinner", 0], ["jazz", "Jazz", 0], ["throwback", "Throwback", 0], ["rain", "Rain", 1], ["fireplace", "Fireplace", 1]].map(([say, name, calm]) => ({ say, name, calm }));
export const QUIET = { t: "music", kind: "", name: "", by: "", playing: 0, began: 0, at: 0, length: 0, cover: "", volume: 50, hint: "", picks: CHOICE };
export const song = (n, playing = 1, at = 47, now = NOW) => ({ ...QUIET, kind: "s", name: SONGS[n][0], by: SONGS[n][1], playing, began: playing ? Math.round(now) - at : 0, at: playing ? 0 : at, length: SONGS[n][2], cover: "cover" + n });
export const calm = name => ({ ...QUIET, kind: "c", name, playing: 1 });

// the only real thing in here: Rabindranath Tagore, Stray Birds 235, printed in 1916
export const WORDS = { t: "words", id: "sample", say: "Do not say, \u201cIt is morning,\u201d and dismiss it with a name of yesterday. See it for the first time as a new-born child that has no name.", by: "Rabindranath Tagore",
  note: "poet from Bengal, Nobel Prize 1913", why: "Tuesday, a day for courage", goal: "Do one thing as if it were the very first time: open the curtain, taste the coffee, say hello.", good: "you", done: 0, stars: 12, day: at(0, 4), seen: 1, moon: 246 };

export const OTHERS = [
  { id: "sample2", say: "Only that day dawns to which we are awake. There is more day to dawn. The sun is but a morning star.", by: "Henry David Thoreau", note: "lived in the woods near Boston", goal: "Do one ordinary thing wide awake today: a whole breakfast, a walk or a shower, without your phone.", good: "you" },
  { id: "sample3", say: "What wisdom can you find that is greater than kindness?", by: "Jean-Jacques Rousseau", note: "thinker from Geneva, 1762", goal: "When you have to choose today between being right and being kind, be kind.", good: "world" },
];

export const SAMPLE = [
  { t: "hello", zone: -5 * HOUR },
  { t: "sky", now: 36, more: "feels like 29°", high: 41, low: 30, rain: 70, code: 61, night: 0, text: "light rain", place: "Boston", say: "Rain until about 8 PM", brief: "Rain until 8 PM", take: "umbrella",
    rows: [[17, 36, 70, 61], [19, 35, 60, 61], [21, 34, 20, 3], [23, 32, 5, 2], [25, 31, 0, 0], [27, 30, 0, 71]].map(([h, temp, rain, code]) => ({ at: at(0, h), temp, rain, code, night: h > 17 })) },
  { t: "trains", rows: [
    { tag: "B", ink: 0x00843d, to: "Boston College", stop: "Park Street", walk: 6, at: [min(10.4), min(19), min(28)] },
    { tag: "RL", ink: 0xda291c, to: "Alewife", stop: "Harvard", walk: 0, at: [min(3), min(11), min(20)] },
    { tag: "BL", ink: 0x003da5, to: "Wonderland", stop: "State", walk: 9, at: [min(5), min(14)] }] },
  { t: "plans", rows: [
    { at: at(0, 8, 30), what: "Stand-up", kind: "e" }, { at: min(35), what: "Dentist", kind: "e" }, { at: at(0, 19), what: "Call grandma", kind: "r" },
    { at: at(0, 20), what: "Trash and recycling", kind: "c", all: 1 }, { at: at(1, 7, 15), what: "Alarm", kind: "a" }, { at: at(2, 12), what: "New Year's Eve", kind: "b", all: 1 }] },
  { t: "timers", rows: [], calm: "Be here now." },
  { t: "out", title: "This weekend",
    spot: SPOTS[0],
    rows: [
      ["fireworks", 2, 18, 0, "First Night: ice sculptures, music and fireworks", "Copley Square", "", "free", "all ages", "Copley, 1\u00a0min"],
      ["drinks", 3, 17, 30, "Hot Cider Happy Hour", "The Copper Kettle", "5 Mill Lane", "", "21+", "Haymarket, 3\u00a0min"],
      ["party", 3, 21, 0, "Big Hair, Don't Care: 80s Night", "The Blue Door", "12 Harbor Street", "$10", "21+", "Harvard Ave, 4\u00a0min"],
      ["market", 4, 11, 0, "Winter Market", "Old Dock Hall", "1 Pier Road", "free", "all ages", "Aquarium, 5\u00a0min"],
      ["comedy", 4, 20, 0, "Late Night Laughs", "The Cellar", "40 River Street", "$15", "18+", "Central, 6\u00a0min"],
      ["music", 4, 21, 0, "Three Bands in a Basement", "Lantern Room", "88 Elm Street", "$12", "21+", "Davis, 2\u00a0min"],
      ["sports", 5, 14, 0, "Skating under the Lights", "Harbor Rink", "", "$8", "all ages", "State, 7\u00a0min"],
      ["quiz", 5, 19, 0, "Trivia Sunday", "A Pub", "3 Union Square", "", "", "Union Square, 4\u00a0min"],
    ].map(([kind, d, h, m, title, place, address, price, ages, way]) => ({ kind, at: at(d, h, m), title, place, address, price, ages, way, link: "https://example.com/tickets/" + title.toLowerCase().replace(/[^a-z0-9]+/g, "-") })) },
  QUIET,
  { t: "notices", rows: [] },
  WORDS,
  { t: "mail", id: "" },
];
export const TROUBLE = { t: "notices", rows: [{ kind: "weather", title: "Winter Storm Watch", text: "Friday 6 PM until Saturday noon", bad: 1 }, { kind: "trains", title: "Trains", text: "Shuttle buses replace trains on one part of the line this evening.", bad: 1 }] };
export const TIMERS = { t: "timers", rows: [{ id: "t1", what: "Pasta", at: NOW + 272, made: NOW - 208, kind: "timer" }, { id: "t2", what: "Laundry", at: NOW + 1900, made: NOW - 100, kind: "timer" }, { id: "a1", what: "Alarm", at: at(1, 7, 15), made: NOW - 9000, kind: "alarm" }] };

// somebody who smiles, as robot/portrait.py sends it. The Mac drew this person itself (robot/practice.py): it is nobody
export const DRAWING = String.raw`a,*,.D>/NP0S<1R=2KR39X3DZ39A2K%1VY0R'/M/.=-+[Pa:1;8O:7.V5RM5+O4C=4'?2V,1KN-I+,U/)WR(1>&IR%:+$W4$WJ%F1&PT((#)8&*MJ-K*.3N/=Y1G134G49<4P#59*63'5[@5V2b,.;,#2+VM,)%,9Zc,9L,E%,??e,4,,40b+4M+)G+$,+$3+/Hb,:7,)D+W;,$*,/;c,@%,@),:De,/3,/6b+/Y+$S*X8+%)+6'c/=$/SH/=6c-ZW.YZ/=$f01<1%31FT1WB1L-1*906:f06:0<601<b06<0L[0X51%$0X?0GN019c)RA)13),#)7=)Y>d)WS&>I%V)*F+d+?H%?N%:0)G0d)AK%)?%/,)G8d)AR%)F%$()1(d)+C%/8%)R(N/d)+J%5)%/D(SYd)1<%51%@A(HUd)&8%KQ&)4(I$d),)&#N&:1)1Od),1&4K&@#)&Kd)BQ&V>'3Z)=3d)BY'P''UM)=:)SV(D%(>?*&-*M>),Qd+61*&9*MJ+LMd6.$6[)7>-6(4d6-R7TG87K637d6-G8SO9106-Bd6IF9M4:*N6-7d5J':;C:A(5OFd536:;7:;3532d4O[:5B:;'4UAd4[&:@F::U5O&d5TD::P:5'6BXd6,4::E:@*6H9d6,):4P::56H-d6+W:?T::*6B8d6&(:?H:447*Zd4T35=(d61,:9S:?88$?d4T(:9G:9C8W$d57':3R:979E356U:>Vd5GE:9'd6*E:8Ud65H:3'd7#W:2Td7.[:=Xd74<:8*d7V&:7Wd89%:2)d8U%:=-d9=G:78g.C0.C:g.>=.>G`;
