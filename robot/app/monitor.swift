// monitor.swift - Boop, always open on this Mac: a window with the page app/monitor.html, and his eyes in the menu bar, which every other app leaves visible.
//
// It knows nothing about his health. The page decides and says what the menu bar shows and when somebody has to be called. The page lies in the app and not in the brain,
// so it can still speak when the brain is off. app/make_monitor.sh builds it, "robot monitor" opens it, launchd opens it at every login (app/monitor.plist).
//
// Nobody closes it by accident, the owner wants it that way: its frame has no buttons, a click on the eyes only shows it, and what makes it vanish or stretches it is undone.
// Away on purpose: right click on the eyes, "Close ...", and type bye. It is back at the next login. For good: robot monitor off.
import AppKit
import IOKit.ps
import IOKit.pwr_mgt
import UserNotifications
import WebKit

// To try it out: BOOP_FOLDER and BOOP_PORT (another brain), BOOP_QUIET=1 (no notifications), BOOP_PICTURE=FILE.png (a picture of the page after five seconds, then it quits).
// BOOP_TRY=FILE.png: all accidents one after the other, out of sight. It says which of them got through, and FILE is a picture of the question before it closes.
let given = ProcessInfo.processInfo.environment
let folder = given["BOOP_FOLDER"] ?? Bundle.main.object(forInfoDictionaryKey: "BoopFolder") as? String ?? NSHomeDirectory() + "/homelab/robot"
let door = given["BOOP_PORT"] ?? "8095"
let kept = UserDefaults.standard

/// Two quick clicks on any of its edges would stretch it over the whole screen.
final class Window: NSWindow {
    override func sendEvent(_ e: NSEvent) {
        let inside = NSRect(x: 8, y: 8, width: frame.width - 16, height: contentLayoutRect.maxY - 8)
        if [.leftMouseDown, .leftMouseUp].contains(e.type) && e.clickCount > 1 && !inside.contains(e.locationInWindow) { return }
        super.sendEvent(e)
    }
}

/// Boop, a little worried.
func face() -> NSImage {
    NSImage(size: NSSize(width: 64, height: 64), flipped: true) { all in
        NSColor(red: 1, green: 0.945, blue: 0.863, alpha: 1).set()
        NSBezierPath(roundedRect: all, xRadius: 15, yRadius: 15).fill()
        for x in [CGFloat(21), 43] {
            NSColor(red: 0.137, green: 0.157, blue: 0.29, alpha: 1).set()
            NSBezierPath(ovalIn: NSRect(x: x - 6.5, y: 16, width: 13, height: 18)).fill()
            NSColor.white.set()
            NSBezierPath(ovalIn: NSRect(x: x - 0.5, y: 19, width: 4.4, height: 4.4)).fill()
        }
        NSColor(red: 0.137, green: 0.157, blue: 0.29, alpha: 1).set()
        let mouth = NSBezierPath(); mouth.lineWidth = 2.6; mouth.lineCapStyle = .round
        mouth.move(to: NSPoint(x: 27, y: 48)); mouth.curve(to: NSPoint(x: 37, y: 48), controlPoint1: NSPoint(x: 30, y: 44.5), controlPoint2: NSPoint(x: 34, y: 44.5)); mouth.stroke()
        return true
    }
}

/// Boop's eyes, 14 points high. macOS colors them: dark on a light menu bar, light on a dark one.
func eyes(_ how: String) -> NSImage {
    let image = NSImage(size: NSSize(width: how == "listening" ? 30 : 20, height: 14), flipped: true) { _ in
        NSColor.black.set()
        let left: CGFloat = how == "listening" ? 10 : 5, right = left + 10
        for x in [left, right] {
            let round = NSRect(x: x - 3.6, y: 1.5, width: 7.2, height: 11)
            switch how {
            case "asleep":
                let p = NSBezierPath(); p.lineWidth = 1.8; p.lineCapStyle = .round
                p.move(to: NSPoint(x: x - 3.4, y: 6.4)); p.curve(to: NSPoint(x: x + 3.4, y: 6.4), controlPoint1: NSPoint(x: x - 1.8, y: 10), controlPoint2: NSPoint(x: x + 1.8, y: 10)); p.stroke()
            case "empty":
                let p = NSBezierPath(ovalIn: round.insetBy(dx: 0.6, dy: 0.6)); p.lineWidth = 1.2; p.setLineDash([2, 1.6], count: 2, phase: 0); p.stroke()
            default:
                NSBezierPath(ovalIn: round).fill()
                NSGraphicsContext.current?.compositingOperation = .destinationOut
                NSBezierPath(ovalIn: NSRect(x: x + 0.2, y: 3, width: 2.4, height: 2.8)).fill()
                NSGraphicsContext.current?.compositingOperation = .sourceOver
            }
        }
        if how == "listening" {
            for (x, side) in [(left - 5, CGFloat(-1)), (right + 5, CGFloat(1))] {
                let p = NSBezierPath(); p.lineWidth = 1.5; p.lineCapStyle = .round
                p.move(to: NSPoint(x: x, y: 3.6)); p.curve(to: NSPoint(x: x, y: 10.4), controlPoint1: NSPoint(x: x + side * 3, y: 5.4), controlPoint2: NSPoint(x: x + side * 3, y: 8.6)); p.stroke()
            }
        }
        return true
    }
    image.isTemplate = true
    return image
}

final class Monitor: NSObject, NSApplicationDelegate, NSWindowDelegate, NSTextFieldDelegate, WKNavigationDelegate, WKScriptMessageHandler, UNUserNotificationCenterDelegate {
    var window: NSWindow!, web: WKWebView!, sign: NSStatusItem!
    var size = NSSize.zero, hand = false, closer: NSButton?                     // as large as a hand made it; is a hand at it; the button that waits for "bye"
    var answered = Date(), awake: IOPMAssertionID = 0
    var day = kept.string(forKey: "day") ?? "", saved = Date(), called = ""     // his last 24 hours, for when the brain is off; what somebody was called for

    func applicationDidFinishLaunching(_ note: Notification) {
        kept.register(defaults: ["front": true])
        sign = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        sign.button?.imagePosition = .imageLeading
        sign.button?.target = self
        sign.button?.action = #selector(pressed)
        sign.button?.sendAction(on: [.leftMouseUp, .rightMouseUp])
        show(sign: "empty", word: "", tip: "One moment")

        let c = WKWebViewConfiguration()
        c.websiteDataStore = .nonPersistent()
        c.userContentController.add(self, name: "monitor")
        c.preferences.inactiveSchedulingPolicy = .none                          // the menu bar has to stay right when another window covers this one
        let room = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 788)
        size = NSSize(width: 480, height: min(788, room.height))
        window = Window(contentRect: NSRect(x: room.maxX - size.width, y: room.maxY - size.height, width: size.width, height: size.height),
                        styleMask: [.titled, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        for button in [NSWindow.ButtonType.closeButton, .miniaturizeButton, .zoomButton] { window.standardWindowButton(button)?.isHidden = true; window.standardWindowButton(button)?.isEnabled = false }
        window.title = "Boop"
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.isMovableByWindowBackground = true
        window.isReleasedWhenClosed = false
        window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        window.contentMinSize = NSSize(width: 360, height: 348)
        window.level = kept.bool(forKey: "front") ? .floating : .normal
        web = WKWebView(frame: window.contentView!.bounds, configuration: c)
        web.autoresizingMask = [.width, .height]
        web.navigationDelegate = self
        web.setValue(false, forKey: "drawsBackground")
        window.contentView!.addSubview(web)
        window.setFrameAutosaveName("Boop")                                     // the same place and size as last time
        if given["BOOP_PICTURE"] ?? given["BOOP_TRY"] != nil { window.setFrameAutosaveName(""); window.setFrame(NSRect(x: -4000, y: 0, width: 480, height: 788), display: false) }
        size = window.frame.size
        window.delegate = self
        window.orderFrontRegardless()                                           // it is there, but it takes the keyboard from nobody
        NSWorkspace.shared.notificationCenter.addObserver(self, selector: #selector(woke), name: NSWorkspace.didWakeNotification, object: nil)
        Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { _ in self.look() }
        open()
        look()
        if given["BOOP_QUIET"] == nil && Bundle.main.bundleIdentifier != nil {
            UNUserNotificationCenter.current().delegate = self
            UNUserNotificationCenter.current().requestAuthorization(options: [.alert]) { yes, why in NSLog("Boop: notifications are %@. %@", yes ? "on" : "off", why?.localizedDescription ?? "") }
        }
        if let file = given["BOOP_TRY"] { DispatchQueue.main.asyncAfter(deadline: .now() + 2) { self.accidents(file) } }
        if let file = given["BOOP_PICTURE"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 5) {
                self.web.takeSnapshot(with: nil) { image, _ in
                    if let t = image?.tiffRepresentation, let b = NSBitmapImageRep(data: t) { try? b.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: file)) }
                    NSApp.terminate(nil)
                }
            }
        }
    }

    // ------------------------------------------------------------------ the page
    func open() {
        let key = ((try? String(contentsOfFile: folder + "/data/remote.key", encoding: .utf8)) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let words = try! JSONSerialization.data(withJSONObject: ["key": key, "port": door, "story": day, "called": called])
        let c = web.configuration.userContentController
        c.removeAllUserScripts()
        c.addUserScript(WKUserScript(source: "window.boop = " + String(decoding: words, as: UTF8.self), injectionTime: .atDocumentStart, forMainFrameOnly: true))
        let page = URL(fileURLWithPath: folder + "/app/monitor.html")
        web.loadFileURL(page, allowingReadAccessTo: page)
        answered = Date()
    }

    func webViewWebContentProcessDidTerminate(_ v: WKWebView) { open() }

    func webView(_ v: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(a.request.url?.isFileURL == true ? .allow : .cancel)    // this window shows Boop and nothing else
    }

    /// Twice a minute: does the page still live? A frozen "All good" is the worst thing that a monitor can show.
    func look() {
        if Date().timeIntervalSince(answered) > 75 { open() }
        web.evaluateJavaScript("window.alive ? alive() : 0") { value, _ in if (value as? NSNumber)?.boolValue == true { self.answered = Date() } }
        if !window.isVisible { window.orderFrontRegardless() }                  // whatever it was
        stay()
    }

    // ------------------------------------------------------------------ it stays
    func applicationDidHide(_ note: Notification) { NSApp.unhideWithoutActivation() }                               // "Hide Others" in another app
    func windowShouldClose(_ w: NSWindow) -> Bool { false }
    func windowShouldZoom(_ w: NSWindow, toFrame f: NSRect) -> Bool { false }

    /// Only a hand on its edge changes its size. macOS stretches a window that touches the menu bar over the whole screen, and calls that a hand as well: so ask the mouse.
    func windowWillStartLiveResize(_ note: Notification) { hand = NSEvent.pressedMouseButtons & 1 == 1 }
    func windowDidEndLiveResize(_ note: Notification) { if hand { size = window.frame.size }; hand = false; windowDidResize(note) }
    func windowDidResize(_ note: Notification) {
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(home), object: nil)
        if !hand && window.frame.size != size { perform(#selector(home), with: nil, afterDelay: 0.5) }
    }

    /// Back to the right edge of its screen, as large as it was.
    @objc func home() {
        guard let room = (window.screen ?? NSScreen.main)?.visibleFrame else { return }
        let s = NSSize(width: min(size.width, room.width), height: min(size.height, room.height))
        window.setFrame(NSRect(x: room.maxX - s.width, y: room.maxY - s.height, width: s.width, height: s.height), display: true)
    }

    /// The only way out: three letters.
    func question() -> NSAlert {
        let a = NSAlert(), field = NSTextField(frame: NSRect(x: 0, y: 0, width: 200, height: 24))
        a.icon = face()
        a.messageText = "Close Boop's window?"
        a.informativeText = "Then nobody tells you when he needs you. It comes back at the next login, or with: robot monitor\n\nTo close it, type bye."
        a.addButton(withTitle: "Keep it open").keyEquivalent = "\u{1b}"
        closer = a.addButton(withTitle: "Close it")
        closer?.isEnabled = false
        field.placeholderString = "bye"
        field.delegate = self
        a.accessoryView = field
        a.window.initialFirstResponder = field
        a.window.level = .modalPanel
        return a
    }

    func controlTextDidChange(_ note: Notification) {
        let bye = (note.object as? NSTextField)?.stringValue.trimmingCharacters(in: .whitespaces).lowercased() == "bye"
        closer?.isEnabled = bye
        closer?.keyEquivalent = bye ? "\r" : ""
    }

    @objc func leave() {
        NSApp.activate(ignoringOtherApps: true)
        if question().runModal() == .alertSecondButtonReturn { NSApp.terminate(nil) }
    }

    /// Everything that a hand does by accident, out of sight.
    func accidents(_ file: String) {
        func key(_ c: String, _ code: UInt16, _ with: NSEvent.ModifierFlags = .command) {
            NSApp.sendEvent(NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: with, timestamp: 0, windowNumber: window.windowNumber, context: nil, characters: c, charactersIgnoringModifiers: c, isARepeat: false, keyCode: code)!)
        }
        func twice(_ x: CGFloat, _ y: CGFloat) {                                 // into the queue: a window that is being pulled takes the next ones from there
            for (n, t) in [(1, NSEvent.EventType.leftMouseDown), (1, .leftMouseUp), (2, .leftMouseDown), (2, .leftMouseUp)] {
                NSApp.postEvent(NSEvent.mouseEvent(with: t, location: NSPoint(x: x, y: y), modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil, eventNumber: n, clickCount: n, pressure: 1)!, atStart: false)
            }
        }
        let first = window.frame.size
        let all: [(String, () -> Void)] = [
            ("Command W", { key("w", 13) }), ("Command Q", { key("q", 12) }), ("Command M", { key("m", 46) }), ("Command H", { key("h", 4) }), ("Escape", { key("\u{1b}", 53, []) }),
            ("the red button", { self.window.performClose(nil) }), ("the yellow button", { self.window.performMiniaturize(nil) }), ("the green button", { self.window.performZoom(nil) }),
            ("zoom", { self.window.zoom(nil) }), ("two clicks at the top", { twice(240, first.height - 8) }), ("two clicks on its left edge", { twice(1, 400) }), ("a click on the eyes", { self.pressed() }),
            ("stretched by macOS", { self.window.setFrame(NSScreen.main!.visibleFrame, display: true, animate: true) }), ("hidden by another app", { NSApp.hide(nil) }), ("gone for no reason", { self.window.orderOut(nil); self.look() })]
        var wrong = 0
        func next(_ i: Int) {
            guard i < all.count else {
                let a = question(), field = a.accessoryView as! NSTextField, shut = !closer!.isEnabled
                a.layout()
                field.stringValue = "Bye "; controlTextDidChange(Notification(name: NSControl.textDidChangeNotification, object: field))
                let v = a.window.contentView!, b = v.bitmapImageRepForCachingDisplay(in: v.bounds)!
                v.cacheDisplay(in: v.bounds, to: b)
                try? b.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: file))
                if !(shut && closer!.isEnabled) { wrong += 1 }
                print("\(shut && closer!.isEnabled ? "ok   " : "WRONG") the way out opens only for the word\n\(wrong == 0 ? "ALL GOOD" : "\(wrong) WRONG")")
                exit(wrong == 0 ? 0 : 1)
            }
            all[i].1()
            DispatchQueue.main.asyncAfter(deadline: .now() + (all[i].0.hasPrefix("stretched") ? 1.6 : 0.8)) {
                let good = self.window.isVisible && !self.window.isMiniaturized && !NSApp.isHidden && self.window.frame.size == first
                if !good { wrong += 1 }
                print("\(good ? "ok   " : "WRONG") \(all[i].0)\(good ? "" : ": visible \(self.window.isVisible), \(self.window.frame)")")
                next(i + 1)
            }
        }
        next(0)
    }

    @objc func woke() {
        answered = Date()
        web.evaluateJavaScript("window.wake && wake()") { _, _ in }
    }

    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let d = m.body as? [String: Any] else { return }
        if let how = d["sign"] as? String { show(sign: how, word: d["word"] as? String ?? "", tip: d["tip"] as? String ?? "") }
        if d["start"] != nil { run("start", "--no-stage") }
        if d["numbers"] != nil { run("health", "page") }
        if let text = d["copy"] as? String { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(text, forType: .string) }
        if let title = d["call"] as? String { called = d["cause"] as? String ?? ""; call(title, d["text"] as? String ?? "") }
        if let text = d["keep"] as? String { day = text; if Date().timeIntervalSince(saved) > 600 { save() } }
        if d["over"] != nil { called = ""; if given["BOOP_QUIET"] == nil { UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: ["boop"]) } }
    }

    func save() { saved = Date(); kept.set(day, forKey: "day") }
    func applicationWillTerminate(_ note: Notification) { save() }

    func run(_ words: String...) {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/bash")
        p.arguments = [folder + "/robot"] + words
        p.standardOutput = FileHandle.nullDevice
        p.standardError = FileHandle.nullDevice
        try? p.run()
    }

    // ------------------------------------------------------------------ calling somebody: one line at the corner of the screen, never a sound
    func call(_ title: String, _ text: String) {
        guard given["BOOP_QUIET"] == nil else { return }
        let c = UNMutableNotificationContent()
        c.title = title
        c.body = text
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: "boop", content: c, trigger: nil))
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification, withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) { done([.banner, .list]) }
    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse, withCompletionHandler done: @escaping () -> Void) { show(); done() }

    // ------------------------------------------------------------------ the menu bar
    func show(sign how: String, word: String, tip: String) {
        sign.button?.image = eyes(how)
        sign.button?.title = word.isEmpty ? "" : " " + word
        sign.button?.toolTip = tip
        sign.button?.setAccessibilityLabel("Boop. " + tip)
    }

    @objc func pressed() {
        let e = NSApp.currentEvent
        guard e?.type == .rightMouseUp || e?.modifierFlags.contains(.control) == true else { return show() }
        let menu = NSMenu()
        for (title, action, on) in [("Stay in front", #selector(front), kept.bool(forKey: "front")), ("Keep the screen on", #selector(light), kept.bool(forKey: "light")), ("All numbers", #selector(numbers), false)] {
            let i = menu.addItem(withTitle: title, action: action, keyEquivalent: "")
            i.target = self
            i.state = on ? .on : .off
        }
        menu.addItem(.separator())
        menu.addItem(withTitle: "Close ...", action: #selector(leave), keyEquivalent: "").target = self
        sign.menu = menu
        sign.button?.performClick(nil)
        sign.menu = nil                                                         // or the next left click would open the menu, too
    }

    @objc func show() {
        if let room = window.screen?.visibleFrame, room.intersection(window.frame).width > window.frame.width / 2 {} else if given["BOOP_TRY"] == nil { home() }           // pushed out of sight
        if given["BOOP_QUIET"] == nil { NSApp.activate(ignoringOtherApps: true) }
        window.makeKeyAndOrderFront(nil)
    }

    @objc func numbers() { run("health", "page") }
    @objc func front() { kept.set(!kept.bool(forKey: "front"), forKey: "front"); window.level = kept.bool(forKey: "front") ? .floating : .normal }
    @objc func light() { kept.set(!kept.bool(forKey: "light"), forKey: "light"); stay() }

    /// Keeps the screen on by day and on the cable, if somebody wants that. While it is on, the Mac does not lock itself either, so it is off until somebody says yes.
    func stay() {
        let hour = Calendar.current.component(.hour, from: Date()), cable = IOPSGetTimeRemainingEstimate() == kIOPSTimeRemainingUnlimited
        let want = kept.bool(forKey: "light") && (8..<23).contains(hour) && cable && window.isVisible
        if want && awake == 0 { IOPMAssertionCreateWithName(kIOPMAssertionTypePreventUserIdleDisplaySleep as CFString, IOPMAssertionLevel(kIOPMAssertionLevelOn), "Boop's window is always up" as CFString, &awake) }
        if !want && awake != 0 { IOPMAssertionRelease(awake); awake = 0 }
    }

    func applicationShouldHandleReopen(_ app: NSApplication, hasVisibleWindows: Bool) -> Bool { show(); return true }
}

let app = NSApplication.shared
let monitor = Monitor()
app.delegate = monitor
app.setActivationPolicy(.accessory)
app.run()
