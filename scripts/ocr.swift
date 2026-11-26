// Taionis (太元) image-AI — local OCR with macOS Vision (no network, no API key).
// Usage: ocr <image> [rotation-degrees: 0|90|270]
// Prints JSON: [{"text","confidence","box":[x,y,w,h]}] in pixels of the (rotated) image, origin top-left.
import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 2, let image = NSImage(contentsOfFile: args[1]),
      var cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    FileHandle.standardError.write("usage: ocr <image> [0|90|270]\n".data(using: .utf8)!)
    exit(2)
}
let rotation = args.count >= 3 ? Int(args[2]) ?? 0 : 0

func rotate(_ img: CGImage, degrees: Int) -> CGImage {
    if degrees % 360 == 0 { return img }
    let w = img.width, h = img.height
    let ctx = CGContext(data: nil, width: h, height: w, bitsPerComponent: 8, bytesPerRow: 0,
                        space: CGColorSpaceCreateDeviceRGB(),
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: h, height: w))
    if degrees == 90 {          // rotate counter-clockwise: vertical bottom-to-top text becomes horizontal
        ctx.translateBy(x: CGFloat(h), y: 0)
        ctx.rotate(by: .pi / 2)
    } else {                    // 270: clockwise
        ctx.translateBy(x: 0, y: CGFloat(w))
        ctx.rotate(by: -.pi / 2)
    }
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
    return ctx.makeImage()!
}
cg = rotate(cg, degrees: rotation)
let W = CGFloat(cg.width), H = CGFloat(cg.height)

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.minimumTextHeight = 0.006
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
do { try handler.perform([request]) } catch {
    FileHandle.standardError.write("OCR failed: \(error)\n".data(using: .utf8)!)
    exit(1)
}
var out: [[String: Any]] = []
for obs in request.results ?? [] {
    guard let cand = obs.topCandidates(1).first else { continue }
    let b = obs.boundingBox  // normalised, origin bottom-left
    out.append(["text": cand.string, "confidence": Double(cand.confidence),
                "box": [Double(b.minX * W), Double((1 - b.maxY) * H), Double(b.width * W), Double(b.height * H)]])
}
let data = try! JSONSerialization.data(withJSONObject: out, options: [])
print(String(data: data, encoding: .utf8)!)
