// boop.js - starts boop.wasm: the same C++ that will run on Boop, compiled for browsers. Used by the preview page and by the tests in Node.
export const FEELINGS = ["neutral", "happy", "laughing", "funny", "sad", "angry", "crying", "loving", "embarrassed", "surprised", "shocked", "thinking", "winking", "cool", "relaxed",
  "delicious", "kissy", "confident", "sleepy", "silly", "confused", "listening", "asleep", "bliss", "ouch", "booped", "woozy", "yawning", "proud"];
export const PAGES = ["Face", "Words", "Trains", "Weather", "Today", "Timers", "Weekend", "Food", "Music"];

export const HIDDEN = ["Dance", "Drawing"];           // screens that no finger finds
export const DANCES = ["renegade", "corvette", "crank"];
export const DREAMS = ["train", "sheep", "duck", "pizza", "space"];

export async function load(bytes, host = {}, seed = 7) {
  let wasm;
  const text = (at, size) => new TextDecoder().decode(new Uint8Array(wasm.memory.buffer, at, size));
  // the few system calls that a C library expects: a clock, random numbers, and somewhere to print
  const system = {
    fd_write(fd, list, count, done) {
      const view = new DataView(wasm.memory.buffer);
      let all = "", size = 0;
      for (let i = 0; i < count; i++) {
        const at = view.getUint32(list + i * 8, true), n = view.getUint32(list + i * 8 + 4, true);
        all += text(at, n), size += n;
      }
      view.setUint32(done, size, true);
      console.log(all.trimEnd());
      return 0;
    },
    clock_time_get(id, precision, at) { new DataView(wasm.memory.buffer).setBigUint64(at, BigInt(Date.now()) * 1000000n, true); return 0; },
    proc_exit(code) { throw new Error("boop.wasm stopped with code " + code); },
  };
  const wasi = new Proxy(system, { get: (o, name) => o[name] ?? (() => 8) });          // everything else: "bad file"
  const boop = {
    send: (at, n) => host.send?.(JSON.parse(text(at, n))),
    listen: on => host.listen?.(!!on),
    light: percent => host.light?.(percent),
    sound: (at, n) => host.sound?.(text(at, n)),
    keep: (at, n, value) => host.keep?.(text(at, n), value),
    menu: () => host.menu?.(),
  };
  const module = await WebAssembly.compile(bytes);
  const wants = {};
  for (const { module: from, name } of WebAssembly.Module.imports(module)) (wants[from] ??= {})[name] = from === "boop" ? boop[name] : wasi[name];
  wasm = (await WebAssembly.instantiate(module, wants)).exports;
  wasm._initialize?.();
  wasm.start(seed);
  return {
    wasm,
    message(m) {
      const data = new TextEncoder().encode(JSON.stringify(m)), at = wasm.room(data.length);
      new Uint8Array(wasm.memory.buffer).set(data, at);
      return !!wasm.message(at, data.length);
    },
    pixels: () => new Uint8ClampedArray(wasm.memory.buffer, wasm.pixels(), 320 * 240 * 4),
  };
}
