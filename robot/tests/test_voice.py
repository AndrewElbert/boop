"""His voice, without a net, a chip or a sound: is it whole when the net is not, and does the real program keep up?
Run: .venv/bin/python tests/test_voice.py               all eight parts, about two minutes
     .venv/bin/python tests/test_voice.py net           only the idea (boop/firmware/robot/voice.h) against ten bad nets
     .venv/bin/python tests/test_voice.py bridge        only the sound that goes over a hole (boop/firmware/robot/bridge.h)
     .venv/bin/python tests/test_voice.py name          only how he knows whether they go on after his name (boop/firmware/robot/called.h)
     .venv/bin/python tests/test_voice.py ear           only the part that takes his own voice out of what he hears (boop/firmware/robot/own_voice.h)
     .venv/bin/python tests/test_voice.py room          only whether he notices that somebody is there, and how fast his head may turn (boop/firmware/robot/room.h, neck.h)
     .venv/bin/python tests/test_voice.py chip          only the audio service of the chip, as it is after our stackchan.patch, with a pretend chip around it
     .venv/bin/python tests/test_voice.py talk          whole talks: the program that decides when he listens and speaks, its lines to the cloud, and somebody who taps and calls at the worst moments
     .venv/bin/python tests/test_voice.py talk bad 7    only one round of that, with its whole diary. When something is wrong, the test says which one
     .venv/bin/python tests/test_voice.py router        three routers with the same name: does he go to the strongest one?

All of it is C++, so it needs the compiler that came with Xcode's tools. The last three also need M5Stack's source (homelab/tools), and say so when it is not there."""
import collections, json, os, re, shutil, statistics, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
FIRMWARE = HERE.parent / "boop/firmware"
SOURCE = Path.home() / "homelab/tools/robot/stackchan/firmware"
bad = 0


def check(name, ok, note=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "WRONG ") + name + (("  " + str(note)[:700]) if note else ""), flush=True)


def build(source, out, *more):
    done = subprocess.run(["clang++", "-std=c++20", "-O1", "-g", *more, str(source), "-o", str(out)], capture_output=True, text=True)
    if done.returncode:
        print(done.stderr[:3000])
    return done.returncode == 0


# ---------------------------------------------------------------- the idea
def net(folder):
    if not build(HERE / "voice_net.cpp", folder / "net", "-Wall", "-Wextra", "-Werror", "-I", str(FIRMWARE / "robot")):
        return check("voice_net.cpp can be built", False)
    rows = collections.defaultdict(list)
    for line in subprocess.run([str(folder / "net")], capture_output=True, text=True, check=True).stdout.splitlines():
        r = json.loads(line)
        rows[r["net"]].append(r)
    seen = {}
    for kind, some in rows.items():
        minutes = sum(r["spoke"] for r in some) / 60000
        holes = lambda key: sum(r[key][0] for r in some) / minutes
        silent = lambda key: sum(r[key][1] for r in some) / minutes
        seen[kind] = dict(was=holes("was"), now=holes("is"), silent_was=silent("was"), silent=silent("is"), longest=max(r["is"][2] for r in some), later=statistics.mean(r["is"][3] - r["was"][3] for r in some),
                          held=max(r["held"] for r in some), longer=statistics.mean((r["is"][4] - r["was"][4]) / r["spoke"] for r in some), missing=sum(r["missing"] for r in some), same=all(r["same"] for r in some))
    # so many holes a minute may be left
    for kind, most in (("clean", 0), ("just in time", 0), ("ahead", 0), ("one stall", .05), ("tight stall", .1), ("bad Wi-Fi", .05), ("slow cloud", 0), ("slow clock", 0), ("UDP", .05)):
        s = seen[kind]
        check("%s: %.1f holes a minute before, %.1f now" % (kind, s["was"], s["now"]), s["now"] <= most, "the longest %d ms" % s["longest"])
    s = seen["half lost"]
    check("half of the pieces lost: nobody can make that whole, but there is less silence", s["silent"] < s["silent_was"] / 20, "%.0f instead of %.0f ms a minute" % (s["silent"], s["silent_was"]))
    check("a good net costs him no time: he begins at once", all(seen[k]["later"] <= 5 for k in ("clean", "just in time", "ahead", "slow cloud", "slow clock")), {k: round(s["later"]) for k, s in seen.items()})
    check("on a bad one the first word waits a quarter of a second at the most", all(s["held"] <= 270 for s in seen.values()), {k: s["held"] for k, s in seen.items()})
    check("his breaks get longer, but nobody notices", all(s["longer"] < .06 for k, s in seen.items() if k != "half lost"), {k: "%.1f %%" % (100 * s["longer"]) for k, s in seen.items()})
    check("the numbers for the Mac are the ones that an ear would count", all(s["same"] for s in seen.values()))
    check("lost pieces are counted, late ones are not lost", seen["UDP"]["missing"] > 0 and not seen["bad Wi-Fi"]["missing"])


# ---------------------------------------------------------------- the sound of a bridge
def alone(name, folder, end):                                                   # a part of his voice that knows no chip, and a program that tries it
    if not build(HERE / f"voice_{name}.cpp", folder / name, "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-I", str(FIRMWARE / "robot")):
        return check(f"voice_{name}.cpp can be built", False)
    done = subprocess.run([str(folder / name)], capture_output=True, text=True)
    for line in done.stdout.splitlines():
        check(line[6:].rstrip(), line.startswith("ok"))
    check("it ran to its end", done.returncode in (0, 1) and end in done.stdout, done.stderr[-900:])


def bridge(folder):
    alone("bridge", folder, "stumble")


def room(folder):
    alone("room", folder, "switched off in his settings")


# ---------------------------------------------------------------- his name, and what comes after it
def name(folder):
    alone("name", folder, "nobody comes for it")


# ---------------------------------------------------------------- the program
FILES = {"xiaozhi-esp32/main/audio/audio_service.h": "audio_service.h", "xiaozhi-esp32/main/audio/audio_service.cc": "audio_service.cc", "xiaozhi-esp32/main/audio/fixed_queue.h": "fixed_queue.h",
         "xiaozhi-esp32/main/protocols/protocol.h": "protocol.h", "main/stackchan/reply_audio_metrics.h": "stackchan/reply_audio_metrics.h",
         **{"xiaozhi-esp32/main/audio/" + name: name for name in ("audio_engine.h", "engines/afe_audio_engine.h", "engines/afe_audio_engine.cc", "wake_words/wake_word_audio_cache.h", "wake_words/wake_word_audio_cache.cc")}}
PRETEND = ("esp_timer.h esp_log.h esp_system.h esp_heap_caps.h freertos/FreeRTOS.h freertos/event_groups.h freertos/task.h model_path.h esp_vad.h esp_ns.h esp_ae_rate_cvt.h esp_audio_enc.h esp_audio_types.h esp_opus_dec.h esp_opus_enc.h "
           "audio_codec.h audio_debugger.h ogg_demuxer.h hal/boop/boop_robot.h esp_afe_sr_models.h esp_vadn_models.h wake_words/custom_wake_word.h").split()
EAR = "engines/afe_audio_engine.cc", "wake_words/wake_word_audio_cache.cc"
# what a whole talk needs on top of that
MORE = {folder + name: name.split("/")[-1] for folder, names in {
    "xiaozhi-esp32/main/": "application.h application.cc device_state.h device_state_machine.h device_state_machine.cc cjson_utils.h protocols/protocol.cc protocols/websocket_protocol.h protocols/websocket_protocol.cc "
                           "protocols/mqtt_protocol.h protocols/mqtt_protocol.cc",
    "managed_components/": "78__esp-ml307/include/network_error.h 78__esp-ml307/include/mqtt.h 78__esp-ml307/include/udp.h espressif__cjson/cJSON/cJSON.h espressif__cjson/cJSON/cJSON.c"}.items() for name in names.split()}
MORE_PRETEND = "assets.h assets/lang_config.h board.h display.h driver/gpio.h esp_err.h hal/hal.h mcp_server.h notify/notify_player.h ota.h psa/crypto.h settings.h system_info.h text_glyph_payload.h web_socket.h".split()
ROUNDS = 25                                                                     # with other dice each time


def program(folder, files, pretend, around):                                    # M5Stack's files with our changes, and pretend ones around them. All in one folder
    if not all((SOURCE / name).is_file() for name in files):
        return print("      M5Stack's source is not on this computer (homelab/tools), so his program can't be tried here")
    tree, flat = folder / "tree", folder / "flat"
    for name in files:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(SOURCE / name, tree / name)
    parts = [p for p in re.split(r"(?m)^(?=--- a/)", (FIRMWARE / "stackchan.patch").read_text()) if p.startswith("--- a/") and p.split("\n", 1)[0][6:].split("\t")[0] in files]
    done = subprocess.run(["patch", "-p1", "--quiet", "-d", str(tree)], input="".join(parts), capture_output=True, text=True)
    if done.returncode:
        return check("our changes fit M5Stack's program", False, done.stdout + done.stderr)
    texts = {to: (tree / name).read_text().replace("std::mutex", "Mutex").replace("std::condition_variable", "Condition").replace("std::chrono::steady_clock", "SteadyClock") for name, to in files.items()}
    texts.update({name: '#pragma once\n#include "%s"\n' % around for name in pretend})
    texts.update({"hal/boop/" + name: (FIRMWARE / "robot" / name).read_text() for name in ("voice.h", "bridge.h", "breath.h", "called.h", "room.h", "hum.h", "clean.h", "own_voice.h", "router.h")})
    texts["hal/boop/clean.h"] = texts["hal/boop/clean.h"].replace("DEEP = 200;", "DEEP = 0;")     # in here every number says when it was heard, so nothing may change it: at 0 Hz the filter lets everything through
    for name, text in texts.items():
        (flat / name).parent.mkdir(parents=True, exist_ok=True)
        (flat / name).write_text(text)
    return flat


def build_two(folder, flat, *two):                                              # at the same time
    two = [subprocess.Popen(["clang++", "-g", "-I", str(flat), "-I", str(HERE), "-Wno-everything", *more], stderr=subprocess.PIPE, text=True) for more in two]
    said = [p.communicate()[1] for p in two]
    return not any(p.returncode for p in two), "".join(said)[:3000]


def chip(folder):
    flat = program(folder, FILES, [*PRETEND, "cJSON.h"], "voice_chip.h")
    if not flat:
        return
    both = folder / "both.cpp"
    both.write_text("".join('#include "%s"\n#undef TAG\n' % f for f in ("audio_service.cc", *EAR, HERE / "voice_chip.cpp")))
    # the same program twice: with a clock of its own, so every round is the same again, and with the Mac's clock and ThreadSanitizer, which finds two tasks that touch the same thing at the same moment
    ok, said = build_two(folder, flat, *[("-std=c++20", "-O1", *more, str(both), "-o", str(folder / name)) for name, more in (("chip", ()), ("threads", ("-DREAL_TIME", "-fsanitize=thread")))])
    if not ok:
        return check("the audio service of the chip can be built here", False, said)
    threads = subprocess.Popen([str(folder / "threads"), "5"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=dict(os.environ, TSAN_OPTIONS="halt_on_error=0 abort_on_error=0 exitcode=66"))
    done = subprocess.run([str(folder / "chip"), str(ROUNDS)], capture_output=True, text=True, timeout=300)
    for line in done.stdout.splitlines():
        check(line[6:], line.startswith("ok"))
    check("it ran to its end", done.returncode in (0, 1) and "the numbers for the Mac" in done.stdout, done.stderr[-600:])
    said, errors = threads.communicate(timeout=120)
    for line in said.splitlines():
        check("with real threads: " + line[6:], line.startswith("ok"))
    races = errors.count("WARNING: ThreadSanitizer")
    check("no two tasks touch the same thing at the same moment", not races and threads.returncode in (0, 1), errors[:6000] if races else errors[-600:])


# ---------------------------------------------------------------- whole talks
def talk(folder, *words):
    flat = program(folder, {**FILES, **MORE}, PRETEND + MORE_PRETEND, "voice_talk.h")
    if not flat:
        return
    # in two halves, because that takes only half of the time
    halves = {"program": ["device_state_machine.cc", "protocol.cc", "websocket_protocol.cc", "mqtt_protocol.cc", "application.cc"], "rest": ["audio_service.cc", *EAR, "cJSON.c", HERE / "voice_talk.cpp"]}
    for name, files in halves.items():
        (folder / (name + ".cpp")).write_text('#include "voice_talk.h"\n' + "".join('#include "%s"\n#undef TAG\n' % f for f in files))
    watchdog = "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"                                          # sees every byte that is touched beside its place
    ok, said = build_two(folder, flat, *[("-std=c++23", "-O1", *watchdog, "-c", str(folder / (name + ".cpp")), "-o", str(folder / (name + ".o"))) for name in halves])
    ok = ok and not subprocess.run(["clang++", *watchdog, *[str(folder / (name + ".o")) for name in halves], "-o", str(folder / "talk")]).returncode
    if not ok:
        return check("his whole program can be built here", False, said)
    def play(*words):                                                                                                    # without abort(): that leaves a crash report on this Mac every time
        return subprocess.run([str(folder / "talk"), *words], capture_output=True, text=True, timeout=600, env={**os.environ, "ASAN_OPTIONS": "abort_on_error=0:exitcode=99"})
    done = play(*words)
    for line in done.stdout.splitlines():
        check(line[6:], line.startswith("ok")) if line[:6].strip() else print(line)
    check("it ran to its end", done.returncode in (0, 1) and done.stdout, "" if done.returncode in (0, 1) else done.stderr[-600:])
    faults = [done.stderr[m.start():m.start() + 2500] for m in re.finditer(r"==\d+==ERROR: AddressSanitizer|\S+ runtime error", done.stderr)]
    asleep = "heap-buffer-overflow" not in play("edge").stderr
    check("no byte beside its place was touched", not faults and not asleep, "the watchdog sleeps: it does not find a mistake on purpose" if asleep else (faults or [""])[0])


# ---------------------------------------------------------------- does he hear others while he speaks himself?
def ear(folder):
    for name in ("esp_heap_caps.h", "esp_log.h", "esp_aec.h", "esp_codec_dev_vol.h", "freertos/FreeRTOS.h", "freertos/task.h"):                               # empty: voice_ear.cpp brings what would stand in them
        (folder / name).parent.mkdir(exist_ok=True)
        (folder / name).write_text("")
    if not build(HERE / "voice_ear.cpp", folder / "ear", "-Wall", "-Wextra", "-Werror", "-fsanitize=address,undefined", "-I", str(folder), "-I", str(FIRMWARE / "robot")):
        return check("voice_ear.cpp can be built", False)
    done = subprocess.run([str(folder / "ear")], capture_output=True, text=True, timeout=60, env={**os.environ, "ASAN_OPTIONS": "abort_on_error=0:exitcode=99"})
    for line in done.stdout.splitlines():
        check(line[6:], line.startswith("ok")) if line[:6].strip() else print(line)
    if done.returncode not in (0, 1) or "it ran to its end" not in done.stdout:
        check("no byte beside its place was touched", False, done.stderr[-1500:])
    link, lock = (FIRMWARE / "components/boop/CMakeLists.txt").read_text(), SOURCE / "dependencies.lock"
    check("on the chip the linker sends these calls to us", all('"-Wl,--wrap=%s"' % name in link for name in ("heap_caps_aligned_calloc", "dl_fft_table_acquire", "esp_codec_dev_vol_calc_reg")))
    if lock.is_file():
        version = re.search(r"(?ms)^  espressif/esp-sr:$.*?^    version: (\S+)$", lock.read_text())
        check("Espressif's library is still the one whose order we know", version and version[1] == "2.4.7", "another version may ask in another order: write it down anew (docs/tried.md, 2026-12-29)" if not version or version[1] != "2.4.7" else "")


# ---------------------------------------------------------------- several routers with one name
def router(folder):
    where, board = "managed_components/78__esp-wifi-connect/", "xiaozhi-esp32/main/boards/common/wifi_board.cc"
    files = {where + name: name.split("/")[-1] for name in ("wifi_manager.cc", "wifi_station.cc", "ssid_manager.cc", "include/wifi_manager.h", "include/wifi_station.h", "include/ssid_manager.h")}
    flat = program(folder, {**files, board: "wifi_board.cc"}, ["wifi_configuration_ap.h", "nvs.h", "nvs_flash.h", *["freertos/%s.h" % n for n in ("FreeRTOS", "event_groups")],
                                                              *["esp_%s.h" % n for n in ("log", "wifi", "netif", "event", "mac", "timer", "system", "idf_version", "wifi_types_generic")]], "voice_router.h")
    if not flat:
        return
    text = (flat / "wifi_board.cc").read_text()
    check("on Boop our part is around the line that makes the Wi-Fi", "boop_robot::strongest_router([&] { wifi_manager.Initialize(config); });" in text and text.count("wifi_manager.Initialize(") == 1)
    (folder / "router.cpp").write_text("".join('#include "%s"\n#undef TAG\n' % f for f in ("wifi_station.cc", "ssid_manager.cc", "wifi_manager.cc", FIRMWARE / "robot/router.cc", HERE / "voice_router.cpp")))
    ok, said = build_two(folder, flat, ("-std=c++20", "-O1", str(folder / "router.cpp"), "-o", str(folder / "router")))
    if not ok:
        return check("M5Stack's part for the Wi-Fi can be built here", False, said)
    for name in ("alone", "near", "own", "channel", "gone", "full"):
        done = subprocess.run([str(folder / "router"), name], capture_output=True, text=True, timeout=60)
        for line in done.stdout.splitlines():
            check(line[6:], line.startswith("ok"))
        if done.returncode not in (0, 1) or not done.stdout:
            check("round %s ran to its end" % name, False, done.stderr[-600:])


if __name__ == "__main__":
    PARTS = {"net": net, "bridge": bridge, "name": name, "ear": ear, "room": room, "chip": chip, "talk": talk, "router": router}
    which, words = [w for w in sys.argv[1:] if w in PARTS] or list(PARTS), [w for w in sys.argv[1:] if w not in PARTS]
    with tempfile.TemporaryDirectory(prefix="boop-voice-") as t:
        for part in which:
            print("--- " + part)
            (Path(t) / part).mkdir()
            PARTS[part](Path(t) / part, *(words if part == "talk" else []))
    print("\n%s" % ("ALL GOOD" if not bad else "%d WRONG" % bad))
    sys.exit(bad != 0)
