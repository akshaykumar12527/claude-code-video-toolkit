// Person matte for "text behind the talker": writes one grayscale PNG per frame (white = person)
// for the first <seconds> of a video, using Apple Vision person segmentation (no installs).
// usage: swift person_matte.swift <video.mp4> <seconds> <outdir>
import AVFoundation
import Vision
import CoreImage
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
guard a.count == 4, let secs = Double(a[2]) else { print("usage: person_matte.swift video seconds outdir"); exit(1) }
let out = URL(fileURLWithPath: a[3]); try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let track = asset.tracks(withMediaType: .video)[0]
let reader = try AVAssetReader(asset: asset)
reader.timeRange = CMTimeRange(start: .zero, duration: CMTime(seconds: secs, preferredTimescale: 600))
let o = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
reader.add(o); reader.startReading()
let req = VNGeneratePersonSegmentationRequest(); req.qualityLevel = .accurate
req.outputPixelFormat = kCVPixelFormatType_OneComponent8
let ctx = CIContext(); var n = 0
while let sb = o.copyNextSampleBuffer(), let pb = CMSampleBufferGetImageBuffer(sb) {
    try VNImageRequestHandler(cvPixelBuffer: pb).perform([req])
    guard let m = req.results?.first?.pixelBuffer else { continue }
    var img = CIImage(cvPixelBuffer: m)
    let sx = Double(CVPixelBufferGetWidth(pb)) / img.extent.width, sy = Double(CVPixelBufferGetHeight(pb)) / img.extent.height
    img = img.transformed(by: CGAffineTransform(scaleX: sx, y: sy))
    let cg = ctx.createCGImage(img, from: CGRect(x: 0, y: 0, width: CVPixelBufferGetWidth(pb), height: CVPixelBufferGetHeight(pb)),
                               format: .L8, colorSpace: CGColorSpaceCreateDeviceGray())!
    let url = out.appendingPathComponent(String(format: "m%05d.png", n))
    let d = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(d, cg, nil); CGImageDestinationFinalize(d); n += 1
}
print("frames", n)
