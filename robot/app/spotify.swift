// spotify.swift - presses the buttons of the Spotify app on this Mac for the robot's brain, and tells what is on.
// It is the app's own remote control for AppleScript: no password, no key, no account of a developer. The person installs Spotify and logs in.
//
// Commands on standard input, one per line:
//   track spotify:playlist:37i9...             plays it. A playlist, a singer: in random order. A song: then similar ones. An album: as it is
//   hunt spotify:artist:4gzp... yellow          looks for a song in its singer's own list, unheard; not there: the singer's songs in random order
//   dance spotify:track:4iV5... 12.5            a song from this second on, unheard until it is really there: somebody dances to it. Behind that
//                                               the list that it comes from, if it has one: spotify:playlist:37i9... Then the list goes on after it
//   where                                       at which second is it? As exactly as it can be known
//   open                                        opens the app in the background when it is closed: somebody will need it in a few seconds
//   play | pause | next                        volume 0..100.  pause: also what is only just coming does not begin any more
//   back                                       like the button in every player: the song from the beginning, or the one before if it has just begun
//   before | again                             really the one before | from the beginning
//   part 0..100                                 steps back to this part of the volume while somebody talks; 100 is normal again
//   look                                        tells everything it knows about what is on
// Lines on standard output, each one a JSON object:
//   {"app": "missing" | "closed" | "open"}          is it installed, is it running
//   {"state": "playing" | "paused" | "stopped", "title", "artist", "album", "id", "length", "at", "volume", "art"}      seconds; volume and art only after "look".
//                                                   "new": true when a list is there that somebody asked for. Until then nothing is told about it
//   {"clock": 14.31, "when": 1798765432.1, "took": 0.02, "id"}      the answer to "where": at this moment (seconds since 1970) it was at this second of the song, and asking took so long
//   {"failed": "track", "code": -1743}              -1743: the person said no (System Settings, Privacy & Security, Automation)
//                                                   -1744: macOS is asking the person right now. The wish waits for the answer
// The volume that the person chose is always remembered here: "look" tells that one, and when this program ends it is set again.
// Nobody has to ask again and again: Spotify sends a message to the whole Mac whenever a song starts, stops or changes.
// It ends by itself when the program that started it goes away (standard input closes).
import AppKit
import Foundation

setvbuf(stdout, nil, _IOLBF, 0)
let SPOTIFY = "com.spotify.client"
let ADDRESS = "^spotify:(station:)?(track|album|artist|playlist|show|episode):[A-Za-z0-9]{8,64}$"

func tell(_ what: [String: Any]) {
    guard let data = try? JSONSerialization.data(withJSONObject: what, options: [.sortedKeys, .withoutEscapingSlashes]) else { return }
    print(String(decoding: data, as: UTF8.self))
}

func later(_ seconds: Double, _ work: @escaping () -> Void) { DispatchQueue.main.asyncAfter(deadline: .now() + seconds, execute: work) }

func open() -> Bool { return !NSRunningApplication.runningApplications(withBundleIdentifier: SPOTIFY).isEmpty }

func tellApp() {
    tell(["app": open() ? "open" : NSWorkspace.shared.urlForApplication(withBundleIdentifier: SPOTIFY) == nil ? "missing" : "closed"])
}

// ---------------------------------------------------------------- the permission
var allowed = false, asking = false
var wish: (made: Date, work: () -> Void)?                 // what they wanted while macOS was still asking

/// 0: this program may press Spotify's buttons. -1743: it may not. -1744: nobody has decided yet.
func permission(_ askThem: Bool) -> Int {
    return Int(AEDeterminePermissionToAutomateTarget(NSAppleEventDescriptor(bundleIdentifier: SPOTIFY).aeDesc, typeWildCard, typeWildCard, askThem))
}

/// The first time macOS has to ask the person. Its question stays on the screen until somebody answers, even hours later.
/// (An AppleScript that simply begins takes the question away again when its time is over. Then nobody gets to see it.)
func whenAllowed(_ name: String, _ work: @escaping () -> Void) {
    if allowed { work(); return }
    let answer = permission(false)
    if answer == 0 { allowed = true; work(); return }
    tell(["failed": name, "code": answer])
    guard answer == -1744 else { return }
    if name != "look" { wish = (Date(), work) }
    guard !asking else { return }
    asking = true
    DispatchQueue.global().async {                        // this call waits for the person, and everything else goes on
        let answer = permission(true)
        DispatchQueue.main.async {
            asking = false
            allowed = answer == 0
            guard allowed else { tell(["failed": name, "code": answer]); return }
            look()
            if let w = wish, w.made.timeIntervalSinceNow > -180 { w.work() }
            wish = nil
        }
    }
}

/// Runs a few lines inside "tell application Spotify".
func ask(_ lines: String, _ name: String) -> NSAppleEventDescriptor? {
    guard open() else { tell(["failed": name, "code": -600]); return nil }           // never let AppleScript start the app, or look for one that is not there
    var problem: NSDictionary?
    let script = NSAppleScript(source: "with timeout of 20 seconds\ntell application id \"\(SPOTIFY)\"\n\(lines)\nend tell\nend timeout")
    let answer = script?.executeAndReturnError(&problem)
    if let p = problem {
        let code = (p[NSAppleScript.errorNumber] as? Int) ?? -1
        if code == -1743 || code == -1744 { allowed = false }            // switched off again in the settings
        tell(["failed": name, "code": code])
        return nil
    }
    return answer
}

// ---------------------------------------------------------------- the volume
var chosen = -1                                          // what the person wants, while it is turned down for a talk; -1: it is not turned down
var goal = 0                                             // the volume that it may have right now
var part = 100
var hush = false                                         // nobody should hear anything for a moment: a list is being shuffled
var last = (value: -1, at: Date.distantPast)             // what was set last
var gliding = false

/// Right after a change the app still tells the old volume. For half a second only our own number counts.
func volume(_ told: Int?) -> Int? { return last.at.timeIntervalSinceNow > -0.5 ? last.value : told }

/// The app tells one less than what was set, except at 0, 20, 40, 60, 80 and 100. So one more is set, and it tells what was meant.
/// Without this, reading the volume and setting it again would make the music a little quieter with every talk.
func setVolume(_ percent: Int) {
    let n = max(0, min(100, percent))
    _ = ask("set sound volume to \(n % 20 == 0 ? n : n + 1)", "volume")
    last = (n, Date())
}

/// Brings the app to the volume that it may have right now: at once, or in small steps, as a polite person would do it.
func turn(_ atOnce: Bool = false) {
    let share = hush ? 0 : part
    guard open(), allowed, share < 100 || chosen >= 0, let now = volume(ask("get sound volume", "volume").map { Int($0.int32Value) }) else { return }
    if chosen < 0 || abs(now - last.value) > 2 { chosen = now }     // not turned down yet, or somebody has moved the slider meanwhile
    last.value = now
    goal = chosen * share / 100
    if atOnce { setVolume(goal); arrived() } else if !gliding { gliding = true; glide() }
}

func glide() {
    let way = goal - last.value
    guard abs(way) > 1, open(), !hush else { gliding = false; if way != 0 || hush { setVolume(goal) }; arrived(); return }
    setVolume(last.value + (abs(way) < 4 ? way.signum() : way * 2 / 5))
    later(0.05, glide)
}

func arrived() { if part == 100, !hush { chosen = -1 } }

// ---------------------------------------------------------------- what is on
var runs = false                                         // a song is playing

/// new: a list that somebody asked for is there now
func look(_ new: Bool = false) {
    guard open() else { tellApp(); return }
    let script = """
        set s to player state as string
        if s is "stopped" then return {s, sound volume}
        set t to current track
        set cover to ""
        try
            set cover to artwork url of t
        end try
        return {s, sound volume, name of t, artist of t, album of t, id of t, duration of t, player position, cover}
        """
    guard let a = ask(script, "look"), a.numberOfItems >= 2 else { return }
    let text = { (i: Int) in a.atIndex(i)?.stringValue ?? "" }
    var out: [String: Any] = ["state": text(1), "volume": chosen >= 0 ? chosen : volume(Int(a.atIndex(2)?.int32Value ?? 0)) ?? 0]
    runs = text(1) == "playing"
    if new { out["new"] = true }
    if a.numberOfItems >= 9 {
        out["title"] = text(3); out["artist"] = text(4); out["album"] = text(5); out["id"] = text(6)
        out["length"] = (a.atIndex(7)?.doubleValue ?? 0) / 1000
        out["at"] = a.atIndex(8)?.doubleValue ?? 0
        out["art"] = text(9)
    }
    tell(out)
}

// ---------------------------------------------------------------- lists in random order
var mix = 0, mixing = false                              // which list, and is it still being shuffled
var first = ""                                           // its first song, which nobody has to hear

func glance() -> (state: String, id: String, at: Double) {
    let a = ask("set i to \"\"\nset p to 0\ntry\nset i to id of current track\nset p to player position\nend try\nreturn {player state as string, i, p}", "glance")
    return (a?.atIndex(1)?.stringValue ?? "", a?.atIndex(2)?.stringValue ?? "", a?.atIndex(3)?.doubleValue ?? 0)
}

/// The app forgets "random" with every new list, always begins it with the first song, and does not hear an "on" that comes right after an "off".
/// So: off, start the list, wait until it is there, on, next song. All of that takes less than a second, and nobody hears it.
/// A radio cannot be shuffled. There it skips a few songs instead, so that it does not begin the same way every time.
func shuffle(_ address: String) {
    whenItPlays(address) { mine, one in
        first = one
        let radio = address.hasPrefix("spotify:station:")
        if !radio { _ = ask("set shuffling to true", "shuffle") }
        later(0.15) {
            guard mine == mix, mixing else { return }
            _ = ask("repeat \(radio ? Int.random(in: 1...5) : 1) times\nnext track\nend repeat", "next")
            later(1.5) { if mine == mix, mixing { mixed() } }                    // a list with only one song
        }
    }
}

/// Starts a list without a sound, and goes on when it is really there: with the number of this try, and the id of the first song.
func whenItPlays(_ address: String, _ list: String? = nil, _ then: @escaping (Int, String) -> Void) {
    let before = glance(), begin = Date()
    mix += 1
    let mine = mix
    mixing = true; first = ""; hush = true
    turn(true)
    guard ask("set shuffling to false\nplay track \"\(address)\"" + (list.map { " in context \"\($0)\"" } ?? ""), "track") != nil else { mixed(false); return }
    func wait() {
        guard mine == mix, mixing else { return }
        let now = glance(), passed = -begin.timeIntervalSinceNow
        // for a moment there is no song at all, and that is not the beginning of the list
        if now.state == "playing", now.id != "", now.id != before.id || now.at < before.at - 0.5 || (passed > 0.8 && now.at < 1.5) { then(mine, now.id) }
        else if passed < 5 { later(0.1, wait) } else { mixed() }
    }
    later(0.2, wait)
}

/// "Dreams - 2004 Remaster" -> "dreams", but "Cruise - Remix" -> "cruiseremix", because that is another song.
/// The brain writes the title that it looks for in the same way (letters() in spotify.py), and a test compares the two.
func letters(_ title: String) -> String {
    let plain = title.decomposedStringWithCompatibilityMapping.unicodeScalars.filter { $0.properties.canonicalCombiningClass == .notReordered }     // é -> e
    var name = String(String.UnicodeScalarView(plain)).lowercased(), more = ""
    for mark in [" - ", " (", " ["] {
        if let r = name.range(of: mark), r.lowerBound > name.startIndex { more = name[r.lowerBound...] + more; name = String(name[..<r.lowerBound]) }
    }
    for word in ["acoustic", "cover", "demo", "instrumental", "karaoke", "live", "remix", "slowed", "sped up", "unplugged"] {
        if more.range(of: "\\b\(word)\\b", options: .regularExpression) != nil { name += word }
    }
    return name.filter { $0.isLetter || $0.isNumber }
}
if CommandLine.arguments.dropFirst().first == "letters" {               // only for that test
    while let title = readLine() { print(letters(title)) }
    exit(0)
}

/// Nobody on the internet could tell the number of a song. So: through the singer's own list, more than ten songs a second, and nobody hears it.
/// The list has about 40 songs, the best known first. It looks at 25 of them, because Spotify notices every song that somebody skips.
/// After the last one there is no song at all for a moment, or the list begins again.
func hunt(_ address: String, _ wanted: String) {
    whenItPlays(address) { mine, start in
        func look(_ step: Int, _ title: String) {
            guard mine == mix, mixing else { return }
            if letters(title) == wanted { _ = ask("set player position to 0", "again"); mixed(); return }
            let next = step < 25 ? ask("""
                set n to ""
                try
                    set n to id of current track
                end try
                next track
                repeat 40 times
                    try
                        if (id of current track) is not n then return {id of current track, name of current track}
                    end try
                    delay 0.02
                end repeat
                return {"", ""}
                """, "hunt") : nil
            let id = next?.atIndex(1)?.stringValue ?? ""
            if id == "" || id == start { shuffle(address) } else { later(0.005) { look(step + 1, next?.atIndex(2)?.stringValue ?? "") } }
        }
        look(0, ask("return name of current track", "hunt")?.stringValue ?? "")
    }
}

/// Somebody dances to this song, so it begins at one exact second. But the clock of the app already runs while the song is still on its way over the internet. When the sound really begins,
/// the clock jumps back to zero and the second is forgotten: after one second, or after three when the app was closed. So: set it, wait for that jump, set it again. Nobody hears any of it.
func dance(_ address: String, _ second: Double, _ list: String?) {
    whenItPlays(address, list) { mine, one in
        if let l = list {
            if one != address { dance(address, second, nil); return }           // it is not in that list any more: then without the list
            if l.contains(":playlist:") || l.contains(":artist:") { _ = ask("set shuffling to true", "shuffle") }         // as it was before, see shuffle()
        }
        let begin = Date(), patience = ready.timeIntervalSinceNow > -10 ? 4.0 : 1.5
        var from = 0.0, since = begin, real = false
        func jump() { _ = ask("set player position to \(second)", "dance"); from = glance().at; since = Date() }
        func wait() {
            guard mine == mix, mixing else { return }
            let now = glance(), ran = -since.timeIntervalSinceNow, off = now.at - from - ran, passed = -begin.timeIntervalSinceNow       // off: 0 as long as it runs as a clock does
            var there = false
            if !real, off < -0.15 || passed > patience { real = true; jump(); there = second < 1 }          // a song that begins with its first beat has no time for a second look
            else if abs(off) > 0.06 { if real, now.at < second - 1 { jump() } else { from = now.at; since = Date() } }
            else { there = real && ran > 0.25 }
            if there || passed > 9 { mixed(); whereIsIt(); keep(16) } else { later(0.1, wait) }
        }
        func keep(_ times: Int) {                                               // with a slow internet the jump comes when people hear it already
            guard mine == mix, times > 0 else { return }
            let now = glance()
            if now.state == "playing", now.id == one, now.at < second - 1 { jump(); whereIsIt() }
            later(0.25) { keep(times - 1) }
        }
        jump()
        later(0.1, wait)
    }
}

/// The app answers within a few hundredths of a second. The middle of that time is the best guess for the moment that it means.
func whereIsIt() {
    let begin = Date(), now = glance(), end = Date()
    guard now.state == "playing" else { return }
    tell(["clock": now.at, "when": (begin.timeIntervalSince1970 + end.timeIntervalSince1970) / 2, "took": end.timeIntervalSince(begin), "id": now.id])
}

/// The song that counts is on: now everybody may hear it and know about it.
func mixed(_ tellIt: Bool = true) {
    mixing = false; hush = false
    turn(true)
    if tellIt { look(true) }
}

/// The app may still be closed: open it in the background, and give it time to log in before the first command.
/// Only the newest wish counts. Who says "pause" meanwhile, or wishes for something else, does not get the old one any more.
var newest = 0, ready = Date.distantPast                    // ready: from then on it has logged in
func whenOpen(_ then: @escaping () -> Void) {
    newest += 1
    let mine = newest
    func go() {
        guard mine == newest else { return }
        if ready > Date() { later(0.2, go) } else { then() }
    }
    if open() { go(); return }
    guard let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: SPOTIFY) else { tellApp(); return }
    let how = NSWorkspace.OpenConfiguration()
    how.activates = false
    how.hides = true
    ready = Date(timeIntervalSinceNow: 20)
    NSWorkspace.shared.openApplication(at: url, configuration: how) { _, problem in
        later(0) {
            ready = Date(timeIntervalSinceNow: problem == nil ? 6 : 0)
            if let p = problem { tell(["failed": "open", "code": (p as NSError).code]) } else { go() }
        }
    }
}

/// They want it quiet, but a song was only just on its way. It may begin a moment after "pause", so look again.
func stayQuiet(_ times: Int) {
    let mine = newest
    later(0.6) {
        guard mine == newest, open() else { return }
        if glance().state == "playing" { _ = ask("pause", "pause") }
        if times > 1 { stayQuiet(times - 1) }
    }
}

func obey(_ line: String) {
    let words = line.split(separator: " ").map(String.init)
    let number = words.count > 1 ? Int(words[1]) : nil
    switch words.first {
    case "track":
        guard words.count > 1, words[1].range(of: ADDRESS, options: .regularExpression) != nil else { tell(["failed": "track", "code": -50]); return }
        let address = words[1], kind = address.split(separator: ":")[1]
        whenOpen { whenAllowed("track") {
            if ["playlist", "artist", "station"].contains(kind) { shuffle(address); return }
            if mixing { mixed(false) }
            if part < 100 { turn(true) }                            // somebody is talking: begin quietly
            // a song is a list with one entry. With "repeat" on it would come again and again; without it, similar songs follow
            _ = ask((kind == "track" ? "set repeating to false\n" : "") + "play track \"\(address)\"", "track")
            later(0.6) { if !mixing { look() } }                    // the song that is on already, wished once more: the app does not tell anybody
        } }
    case "hunt":
        guard words.count > 2, words[1].range(of: ADDRESS, options: .regularExpression) != nil else { tell(["failed": "hunt", "code": -50]); return }
        whenOpen { whenAllowed("hunt") { hunt(words[1], words[2]) } }
    case "dance":
        guard words.count > 2, words[1].hasPrefix("spotify:track:") || words[1].hasPrefix("spotify:episode:"), words[1].range(of: ADDRESS, options: .regularExpression) != nil, let second = Double(words[2]), second >= 0 else { tell(["failed": "dance", "code": -50]); return }
        let list = words.count > 3 && words[3].range(of: ADDRESS, options: .regularExpression) != nil ? words[3] : nil
        whenOpen { whenAllowed("dance") { dance(words[1], second, list) } }
    case "where": if open(), allowed, !mixing { whereIsIt() }
    case "play": whenOpen { whenAllowed("play") { _ = ask("play", "play") } }
    case "open": whenOpen {}
    case "pause":
        wish = nil; newest += 1                                     // they want it quiet now
        guard open(), allowed else { return }
        _ = ask("pause", "pause")
        if mixing { mixed(); stayQuiet(4) }
    case "next", "back", "before", "again":
        let how = ["next": "next track", "back": "previous track", "before": "set player position to 0\nprevious track", "again": "set player position to 0\nplay"][words[0]]!
        guard open(), allowed, !mixing else { return }
        _ = ask(how, words[0])
        later(0.5) { if !mixing { look() } }                        // when the same song begins again, the app does not tell anybody
    case "volume":
        guard let n = number, open(), allowed else { return }
        if chosen >= 0 { chosen = max(0, min(100, n)); turn() } else { setVolume(n) }
    case "part": if let n = number { part = max(0, min(100, n)); turn() }
    case "look": if open() { whenAllowed("look") { look() } } else { tellApp() }
    default: break
    }
}

DistributedNotificationCenter.default().addObserver(forName: Notification.Name("com.spotify.client.PlaybackStateChanged"), object: nil, queue: .main) { note in
    let info = note.userInfo ?? [:]
    let number = { (key: String) in (info[key] as? NSNumber)?.doubleValue ?? 0 }
    let state = (info["Player State"] as? String ?? "stopped").lowercased()
    runs = state == "playing"
    if mixing {
        if runs, first != "", info["Track ID"] as? String != first { mixed() }
        return
    }
    var out: [String: Any] = ["state": state]
    if let title = info["Name"] as? String {
        out["title"] = title; out["artist"] = info["Artist"] as? String ?? ""; out["album"] = info["Album"] as? String ?? ""
        out["id"] = info["Track ID"] as? String ?? ""; out["length"] = number("Duration") / 1000; out["at"] = number("Playback Position")
    }
    tell(out)
}
for name in [NSWorkspace.didLaunchApplicationNotification, NSWorkspace.didTerminateApplicationNotification] {
    NSWorkspace.shared.notificationCenter.addObserver(forName: name, object: nil, queue: .main) { note in
        guard (note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication)?.bundleIdentifier == SPOTIFY else { return }
        tellApp()
        later(5) { if open(), chosen >= 0 { turn(true) } }             // it was closed while it whispered, and came back as quiet as that
    }
}

FileHandle.standardInput.readabilityHandler = { handle in
    let data = handle.availableData
    if data.isEmpty { DispatchQueue.main.async { part = 100; hush = false; turn(true); exit(0) }; handle.readabilityHandler = nil; return }
    for line in String(decoding: data, as: UTF8.self).split(separator: "\n") { DispatchQueue.main.async { obey(String(line)) } }
}
/// Somebody may drag the song or the volume in the app's own window, and that is never told. So it looks from time to time.
Timer.scheduledTimer(withTimeInterval: 10, repeats: true) { _ in if runs, allowed, !mixing, open() { look() } }
tellApp()
RunLoop.main.run()
