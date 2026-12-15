// Encode PNG artboard frames with the macOS media frameworks. No desktop capture.
import Foundation
import AVFoundation
import ImageIO

struct EncodingError: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

func readFrame(_ root: URL, _ index: Int) throws -> CGImage {
    let name = String(format: "frame-%06d.png", index)
    let url = root.appendingPathComponent(name)
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(source, 0, nil)
    else { throw EncodingError("Missing or unreadable frame \(name)") }
    return image
}

func encode(root: URL, output: URL, count: Int, fps: Int32) throws {
    let first = try readFrame(root, 0)
    let width = first.width + first.width % 2, height = first.height + first.height % 2
    let writer = try AVAssetWriter(outputURL: output, fileType: .mp4)
    writer.shouldOptimizeForNetworkUse = true
    let properties: [String: Any] = [
        AVVideoAverageBitRateKey: min(36_000_000, max(4_000_000, width * height * Int(fps) / 4)),
        AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
        AVVideoMaxKeyFrameIntervalKey: Int(fps) * 2,
    ]
    let settings: [String: Any] = [
        AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: width, AVVideoHeightKey: height,
        AVVideoCompressionPropertiesKey: properties
    ]
    let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
    input.expectsMediaDataInRealTime = false
    let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
        kCVPixelBufferWidthKey as String: width, kCVPixelBufferHeightKey as String: height,
        kCVPixelBufferCGImageCompatibilityKey as String: true,
        kCVPixelBufferCGBitmapContextCompatibilityKey as String: true
    ])
    guard writer.canAdd(input) else { throw EncodingError("Unsupported H.264 size \(width)×\(height)") }
    writer.add(input)
    guard writer.startWriting() else { throw writer.error ?? EncodingError("Cannot start H.264 encoding") }
    writer.startSession(atSourceTime: .zero)
    guard let pool = adaptor.pixelBufferPool else { throw EncodingError("No pixel buffer pool") }
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    for i in 0..<count {
        try autoreleasepool {
            let frame = try readFrame(root, i)
            guard frame.width == first.width, frame.height == first.height else {
                throw EncodingError("Artboard size changed at frame \(i)")
            }
            let deadline = Date().addingTimeInterval(30)
            while !input.isReadyForMoreMediaData {
                guard writer.status == .writing, Date() < deadline else {
                    throw writer.error ?? EncodingError("H.264 encoder stalled")
                }
                Thread.sleep(forTimeInterval: 0.003)
            }
            var buffer: CVPixelBuffer?
            guard CVPixelBufferPoolCreatePixelBuffer(nil, pool, &buffer) == kCVReturnSuccess, let b = buffer
            else { throw EncodingError("Cannot allocate frame \(i)") }
            CVPixelBufferLockBaseAddress(b, [])
            defer { CVPixelBufferUnlockBaseAddress(b, []) }
            let info = CGBitmapInfo.byteOrder32Little.rawValue | CGImageAlphaInfo.premultipliedFirst.rawValue
            guard let ctx = CGContext(data: CVPixelBufferGetBaseAddress(b), width: width, height: height,
                                      bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(b),
                                      space: space, bitmapInfo: info)
            else { throw EncodingError("Cannot draw frame \(i)") }
            ctx.setFillColor(gray: 1, alpha: 1)
            ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
            ctx.draw(frame, in: CGRect(x: 0, y: height - frame.height, width: frame.width, height: frame.height))
            guard adaptor.append(b, withPresentationTime: CMTime(value: Int64(i), timescale: fps))
            else { throw writer.error ?? EncodingError("Cannot encode frame \(i)") }
        }
    }
    input.markAsFinished()
    writer.endSession(atSourceTime: CMTime(value: Int64(count), timescale: fps))
    let complete = DispatchSemaphore(value: 0)
    writer.finishWriting { complete.signal() }
    guard complete.wait(timeout: .now() + 60) == .success, writer.status == .completed
    else { throw writer.error ?? EncodingError("H.264 finalisation failed") }
    print("\(width)x\(height)")
}

let args = CommandLine.arguments
do {
    guard args.count == 5, let n = Int(args[3]), n > 0, let rate = Int32(args[4]), rate > 0
    else { throw EncodingError("Usage: swift cursor_movie.swift FRAMES OUTPUT.mp4 COUNT FPS") }
    try encode(root: URL(fileURLWithPath: args[1]), output: URL(fileURLWithPath: args[2]), count: n, fps: rate)
} catch {
    FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
    exit(1)
}
