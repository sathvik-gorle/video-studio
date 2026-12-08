// Draws the Video Studio app icon (flat: dark rounded square, off-white play triangle, one thin accent line)
// into an .iconset folder. Usage: swift make_icon.swift <out.iconset>   (then: iconutil -c icns <out.iconset>)
import AppKit

let out = URL(fileURLWithPath: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "AppIcon.iconset")
try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)

func srgb(_ hex: UInt32) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xff) / 255, green: CGFloat((hex >> 8) & 0xff) / 255, blue: CGFloat(hex & 0xff) / 255, alpha: 1)
}

func render(_ px: Int) -> Data {
    let cs = CGColorSpace(name: CGColorSpace.sRGB)!
    let ctx = CGContext(data: nil, width: px, height: px, bitsPerComponent: 8, bytesPerRow: 0, space: cs,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    let s = CGFloat(px) / 1024
    ctx.scaleBy(x: s, y: s)
    // macOS icon grid: 824 pt body centred in 1024, corner radius ~185.
    let body = CGRect(x: 100, y: 100, width: 824, height: 824)
    ctx.addPath(CGPath(roundedRect: body, cornerWidth: 185, cornerHeight: 185, transform: nil))
    ctx.setFillColor(srgb(0x17181B))
    ctx.fillPath()
    // Play triangle, optically centred (nudged right), with slightly rounded joins.
    let tri = CGMutablePath()
    tri.move(to: CGPoint(x: 424, y: 352))
    tri.addLine(to: CGPoint(x: 424, y: 712))
    tri.addLine(to: CGPoint(x: 716, y: 532))
    tri.closeSubpath()
    ctx.addPath(tri)
    ctx.setFillColor(srgb(0xF2EFE8))
    ctx.setStrokeColor(srgb(0xF2EFE8))
    ctx.setLineWidth(28)
    ctx.setLineJoin(.round)
    ctx.drawPath(using: .fillStroke)
    // Thin accent line under the triangle (a timeline / scrub bar).
    ctx.setStrokeColor(srgb(0xE8A33D))
    ctx.setLineWidth(14)
    ctx.setLineCap(.round)
    ctx.move(to: CGPoint(x: 330, y: 262))
    ctx.addLine(to: CGPoint(x: 694, y: 262))
    ctx.strokePath()
    let img = ctx.makeImage()!
    let rep = NSBitmapImageRep(cgImage: img)
    return rep.representation(using: .png, properties: [:])!
}

for (name, px) in [("16x16", 16), ("16x16@2x", 32), ("32x32", 32), ("32x32@2x", 64), ("128x128", 128),
                   ("128x128@2x", 256), ("256x256", 256), ("256x256@2x", 512), ("512x512", 512), ("512x512@2x", 1024)] {
    try! render(px).write(to: out.appendingPathComponent("icon_\(name).png"))
}
