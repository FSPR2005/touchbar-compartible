// Mide cuánto ancho da de verdad un botón '▸' de MTMR: un NSPopoverTouchBarItem con collapsedRepresentationLabel
// (TouchBarController.swift:349-352) y, antes, el `width` del preset (TouchBarController.swift:343-345 y 500-504).
// Repite la misma secuencia de llamadas que MTMR, en un proceso aparte y sin tocar la Touch Bar:
//   1) item = NSPopoverTouchBarItem(identifier:)           (GroupBarItem.swift:22-26 llama a super.init(identifier:))
//   2) item.view?.widthAnchor.constraint(equalToConstant: w).isActive = true      (setWidth, antes de poner el título)
//   3) item.collapsedRepresentationLabel = título                                  (después)
// y lee el ancho que queda. También prueba el orden contrario (título y luego width) y la apariencia de Touch Bar.
// Uso: arnes-flecha [título ...]
import AppKit

_ = NSApplication.shared
let fuente = NSFont.systemFont(ofSize: 15, weight: .regular)
func texto(_ t: String) -> CGFloat { ceil(NSAttributedString(string: t, attributes: [.font: fuente]).size().width) }
func f(_ x: CGFloat) -> String { String(format: "%6.1f", x) }

let titulos: [String] = CommandLine.arguments.count > 1 ? Array(CommandLine.arguments.dropFirst())
    : ["🟧 Claudes ▸", "🟦 Control ▸", "🟪 Capturas ▸", "Más ▸", "🟩 Música ▸", "Control ▸", "▸"]
let touch = NSAppearance(named: NSAppearance.Name("NSAppearanceNameTouchBar"))
print("apariencia NSAppearanceNameTouchBar disponible:", touch != nil)

struct Medida { var vista: String; var clase: String; var ajuste: CGSize; var intrinseco: CGSize; var restricciones: Int }

func medir(_ v: NSView?) -> Medida {
    guard let v = v else { return Medida(vista: "nil", clase: "-", ajuste: .zero, intrinseco: .zero, restricciones: 0) }
    return Medida(vista: "ok", clase: String(describing: type(of: v)), ajuste: v.fittingSize, intrinseco: v.intrinsicContentSize, restricciones: v.constraints.count)
}

func rellena(_ s: String, _ n: Int) -> String { s.count >= n ? s : s + String(repeating: " ", count: n - s.count) }

func linea(_ etiqueta: String, _ m: Medida, _ t: String) {
    print("  " + rellena(etiqueta, 50) + " vista=\(m.vista) \(m.clase) ajuste=\(f(m.ajuste.width))x\(f(m.ajuste.height)) intrínseco=\(f(m.intrinseco.width))x\(f(m.intrinseco.height)) restricciones=\(m.restricciones)")
}

for t in titulos {
    print("== '\(t)'  (texto a 15 pt: \(f(texto(t))) pt; con +34: \(f(texto(t) + 34)) pt)")

    // A) sin width, como un ▸ sin el parámetro
    do {
        let it = NSPopoverTouchBarItem(identifier: NSTouchBarItem.Identifier("prueba.a"))
        linea("A0 recién creado: item.view", medir(it.view), t)
        it.collapsedRepresentationLabel = t
        linea("A1 con título, sin width: item.view", medir(it.view), t)
        linea("A1 collapsedRepresentation", medir(it.collapsedRepresentation), t)
        if let b = it.collapsedRepresentation as? NSButton {
            print("     NSButton: bezelStyle=\(b.bezelStyle.rawValue) controlSize=\(b.controlSize.rawValue) font=\(b.font?.pointSize ?? -1) título='\(b.title)' imagen=\(b.image != nil)")
        }
    }
    // B) la secuencia de MTMR: width primero (view?), título después
    do {
        let it = NSPopoverTouchBarItem(identifier: NSTouchBarItem.Identifier("prueba.b"))
        let tenia = it.view != nil
        it.view?.widthAnchor.constraint(equalToConstant: 200).isActive = true
        it.collapsedRepresentationLabel = t
        let m = medir(it.view)
        linea("B  secuencia MTMR (width 200, luego título): view", m, t)
        print("     ¿item.view existía antes del título? \(tenia ? "sí" : "no"); ancho final \(f(m.ajuste.width)) (200 = el width se aplicó)")
    }
    // C) orden contrario: título y luego width
    do {
        let it = NSPopoverTouchBarItem(identifier: NSTouchBarItem.Identifier("prueba.c"))
        it.collapsedRepresentationLabel = t
        it.view?.widthAnchor.constraint(equalToConstant: 200).isActive = true
        let m = medir(it.view)
        linea("C  orden contrario (título, luego width 200): view", m, t)
    }
    // D) con la apariencia de Touch Bar
    if let touch = touch {
        let it = NSPopoverTouchBarItem(identifier: NSTouchBarItem.Identifier("prueba.d"))
        it.collapsedRepresentationLabel = t
        it.view?.appearance = touch
        linea("D  con apariencia de Touch Bar: view", medir(it.view), t)
    }
}
