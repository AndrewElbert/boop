// speaker.swift - plays every short sound of the robot's brain: voices, effects, melodies and songs.
// One program for all of them: when many small players come and go on a busy Mac, macOS's sound system falls behind (seen on 2026-12-27).
//   Commands on standard input:   play <number> <volume 0..1> <file>   |   stop <number>
//   Answers on standard output:   on <number>   |   done <number>   |   failed <number>
// It ends by itself when the program that started it goes away (standard input closes).
import AVFoundation
import Foundation

setvbuf(stdout, nil, _IOLBF, 0)

final class Speaker: NSObject, AVAudioPlayerDelegate {
    var playing: [String: AVAudioPlayer] = [:]
    var lastSound = Date.distantPast

    func play(_ number: String, _ volume: Float, _ path: String) {
        guard let player = try? AVAudioPlayer(contentsOf: URL(fileURLWithPath: path)) else {
            print("failed \(number)")
            return
        }
        player.delegate = self
        player.volume = max(0, min(1, volume))
        playing[number] = player
        if player.play() {
            print("on \(number)")
        } else {
            playing[number] = nil
            print("failed \(number)")
        }
    }

    func stop(_ number: String) {                     // a very short fade, so it does not click
        guard let player = playing[number] else { return }
        player.setVolume(0, fadeDuration: 0.03)
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { self.ended(player) }
    }

    func ended(_ player: AVAudioPlayer) {
        guard let number = playing.first(where: { $0.value === player })?.key else { return }
        player.stop()
        playing[number] = nil
        lastSound = Date()
        print("done \(number)")
    }

    func leave() {
        if !playing.isEmpty { lastSound = Date() }
        for player in playing.values { player.stop() }
        // macOS switches the speakers off 2.2 s after the last sound. Who quits earlier can leave them on.
        DispatchQueue.main.asyncAfter(deadline: .now() + max(0, 3.5 + lastSound.timeIntervalSinceNow)) { exit(0) }
    }

    func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully ok: Bool) { ended(player) }
    func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: Error?) { ended(player) }
}

let speaker = Speaker()
Thread.detachNewThread {
    while let line = readLine() {
        let part = line.split(separator: " ", maxSplits: 3).map(String.init)
        DispatchQueue.main.async {
            if part.count == 4, part[0] == "play" {
                speaker.play(part[1], Float(part[2]) ?? 0, part[3])
            } else if part.count == 2, part[0] == "stop" {
                speaker.stop(part[1])
            }
        }
    }
    DispatchQueue.main.async { speaker.leave() }
}
RunLoop.main.run()
