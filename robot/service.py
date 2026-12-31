"""service.py - the robot's brain on this Mac. Start it and leave it running:

    ~/homelab/robot/.venv/bin/python ~/homelab/robot/service.py

It keeps the line to the robot's cloud open, answers its tool calls, rings reminders, plays sounds and songs, dreams at night, and
moves the robot from the phone page while its DANCE app is open. Stop it with Ctrl-C. Log: ~/homelab/logs/robot.log
"""
import argparse
import asyncio
import fcntl
import json
import logging
import logging.handlers
import os
import re
import signal
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import audio                                             # noqa: E402
from clock import Clock                                  # noqa: E402
from link import Link, Refused, make_hider, read_address  # noqa: E402
from nerve import Feed, Nerve                            # noqa: E402
from powers import Powers                                # noqa: E402
from room import Room                                    # noqa: E402
from soul import Soul                                    # noqa: E402
from store import Store                                  # noqa: E402

log = logging.getLogger("service")
re._MAXCACHE = 2000                                      # Python keeps 512 search patterns ready, and a varied day here needs 742: a reminder then built its own again, for up to 25 ms while all else waited


class Hide(logging.Filter):
    """The last net: no log line may ever hold the robot's address."""

    def __init__(self, hide):
        super().__init__()
        self.hide = hide

    def filter(self, record):
        text = record.getMessage()
        clean = self.hide(text)
        if clean != text:
            record.msg, record.args = clean, ()
        if record.exc_info and not record.exc_text:
            record.exc_text = self.hide(logging.Formatter().formatException(record.exc_info))
        return True


def set_up_log(path, hide, show):
    path.parent.mkdir(parents=True, exist_ok=True)
    handlers = [logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=2)]
    if show:
        handlers.append(logging.StreamHandler())
    for h in handlers:
        h.setFormatter(logging.Formatter("%(asctime)s %(name)-8s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
        h.addFilter(Hide(hide))
    logging.basicConfig(level=logging.INFO, handlers=handlers, force=True)
    os.chmod(path, 0o600)


async def keep(name, make, stop, again=5.0):
    """Run one part for as long as the service lives; if it crashes, note it and start it again."""
    while not stop.is_set():
        try:
            await make()
            return
        except Refused:
            raise
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("%s crashed, starting it again", name)
            try:
                await asyncio.wait_for(stop.wait(), again)
            except asyncio.TimeoutError:
                pass


async def sounds(stop, after):
    """A sound is made when somebody wants it for the first time, and a calm one takes two seconds, or six when this Mac is busy. So once, when nobody waits, a program of its own makes all that are missing
    (20 seconds of work, 54 MB) and gives way to everything else."""
    try:
        return await asyncio.wait_for(stop.wait(), after)
    except asyncio.TimeoutError:
        maker = await asyncio.create_subprocess_exec(sys.executable, str(HERE / "synth.py"), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    jobs = [asyncio.ensure_future(maker.wait()), asyncio.ensure_future(stop.wait())]
    await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
    if maker.returncode is None:
        maker.terminate()
    jobs[1].cancel()
    await jobs[0]


async def main(args):
    store = Store()
    lock = open(store.folder / "service.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("The robot's brain is already running.")
        return 3
    address = Path(args.address).expanduser()
    set_up_log(Path(args.log).expanduser(), make_hider(read_address(address)), not args.quiet)
    stop = asyncio.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(s, stop.set)

    if audio.SPEAKER.exists() and not audio.silent():
        await audio.Speaker.get()                                  # ready before the first sound
    nerve, feed = Nerve(), Feed(store.folder / "live.sock")
    nerve.listeners.append(feed.send)
    nerve.deep = feed.cable
    room = Room(store, nerve)
    clock, soul = Clock(store, room), Soul(store)
    director = None
    if not args.no_stage:
        try:
            from director import Director
            director = Director(store, room)
            director.nerve = nerve
        except Exception as e:
            log.warning("no stage: %s: %s", type(e).__name__, e)
    powers = Powers(store, room, clock, soul)
    if args.test_tools:
        from testing import add_test_tools
        add_test_tools(powers)
    powers.listeners.append(lambda name, given, text, took: feed.send("power", "%s %s (%.1f s) %s" % (name, json.dumps(given, ensure_ascii=False), took, text)))
    link = Link(address, powers)
    nerve.listeners.append(link.felt)
    log.info("started with %d tools%s", len(powers.tools), "" if director else ", without the stage")

    page = None

    async def heartbeat():
        path = store.folder / "status.json"
        while not stop.is_set():
            state = {"pid": os.getpid(), "at": time.time(), "link": link.state, "since": link.since, "connected": link.connected, "calls": powers.calls,
                     "waiting": len(clock.waiting()), "calendar": powers.agenda.ready, "dates": len(powers.agenda.events), "pocket": powers.pocket.ready, "music": room.playing, "stage": director.state if director else "off",
                     "cable": nerve.fd is not None, "wifi": nerve.wifi, "pulse": page.pulses[-1] if page and page.pulses else {}, "next": clock.when(clock.waiting()[0]).timestamp() if clock.waiting() else None, "robot": nerve.state, "app": nerve.app, "signal": nerve.signal, "lost": nerve.lost, "free": nerve.free}
            part = path.with_suffix(".part")
            part.write_text(json.dumps(state))
            os.replace(part, path)
            try:
                await asyncio.wait_for(stop.wait(), 5)
            except asyncio.TimeoutError:
                pass
        path.unlink(missing_ok=True)

    parts = {"clock": lambda: clock.run(stop), "sounds": lambda: sounds(stop, args.sounds_after), "music watch": lambda: room.watch(stop), "sleep": lambda: soul.sleep(stop), "heartbeat": heartbeat}
    if not args.no_cable:
        parts["cable"] = lambda: nerve.run(stop)
        parts["live feed"] = lambda: feed.run(stop)
        parts["rescue"] = lambda: room.rescue(stop)
    if director:
        parts["stage"] = lambda: director.run(stop)
    if not args.no_remote:
        try:
            from remote import Remote
            page = Remote(store, room, clock, soul, powers, link, director)
            parts["remote"] = lambda: page.run(stop)
        except ImportError:
            pass
    import health
    import trials
    tracker = health.Health(store.folder)
    tries = trials.Trials(tracker)
    health.follow(tracker, powers, nerve)
    if page:
        page.health, page.tries = tracker, tries
    parts["health"] = lambda: health.watch(tracker, stop, link, nerve, trials.keeper(tries, page, nerve, link, clock, log))
    from watch import Watcher
    watcher = Watcher(powers)
    parts["watch"] = lambda: watcher.run(stop)
    parts["calendar"] = lambda: powers.agenda.run(stop)
    parts["spotify"] = lambda: powers.spotify.run(stop)

    async def new_tools():
        """When the phone was just connected or taken off, the robot must hear about it: call the cloud again, in a quiet moment."""
        had = powers.pocket.ready
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), 10)
            except asyncio.TimeoutError:
                if powers.pocket.ready != had and not nerve.awake:
                    had = powers.pocket.ready
                    await link.again()
    parts["new tools"] = new_tools
    tasks = [asyncio.ensure_future(keep(n, m, stop)) for n, m in parts.items()]
    code = 0
    try:
        await keep("link", lambda: link.run(stop), stop)
        await stop.wait()
    except Refused:
        code = 2
        log.error("The robot's address is no longer valid. Get a new one from the phone app and save it with voice/receive_address.py.")
        if args.stay:                                             # reminders, music and the stage still work without the cloud
            await stop.wait()
    finally:
        stop.set()
        audio.stop_all()                                           # a song on Spotify goes on: it is their music, and the brain is soon back
        await room.stop_noise()
        done, late = await asyncio.wait(tasks, timeout=4)
        for t in late:
            t.cancel()
        if room.leaving:
            await room.leaving
        await audio.Speaker.close()
        powers.eyes.light.close(), powers.eyes.heavy.close()
        log.info("stopped")
    return code


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="The robot's brain on this Mac.")
    p.add_argument("--address", default="~/homelab/secrets/mcp-endpoint.txt")
    p.add_argument("--log", default="~/homelab/logs/robot.log")
    p.add_argument("--no-stage", action="store_true", help="never use Bluetooth")
    p.add_argument("--no-remote", action="store_true", help="no web page for the phone")
    p.add_argument("--no-cable", action="store_true", help="do not read the robot's log over USB")
    p.add_argument("--test-tools", action="store_true", help="add the tools that measure the cloud's limits")
    p.add_argument("--stay", action="store_true", help="keep ringing reminders even when the cloud refuses the address")
    p.add_argument("--quiet", action="store_true", help="log only to the file")
    p.add_argument("--sounds-after", type=float, default=120, help="after so many seconds, make the sounds that are missing")

    async def whole(args):
        code = await main(args)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            await asyncio.get_running_loop().shutdown_default_executor(2)       # threads that write get their two seconds
        logging.shutdown()
        sys.stdout.flush()
        os._exit(code)                                             # not sys.exit: that waits for minutes when a thread still asks a slow website, and "robot again" would find a brain that does not stop
    asyncio.run(whole(p.parse_args()))
