import AppKit
// icon <in> <out> <size> <levels>: the listing's icon at one size with `levels`
// values a channel (4 = the watches' 64 colours, 2 = 8 colours, 0 = as it is),
// Floyd-Steinberg dithered; under full colour the edge is cut clean (no soft alpha).
let a = CommandLine.arguments
let src = NSImage(contentsOfFile: a[1])!.cgImage(forProposedRect: nil, context: nil, hints: nil)!
let n = Int(a[3])!, levels = Int(a[4])!
let ctx = CGContext(data: nil, width: n, height: n, bitsPerComponent: 8, bytesPerRow: n*4, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.interpolationQuality = .high
ctx.draw(src, in: CGRect(x: 0, y: 0, width: n, height: n))
let p = ctx.data!.bindMemory(to: UInt8.self, capacity: n*n*4)
if levels > 0 {
  let step = 255.0 / Double(levels - 1)
  var err = [Double](repeating: 0, count: n*n*3)
  for y in 0..<n { for x in 0..<n {
    let i = y*n + x
    let al = Double(p[i*4+3])
    if al < 128 { p[i*4] = 0; p[i*4+1] = 0; p[i*4+2] = 0; p[i*4+3] = 0; continue }
    for c in 0..<3 {
      let v = min(255, max(0, Double(p[i*4+c]) * 255.0 / al + err[i*3+c]))   // un-premultiply
      let q = (v / step).rounded() * step
      p[i*4+c] = UInt8(q)
      let e = v - q
      if x + 1 < n { err[(i+1)*3+c] += e * 7/16 }
      if y + 1 < n {
        if x > 0 { err[(i+n-1)*3+c] += e * 3/16 }
        err[(i+n)*3+c] += e * 5/16
        if x + 1 < n { err[(i+n+1)*3+c] += e * 1/16 }
      }
    }
    p[i*4+3] = 255
  } }
}
try! NSBitmapImageRep(cgImage: ctx.makeImage()!).representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]))
