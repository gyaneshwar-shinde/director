import Vision
import CoreImage
import AppKit
let a = CommandLine.arguments
let src = CIImage(contentsOf: URL(fileURLWithPath: a[1]), options: [.applyOrientationProperty: true])!
let k = min(1, 2000 / max(src.extent.width, src.extent.height))
let img = src.transformed(by: CGAffineTransform(scaleX: k, y: k))
let ctx = CIContext()
let cg = ctx.createCGImage(img, from: img.extent)!
let h = VNImageRequestHandler(cgImage: cg)
let r = VNGenerateForegroundInstanceMaskRequest()
try h.perform([r])
let o = r.results!.first!
var ids = o.allInstances
let full = a.contains("--full")
if a.count > 3 && a[3] != "--full" { ids = IndexSet(a[3].split(separator: ",").map { Int($0)! }) }
print(a[1].split(separator: "/").last!, "instances", o.allInstances.count)
let buf = try o.generateMaskedImage(ofInstances: ids, from: h, croppedToInstancesExtent: !full)
let out = CIImage(cvPixelBuffer: buf)
try ctx.writePNGRepresentation(of: out, to: URL(fileURLWithPath: a[2]), format: .RGBA8, colorSpace: CGColorSpaceCreateDeviceRGB())
