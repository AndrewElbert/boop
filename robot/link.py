"""link.py - the line between the robot's cloud and this Mac.

This Mac calls out to the robot's access point (a wss:// address) and answers the tool calls that come back, in the MCP
format (JSON messages). Nothing can call in. The address works like a password: it is read from a file that only this user
can open, and hide() takes it out of every message before it is logged or shown.
"""
import asyncio
import json
import logging
import random
import re
import time
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

log = logging.getLogger("link")
logging.getLogger("websockets").setLevel(logging.ERROR)          # its debug lines would show the address
VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
REFUSED = (401, 403)


class Refused(Exception):
    """The cloud does not accept the address any more. Trying again would be pointless."""


def read_address(path):
    text = Path(path).read_text("utf-8").strip()
    if not re.fullmatch(r"wss?://\S+", text):
        raise ValueError("the address file does not hold a wss:// address")
    return text


def make_hider(address):
    """A function that removes the address and its secret part from any text."""
    token = (re.search(r"[?&]token=([^&\s]+)", address) or [None, ""])[1]
    parts = [p for p in (address, address.split("://", 1)[-1], token, *token.split(".")) if len(p) > 7]

    def hide(text):
        text = str(text)
        for p in sorted(parts, key=len, reverse=True):
            text = text.replace(p, "<address hidden>")
        return re.sub(r"token=[^&\s'\")]+", "token=<hidden>", text)
    return hide


class Link:
    def __init__(self, address_file, powers, name="home-robot-brain"):
        self.address_file, self.powers, self.name = address_file, powers, name
        self.state, self.since, self.connected, self.asked_tools = "off", time.time(), 0, 0
        self.hide, self.ws = str, None

    def _set(self, state):
        if state != self.state:
            self.state, self.since = state, time.time()

    async def run(self, stop):
        """Stay connected until stop is set. Raises Refused when the cloud says the address is no longer valid."""
        wait = 1.0
        while not stop.is_set():
            address = read_address(self.address_file)
            self.hide, begin = make_hider(address), time.monotonic()
            self._set("connecting")
            ending = asyncio.ensure_future(stop.wait())
            try:
                async with connect(address, open_timeout=15, ping_interval=20, ping_timeout=25, close_timeout=3, max_size=2 ** 20) as ws:
                    self._set("on")
                    self.ws = ws
                    self.connected += 1
                    log.info("connected to the robot's cloud")
                    talking = asyncio.ensure_future(self._talk(ws))
                    await asyncio.wait({talking, ending}, return_when=asyncio.FIRST_COMPLETED)
                    if not talking.done():
                        talking.cancel()
                    else:
                        talking.result()
            except InvalidStatus as e:
                code = e.response.status_code
                if code in REFUSED:
                    self._set("refused")
                    log.error("the cloud refused the address (HTTP %d); not trying again", code)
                    raise Refused("HTTP %d" % code) from None
                log.warning("the cloud answered with HTTP %d", code)
            except (ConnectionClosed, OSError, asyncio.TimeoutError, TimeoutError) as e:
                log.warning("the line dropped: %s", self.hide(type(e).__name__ + " " + str(e))[:200])
            except Exception as e:
                log.warning("the line failed: %s", self.hide(type(e).__name__ + " " + str(e))[:200])
            finally:
                self.ws = None
                ending.cancel()
            if stop.is_set():
                break
            self._set("waiting")
            wait = 1.0 if time.monotonic() - begin > 60 else min(60.0, wait * 2)
            try:
                await asyncio.wait_for(stop.wait(), wait * random.uniform(0.8, 1.2))
            except asyncio.TimeoutError:
                pass
        self._set("off")

    async def again(self):
        """Hang up and call again: the cloud only asks for the tool list at the beginning of a call."""
        if self.ws:
            await self.ws.close()

    async def _talk(self, ws):
        running = {}
        try:
            async for raw in ws:
                try:
                    message = json.loads(raw)
                except ValueError:
                    continue
                for m in message if isinstance(message, list) else [message]:
                    if not isinstance(m, dict) or "method" not in m:
                        continue
                    if "id" not in m or m["id"] is None:
                        if m["method"] == "notifications/cancelled":
                            task = running.get(str((m.get("params") or {}).get("requestId")))
                            if task:
                                log.info("the cloud stopped waiting for an answer")
                        continue
                    task = asyncio.ensure_future(self._answer(ws, m))
                    running[str(m["id"])] = task
                    task.add_done_callback(lambda _, k=str(m["id"]): running.pop(k, None))
        finally:
            for task in list(running.values()):
                task.cancel()

    async def _answer(self, ws, m):
        method, params = m["method"], m.get("params") or {}
        reply = {"jsonrpc": "2.0", "id": m["id"]}
        begin = time.monotonic()
        if method == "initialize":
            wanted = params.get("protocolVersion")
            reply["result"] = {"protocolVersion": wanted if wanted in VERSIONS else VERSIONS[0], "capabilities": {"tools": {"listChanged": False}},
                               "serverInfo": {"name": self.name, "version": "1.0"}}
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":
            self.asked_tools += 1
            reply["result"] = {"tools": self.powers.listing()}
            log.info("the cloud asked for the tool list (%d tools)", len(reply["result"]["tools"]))
        elif method == "tools/call":
            text = await self.powers.call(str(params.get("name", "")), params.get("arguments"))
            reply["result"] = {"content": [{"type": "text", "text": text}], "isError": False}
        else:
            reply["error"] = {"code": -32601, "message": "not supported"}
        try:
            await ws.send(json.dumps(reply, ensure_ascii=False))
        except ConnectionClosed:
            log.warning("an answer after %.1f s came too late, the line was closed", time.monotonic() - begin)
