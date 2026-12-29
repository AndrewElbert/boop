// run_page.mjs - runs the program of a page without a browser: node run_page.mjs <page.html> <messages.json>
// Every part of the page is a stand-in that accepts everything. So nobody sees how it looks, but a program that dies at the
// start, at a message of the brain or at a click is found. Prints one line of JSON: {"wrong": [...], "sent": [...], "clicks": n}
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import vm from "node:vm";

const root = join(dirname(fileURLToPath(import.meta.url)), ".."), [page, messages] = process.argv.slice(2);
const html = readFileSync(page, "utf8"), [, kind, code] = html.match(/<script([^>]*)>([\s\S]*?)<\/script>\s*<\/body>/) ?? html.match(/<script([^>]*)>([\s\S]*?)<\/script>/);
const wrong = [], sent = [], handlers = [], timers = [], lines = [], ids = new Map(), known = new Set([...html.matchAll(/\sid="([^"]+)"/g)].map(m => m[1]));
const attempt = (what, f) => { try { return f(); } catch (e) { wrong.push(`${what}: ${e.stack.split("\n").slice(0, 3).join(" ")}`.slice(0, 400)); } };

function any() {
  const kept = new Map(), me = new Proxy(function () {}, {
    get(_, k) {
      if (k === Symbol.toPrimitive) return () => 0;
      if (k === Symbol.iterator) return function* () {};
      if (k === "then") return undefined;
      if (k === "addEventListener") return (type, f) => { typeof f === "function" && handlers.push([type, f]) };
      if (!kept.has(k)) kept.set(k, k === "value" || k === "textContent" ? "2" : k === "length" ? 0 : any());
      return kept.get(k);
    },
    set(_, k, v) { if (/^on[a-z]+$/.test(String(k)) && typeof v === "function") handlers.push([k.slice(2), v]); kept.set(k, v); return true; },
    has: () => true, apply: () => any(), construct: () => any(), deleteProperty: () => true,
  });
  return me;
}
const byId = id => { if (!known.has(id)) return null; if (!ids.has(id)) ids.set(id, any()); return ids.get(id); };          // a wrong name gives nothing, as in a browser
const box = () => { const m = new Map(); return { getItem: k => m.get(k) ?? null, setItem: (k, v) => void m.set(k, String(v)), removeItem: k => void m.delete(k) }; };
const later = (f, ms) => (timers.push(f), timers.length), document = any();
Object.assign(document, { getElementById: byId, querySelectorAll: () => [any(), any()], hidden: false, title: "", visibilityState: "visible" });
const stand = {
  document, localStorage: box(), sessionStorage: box(), location: { hash: "#k=key", pathname: "/", host: "127.0.0.1", protocol: "http:", origin: "http://127.0.0.1", search: "", href: "", reload() {}, replace() {} },
  history: any(), navigator: any(), matchMedia: () => ({ matches: false, addEventListener() {} }), screen: any(), innerWidth: 390, innerHeight: 844, devicePixelRatio: 2, AudioContext: any(), Audio: any(), Image: any(), ImageData: class { constructor(a) { this.data = a; } },
  setTimeout: later, setInterval: later, requestAnimationFrame: later, clearTimeout() {}, clearInterval() {}, cancelAnimationFrame() {}, getComputedStyle: () => any(), scrollTo() {}, alert() {}, confirm: () => true, HTMLElement: class {}, Element: class {}, Node: class {}, Event: class {}, ResizeObserver: any(),
  addEventListener: (type, f) => { typeof f === "function" && handlers.push([type, f]) }, removeEventListener() {},
  fetch: async url => { const data = readFileSync(join(root, "boop/web", String(url).split("/").pop())); return { ok: true, status: 200, arrayBuffer: async () => data.buffer.slice(data.byteOffset, data.byteOffset + data.length), json: async () => ({}), text: async () => "" }; },
  WebSocket: Object.assign(class { constructor(url) { lines.push(this); this.readyState = 1; } send(text) { sent.push(JSON.parse(text)); } close() {} addEventListener(type, f) { this["on" + type] = f; } }, { OPEN: 1 }),
};
stand.window = stand.self = globalThis;
for (const [name, value] of Object.entries(stand)) Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
process.on("unhandledRejection", e => wrong.push("later: " + (e?.stack ?? e).toString().slice(0, 400)));

if (/module/.test(kind)) {
  const file = join(dirname(messages), "page.mjs"), at = name => pathToFileURL(join(root, name)).href;
  writeFileSync(file, code.replace('"/boop.js"', `"${at("boop/web/boop.js")}"`).replace('"/boop-sample.js"', `"${at("boop/tools/sample.mjs")}"`));
  try { await import(pathToFileURL(file).href); } catch (e) { wrong.push("start: " + e.stack.slice(0, 400)); }
} else attempt("start", () => vm.runInThisContext(code, { filename: page }));

const turn = n => { for (let i = 0; i < n; i++) for (const f of timers.splice(0)) attempt("a timer", () => typeof f === "function" && f(performance.now() + i * 33)); };
turn(3);
const line = lines.at(-1);
if (!line) wrong.push("it does not call the brain");
else {
  attempt("connected", () => line.onopen?.({}));
  for (const m of JSON.parse(readFileSync(messages, "utf8"))) attempt("message " + (m.type ?? m.t), () => line.onmessage({ data: JSON.stringify(m) })), turn(2);
}
let clicks = 0;
for (const [type, f] of [...handlers]) if (/^(click|submit|input|change|pointerdown|pointermove|pointerup|keydown|toggle)$/.test(type)) clicks++, attempt("a " + type, () => f(Object.assign(any(), { key: "Enter", clientX: 100, clientY: 100, pointerId: 1 }))), turn(1);
await new Promise(done => setImmediate(done));
if (line) attempt("the line breaks", () => line.onclose?.({ code: 1006 })), turn(2);
console.log(JSON.stringify({ wrong: [...new Set(wrong)], sent, clicks }));
process.exit(0);
