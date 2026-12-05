import AppKit
// hero <icon.png> <out.png> <face.png> <face.png> <face.png>: the store listing's
// hero image, 1440 x 720: the app's icon and name on the left, three of the
// screenshots as watch faces on the right (the middle one forward).
let a = CommandLine.arguments
let W = 1440, H = 720
func image(_ p: String) -> CGImage { NSImage(contentsOfFile: p)!.cgImage(forProposedRect: nil, context: nil, hints: nil)! }
let ctx = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
func rgb(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ al: CGFloat = 1) -> CGColor { CGColor(red: r/255, green: g/255, blue: b/255, alpha: al) }

// Background: near black, lifting to the icon's olive at the lower left.
let bg = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(), colors: [rgb(38, 48, 30), rgb(12, 14, 11), rgb(6, 7, 6)] as CFArray, locations: [0, 0.55, 1])!
ctx.drawRadialGradient(bg, startCenter: CGPoint(x: 240, y: 200), startRadius: 0, endCenter: CGPoint(x: 240, y: 200), endRadius: 1300, options: [.drawsAfterEndLocation])

// A watch: a dark case, a thin bezel ring, the face inside.
func watch(_ face: CGImage, cx: CGFloat, cy: CGFloat, d: CGFloat) {
    let caseD = d * 1.16
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -14), blur: 40, color: rgb(0, 0, 0, 0.7))
    ctx.setFillColor(rgb(30, 32, 30)); ctx.fillEllipse(in: CGRect(x: cx - caseD/2, y: cy - caseD/2, width: caseD, height: caseD))
    ctx.restoreGState()
    ctx.setStrokeColor(rgb(120, 126, 112)); ctx.setLineWidth(d * 0.012)
    ctx.strokeEllipse(in: CGRect(x: cx - caseD/2 + 3, y: cy - caseD/2 + 3, width: caseD - 6, height: caseD - 6))
    ctx.setStrokeColor(rgb(58, 62, 55)); ctx.setLineWidth(d * 0.03)
    let ringD = d * 1.07
    ctx.strokeEllipse(in: CGRect(x: cx - ringD/2, y: cy - ringD/2, width: ringD, height: ringD))
    ctx.saveGState()
    ctx.addEllipse(in: CGRect(x: cx - d/2, y: cy - d/2, width: d, height: d)); ctx.clip()
    ctx.interpolationQuality = .high
    ctx.draw(face, in: CGRect(x: cx - d/2, y: cy - d/2, width: d, height: d))
    ctx.restoreGState()
}
let faces = [image(a[3]), image(a[4]), image(a[5])]
watch(faces[0], cx: 745, cy: 330, d: 280)
watch(faces[2], cx: 1265, cy: 330, d: 280)
watch(faces[1], cx: 1005, cy: 370, d: 350)

// Icon, name, line.
let icon = image(a[1])
ctx.interpolationQuality = .high
ctx.draw(icon, in: CGRect(x: 90, y: 470, width: 130, height: 130))
func text(_ s: String, x: CGFloat, y: CGFloat, size: CGFloat, weight: NSFont.Weight, color: CGColor) {
    let attrs: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: size, weight: weight), .foregroundColor: NSColor(cgColor: color)!, .kern: size * -0.01]
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: s, attributes: attrs))
    ctx.textPosition = CGPoint(x: x, y: y); CTLineDraw(line, ctx)
}
text("Training", x: 90, y: 370, size: 84, weight: .bold, color: rgb(245, 245, 240))
text("Companion", x: 90, y: 286, size: 84, weight: .bold, color: rgb(245, 245, 240))
text("Your program on your wrist,", x: 92, y: 212, size: 32, weight: .regular, color: rgb(190, 198, 178))
text("step by step.", x: 92, y: 170, size: 32, weight: .regular, color: rgb(190, 198, 178))
text("Sets · Intervals · Rests · Heart-rate zones", x: 92, y: 96, size: 22, weight: .medium, color: rgb(140, 160, 110))

try! NSBitmapImageRep(cgImage: ctx.makeImage()!).representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]))
