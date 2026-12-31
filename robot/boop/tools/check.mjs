// check.mjs - tests Boop's screen program without a screen. It plays with the same boop.wasm that the preview uses:
// fingers, petting, messages (good and broken), many screen changes.
//   node check.mjs                  everything. Prints only what is WRONG, and one line at the end
//   node check.mjs hands weekend    only these parts (the files in checks/)
//   node check.mjs --all            also every check that is good
//   node check.mjs messages.json    with the messages of a real brain (tests/test_panel.py does that)
// The parts do not need each other, so three of them run at the same time.
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url)), PARTS = ["nap", "sleep", "limits", "everyday", "weekend", "hands", "words", "music", "robot", "head", "eyes", "drawing", "dance"];
const asked = process.argv.slice(2), files = asked.filter(w => w.endsWith(".json")), chosen = PARTS.filter(p => asked.includes(p));
const strange = asked.filter(w => w !== "--all" && !files.includes(w) && !PARTS.includes(w));
if (strange.length) console.log(`There is no part "${strange[0]}". The parts: ${PARTS.join(", ")}`), process.exit(2);
const run = name => new Promise(done => {
  const p = spawn(process.execPath, [join(here, "checks", name + ".mjs"), ...files]);
  let said = "";
  for (const out of [p.stdout, p.stderr]) out.setEncoding("utf8"), out.on("data", d => said += d);
  p.on("close", code => done({ name, code, said }));
});

let bad = 0, good = 0;
const left = chosen.length ? chosen : [...PARTS], count = (said, word) => said.split("\n").filter(l => l.startsWith(word)).length;
await Promise.all([1, 2, 3].map(async () => {
  while (left.length) {
    const { name, code, said } = await run(left.shift()), wrong = count(said, "WRONG "), ok = count(said, "ok ");
    process.stdout.write(asked.includes("--all") ? said : said.split("\n").filter(l => l && !l.startsWith("ok ")).map(l => l + "\n").join(""));
    if ((code && !wrong) || !ok) bad++, console.log(`WRONG the part "${name}" did not come to its end`);
    bad += wrong, good += ok;
  }
}));
console.log(bad ? `${bad} WRONG` : `ALL GOOD (${good} checks)`);
process.exit(bad ? 1 : 0);
