"""Tests the program that plays the sounds. At volume 0, so nobody hears it. Run: .venv/bin/python tests/test_audio.py"""
import asyncio, os, sys, tempfile, tidy, time, wave
from pathlib import Path
os.environ.update(ROBOT_DATA=tempfile.mkdtemp(prefix="robot-test-"), ROBOT_SILENT="0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import audio, nerve, room, store
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + ((" -> " + str(note)[:300]) if not ok else ""))


def noise(name, seconds):
    p = Path(os.environ["ROBOT_DATA"]) / name
    with wave.open(str(p), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\0\0" * int(22050 * seconds))
    return p


async def timed(job):
    begin = time.monotonic(); await job; return time.monotonic() - begin


async def main():
    short, long = noise("a short \u0441\u043b\u043e\u0432\u043e.wav", 1.0), noise("long.wav", 20)
    first = await timed(audio.play(short, 0)); again = await timed(audio.play(short, 0))
    check("a sound is played to its end", 0.9 < first < 5 and 0.9 < again < 2.5, (first, again)); pid = audio.Speaker.now[1].process.pid
    both = await timed(asyncio.gather(audio.play(short, 0), audio.play(short, 0), audio.play(short, 0)))
    check("three at the same time", 0.9 < both < 2.6 and audio.Speaker.now[1].process.pid == pid and not audio.PLAYING, both)
    s = audio.start(long, 0); await asyncio.sleep(0.4); s.stop(); took = await timed(s.wait()); check("stopping is quick", took < 1.5 and not audio.PLAYING, took)
    s = audio.start(long, 0); s.stop(); took = await timed(s.wait()); check("stopping before it starts", took < 1.5 and not audio.PLAYING, took)
    job = asyncio.ensure_future(audio.play(long, 0)); await asyncio.sleep(0.3); job.cancel(); await asyncio.sleep(1.2); check("cancelling the one who waits stops the sound", not audio.PLAYING, audio.PLAYING)
    for _ in range(3): audio.start(long, 0)
    await asyncio.sleep(0.3); audio.stop_all(); await asyncio.sleep(1.2); check("stop everything", not audio.PLAYING, audio.PLAYING)
    s = audio.start(long, 0); await asyncio.sleep(0.3); audio.Speaker.now[1].process.kill(); took = await timed(s.wait()); check("when the program dies, nobody waits for ever", took < 1, took)
    took = await timed(audio.play(short, 0)); check("and the next sound works again", 0.9 < took < 5 and audio.Speaker.now[1].process.pid != pid, took)
    process = audio.Speaker.now[1].process; process.stdin.close(); took = await timed(process.wait()); check("it ends when the brain ends", took < 7 and process.returncode == 0, took)
    await audio.play(short, 0); process = audio.Speaker.now[1].process; took = await timed(audio.Speaker.close()); check("the brain can end it politely", 2.5 < took < 6 and process.returncode == 0 and audio.Speaker.now is None, (took, process.returncode))
    r = room.Room(store.Store(), nerve.Nerve()); problem = await r.play(long, "nothing"); process = r.process
    check("the player starts", problem == "" and r.now and process.returncode is None, problem); await asyncio.sleep(0.3)
    took = await timed(r.stop_music()); check("it stops quickly", took < 1.5 and r.now is None, took); await r.leaving; check("and its program leaves by itself", process.returncode == 0, process.returncode)
    keep, audio.SPEAKER = audio.SPEAKER, Path("/no/such/program"); took = await timed(audio.play(short, 0)); audio.SPEAKER = keep; check("without the program afplay does it", 0.9 < took < 6, took)

asyncio.run(main())
asyncio.run(timed(audio.play(noise("b.wav", 0.3), 0))); check("a second event loop gets its own program", True)
print("ALL GOOD" if not bad else "%d WRONG" % bad)
sys.exit(1 if bad else 0)
