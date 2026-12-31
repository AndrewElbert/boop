"""Tests that android/README.md, from which somebody will build the phone app, says what remote.py does: every command and its fields,
every field of welcome and state, every example, and the practice server with its key. Uses a free port, no robot, no sound, no internet.
Run: ~/homelab/robot/.venv/bin/python tests/test_phone_doc.py"""
import asyncio, inspect, json, re, select, socket, subprocess, sys, time
from pathlib import Path
from pretend import check, done                                  # comes first: nobody here finds the real data
import remote
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
ANDROID = Path(__file__).resolve().parent.parent / "android"
DOC, FREE = (ANDROID / "README.md").read_text("utf-8"), {"lists": "lists.<name>", "colours": "colours.<name>"}      # FREE: here the names are data


def paths(value, at=""):
    """{"a": {"b": [{"c": 1}]}} -> a, a.b, a.b[].c: the way the document writes a field."""
    out = {at} if at else set()
    if isinstance(value, dict):
        for k, v in value.items():
            out |= paths(v, FREE.get(at) or (at + "." if at else "") + k)
    for v in value if isinstance(value, list) else []:
        out |= {p for p in paths(v, at + "[]") if p != at + "[]"}
    return out


def read(text):
    """The JSON in a block: one large message, or one in each line."""
    try:
        return [json.loads(text)]
    except ValueError:
        return [json.loads(line) for line in text.strip().splitlines()]


# ---------------------------------------------------------------- the document and the code
blocks, broken = [], ""
for text in re.findall(r"```json\n(.*?)```", DOC, re.S):
    try:
        blocks += read(text)
    except ValueError as e:
        broken = "%s in: %s" % (e, text[:80])
check("every JSON block can be read", blocks and not broken, broken)
rows, broken = [], ""
for text in re.findall(r'`(\{"do".*?\})`', DOC):
    try:
        rows.append(json.loads(text))
    except ValueError:
        broken = text
check("every example of a command can be read", rows and not broken, broken)

real = {n[3:]: inspect.getsource(f) for n, f in inspect.getmembers(remote.Remote, inspect.isfunction) if n.startswith("do_")}
named = {r["do"] for r in rows} | set(re.findall(r'"do": "(\w+)"', DOC))
check("no command is missing in the document", not set(real) - named, sorted(set(real) - named))
check("no command in the document is made up", not named - set(real), sorted(named - set(real)))
for name in sorted(set(real) & named):
    limits, numbers = dict(re.findall(r'_words\(m, "(\w+)", (\d+)\)', real[name])), {k: (float(a), float(b)) for k, a, b in re.findall(r'_number\(m, "(\w+)", ([^,]+), ([^,)]+)', real[name])}
    wants, mine = {*limits, *numbers, *re.findall(r'm\.get\("(\w+)"', real[name])}, [r for r in rows if r["do"] == name]
    lines = "\n".join(line for line in DOC.splitlines() if line.startswith('| `{"do": "%s"' % name))
    shown = {k for r in mine for k in r} - {"do"}
    check("%s: its fields and their limits" % name, shown <= wants and all("`%s`" % w in lines for w in wants) and all(re.search(r"`%s`[^|.]*? %s\b" % (k, n), lines) for k, n in limits.items())
          and all("`%s` %g to %g" % (k, a, b) in lines for k, (a, b) in numbers.items() if b < 1e6), "in the code: %s with the limits %s %s, in the examples: %s" % (sorted(wants), limits, numbers, sorted(shown)))
    check("%s: its examples fit" % name, all(isinstance(r.get(k, a), (int, float)) and a <= r.get(k, a) <= b for r in mine for k, (a, b) in numbers.items()) and all(len(r.get(k, "")) <= int(n) for r in mine for k, n in limits.items()), mine)


# ---------------------------------------------------------------- the practice server, with the key from the document
async def talk(port, key):
    async def hello(key, role="phone"):
        ws = await connect("ws://127.0.0.1:%d/live" % port, max_size=None)
        await ws.send(json.dumps({"key": key, "role": role}))
        return ws

    async def refused():
        ws = await hello("not the key")
        try:
            await asyncio.wait_for(ws.recv(), 10)
        except ConnectionClosed:
            return ws.close_code
    away, ws, notes, state = asyncio.ensure_future(refused()), await hello(key), [], {}
    welcome, first = json.loads(await ws.recv()), json.loads(await ws.recv())
    check("welcome comes first, then state", (welcome["type"], first["type"]) == ("welcome", "state"), (welcome["type"], first["type"]))

    async def until(right, seconds):
        end = time.monotonic() + seconds
        while not right() and time.monotonic() < end:
            try:
                m = json.loads(await asyncio.wait_for(ws.recv(), max(.01, end - time.monotonic())))
            except asyncio.TimeoutError:
                break
            state.update(m) if m["type"] == "state" else notes.append(m) if m["type"] == "note" else None
        return right()
    await ws.send('{"do": "remind", "what": "tea", "when": "in 1 second", "kind": "timer"}')
    check("a command gets its answer", await until(lambda: notes, 10) and notes[0]["good"] and notes[0]["text"].startswith("Set: tea"), notes)
    for wish, field in (('{"do": "say", "text": "Hello"}', "talk"), ('{"do": "music", "what": "jazz"}', "music"), ('{"do": "dance", "name": "renegade"}', "dancing")):
        await ws.send(wish)                                     # so that the log, the music and the dance are not empty. One after the other: music that comes late would end the dance
        await until(lambda: state.get(field), 20)
    check("the sample data fills every field", await until(lambda: all(state.get(k) for k in first if k != "type"), 20), [k for k in first if not state.get(k)])
    again = await hello(key)
    welcome = json.loads(await again.recv())
    await again.send('{"do": "health", "hours": 24}')
    health = {}
    while health.get("type") != "health":
        health = json.loads(await asyncio.wait_for(again.recv(), 10))
    await again.close()
    watch, story = await hello(key, "health"), {}
    now = json.loads(await watch.recv())
    await watch.send('{"do": "watch"}')
    while story.get("type") != "story":
        story = json.loads(await asyncio.wait_for(watch.recv(), 10))
    await watch.close()
    now["head"].update(button={"press": "", "text": ""}, call={"title": "", "text": ""}), now.update(did={"name": "", "took": 0, "good": True, "at": 0})             # here he is well, and nobody has asked him anything
    for name, live, chapter in (("welcome", welcome, "### 4.2"), ("state", state, "### 4.3"), ("health", health, "### 4.10"), ("now", now, "### 4.11"), ("story", story, "### 4.12")):
        have, example = paths(live) - {"type"}, set().union(*(paths(b) for b in blocks if b.get("type") == name)) - {"type"}
        table = {t for line in re.split(r"\n##+ ", DOC.partition(chapter)[2])[0].splitlines() if line.startswith("| `") for t in re.findall(r"`([^`]+)`", line.split(" | ")[0])}
        ends = {p for p in have if not any(q.startswith((p + ".", p + "[]")) for q in have)}
        check("%s: every field is explained" % name, ends <= table, sorted(ends - table))
        check("%s: no explained field is made up" % name, table <= have, sorted(table - have))
        check("%s: the example has the same fields" % name, have == example, "only live: %s, only in the document: %s" % (sorted(have - example), sorted(example - have)))
    notes.clear()
    for r in rows:
        await ws.send(json.dumps(r))
        await asyncio.sleep(.03)
    while await until(lambda n=len(notes): len(notes) > n, 1.5):
        pass                                                    # until nobody has anything to say any more
    strange = [n["text"] for n in notes if n["text"] in ("I don't know that button.", "That did not make sense to me.", "Something went wrong inside the laptop.")]
    check("the brain understands every example", len(notes) > 12 and not strange, strange or "only %d answers" % len(notes))
    check("a wrong key is sent away with 4401", await away == 4401, away.result())
    await ws.close()


key, port = re.search(r"The practice key is\s+`([\w-]+)`", DOC), re.search(r"port \*\*(\d+)\*\*", DOC)
server = (ANDROID / "practice_server.py").read_text("utf-8")
check("the practice key and the port stand in the document", key and port and 'KEY, PORT = "%s", %s' % (key[1], port[1]) in server and port[1] != "8095")
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    free = s.getsockname()[1]
practice = subprocess.Popen([sys.executable, str(ANDROID / "practice_server.py"), "--port", str(free)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
try:
    ready = practice.stdout.readline() if select.select([practice.stdout], [], [], 20)[0] else "it says nothing"
    check("the practice server starts, on this computer only", "ws://127.0.0.1:%d/live" % free in ready, ready)
    if "ready" in ready:
        asyncio.run(asyncio.wait_for(talk(free, key[1] if key else ""), 90))
finally:
    practice.terminate()
    trouble = practice.communicate(timeout=10)[1]
    check("it stops when it is told to, without a complaint", practice.returncode == 0 and "Traceback" not in trouble, trouble[-280:])
done()
