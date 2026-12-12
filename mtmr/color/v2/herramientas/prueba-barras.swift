// Dibuja candidatos de barra de progreso (texto blanco de 15 pt sobre el verde de la música) para compararlos a ojo.
// Cada fila: un botón de ancho fijo (el que se pase como segundo argumento) con el texto centrado, y a la derecha el ancho medido.
// Uso: prueba-barras <salida.png> <ancho del botón en pt> <texto>...
import AppKit

let args = CommandLine.arguments
guard args.count >= 4, let ancho = Double(args[2]) else { print("uso: prueba-barras salida.png ancho texto..."); exit(2) }
let textos = Array(args.dropFirst(3))
_ = NSApplication.shared
let PT: CGFloat = 2
let fuente = NSFont.systemFont(ofSize: 15, weight: .regular)
let fila: CGFloat = 40
let W: CGFloat = 520
let H: CGFloat = CGFloat(textos.count) * fila + 10
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(W * PT), pixelsHigh: Int(H * PT), bitsPerSample: 8, samplesPerPixel: 4,
                           hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
let ctx = NSGraphicsContext(bitmapImageRep: rep)!
NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = ctx
ctx.cgContext.scaleBy(x: PT, y: PT)
NSColor.black.setFill()
NSRect(x: 0, y: 0, width: W, height: H).fill()
let p = NSMutableParagraphStyle(); p.alignment = .center; p.lineBreakMode = .byTruncatingTail
let nota = NSMutableParagraphStyle(); nota.alignment = .left
for (i, t) in textos.enumerated() {
    let y = H - CGFloat(i + 1) * fila + 5
    let rect = NSRect(x: 8, y: y, width: CGFloat(ancho), height: 30)
    NSColor(srgbRed: 0x0C / 255, green: 0x3F / 255, blue: 0x20 / 255, alpha: 1).setFill()
    NSBezierPath(roundedRect: rect.insetBy(dx: 1, dy: 0), xRadius: 6, yRadius: 6).fill()
    let atr = NSAttributedString(string: t, attributes: [.font: fuente, .foregroundColor: NSColor.white, .paragraphStyle: p, .baselineOffset: 1])
    let tam = atr.size()
    atr.draw(with: NSRect(x: rect.minX, y: rect.minY + (30 - ceil(tam.height)) / 2, width: rect.width, height: ceil(tam.height)), options: [.truncatesLastVisibleLine, .usesLineFragmentOrigin])
    let info = NSAttributedString(string: String(format: "%.1f pt", Double(tam.width)),
                                  attributes: [.font: NSFont.systemFont(ofSize: 12), .foregroundColor: NSColor.lightGray, .paragraphStyle: nota])
    info.draw(at: NSPoint(x: rect.maxX + 12, y: rect.minY + 8))
}
NSGraphicsContext.restoreGraphicsState()
try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[1]))
print("escribí \(args[1])")
