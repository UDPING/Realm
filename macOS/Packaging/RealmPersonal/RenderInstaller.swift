import AppKit

let output = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let app = URL(fileURLWithPath: CommandLine.arguments[2])
let source = URL(fileURLWithPath: CommandLine.arguments[3])
let size = NSSize(width: 720, height: 440)
_ = NSApplication.shared
guard let artwork = NSImage(contentsOf: source), artwork.representations.first?.pixelsWide == 1440,
      artwork.representations.first?.pixelsHigh == 880 else { fatalError("Expected 1440 × 880 Summit artwork") }

func render(_ scale: Int, preview: Bool = false) -> NSBitmapImageRep {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 720 * scale, pixelsHigh: 440 * scale,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    bitmap.size = size
    NSGraphicsContext.saveGraphicsState()
    defer { NSGraphicsContext.restoreGraphicsState() }
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    NSGraphicsContext.current?.imageInterpolation = .high
    artwork.draw(in: NSRect(origin: .zero, size: size))
    // Only the preview includes icons. Finder supplies both draggable items on the DMG.
    if preview {
        let target = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Applications")
        for (url, label, x) in [(app, "Realm", CGFloat(178)), (target, "Applications", CGFloat(542))] {
            NSWorkspace.shared.icon(forFile: url.path).draw(in: NSRect(x:x-52, y:99, width:104, height:104))
            let attrs: [NSAttributedString.Key:Any] = [.font:NSFont.systemFont(ofSize:12, weight:.medium), .foregroundColor:NSColor.white]
            let textSize = label.size(withAttributes: attrs)
            label.draw(at: NSPoint(x:x-textSize.width/2, y:84-textSize.height/2), withAttributes:attrs)
        }
    }
    return bitmap
}

let reps = [render(1), render(2)]
let tiff = NSBitmapImageRep.representationOfImageReps(in: reps, using: .tiff,
    properties: [.compressionMethod: NSBitmapImageRep.TIFFCompression.lzw.rawValue])!
try tiff.write(to: output.appendingPathComponent("Installer.tiff"))
try reps[0].representation(using:.png,properties:[:])!.write(to:output.appendingPathComponent("Installer.png"))
try render(2,preview:true).representation(using:.png,properties:[:])!.write(to:output.appendingPathComponent("Preview.png"))
