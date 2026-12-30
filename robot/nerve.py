"""nerve.py - feels what the robot is doing through its USB cable.

While the robot is plugged into this Mac it writes a running log to the cable. From that log this file picks only: awake or
asleep, listening or speaking, what it heard and said, and which app is open. Everything else in the log (Wi-Fi names and so
on) is dropped at once, and nothing is ever written to disk here. It can restart() the robot, the same as a press on its reset
button. And it can write() one line, but only when Boop's own program asks where this Mac lives (see remote.py).
Who looks for a mistake in the program on the chip wants to see all of it: ./robot log cable 60 shows it live, for 60 seconds, without names, addresses and what people said: plain().
Without a cable Boop's own program tells the same over the Wi-Fi: far(). With M5Stack's program everything still works without
a cable, only the timing is less exact.
"""
import asyncio
import collections
import difflib
import fcntl
import json
import logging
import os
import re
import struct
import sys
import termios
import time

log = logging.getLogger("nerve")
ESPRESSIF = 12346                       # the USB maker number of the robot's chip (0x303A)
STATE = re.compile(r"State: (\w+) -> (\w+)")
APP = re.compile(r"\[(Launcher|AI\.AGENT|DANCE|AVATAR|SETUP|EZDATA|APP\.CENTER|[A-Z][A-Z. ]{2,18})\] on (open|close)", re.IGNORECASE)
HOME = "LAUNCHER"                       # the home screen: the robot is on, but it cannot hear anybody there
HOME_MEMORY = 100000                    # free memory on the home screen is about 110000 (measured 2026-12-27); talking needs much more of it
TROUBLE = re.compile(r"Guru Meditation|Backtrace:|abort\(\) was called|stack overflow|assert failed|task_wdt: |Rebooting\.\.\.")
HEARD, SAID = re.compile(r"Application: >> (.+)"), re.compile(r"Application: << (.+)")
HIDDEN = re.compile(r"\((?:wifi|Wifi\w*|WiFi\w*|Ota|OTA|Settings|esp_netif\w*|nvs\w*|SSID\w*|Provision\w*|blufi\w*)\)|\b(?:wifi|Wifi\w*|WiFi\w*|Ota|OTA|Settings|esp_netif\w*|SSID\w*|SsidManager|blufi\w*)\s*:", re.IGNORECASE)
SECRETS = ((re.compile(r"(Application: (?:>>|<<) )(.+)"), lambda m: "%s(%d letters)" % (m.group(1), len(m.group(2)))), (re.compile(r"\b\w+://\S+"), "(address)"), (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "(address)"),
           (re.compile(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b"), "(address)"), (re.compile(r"\"[^\"]{3,}\""), "(text)"), (re.compile(r"[\w+/=-]{20,}(?=\s|$|[,;.)])"), "(key)"))


def plain(raw):
    """A line of his program that everybody may see, or None: nothing about the Wi-Fi and the cloud's address book, no address, no key, and of what people said only how long it was."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
    if not text or HIDDEN.search(text):
        return None
    for what, instead in SECRETS:
        text = what.sub(instead, text)
    return text[:300]


async def find_port():
    """The robot's port, or ''. Asks macOS which USB serial device has the robot's maker number."""
    p = await asyncio.create_subprocess_exec("/usr/sbin/ioreg", "-rc", "IOUSBHostDevice", "-l", "-w0", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    out, _ = await p.communicate()
    maker = None
    for line in out.decode("utf-8", "replace").splitlines():
        m = re.search(r'"idVendor" = (\d+)', line)
        if m:
            maker = int(m.group(1))
        m = re.search(r'"IOCalloutDevice" = "(/dev/cu\.usb[^"]+)"', line)
        if m and maker == ESPRESSIF:
            return m.group(1)
    return ""


class Nerve:
    def __init__(self):
        self.attached, self.state, self.app, self.since = False, "unknown", "", time.monotonic()          # attached: through the cable or over the Wi-Fi
        self.wifi, self.own = False, False                  # Boop's own program is on the line; it is the one that writes to the cable
        self.moved = time.monotonic()                       # the last time anything happened in a talk
        self.woke, self.lost, self.lost_at, self.signal, self.free, self.routers = 0.0, 0, 0.0, None, None, []
        self.talk = collections.deque(maxlen=60)            # (time, "heard" or "said", text): only in memory
        self.listeners, self.changed, self.fd, self.restarted = [], asyncio.Event(), None, -1e9
        self.deep = None                                    # a function that wants every line, see plain()

    # ---------------------------------------------------------------- what others ask
    @property
    def awake(self):
        return self.attached and self.state in ("listening", "speaking", "connecting")

    def silence(self):
        """For how many seconds nobody has said anything."""
        if self.state in ("speaking", "connecting"):
            return 0.0
        return 999.0 if not self.awake else min(time.monotonic() - self.since, time.time() - self.talk[-1][0] if self.talk else 999.0)

    def stuck(self, seconds=30):
        """The robot seems to talk, but no new sentence comes: its cloud never ended the turn, and the robot is deaf."""
        return self.attached and self.app in ("", "AI.AGENT") and self.state == "speaking" and time.monotonic() - self.moved > seconds

    def way(self):
        """How somebody gets from the talking face to M5Stack's other apps, such as DANCE. Boop's own program has another way there."""
        return "pull down from the top, tap the battery, then M5Stack menu" if self.own or self.wifi else "swipe up from the bottom"

    def heard_like(self, text, since):
        """Did the robot hear these words (more or less) after that moment?"""
        text = text.lower()
        return any(kind == "heard" and at > since and difflib.SequenceMatcher(None, text, said.lower()).ratio() > 0.45 for at, kind, said in self.talk)

    async def until(self, test, seconds):
        """Wait until test() is true. False when it takes longer than that many seconds."""
        end = time.monotonic() + seconds
        while not test():
            left = end - time.monotonic()
            if left <= 0:
                return False
            self.changed.clear()
            try:
                await asyncio.wait_for(self.changed.wait(), min(left, 0.5))
            except asyncio.TimeoutError:
                pass
        return True

    @property
    def can_restart(self):
        return self.fd is not None

    async def restart(self):
        """Press the robot's reset button through the cable. It is back after about ten seconds."""
        if self.fd is None or time.monotonic() - self.restarted < 20:
            return False
        self.restarted = time.monotonic()

        def line(on, which):
            fcntl.ioctl(self.fd, termios.TIOCMBIS if on else termios.TIOCMBIC, struct.pack("I", which))
        log.info("restarting the robot through the cable")
        try:
            line(False, termios.TIOCM_DTR)                       # never touch the other line: that would start the download mode
            line(True, termios.TIOCM_RTS)
            await asyncio.sleep(0.2)
            line(False, termios.TIOCM_RTS)
        except (OSError, TypeError) as e:
            log.warning("restarting did not work: %s", type(e).__name__)
            return False
        self.app, self.state = "", "unknown"
        self.tell("app", "restart")
        return True

    async def quiet(self, seconds=8.0, blind=3.5):
        """Wait for the robot to finish its sentence. Without a cable: just wait a moment."""
        if not self.attached or self.state == "unknown":
            await asyncio.sleep(blind)
            return
        await self.until(lambda: self.state == "speaking", 2.5)
        await self.until(lambda: self.state != "speaking", seconds)

    # ---------------------------------------------------------------- reading
    def tell(self, kind, text=""):
        self.moved = time.monotonic()
        for f in self.listeners:
            try:
                f(kind, text)
            except Exception:
                log.exception("listener failed")
        self.changed.set()

    def _touch(self):
        """The cable or Boop's own line has come or gone."""
        on = self.fd is not None or self.wifi
        if on != self.attached:
            self.attached = on
            if not on:
                self.state, self.app = "unknown", ""
            self.tell("cable", "on" if on else "off")

    def far(self, kind, text=""):
        """What the cable would tell, but over the Wi-Fi. While the cable is there, it is enough."""
        if self.fd is not None or not self.wifi:
            return
        self.app = "AI.AGENT"                                       # Boop's own program is always ready to talk
        if kind == "state":
            self.state, self.since = text, time.monotonic()
        elif kind in ("heard", "said"):
            self.talk.append((time.time(), kind, text))
        elif kind == "woke":
            self.woke = time.monotonic()
        self.tell(kind, text)

    def write(self, text):
        """One line to Boop's own program, through the cable."""
        try:
            return self.fd is not None and os.write(self.fd, text.encode() + b"\n") > 0
        except OSError:
            return False

    def line(self, raw):
        if self.deep:
            self.deep(raw)
        text = re.sub(r"\x1b\[[0-9;]*m", "", raw)
        m = STATE.search(text)
        if m:
            self.state, self.since, self.app = m.group(2), time.monotonic(), "AI.AGENT"       # only this app has these states
            return self.tell("state", m.group(2))
        m = HEARD.search(text)
        if m:
            self.talk.append((time.time(), "heard", m.group(1).strip()[:400]))
            return self.tell("heard", m.group(1).strip()[:400])
        m = SAID.search(text)
        if m:
            said = m.group(1).strip()[:400]
            if said.startswith("%"):
                return self.tell("tool", said.strip("% ."))
            self.talk.append((time.time(), "said", said))
            return self.tell("said", said)
        if "Wake word detected" in text:
            if time.monotonic() - self.woke > 1.5:
                self.woke = time.monotonic()
                self.tell("woke")
            return
        m = APP.search(text)
        if m:
            name, what = m.group(1).upper(), m.group(2).lower()
            if what == "open":
                self.app, self.state = name, "idle" if name == "AI.AGENT" else "unknown"
            elif self.app == name:
                self.app, self.state = "", "unknown"
            return self.tell("app", "%s %s" % (name, what))
        if text.startswith("ESP-ROM:"):                             # it starts again, maybe with another program
            self.own = False
            return
        if re.match(r"\W*[IWE] \(\d+\) boop: ", text):
            self.own = True
            return self.tell("homeless") if text.strip().endswith("boop: looking for a home") else None
        if TROUBLE.search(text):
            log.warning("the robot's program: %s", text.strip()[:400])
            return self.tell("trouble", text.strip()[:400])
        if "Send failed" in text:
            self.lost, self.lost_at = self.lost + 1, time.monotonic()
            return
        m = re.search(r"Found AP: .*RSSI: (-\d+), Channel: (\d+)", text)
        if m:                                                       # the line has the name of the network in it, so only the numbers go on
            self.routers.append("%s on channel %s" % m.groups())
            return
        if "Got IP:" in text and self.routers:
            log.info("Boop heard %d router%s of this home, the strongest first: %s", len(self.routers), "" if len(self.routers) == 1 else "s", ", ".join(self.routers))
            self.routers = []
            return
        m = re.search(r"rssi: (-\d+)", text)
        if m:
            self.signal = int(m.group(1))
            return
        m = re.search(r"SystemInfo: free sram: (\d+)", text)
        if m:                                                       # comes every ten seconds, whatever is open
            self.free = int(m.group(1))
            if not self.app:                                        # this Mac started listening later than the robot started
                self.app, self.state = (HOME, "unknown") if self.free > HOME_MEMORY and not self.own else ("AI.AGENT", "idle")
                self.tell("app", "%s open" % self.app)

    async def run(self, stop):
        while not stop.is_set():
            port = await find_port()
            if port:
                try:
                    await self._read(port, stop)
                except OSError as e:
                    log.info("the cable went away (%s)", type(e).__name__)
            self._touch()
            try:
                await asyncio.wait_for(stop.wait(), 4)
            except asyncio.TimeoutError:
                pass

    async def _read(self, port, stop):
        fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        gone = asyncio.get_running_loop().create_future()
        buffer = bytearray()

        def ready():
            try:
                data = os.read(fd, 16384)
            except BlockingIOError:
                return
            except OSError as e:
                if not gone.done():
                    gone.set_exception(e)
                return
            if not data:
                if not gone.done():
                    gone.set_exception(OSError("end"))
                return
            buffer.extend(data)
            while b"\n" in buffer:
                raw, _, rest = bytes(buffer).partition(b"\n")
                buffer[:] = rest
                try:
                    self.line(raw.decode("utf-8", "replace"))
                except Exception:
                    log.exception("bad line")
            if len(buffer) > 20000:
                buffer.clear()

        loop = asyncio.get_running_loop()
        ending = asyncio.ensure_future(stop.wait())
        try:
            x = termios.tcgetattr(fd)
            x[0] = x[1] = x[3] = 0
            x[2] = (x[2] | termios.CLOCAL | termios.CREAD | termios.CS8) & ~termios.HUPCL      # closing must never restart the robot
            termios.tcsetattr(fd, termios.TCSANOW, x)
            loop.add_reader(fd, ready)
            self.fd = fd
            log.info("feeling the robot through the USB cable")
            self._touch()
            await asyncio.wait({ending, gone}, return_when=asyncio.FIRST_COMPLETED)
            if gone.done():
                gone.result()
        finally:
            self.fd = None
            ending.cancel()
            loop.remove_reader(fd)
            os.close(fd)


class Feed:
    """Lets other programs of this Mac user (the test script, for example) watch live. A socket file inside the private data folder. Whoever says "cable" first gets every line of his program, too."""

    def __init__(self, path):
        self.path, self.writers, self.curious = path, set(), set()

    def cable(self, raw):
        """For Nerve.deep. Costs nothing while nobody asks."""
        if self.curious and (text := plain(raw)):
            self.send("cable", text, self.curious)

    def send(self, kind, text="", to=None):
        line = (json.dumps({"at": round(time.time(), 2), "kind": kind, "text": text}, ensure_ascii=False) + "\n").encode()
        for w in list(self.writers if to is None else to):
            if w.is_closing() or w.transport.get_write_buffer_size() > 200_000:
                self.writers.discard(w), self.curious.discard(w)
                continue
            w.write(line)

    async def run(self, stop):
        async def client(reader, writer):
            self.writers.add(writer)
            try:
                while said := await reader.readline():
                    if said.strip() == b"cable":
                        self.curious.add(writer)
            finally:
                self.writers.discard(writer), self.curious.discard(writer)
                writer.close()
        self.path.unlink(missing_ok=True)
        server = await asyncio.start_unix_server(client, path=str(self.path))
        os.chmod(self.path, 0o600)
        async with server:
            await stop.wait()
            for w in list(self.writers):
                w.close()
        self.path.unlink(missing_ok=True)


async def look(path, seconds):
    """For ./robot log cable: what his own program writes, live."""
    try:
        reader, writer = await asyncio.open_unix_connection(str(path))
    except OSError:
        return print("The brain is not running, and it is the one that holds the cable: ./robot start --no-stage")
    writer.write(b"cable\n")
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        try:
            m = json.loads(await asyncio.wait_for(reader.readline(), left) or "0")
        except asyncio.TimeoutError:
            break
        if not m:
            return print("The brain has stopped.")
        if m["kind"] == "cable":
            print("%s.%02d  %s" % (time.strftime("%H:%M:%S", time.localtime(m["at"])), m["at"] * 100 % 100, m["text"]), flush=True)


if __name__ == "__main__":
    asyncio.run(look(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 60))
