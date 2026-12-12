// Mide el ancho exacto (con decimales) de textos a 15 pt con la letra de los botones de MTMR
// (NSFont.systemFont(ofSize: 15, weight: .regular), CustomButtonTouchBarItem.swift:336) y dice qué letra usa cada carácter
// (si una no está en la del sistema, AppKit la toma de otra). Sirve para armar barras de progreso de ancho constante.
// Uso: medir-glifos <texto>...        (cada argumento es un texto)
//      medir-glifos -u <U+XXXX>...    (cada argumento es un punto de código; imprime también el nombre)
import AppKit

let fuente = NSFont.systemFont(ofSize: 15, weight: .regular)
func ancho(_ t: String) -> Double { Double(NSAttributedString(string: t, attributes: [.font: fuente]).size().width) }

func letraDe(_ t: String) -> String {
    let cf = t as CFString
    let f = CTFontCreateForString(fuente as CTFont, cf, CFRange(location: 0, length: min(1, CFStringGetLength(cf))))
    return CTFontCopyPostScriptName(f) as String
}

var args = Array(CommandLine.arguments.dropFirst())
var porCodigo = false
if args.first == "-u" { porCodigo = true; args.removeFirst() }
for a in args {
    var t = a
    if porCodigo {
        let h = a.uppercased().replacingOccurrences(of: "U+", with: "")
        guard let v = UInt32(h, radix: 16), let u = Unicode.Scalar(v) else { print("código no válido: \(a)"); continue }
        t = String(Character(u))
    }
    let nombre = t.unicodeScalars.count == 1 ? (t.unicodeScalars.first!.properties.name ?? "?") : "\(t.unicodeScalars.count) caracteres"
    print(String(format: "%9.4f pt  %@  [%@]  %@", ancho(t), t.unicodeScalars.map { String(format: "U+%04X", $0.value) }.joined(separator: " "), letraDe(t), nombre))
}
