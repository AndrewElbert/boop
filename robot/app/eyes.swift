// eyes.swift - says what is in a small picture of the robot's camera: faces, hands, where somebody is. Apple's own Vision does it, on this Mac.
// No picture is kept here, none is written to the disk, and nothing goes to the internet: a picture comes in, a few numbers go out, and the next picture takes its place.
//
// One question on standard input: a line of JSON, and right behind it the bytes of the picture.
//   {"n": 7, "w": 160, "h": 120, "color": false, "want": ["faces", "hands"], "bytes": 19200}
//   color: false is one byte for each point (how bright), true is two (UYVY, as the camera gives them)
//   want:  faces      where they are and how they are turned
//          smile      and the points of eyes and mouth (needs faces)
//          face       and all points of a face, to draw it (needs faces)
//          hands      21 points for each hand, two hands at the most
//          body       where the people are, as a small map, to draw them
// One answer on standard output, a line of JSON. Places are from 0 to 1, from the top left corner; angles are degrees
//   {"n": 7, "ms": 24.1, "faces": [{"x": 0.31, "y": 0.22, "w": 0.2, "h": 0.27, "sure": 0.8, "roll": 3, "yaw": -10, "pitch": 4}], "hands": []}
// It ends by itself when the program that started it goes away (standard input closes).
import CoreImage
import CoreVideo
import Foundation
import Vision

setvbuf(stdout, nil, _IOLBF, 0)
setvbuf(stdin, nil, _IONBF, 0)                                              // straight from the pipe: in a buffer the end of a picture would stay until the next one comes
typealias Json = [String: Any]

func tell(_ what: Json) {
    guard let data = try? JSONSerialization.data(withJSONObject: what, options: [.sortedKeys, .withoutEscapingSlashes]) else { return }
    print(String(decoding: data, as: UTF8.self))
}
func short(_ v: CGFloat) -> Double { return (Double(v) * 1000).rounded() / 1000 }
func short(_ v: Float) -> Double { return (Double(v) * 100).rounded() / 100 }
func degrees(_ v: NSNumber?) -> Int { return Int(((v?.doubleValue ?? 0) * 180 / .pi).rounded()) }
func box(_ b: CGRect) -> Json { return ["x": short(b.minX), "y": short(1 - b.maxY), "w": short(b.width), "h": short(b.height)] }

// The tools are made once. Each of them loads something large when it is used for the first time, so only what is asked for is ever loaded.
let faces: VNDetectFaceRectanglesRequest = { let r = VNDetectFaceRectanglesRequest(); r.revision = VNDetectFaceRectanglesRequestRevision3; return r }()
let marks = VNDetectFaceLandmarksRequest()
let hands: VNDetectHumanHandPoseRequest = { let r = VNDetectHumanHandPoseRequest(); r.maximumHandCount = 2; return r }()
let body: VNGeneratePersonSegmentationRequest = { let r = VNGeneratePersonSegmentationRequest(); r.qualityLevel = .balanced; r.outputPixelFormat = kCVPixelFormatType_OneComponent8; return r }()

let JOINTS: [VNHumanHandPoseObservation.JointName] = [
    .wrist, .thumbCMC, .thumbMP, .thumbIP, .thumbTip, .indexMCP, .indexPIP, .indexDIP, .indexTip, .middleMCP, .middlePIP, .middleDIP, .middleTip,
    .ringMCP, .ringPIP, .ringDIP, .ringTip, .littleMCP, .littlePIP, .littleDIP, .littleTip]

// The picture lives in the same memory all the time. It is only made anew when the size changes
var kept: CVPixelBuffer?
func canvas(_ w: Int, _ h: Int, _ kind: OSType) -> CVPixelBuffer? {
    if let k = kept, CVPixelBufferGetWidth(k) == w, CVPixelBufferGetHeight(k) == h, CVPixelBufferGetPixelFormatType(k) == kind { return k }
    kept = nil
    CVPixelBufferCreate(nil, w, h, kind, [kCVPixelBufferIOSurfacePropertiesKey: [:]] as CFDictionary, &kept)
    return kept
}

func read(_ to: UnsafeMutableRawPointer, _ size: Int) -> Bool { return fread(to, 1, size, stdin) == size }

func points(_ r: VNFaceLandmarkRegion2D?) -> [[Double]] {                     // in the picture, from the top left
    guard let r = r else { return [] }
    return r.pointsInImage(imageSize: CGSize(width: 1, height: 1)).map { [short($0.x), short(1 - $0.y)] }
}

func answer(_ q: Json, _ image: CVPixelBuffer) -> Json {
    let want = Set(q["want"] as? [String] ?? []), began = DispatchTime.now().uptimeNanoseconds
    var a: Json = ["n": q["n"] ?? 0], jobs: [VNImageBasedRequest] = []
    if want.contains("faces") { jobs.append(faces) }
    if want.contains("hands") { jobs.append(hands) }
    if want.contains("body") { jobs.append(body) }
    let handler = VNImageRequestHandler(cvPixelBuffer: image, options: [:])
    do { if !jobs.isEmpty { try handler.perform(jobs) } } catch { a["failed"] = (error as NSError).code }

    if want.contains("faces") {
        let found = faces.results ?? []
        var list: [Json] = found.map { f in
            var one = box(f.boundingBox)
            one["sure"] = short(f.confidence); one["roll"] = degrees(f.roll); one["yaw"] = degrees(f.yaw); one["pitch"] = degrees(f.pitch)
            return one
        }
        if !found.isEmpty && (want.contains("smile") || want.contains("face")) {
            marks.inputFaceObservations = found
            try? handler.perform([marks])
            for (i, f) in (marks.results ?? []).enumerated() where i < list.count {
                guard let l = f.landmarks else { continue }
                var p: Json = ["lips": points(l.outerLips), "left": points(l.leftEye), "right": points(l.rightEye)]
                if want.contains("face") {
                    for (name, r) in [("inner", l.innerLips), ("brow", l.leftEyebrow), ("brow2", l.rightEyebrow), ("nose", l.nose), ("ridge", l.noseCrest), ("chin", l.faceContour), ("pupil", l.leftPupil), ("pupil2", l.rightPupil)] { p[name] = points(r) }
                }
                list[i]["points"] = p
            }
        }
        a["faces"] = list
    }
    if want.contains("hands") {
        a["hands"] = (hands.results ?? []).map { h -> Json in
            let all = (try? h.recognizedPoints(.all)) ?? [:]
            return ["sure": short(h.confidence), "left": h.chirality == .left,
                    "points": JOINTS.map { j -> [Double] in guard let p = all[j] else { return [0, 0, 0] }; return [short(p.location.x), short(1 - p.location.y), short(p.confidence)] }]
        }
    }
    if want.contains("body"), let mask = body.results?.first?.pixelBuffer { a["body"] = map(mask) }
    a["ms"] = (Double(DispatchTime.now().uptimeNanoseconds - began) / 1e5).rounded() / 10
    return a
}

/// Where the people are, as a small map: 80 x 60 bytes, from 0 (nobody) to 255 (surely somebody).
func map(_ mask: CVPixelBuffer) -> Json {
    CVPixelBufferLockBaseAddress(mask, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(mask, .readOnly) }
    let w = CVPixelBufferGetWidth(mask), h = CVPixelBufferGetHeight(mask), row = CVPixelBufferGetBytesPerRow(mask), wide = 80, high = 60
    guard let base = CVPixelBufferGetBaseAddress(mask), w >= wide, h >= high else { return [:] }
    let p = base.assumingMemoryBound(to: UInt8.self)
    var all = Data(count: wide * high)
    for y in 0..<high {
        for x in 0..<wide {
            var sum = 0, n = 0
            for j in y * h / high..<(y + 1) * h / high { for i in x * w / wide..<(x + 1) * w / wide { sum += Int(p[j * row + i]); n += 1 } }
            all[y * wide + x] = UInt8(sum / max(1, n))
        }
    }
    return ["w": wide, "h": high, "map": all.base64EncodedString()]
}

var more = true
while more {
    autoreleasepool {                                                       // around all of it: outside, every question left 170 bytes behind
        guard let line = readLine(strippingNewline: true) else { more = false; return }
        guard let q = (try? JSONSerialization.jsonObject(with: Data(line.utf8))) as? Json, let w = q["w"] as? Int, let h = q["h"] as? Int, let size = q["bytes"] as? Int,
              w > 15, h > 15, w <= 1280, h <= 960, size == w * h * (q["color"] as? Bool == true ? 2 : 1) else { fputs("a strange question\n", stderr); exit(1) }        // nobody knows any more where the next one begins
        let color = q["color"] as? Bool == true
        guard let image = canvas(w, h, color ? kCVPixelFormatType_422YpCbCr8 : kCVPixelFormatType_OneComponent8) else { exit(1) }
        CVPixelBufferLockBaseAddress(image, [])
        let to = CVPixelBufferGetBaseAddress(image)!, row = CVPixelBufferGetBytesPerRow(image), wide = w * (color ? 2 : 1)
        var good = true
        for y in 0..<h where good { good = read(to + y * row, wide) }
        CVPixelBufferUnlockBaseAddress(image, [])
        if !good { more = false; return }
        tell(answer(q, image))
        CVPixelBufferLockBaseAddress(image, [])
        memset(CVPixelBufferGetBaseAddress(image)!, 0, row * h)             // and nobody can look at it any more
        CVPixelBufferUnlockBaseAddress(image, [])
    }
}
