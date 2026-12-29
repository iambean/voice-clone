import AppKit
let icon = NSImage(contentsOfFile:"AppIcon.icns")!
for file in CommandLine.arguments.dropFirst(){
    let result = NSWorkspace.shared.setIcon(icon,forFile:file,options:[])
    print((file as NSString).lastPathComponent,result)
}
