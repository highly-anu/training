import AppKit
// crop <in> <out> <x> <y> <size>: a square of a window capture, masked to the
// round face on black (shots.sh).
let a = CommandLine.arguments
let src = NSImage(contentsOfFile: a[1])!.cgImage(forProposedRect: nil, context: nil, hints: nil)!
let x = Int(a[3])!, y = Int(a[4])!, n = Int(a[5])!
let cut = src.cropping(to: CGRect(x: x, y: y, width: n, height: n))!
let ctx = CGContext(data: nil, width: n, height: n, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.setFillColor(CGColor(red: 0, green: 0, blue: 0, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: n, height: n))
ctx.addEllipse(in: CGRect(x: 0, y: 0, width: n, height: n)); ctx.clip()
ctx.draw(cut, in: CGRect(x: 0, y: 0, width: n, height: n))
let rep = NSBitmapImageRep(cgImage: ctx.makeImage()!)
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]))
