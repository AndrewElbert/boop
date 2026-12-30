"""alive.py - the pretend Mac for alive.cpp, and the one who starts the simulated chip and reads what it says.

    ~/homelab/robot/.venv/bin/python -I simulator/alive.py <folder with flash.bin>

What the pretend Mac does, connection by connection: the news of a full day with garbage in between, then it is gone without a word; "404", as if
another program lived there now; ten quiet seconds and a polite goodbye; a long busy time, and at the end "I don't know this key"."""
import asyncio
import json
import random
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

PORT, KEY = 8098, "practice_key-1"
boop = Path(__file__).resolve().parents[2]
work = Path(sys.argv[1]).resolve()
NEWS = json.loads(subprocess.run(["node", "--input-type=module", "-e", f"""
import * as s from "{boop}/tools/sample.mjs";
console.log(JSON.stringify([...s.SAMPLE, s.TIMERS, s.TROUBLE, s.WORDS, s.QUIET, ...[0, 1, 2].flatMap(i => [s.cover(i), s.song(i)]), {{t: "ring", id: "r1", what: "Pasta", kind: "timer"}}, {{t: "ring", id: ""}},
  {{t: "mail", id: "7", to: "Sam", from: "Robin", text: "Dinner is in the oven."}}, {{t: "note", text: "Nothing wrong"}}, ...["Face", "Words", "Trains", "Weather", "Today", "Timers", "Weekend", "Food", "Music"].map(page => ({{t: "show", page}}))]))"""],
    check=True, capture_output=True, text=True).stdout)
NEWS += [{"t": "tune", "step": [25, 15, 60], "share": [80, 60, 95], "light": [40, 90], "patience": [500, 8, 1]}, {"t": "tune"}]           # for the robot itself: components/boop/tune.h
GARBAGE = ["", "no JSON at all", "{", "[]", "null", "17", '{"t":17}', '{"t":"unknown"}', '{"t":"trains","rows":7}', '{"t":"cover","id":"x","px":"####"}', "[" * 3000, '{"t":"out","rows":[' + ",".join(["{}"] * 900) + "]}", b"bytes", '{"t":"says","text":"' + "\u00e4" * 9000 + '"}']
visits, seen, wrong = 0, {"commands": 0, "bytes": 0, "messages": 0}, []


def say(ok, text):
    print(("ok    " if ok else "WRONG ") + text, flush=True)
    if not ok:
        wrong.append(text)


def knock(connection, request):
    global visits
    visits += 1
    if visits == 2:
        return connection.respond(HTTPStatus.NOT_FOUND, "nobody here\n")


async def visitor(c):
    try:
        await entertain(c, visits)
    except ConnectionClosed:
        say(False, f"connection {visits} broke in the middle")


async def entertain(c, mine):
    first = json.loads(await asyncio.wait_for(c.recv(), 10))
    if first != {"key": KEY, "role": "robot"}:
        say(False, f"the first message was {first}")
    async def read():
        try:
            async for text in c:
                command = json.loads(text)
                seen["commands"] += 1
                if not isinstance(command.get("do"), str):
                    say(False, f"no command: {text[:80]}")
        except ConnectionClosed:
            say(False, f"connection {mine} broke")
    reader = asyncio.create_task(read())
    end = time.monotonic() + {1: 14, 3: 10}.get(mine, 26)
    async def give(m):
        text = m if isinstance(m, (str, bytes)) else json.dumps(m, ensure_ascii=False)
        seen["messages"] += 1
        seen["bytes"] += len(text)
        await c.send(text)
    for m in NEWS:
        await give(m)
    alive = await asyncio.wait_for(await c.ping(), 5)
    print(f"      connection {mine}: a ping came back after {alive * 1000:.0f} ms", flush=True)
    while time.monotonic() < end:
        await give(random.choice(GARBAGE) if random.random() < 0.25 else random.choice(NEWS))
        await asyncio.sleep(random.choice([0, 0.02, 0.1, 0.5, 1]))
    reader.cancel()
    if mine == 1:
        c.transport.abort()
    elif mine == 3:
        await c.close(1001)
    else:
        await c.close(4401, "wrong key")


def free():
    """Is the door that the simulated chip knows free?"""
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", PORT))
        except OSError:
            return False
    return True


async def main():
    while not free():                                                           # its number is built into the simulated chip, so only one can test at a time
        print("somebody else on this Mac is testing right now. I wait for my turn", flush=True)
        await asyncio.sleep(10)
    async with serve(visitor, "127.0.0.1", PORT, process_request=knock, max_size=8000, compression=None, ping_interval=4, ping_timeout=6):
        p = await asyncio.create_subprocess_exec(
            "docker", "run", "--rm", "--cpus", "3", "-v", f"{work}:/work", "boop-simulator", "timeout", "200", "qemu-system-xtensa", "-nographic", "-machine", "esp32s3", "-m", "8M",
            "-drive", "file=/work/flash.bin,if=mtd,format=raw", "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true", "-nic", "user,model=open_eth", "-semihosting", "-no-reboot",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        log = open(work / "alive.log", "w", buffering=1)
        async for line in p.stdout:
            text = line.decode("utf-8", "replace").rstrip()
            log.write(text + "\n")
            if text.startswith(("RESULT", "WRONG", "after", "kept")) or any(w in text for w in ("line:", "Guru", "abort()", "assert", "Backtrace", "stack overflow", "Rebooting")):
                print(text, flush=True)
        code = await p.wait()
    say(code == 0, f"the simulated chip stopped with code {code}")
    say(visits == 4, f"{visits} visits: hung up on, sent away, said goodbye, refused")
    say(seen["commands"] > 0, f"{seen['commands']} commands came from the screen")
    print(f"      {seen['messages']} messages with {seen['bytes'] // 1024} kB went to the screen")
    sys.exit(1 if wrong else 0)


asyncio.run(main())
