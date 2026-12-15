// Record a single named Illustrator document window, including its docked panels.
// No display, microphone, system audio or other application's windows are captured.
import Foundation
import AppKit
import AVFoundation
import ScreenCaptureKit

struct CaptureError: LocalizedError {
    let reason: String
    init(_ reason: String) { self.reason = reason }
    var errorDescription: String? { reason }
}

func send(_ msg: String) {
    FileHandle.standardOutput.write(Data((msg + "\n").utf8))
}

@available(macOS 13.0, *)
final class Recorder: NSObject, SCStreamOutput, SCStreamDelegate {
    let queue = DispatchQueue(label: "taionis.frames")
    let writer: AVAssetWriter
    let video: AVAssetWriterInput
    private var start: CMTime?
    private var last = CMTime.zero
    private var frames = 0

    init(output: URL, width: Int, height: Int, fps: Int) throws {
        writer = try AVAssetWriter(outputURL: output, fileType: .mp4)
        writer.shouldOptimizeForNetworkUse = true
        let compression: [String: Any] = [
            AVVideoAverageBitRateKey: min(60_000_000, max(4_000_000, width * height * fps / 4)),
            AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel,
            AVVideoMaxKeyFrameIntervalKey: fps * 2,
            AVVideoExpectedSourceFrameRateKey: fps
        ]
        let settings: [String: Any] = [
            AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: width, AVVideoHeightKey: height,
            AVVideoCompressionPropertiesKey: compression
        ]
        video = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
        video.expectsMediaDataInRealTime = true
        guard writer.canAdd(video) else { throw CaptureError("Unsupported H.264 size \(width)×\(height)") }
        writer.add(video)
        guard writer.startWriting() else { throw writer.error ?? CaptureError("Unable to start recording") }
    }

    func stream(_ stream: SCStream, didStopWithError error: Error) { abortCapture(error) }

    func stream(_ stream: SCStream, didOutputSampleBuffer sample: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .screen, sample.isValid, sample.imageBuffer != nil,
              let info = (CMSampleBufferGetSampleAttachmentsArray(sample, createIfNecessary: false)
                as? [[SCStreamFrameInfo: Any]])?.first,
              let code = info[.status] as? Int, SCFrameStatus(rawValue: code) == .complete else { return }
        let pts = sample.presentationTimeStamp
        if start == nil {
            writer.startSession(atSourceTime: pts)
            start = pts
        }
        guard video.isReadyForMoreMediaData else { return }
        guard video.append(sample) else { abortCapture(writer.error ?? CaptureError("Cannot write frame")) }
        last = pts
        frames += 1
        if frames == 1 { send("READY") }
    }

    func finish() async throws {
        let result = try queue.sync { () throws -> (Int, Double) in
            guard let start = start, frames > 0 else { throw CaptureError("No complete frames received") }
            let end = max(last + CMTime(value: 1, timescale: 60), CMClockGetTime(CMClockGetHostTimeClock()))
            video.markAsFinished()
            writer.endSession(atSourceTime: end)
            return (frames, (end - start).seconds)
        }
        await writer.finishWriting()
        guard writer.status == .completed else { throw writer.error ?? CaptureError("Incomplete recording") }
        send("\(result.0) \(result.1)")
    }
}

func abortCapture(_ error: Error) -> Never {
    FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
    exit(1)
}

@available(macOS 13.0, *)
func capture(_ document: String, _ path: String, _ edge: Int, _ fps: Int) async throws {
    guard CGPreflightScreenCaptureAccess() else {
        throw CaptureError("Allow Screen Recording for your terminal or agent in macOS Privacy & Security, or use --video for an artboard-only movie.")
    }
    let content = try await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
    let matches = content.windows.filter { w in
        guard w.owningApplication?.bundleIdentifier == "com.adobe.illustrator", w.windowLayer == 0,
              let title = w.title, w.frame.width > 100, w.frame.height > 100 else { return false }
        let rest = title.dropFirst(document.count)
        return title.hasPrefix(document) && (rest.isEmpty || rest.hasPrefix("*") || rest.hasPrefix(" @"))
    }
    guard matches.count == 1, let window = matches.first else {
        throw CaptureError("Show the Illustrator window for \(document) and try again. Refusing to record a different window.")
    }
    let filter = SCContentFilter(desktopIndependentWindow: window)
    let config = SCStreamConfiguration()
    let scale = Double(edge) / max(window.frame.width, window.frame.height)
    config.width = max(2, 2 * Int((window.frame.width * scale / 2).rounded()))
    config.height = max(2, 2 * Int((window.frame.height * scale / 2).rounded()))
    config.minimumFrameInterval = CMTime(value: 1, timescale: CMTimeScale(fps))
    config.queueDepth = 5
    config.showsCursor = false
    config.capturesAudio = false
    config.pixelFormat = kCVPixelFormatType_32BGRA
    config.colorSpaceName = CGColorSpace.sRGB
    if #available(macOS 14.0, *) {
        config.ignoreShadowsSingleWindow = true
        config.captureResolution = .best
    }
    let rec = try Recorder(output: URL(fileURLWithPath: path), width: config.width, height: config.height, fps: fps)
    let stream = SCStream(filter: filter, configuration: config, delegate: rec)
    try stream.addStreamOutput(rec, type: .screen, sampleHandlerQueue: rec.queue)
    try await stream.startCapture()
    // Python closes stdin on stop or exit. Never continue recording without the parent.
    _ = await Task.detached { FileHandle.standardInput.readData(ofLength: 1) }.value
    try await stream.stopCapture()
    try await rec.finish()
    send("\(config.width)x\(config.height)")
}

do {
    _ = NSApplication.shared
    let a = CommandLine.arguments
    guard #available(macOS 13.0, *), a.count == 5, let size = Int(a[3]), let rate = Int(a[4]),
          (320...3840).contains(size), (2...60).contains(rate) else {
        throw CaptureError("Requires macOS 13+. Usage: swift cursor_window.swift DOCUMENT OUTPUT.mp4 SIZE FPS")
    }
    try await capture(a[1], a[2], size, rate)
} catch { abortCapture(error) }
