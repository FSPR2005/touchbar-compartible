// ¿Cuánto cuesta repintar el botón de progreso cuando solo cambia el texto (una vez por segundo)? Repite lo que hace MTMR 0.27 en cada refresco de un
// botón de AppleScript (AppleScriptTouchBarItem.swift:50-56): título nuevo con defaultTouchbarAttributedString (CustomButtonTouchBarItem.swift:334-340,
// 89-94), y el botón (NSButton con bisel de color, imageLeading, celda con drawingRect completo) se repinta. No incluye al servidor de la Touch Bar.
// Casos: A) el texto cambia cada vez (progreso: '1:23 ▮▮▮▯▯▯▯▯', '1:24 …'); B) el texto es igual al anterior; C) texto cambia + ícono nuevo (eq);
//        D) texto largo del panel (22 celdas y total).
// Uso: arnes-ui3 <carpeta con eq-1.png...>      (imprime milisegundos de CPU por actualización)
import AppKit
import QuartzCore

final class Celda: NSButtonCell {
    override func drawingRect(forBounds rect: NSRect) -> NSRect { rect }
}

extension String {   // copia literal de CustomButtonTouchBarItem.swift:334-340
    var defaultTouchbarAttributedString: NSAttributedString {
        let attrTitle = NSMutableAttributedString(string: self, attributes: [.foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 15, weight: .regular), .baselineOffset: 1])
        attrTitle.setAlignment(.center, range: NSRange(location: 0, length: count))
        return attrTitle
    }
}
extension NSImage {   // copia de SupportHelpers.swift:42-74
    func resizeMTMR(maxSize: NSSize) -> NSImage {
        var ratio: Float = 0.0
        let w = Float(size.width), h = Float(size.height)
        ratio = w > h ? Float(maxSize.width) / w : Float(maxSize.height) / h
        var r = NSMakeRect(0, 0, size.width, size.height)
        return NSImage(cgImage: cgImage(forProposedRect: &r, context: nil, hints: nil)!, size: NSSize(width: Int(w * ratio), height: Int(h * ratio)))
    }
}

_ = NSApplication.shared
let carpeta = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "."
final class VentanaActiva: NSWindow { override var canBecomeKey: Bool { true } }
let ventana = VentanaActiva(contentRect: NSRect(x: -20000, y: -20000, width: 400, height: 40), styleMask: [.borderless], backing: .buffered, defer: false)
ventana.contentView!.wantsLayer = true
ventana.orderFrontRegardless()
let fondo = NSColor(srgbRed: 0x0C / 255, green: 0x3F / 255, blue: 0x20 / 255, alpha: 1)

func boton(_ ancho: CGFloat) -> NSButton {
    let b = NSButton(frame: NSRect(x: 0, y: 0, width: ancho, height: 30))
    let cel = Celda(textCell: "")
    b.cell = cel
    cel.isBordered = true
    b.bezelColor = fondo
    b.bezelStyle = .rounded
    cel.backgroundColor = fondo
    b.imageScaling = .scaleProportionallyDown
    b.imageHugsTitle = true
    b.imagePosition = .imageLeading
    ventana.contentView!.addSubview(b)
    return b
}
let FINO = "\u{2009}", PELO = "\u{200A}"
let rellenos = ["", FINO + PELO, PELO, "", "", "", "", PELO, "", ""]
func etiqueta(_ s: Int) -> String {
    let m = s / 60, sc = s % 60
    func c(_ d: Int) -> String { String(d) + rellenos[d] }
    return c(m) + ":" + c(sc / 10) + c(sc % 10)
}
func barra(_ llenas: Int, _ n: Int) -> String { String(repeating: "▮", count: llenas) + String(repeating: "▯", count: n - llenas) }

var ts = timespec()
func cpu() -> Double { clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts); return Double(ts.tv_sec) + Double(ts.tv_nsec) / 1e9 }
func actualizar(_ b: NSButton, titulo: String, imagen: NSImage?) {
    if let im = imagen { b.image = im }
    b.attributedTitle = titulo.defaultTouchbarAttributedString
    b.imagePosition = titulo.isEmpty ? .imageOnly : .imageLeading
    ventana.displayIfNeeded()
    CATransaction.flush()
}
func medir(_ nombre: String, _ n: Int, _ f: (Int) -> Void) {
    for i in 0..<10 { f(i) }                                  // calentamiento
    let c0 = cpu()
    for i in 0..<n { f(i + 10) }
    print(String(format: "%-70@ %.3f ms de CPU por actualización", nombre as NSString, (cpu() - c0) * 1000 / Double(n)))
}

let principal = boton(136)
let panel = boton(298)
var imagenes: [NSImage] = []
for i in 1...4 {
    if let d = try? Data(contentsOf: URL(fileURLWithPath: "\(carpeta)/eq-\(i).png")), let im = NSImage(data: d) { imagenes.append(im.resizeMTMR(maxSize: NSSize(width: 24, height: 24))) }
}
medir("A) principal: el texto cambia cada vez (m:ss + 8 celdas)", 300) { i in
    actualizar(principal, titulo: etiqueta(60 + i) + " " + FINO + PELO + barra(3 + (i / 30) % 3, 8), imagen: nil) }
medir("B) principal: el mismo texto (sin cambio)", 300) { _ in
    actualizar(principal, titulo: etiqueta(83) + " " + FINO + PELO + barra(3, 8), imagen: nil) }
medir("D) panel: el texto cambia cada vez (m:ss + 22 celdas + total)", 300) { i in
    actualizar(panel, titulo: etiqueta(60 + i) + " " + FINO + PELO + barra(5 + (i / 30) % 4, 22) + " 3:35", imagen: nil) }
if !imagenes.isEmpty {
    medir("C) principal: texto nuevo + ícono nuevo (como v1: eq-N)", 300) { i in
        actualizar(principal, titulo: etiqueta(60 + i) + " " + FINO + PELO + barra(3, 8), imagen: imagenes[i % imagenes.count]) }
}
// solo asignar el texto, sin repintar: lo que cuesta MTMR cuando el título es igual (no llama a displayIfNeeded el programa, lo hace AppKit solo si hay cambios)
medir("E) solo asignar un título igual (sin forzar el repintado)", 300) { _ in
    principal.attributedTitle = etiqueta(83).defaultTouchbarAttributedString }
