import Foundation
import CoreGraphics
import ImageIO

// Check the colours after PNG encoding, including Xcode's resized app icons.
func checkIcon(_ url: URL, size: Int? = nil) {
    guard let source = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(source, 0, nil),
          image.width == image.height, image.width == (size ?? image.width),
          let test = CGContext(data: nil, width: 64, height: 64, bitsPerComponent: 8, bytesPerRow: 256,
                               space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
    else { fatalError("Missing or invalid app icon: \(url.lastPathComponent)") }
    test.draw(image, in: CGRect(x: 0, y: 0, width: 64, height: 64))
    let bytes = test.data!.assumingMemoryBound(to: UInt8.self)
    let brass = (0..<4096).filter { bytes[$0*4] > 200 && bytes[$0*4+1] > 135 && bytes[$0*4+2] < 170 }
    let green = (0..<4096).filter { bytes[$0*4] < 50 && bytes[$0*4+1] > 40 && bytes[$0*4+2] < 110 }
    guard brass.count > 180 && green.count > 1800 else { fatalError("Missing drawer mark or background") }
    print(url.lastPathComponent, image.width, "checked green and brass")
}

if CommandLine.arguments.count == 2 {
    let dir = URL(fileURLWithPath: CommandLine.arguments[1])
    let icons = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)
        .filter { $0.lastPathComponent.hasPrefix("AppIcon") && $0.pathExtension == "png" }
    precondition(!icons.isEmpty, "Missing compiled app icons")
    for url in icons {
        // Device resources may use Apple's optimized CgBI PNG encoding.
        // Inspect a temporary standard PNG without modifying the tested archive.
        let header = try Data(contentsOf:url).dropFirst(12).prefix(4)
        if String(decoding:header, as:UTF8.self) == "CgBI" {
            let path = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".png")
            defer { try? FileManager.default.removeItem(at:path) }
            let proc = try Process.run(URL(fileURLWithPath:"/usr/bin/xcrun"),
                                       arguments:["pngcrush","-revert-iphone-optimizations","-q",url.path,path.path])
            proc.waitUntilExit()
            guard proc.terminationStatus == 0 else { fatalError("Cannot decode device icon") }
            checkIcon(path)
        } else { checkIcon(url) }
    }
} else {
    let folder = URL(fileURLWithPath:"StoreOrganizer/Assets.xcassets/AppIcon.appiconset")
    try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
    // Draw directly into an opaque sRGB buffer. Never use an implicit AppKit drawing context.
    let ctx = CGContext(data:nil,width:1024,height:1024,bitsPerComponent:8,bytesPerRow:4096,
                        space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
    ctx.scaleBy(x: 8, y: 8)
    ctx.setFillColor(red:0.063, green:0.22, blue:0.18, alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:128,height:128))
    ctx.setStrokeColor(red:0.96, green:0.74, blue:0.46, alpha:1)
    ctx.setLineWidth(5)
    ctx.setLineCap(.round)
    ctx.addPath(CGPath(roundedRect: CGRect(x:28,y:25,width:72,height:78),cornerWidth:7,cornerHeight:7,transform:nil))
    for (y,half) in [(64,36),(44,12),(84,12)] {
        ctx.move(to:CGPoint(x:64-half,y:y))
        ctx.addLine(to:CGPoint(x:64+half,y:y))
    }
    ctx.strokePath()
    let url = folder.appendingPathComponent("Icon.png")
    let png = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(png, ctx.makeImage()!, nil)
    guard CGImageDestinationFinalize(png) else { fatalError("PNG encoding failed") }
    checkIcon(url,size:1024)
    let contents = #"{"images":[{"filename":"Icon.png","idiom":"universal","platform":"ios","size":"1024x1024"}],"info":{"version":1,"author":"xcode"}}"#
    try contents.write(to:folder.appendingPathComponent("Contents.json"),atomically:true,encoding:.utf8)
    try #"{"info":{"version":1,"author":"xcode"}}"#.write(to:folder.deletingLastPathComponent().appendingPathComponent("Contents.json"),atomically:true,encoding:.utf8)
}
