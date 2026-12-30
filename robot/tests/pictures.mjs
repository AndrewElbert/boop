// pictures.mjs - pictures of pages, taken by the Chrome of this Mac without a window. It waits for each page to be ready, so the pictures show what a person would see.
//
//   node tests/pictures.mjs DIR --states [NAME ...]          the situations of the window about Boop (it starts tests/monitor_states.py for as long as it needs it)
//   node tests/pictures.mjs DIR name=URL [name=URL ...]      any other page
//   --size 384x560    --night    --click SELECTOR (may stand there more than once)    --wait MILLISECONDS after the clicks    --run "SOME SCRIPT" in the page, before the clicks
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2), here = dirname(fileURLToPath(import.meta.url)), out = args.shift(), clicks = [], pages = [], names = [];
let [w, h] = [384, 560], night = false, wait = 400, run = "", states = false, server = null;
while (args.length) {
  const a = args.shift();
  if (a === "--size") [w, h] = args.shift().split("x").map(Number);
  else if (a === "--night") night = true;
  else if (a === "--click") clicks.push(args.shift());
  else if (a === "--wait") wait = Number(args.shift());
  else if (a === "--run") run = args.shift();
  else if (a === "--states") states = true;
  else if (a.includes("=")) pages.push([a.slice(0, a.indexOf("=")), a.slice(a.indexOf("=") + 1)]);
  else names.push(a);
}
if (!out || !states && !pages.length) console.log("How to call it stands at the top of this file."), process.exit(1);
mkdirSync(out, { recursive: true });
if (states) {
  run = "began -= 2e5, paint();" + run;                                               // as if it had been open for a while: in the first two minutes it says "One moment"
  const python = [join(here, "../.venv/bin/python"), join(homedir(), "homelab/robot/.venv/bin/python")].find(existsSync);
  server = spawn(python, [join(here, "monitor_states.py")], { stdio: ["ignore", "pipe", "inherit"] });
  const all = await new Promise(ok => { let t = ""; server.stdout.on("data", d => { t += d; if (t.includes("k=rough\n")) ok(t.trim().split("\n")); }); server.on("exit", () => ok([])); });
  for (const url of all) { const name = url.split("k=")[1]; if (!names.length || names.includes(name)) pages.push([name, url]); }
}
const home = mkdtempSync(join(tmpdir(), "pictures-"));
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--remote-debugging-port=0", "--user-data-dir=" + home, "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const door = await new Promise((ok, no) => { let t = ""; chrome.stderr.on("data", d => { t += d; const m = t.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); setTimeout(() => no(new Error("Chrome did not start: " + t)), 20000).unref(); });
const line = new WebSocket(door), open = new Map(), errors = new Set(), sleep = ms => new Promise(ok => setTimeout(ok, ms));
await new Promise(ok => line.onopen = ok);
let id = 0;
line.onmessage = e => {
  const m = JSON.parse(e.data);
  if (open.has(m.id)) open.get(m.id)(m.result || {}), open.delete(m.id);
  else if (m.method === "Runtime.exceptionThrown") errors.add(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
};
const cmd = (method, params = {}, sessionId) => new Promise(ok => { open.set(++id, ok), line.send(JSON.stringify({ id, method, params, sessionId })); });
let turn = Promise.resolve();                                                         // one picture after the other: a page in the back is not drawn
async function one([name, url]) {
  const { targetId } = await cmd("Target.createTarget", { url: "about:blank" }), { sessionId: s } = await cmd("Target.attachToTarget", { targetId, flatten: true });
  const ask = async x => { const r = await cmd("Runtime.evaluate", { expression: x, returnByValue: true }, s); if (r.exceptionDetails) errors.add(name + ": " + (r.exceptionDetails.exception?.description || r.exceptionDetails.text)); return r.result?.value; };
  await cmd("Runtime.enable", {}, s), await cmd("Page.enable", {}, s);
  await cmd("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: false }, s);
  await cmd("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: night ? "dark" : "light" }] }, s);
  await cmd("Page.navigate", { url }, s);
  for (let i = 0; i < 50 && !await ask("document.readyState === 'complete' && (typeof story === 'undefined' || !!story && !!now)"); i++) await sleep(100);
  if (run) await ask(run);
  for (const c of clicks) await ask(`document.querySelector(${JSON.stringify(c)}).click()`), await sleep(200);
  await sleep(wait);
  const mine = turn; let done; turn = new Promise(ok => done = ok); await mine;
  await cmd("Page.bringToFront", {}, s), await sleep(250);
  writeFileSync(join(out, name + ".png"), Buffer.from((await cmd("Page.captureScreenshot", { format: "png" }, s)).data, "base64")), done();
  await cmd("Target.closeTarget", { targetId });
}
const rest = [...pages];
await Promise.all([1, 2, 3].map(async () => { while (rest.length) await one(rest.shift()); }));
for (const e of errors) console.log("WRONG", e);
console.log(pages.length + " pictures in " + out);
line.close(), chrome.kill(), server && server.kill();
await sleep(300), rmSync(home, { recursive: true, force: true });
process.exit(errors.size ? 1 : 0);
