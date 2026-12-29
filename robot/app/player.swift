// player.swift - plays one calm sound again and again, without a gap: rain, ocean, a fireplace.
//   player /path/to/file.wav 0.35
// Commands on standard input, one per line:  volume 0.2   |   stop
// Lines on standard output:  playing   |   failed <why>
// It stops by itself when the program that started it goes away (standard input closes).
import AVFoundation
import Foundation

setvbuf(stdout, nil, _IOLBF, 0)
let words = CommandLine.arguments
guard words.count == 3, let start = Float(words[2]) else {
    print("failed usage: player <file> <volume 0..1>")
    exit(2)
}

func clamp(_ v: Float) -> Float { return max(0, min(1, v)) }

guard let sound = try? AVAudioPlayer(contentsOf: URL(fileURLWithPath: words[1])) else {
    print("failed I can't open that")
    exit(1)
}
sound.numberOfLoops = -1
sound.volume = 0
sound.play()
sound.setVolume(clamp(start), fadeDuration: 1.5)
print("playing")

func setVolume(_ v: Float) {
    sound.setVolume(clamp(v), fadeDuration: 0.4)
}

func leave() {        // fade out, stop, and go later: macOS switches the speakers off 2.2 s after the last sound, and who quits earlier can leave them on
    setVolume(0)
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.45) {
        sound.stop()
        DispatchQueue.main.asyncAfter(deadline: .now() + 3.5) { exit(0) }
    }
}

FileHandle.standardInput.readabilityHandler = { handle in
    let data = handle.availableData
    if data.isEmpty {
        handle.readabilityHandler = nil
        DispatchQueue.main.async { leave() }
        return
    }
    for line in String(decoding: data, as: UTF8.self).split(separator: "\n") {
        let part = line.split(separator: " ")
        DispatchQueue.main.async {
            if part.first == "stop" {
                leave()
            } else if part.first == "volume", part.count == 2, let v = Float(part[1]) {
                setVolume(v)
            }
        }
    }
}
RunLoop.main.run()
