import AppKit

let folder = URL(fileURLWithPath:"StoreOrganizer/Assets.xcassets/AppIcon.appiconset")
try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
let image = NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:1024,pixelsHigh:1024,bitsPerSample:8,
                             samplesPerPixel:3,hasAlpha:false,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep:image)
NSColor(red:0.063,green:0.22,blue:0.18,alpha:1).setFill()
NSBezierPath(rect:NSRect(x:0,y:0,width:1024,height:1024)).fill()
NSColor(red:0.96,green:0.74,blue:0.46,alpha:1).setStroke()
let path = NSBezierPath(roundedRect:NSRect(x:247,y:222,width:530,height:580),xRadius:46,yRadius:46)
path.lineWidth = 34
for (y,w) in [(512,265),(367,94),(657,94)] {
    path.move(to:NSPoint(x:512-w,y:y))
    path.line(to:NSPoint(x:512+w,y:y))
}
path.stroke()
try image.representation(using:.png,properties:[:])!.write(to:folder.appendingPathComponent("Icon.png"))
let contents = #"{"images":[{"filename":"Icon.png","idiom":"universal","platform":"ios","size":"1024x1024"}],"info":{"version":1,"author":"xcode"}}"#
try contents.write(to:folder.appendingPathComponent("Contents.json"),atomically:true,encoding:.utf8)
try #"{"info":{"version":1,"author":"xcode"}}"#.write(to:folder.deletingLastPathComponent().appendingPathComponent("Contents.json"),atomically:true,encoding:.utf8)
