// launcher.swift - the whole of "Beep Robot.app". It starts the robot's brain (service.py) as its child and waits for it.
// Why an app: macOS gives the Bluetooth permission to the app that started a program. This way it says "Beep Robot", not "Python".
//
// It looks for the brain in the folder that holds the app. SIGTERM, SIGINT and SIGHUP are passed on to the brain, and the app
// ends with the brain's exit code. A brain that does not stop within 15 seconds is ended.
// For tests: ROBOT_PYTHON and ROBOT_SCRIPT name another program and another script.
import Foundation

let robot = Bundle.main.bundleURL.deletingLastPathComponent()
let settings = ProcessInfo.processInfo.environment
let python = settings["ROBOT_PYTHON"] ?? robot.appendingPathComponent(".venv/bin/python").path
let script = settings["ROBOT_SCRIPT"] ?? robot.appendingPathComponent("service.py").path
var child: pid_t = 0

// A handler that does nothing: this process survives the signal, dispatch sees it, and the child starts with normal signals.
var listeners: [DispatchSourceSignal] = []
for number in [SIGTERM, SIGINT, SIGHUP] {
    signal(number) { _ in }
    let listener = DispatchSource.makeSignalSource(signal: number, queue: .main)
    listener.setEventHandler {
        kill(child, number)
        DispatchQueue.main.asyncAfter(deadline: .now() + 15) { kill(child, SIGKILL) }
    }
    listener.resume()
    listeners.append(listener)
}

FileManager.default.changeCurrentDirectoryPath(robot.path)
var arguments = ([python, script] + CommandLine.arguments.dropFirst()).map { strdup($0) } + [nil]
let problem = posix_spawn(&child, python, nil, nil, &arguments, environ)
if problem != 0 {
    FileHandle.standardError.write("Beep Robot cannot start \(python): \(String(cString: strerror(problem)))\n".data(using: .utf8)!)
    exit(127)
}

DispatchQueue.global().async {
    var status: Int32 = 0
    while waitpid(child, &status, 0) == -1 && errno == EINTR {}
    let killer = status & 0x7f
    exit(killer == 0 ? (status >> 8) & 0xff : 128 + killer)
}
dispatchMain()
