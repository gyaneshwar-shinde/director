// Person-segmentation matte with Apple's Vision framework (on-device, no model download).
// usage: personmatte <in.mp4> <out.mp4> [fast|balanced|accurate] [startSec] [endSec]
// Writes a greyscale H.264 video the same size and frame timing as the input: white = person.
import AVFoundation
import CoreImage
import Vision

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("usage: personmatte in.mp4 out.mp4 [fast|balanced|accurate] [start] [end]\n".data(using: .utf8)!)
    exit(2)
}
let inURL = URL(fileURLWithPath: args[1]), outURL = URL(fileURLWithPath: args[2])
let quality = args.count > 3 ? args[3] : "balanced"
let startSec = args.count > 4 ? Double(args[4]) ?? 0 : 0
let endSec = args.count > 5 ? Double(args[5]) ?? 0 : 0

let asset = AVURLAsset(url: inURL)
guard let track = try await asset.loadTracks(withMediaType: .video).first else {
    FileHandle.standardError.write("no video track\n".data(using: .utf8)!)
    exit(1)
}
let size = try await track.load(.naturalSize)
let W = Int(size.width), H = Int(size.height)

let reader = try AVAssetReader(asset: asset)
if endSec > startSec {
    reader.timeRange = CMTimeRange(start: CMTime(seconds: startSec, preferredTimescale: 60000),
                                   end: CMTime(seconds: endSec, preferredTimescale: 60000))
}
let rout = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
rout.alwaysCopiesSampleData = false
reader.add(rout)
reader.startReading()

try? FileManager.default.removeItem(at: outURL)
let writer = try AVAssetWriter(outputURL: outURL, fileType: .mp4)
let win = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 5_000_000],
])
win.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: win, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H,
])
writer.add(win)
writer.startWriting()

let req = VNGeneratePersonSegmentationRequest()
req.qualityLevel = quality == "accurate" ? .accurate : (quality == "fast" ? .fast : .balanced)
req.outputPixelFormat = kCVPixelFormatType_OneComponent8
let handler = VNSequenceRequestHandler()
let ctx = CIContext()
let rgb = CGColorSpaceCreateDeviceRGB()
var n = 0
var first: CMTime? = nil

while let sb = rout.copyNextSampleBuffer() {
    guard let pb = CMSampleBufferGetImageBuffer(sb) else { continue }
    let pts = CMSampleBufferGetPresentationTimeStamp(sb)
    if first == nil {
        first = pts
        writer.startSession(atSourceTime: .zero)
    }
    var out: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &out)
    guard let dst = out else { continue }
    try handler.perform([req], on: pb)
    if let mask = req.results?.first?.pixelBuffer {
        var ci = CIImage(cvPixelBuffer: mask)
        ci = ci.transformed(by: CGAffineTransform(scaleX: CGFloat(W) / ci.extent.width, y: CGFloat(H) / ci.extent.height))
        ci = ci.applyingFilter("CIMaximumComponent")   // single-channel mask -> neutral grey
        ctx.render(ci, to: dst, bounds: CGRect(x: 0, y: 0, width: W, height: H), colorSpace: rgb)
    } else {
        ctx.render(CIImage(color: .black).cropped(to: CGRect(x: 0, y: 0, width: W, height: H)), to: dst, bounds: CGRect(x: 0, y: 0, width: W, height: H), colorSpace: rgb)
    }
    while !win.isReadyForMoreMediaData { usleep(2000) }
    adaptor.append(dst, withPresentationTime: CMTimeSubtract(pts, first!))
    n += 1
    if n % 300 == 0 { FileHandle.standardError.write("matte: \(n) frames\n".data(using: .utf8)!) }
}
win.markAsFinished()
await writer.finishWriting()
if writer.status != .completed {
    FileHandle.standardError.write("writer failed: \(String(describing: writer.error))\n".data(using: .utf8)!)
    exit(1)
}
print(n)
