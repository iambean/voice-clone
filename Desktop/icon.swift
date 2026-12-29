import AppKit
let folder = CommandLine.arguments[1]
let reader = CommandLine.arguments.last == "reader"
for size in [16,32,128,256,512] {
 for scale in [1,2] {
    let n=size*scale
    let image=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:n,pixelsHigh:n,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
    let ctx=NSGraphicsContext(bitmapImageRep:image)!
    NSGraphicsContext.current=ctx
    ctx.cgContext.scaleBy(x:CGFloat(n)/1024,y:CGFloat(n)/1024)
    let bg=NSBezierPath(roundedRect:NSRect(x:76,y:76,width:872,height:872),xRadius:202,yRadius:202)
    let shadow=NSShadow();shadow.shadowBlurRadius=24;shadow.shadowOffset=NSSize(width:0,height:-12);shadow.shadowColor=NSColor.black.withAlphaComponent(0.22)
    NSGraphicsContext.saveGraphicsState();shadow.set();NSColor.white.setFill();bg.fill();NSGraphicsContext.restoreGraphicsState()
    let end = reader ? NSColor(srgbRed:0.03,green:0.52,blue:0.46,alpha:1) : NSColor(srgbRed:0.262,green:0.22,blue:0.812,alpha:1)
    NSGradient(starting:NSColor(srgbRed:0.46,green:0.415,blue:1,alpha:1),ending:end)!.draw(in:bg,angle:-45)
    NSColor.white.setFill()
    if reader {
        for x in [210,533] {
            NSBezierPath(roundedRect:NSRect(x:x,y:288,width:281,height:448),xRadius:36,yRadius:36).fill()
        }
        end.setFill()
        for y in [456,536,616] {
            NSBezierPath(roundedRect:NSRect(x:260,y:y,width:175,height:26),xRadius:12,yRadius:12).fill()
        }
    } else { for (i,h) in [158,402,586,316,158].enumerated() {
        NSBezierPath(roundedRect:NSRect(x:478+(i-2)*136,y:512-h/2,width:68,height:h),xRadius:34,yRadius:34).fill()
    }
    }
    try image.representation(using:.png,properties:[:])!.write(to:URL(fileURLWithPath:"\(folder)/icon_\(size)x\(size)\(scale==2 ? "@2x" : "").png"))
 }
}
