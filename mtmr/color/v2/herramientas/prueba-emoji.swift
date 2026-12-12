// ¿Por qué un botón de MTMR con solo un emoji sale vacío? Hipótesis: defaultTouchbarAttributedString (CustomButtonTouchBarItem.swift:334-340)
// fija la alineación con NSRange(location: 0, length: count), y `count` cuenta caracteres (un emoji = 1) mientras que el NSString mide
// en unidades UTF-16 (un emoji = 2): el rango parte el par sustituto por la mitad.
// Este programa copia esa función tal cual, mira los tramos de atributos y dibuja el resultado en un mapa de bits.
// Uso: prueba-emoji <salida.png> <texto>...
import AppKit

extension String {   // copia literal de CustomButtonTouchBarItem.swift:334-340
    var defaultTouchbarAttributedString: NSAttributedString {
        let attrTitle = NSMutableAttributedString(string: self, attributes: [.foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 15, weight: .regular), .baselineOffset: 1])
        attrTitle.setAlignment(.center, range: NSRange(location: 0, length: count))
        return attrTitle
    }
    var tituloCorregido: NSAttributedString {   // la corrección: el largo en UTF-16
        let attrTitle = NSMutableAttributedString(string: self, attributes: [.foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 15, weight: .regular), .baselineOffset: 1])
        attrTitle.setAlignment(.center, range: NSRange(location: 0, length: (self as NSString).length))
        return attrTitle
    }
}

var args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2 else { print("uso: prueba-emoji salida.png texto..."); exit(2) }
let salida = args.removeFirst()
_ = NSApplication.shared
let PT: CGFloat = 2
let fila: CGFloat = 36
let ancho: CGFloat = 330
let alto = CGFloat(args.count) * fila + 8
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(ancho * PT), pixelsHigh: Int(alto * PT), bitsPerSample: 8, samplesPerPixel: 4,
                           hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
let ctx = NSGraphicsContext(bitmapImageRep: rep)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = ctx
ctx.cgContext.scaleBy(x: PT, y: PT)
NSColor(srgbRed: 0.28, green: 0.16, blue: 0.56, alpha: 1).setFill()
NSRect(x: 0, y: 0, width: ancho, height: alto).fill()
func pintados(_ a: NSAttributedString) -> Int {   // cuántos píxeles de un mapa aparte se apartan del fondo
    let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 120, pixelsHigh: 60, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true,
                             isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let c = NSGraphicsContext(bitmapImageRep: r)!
    NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = c
    NSColor.black.setFill(); NSRect(x: 0, y: 0, width: 120, height: 60).fill()
    a.draw(at: NSPoint(x: 10, y: 15))
    NSGraphicsContext.restoreGraphicsState()
    var n = 0
    for x in 0..<120 { for y in 0..<60 { if let col = r.colorAt(x: x, y: y), col.redComponent + col.greenComponent + col.blueComponent > 0.15 { n += 1 } } }
    return n
}
for (i, t) in args.enumerated() {
    let y = alto - CGFloat(i + 1) * fila + 4
    let tal = t.defaultTouchbarAttributedString
    let bien = t.tituloCorregido
    var corridas: [String] = []
    tal.enumerateAttributes(in: NSRange(location: 0, length: tal.length)) { attrs, rango, _ in
        corridas.append("\(rango.location)+\(rango.length)\(attrs[.paragraphStyle] != nil ? "(con alineación)" : "(sin alineación)")")
    }
    print("'\(t)'  count=\(t.count) utf16=\((t as NSString).length)  tramos de atributos: \(corridas.joined(separator: " "))  píxeles pintados: MTMR \(pintados(tal)), corregido \(pintados(bien))")
    tal.draw(at: NSPoint(x: 10, y: y + 6))
    bien.draw(at: NSPoint(x: 170, y: y + 6))
}
NSGraphicsContext.restoreGraphicsState()
try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: salida))
