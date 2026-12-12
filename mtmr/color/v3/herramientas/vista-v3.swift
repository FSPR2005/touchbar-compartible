// Vista previa de la Touch Bar v3 de MTMR 0.27 con AppKit (adaptada de v2/herramientas/vista-v2.swift).
// Lee items-v3.json tal como lo leería MTMR y dibuja la barra principal y cada panel en PNG de 2170x60 px (1085x30 pt a 2 px por pt, la Touch Bar de 13").
//
//   vista-v3 vistas <items-v3.json> <modelo-v3.json> <escenarios.json|-> <carpeta>   todo: la barra principal con Terminal, Chrome y otra app al
//                                                                                    frente, cada panel, vista-v3-huecos.png y hoja-v3.png; imprime una tabla
//   vista-v3 anchos <items-v3.json> [<escenarios.json>]                             anchos medidos (JSON) de cada barra; lo usa v2/herramientas/comparar-foto.py
//   vista-v3 textos <texto>...                                                      ancho de cada texto a 15 pt
//
// Un escenario dice qué título e ícono tiene un botón que cambia solo (appleScriptTitledButton):
//   { "principal#1": {"titulo": "✻1 ✋1 💤1", "icono": "te-necesita-1"}, ... }   (clave = barra#lugar dentro de la barra)
// Las tres ranuras de la barra principal no van en el escenario: cambian con la app al frente y su texto e ícono salen de modelo-v3.json
// (por_modo), la misma tabla de la que armar_v3.py saca los guiones; probar_guiones_v3.py comprueba que cada guion devuelve esos textos.
// Las medidas salen de un NSButton real (fuente de 15 pt, bisel redondeado), igual que en DISENO-V3.md.
//
// Lo que se conserva de la v2 (todo con su fuente):
//   - el bisel visible mide width − 2 pt (1 pt de margen por lado) [FOTO real de la barra instalada];
//   - 8 pt entre botones de la izquierda de la barra principal (BasicView.swift:29) y 1 pt entre los del centro (ScrollViewItem.swift:9) [FOTO];
//   - la separación entre botones de un panel la pone el sistema (Widgets/GroupBarItem.swift:51-59) y NO está medida: VISTA_SEP_PANEL, 8 por omisión
//     [SUPUESTO 1 de DISENO-V3.md, se mide con la barra puesta].
// Lo que trae de más:
//   - `vistas` mide cada PNG ya dibujado (no solo la suma de anchos): hasta dónde llega el último color, el negro de la orilla derecha y el
//     tramo negro más largo entre dos botones, y avisa de todo texto que el dibujo corte o que deje menos de 17 pt de holgura (regla del validador);
//   - la hoja junta las ocho barras en una sola imagen, con la separación de los paneles dicha como supuesto.
import AppKit
import CryptoKit

typealias Escenario = [String: [String: String]]

let PT: CGFloat = 2            // píxeles por punto
let ALTO_PT: CGFloat = 30
let ANCHO_PT: CGFloat = 1085
let SEPARACION: CGFloat = 8    // BasicView.swift:29
let SEP_PANEL: CGFloat = {
    if let v = ProcessInfo.processInfo.environment["VISTA_SEP_PANEL"], let d = Double(v) { return CGFloat(d) }
    return 8
}()
let MARGEN_BISEL: CGFloat = 1   // el bisel visible es width − 2 pt [FOTO]
let FLECHAS_REALES: [String: CGFloat] = ["🟧 Claudes ▸": 110, "🟦 Control ▸": 110, "🟪 Capturas ▸": 128]   // [FOTO] de la v1; en la v3 todos los ▸ traen width
let RADIO: CGFloat = 6
let FUENTE = NSFont.systemFont(ofSize: 15, weight: .regular)   // CustomButtonTouchBarItem.swift:336
let GRIS_DEFECTO = NSColor(srgbRed: 0.235, green: 0.235, blue: 0.243, alpha: 1)
let ZWSP = "\u{200B}"          // lo que devuelve la ranura 3: un botón de AppleScript no puede devolver texto vacío
let HOLGURA_MINIMA: CGFloat = 17   // regla del validador (DISENO-V3.md §3.1): width − contenido, con ícono de 24 pt y 5 pt entre ícono y texto
let FONDO_HOJA = NSColor(srgbRed: 0.09, green: 0.10, blue: 0.13, alpha: 1)
let VERDE = NSColor(srgbRed: 0.6, green: 1, blue: 0.7, alpha: 1)
let ROJO_CLARO = NSColor(srgbRed: 1, green: 0.55, blue: 0.55, alpha: 1)

var CORTES: [String] = []       // textos que el dibujo corta con '…': son un problema
var HOLGURAS: [String] = []     // textos que caben pero dejan menos holgura que la regla del validador: se informan, no fallan

// MARK: colores y fuentes de datos como los lee MTMR

func hexColor(_ s: String) -> NSColor? {          // SupportHelpers.swift:22-38
    let hex = s.filter { $0.isLetter || $0.isNumber }
    guard let v = UInt32(hex, radix: 16) else { return nil }
    switch hex.count {
    case 3: return NSColor(srgbRed: CGFloat((v >> 8) * 17) / 255, green: CGFloat((v >> 4 & 0xF) * 17) / 255, blue: CGFloat((v & 0xF) * 17) / 255, alpha: 1)
    case 6: return NSColor(srgbRed: CGFloat(v >> 16) / 255, green: CGFloat(v >> 8 & 0xFF) / 255, blue: CGFloat(v & 0xFF) / 255, alpha: 1)
    case 8: return NSColor(srgbRed: CGFloat(v >> 16 & 0xFF) / 255, green: CGFloat(v >> 8 & 0xFF) / 255, blue: CGFloat(v & 0xFF) / 255, alpha: CGFloat(v >> 24) / 255)
    default: return nil
    }
}

func imagenDeSource(_ d: Any?) -> NSImage? {
    guard let d = d as? [String: Any] else { return nil }
    if let b = d["base64"] as? String, let data = Data(base64Encoded: b) { return NSImage(data: data) }
    if let p = d["filePath"] as? String {
        let ruta = (p as NSString).expandingTildeInPath
        if let data = try? Data(contentsOf: URL(fileURLWithPath: ruta)) { return NSImage(data: data) }
    }
    return nil
}

func simbolo(_ nombre: String) -> NSImage? {
    let cfg = NSImage.SymbolConfiguration(pointSize: 15, weight: .regular)
    guard let im = NSImage(systemSymbolName: nombre, accessibilityDescription: nil)?.withSymbolConfiguration(cfg) else { return nil }
    return im
}

// MARK: modelo

final class Boton {
    var tipo = ""
    var titulo = ""
    var ancho: CGFloat?
    var alineacion = "center"
    var fondo: NSColor?
    var sinBisel = false
    var imagen: NSImage?
    var plantilla = false              // ícono de sistema (se pinta en blanco)
    var alternativas: [String: NSImage] = [:]
    var esGrupo = false
    var hijos: [Boton] = []
    var dinamico = false
    var clave = ""                     // barra#lugar
}

func leer(_ items: [[String: Any]], ruta: String) -> [Boton] {
    var lista: [Boton] = []
    for (i, it) in items.enumerated() {
        let b = Boton()
        b.tipo = it["type"] as? String ?? ""
        b.alineacion = it["align"] as? String ?? "center"
        if let w = it["width"] as? NSNumber { b.ancho = CGFloat(truncating: w) }
        if let f = it["background"] as? String { b.fondo = hexColor(f) }
        if let bo = it["bordered"] as? Bool, bo == false { b.sinBisel = true }
        b.titulo = it["title"] as? String ?? ""
        b.imagen = imagenDeSource(it["image"])
        if let alt = it["alternativeImages"] as? [String: Any] {
            for (k, v) in alt { if let im = imagenDeSource(v) { b.alternativas[k] = im } }
        }
        b.clave = "\(ruta)#\(i)"
        switch b.tipo {
        case "escape": b.titulo = "esc"; b.alineacion = "left"
        case "close": b.titulo = ""; b.ancho = 30; b.imagen = simbolo("xmark.circle"); b.plantilla = true
        case "brightnessDown": b.titulo = ""; b.imagen = simbolo("sun.min"); b.plantilla = true
        case "brightnessUp": b.titulo = ""; b.imagen = simbolo("sun.max"); b.plantilla = true
        case "illuminationDown": b.titulo = ""; b.imagen = simbolo("light.min"); b.plantilla = true
        case "illuminationUp": b.titulo = ""; b.imagen = simbolo("light.max"); b.plantilla = true
        case "volumeDown": b.titulo = ""; b.imagen = simbolo("speaker.wave.1"); b.plantilla = true
        case "volumeUp": b.titulo = ""; b.imagen = simbolo("speaker.wave.3"); b.plantilla = true
        case "mute": b.titulo = ""; b.imagen = simbolo("speaker.slash"); b.plantilla = true
        case "exitTouchbar":
            if (it["title"] as? String) == nil { b.titulo = "exit" }
        case "appleScriptTitledButton": b.dinamico = true
        case "shellScriptTitledButton": b.dinamico = true
        case "group":
            b.esGrupo = true
            if let sub = it["items"] as? [[String: Any]] {
                b.hijos = leer(sub, ruta: subruta(ruta, it["title"] as? String ?? "grupo"))
            }
        default: break
        }
        lista.append(b)
    }
    return lista
}

func subruta(_ ruta: String, _ titulo: String) -> String {
    ruta == "principal" ? slug(titulo) : ruta + "/" + slug(titulo)
}

func slug(_ s: String) -> String {
    let base = s.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: nil).lowercased()
    var out = ""
    for ch in base.unicodeScalars {
        if (ch.value >= 97 && ch.value <= 122) || (ch.value >= 48 && ch.value <= 57) { out.unicodeScalars.append(ch) }
        else if !out.isEmpty && !out.hasSuffix("-") { out += "-" }
    }
    return out.trimmingCharacters(in: CharacterSet(charactersIn: "-"))
}

// MARK: medidas

// Relleno de un botón sin "width": DISENO.md midió texto + 20 pt; un NSButton redondeado de macOS da texto + 34 pt.
// Se usa el segundo salvo que VISTA_RELLENO diga otra cosa: es la medida prudente para el presupuesto de ancho. En la v3 todo botón trae width.
let RELLENO: CGFloat = {
    if let v = ProcessInfo.processInfo.environment["VISTA_RELLENO"], let d = Double(v) { return CGFloat(d) }
    return 34
}()

func anchoTexto(_ titulo: String) -> CGFloat {
    titulo.isEmpty ? 0 : ceil(NSAttributedString(string: titulo, attributes: [.font: FUENTE]).size().width)
}

func medir(titulo: String, conImagen: Bool) -> CGFloat {
    var w = anchoTexto(titulo) + RELLENO
    if conImagen { w += titulo.isEmpty ? 24 : 28 }
    return w
}

func anchoDe(_ b: Boton, escenario: Escenario) -> CGFloat {
    if let w = b.ancho { return w }
    if b.esGrupo, let w = FLECHAS_REALES[b.titulo] { return w }
    var titulo = b.titulo
    var conImagen = b.imagen != nil
    if b.dinamico, let e = escenario[b.clave] {
        titulo = e["titulo"] ?? titulo
        conImagen = (e["icono"] != nil) || conImagen
    }
    return medir(titulo: titulo, conImagen: conImagen)
}

// Lo que se ve de un botón: su texto y si lleva ícono (el del escenario, si el botón cambia solo).
func contenidoVisible(_ b: Boton, escenario: Escenario) -> (titulo: String, conImagen: Bool) {
    var titulo = b.titulo
    var hayImagen = b.imagen != nil
    if b.dinamico, let e = escenario[b.clave] {
        if let t = e["titulo"] { titulo = t }
        if e["icono"] != nil { hayImagen = true }
    }
    return (titulo, hayImagen)
}

// Ancho del contenido de un botón (texto + ícono de 24 pt + 4 pt entre los dos), para comprobar que el width le deja holgura.
// En la foto real un texto de 113 pt cupo en un bisel de 130 pt (holgura 17) y los '▸' naturales traen 19; con menos se arriesga a que se corte.
func contenidoDe(_ b: Boton, escenario: Escenario) -> CGFloat {
    let (titulo, hayImagen) = contenidoVisible(b, escenario: escenario)
    let texto = anchoTexto(titulo)
    return texto + (hayImagen ? 24 + (texto < 1 ? 0 : 4) : 0)
}

// MARK: dibujo

func texto(_ s: String, color: NSColor = .white) -> NSAttributedString {
    let p = NSMutableParagraphStyle()
    p.alignment = .center
    p.lineBreakMode = .byTruncatingTail
    return NSAttributedString(string: s, attributes: [.font: FUENTE, .foregroundColor: color, .paragraphStyle: p, .baselineOffset: 1])
}

func pintarImagen(_ im: NSImage, en rect: NSRect, plantilla: Bool, nitido: Bool) {
    guard let ctx = NSGraphicsContext.current else { return }
    ctx.saveGraphicsState()
    ctx.imageInterpolation = nitido ? .none : .high
    if plantilla {
        let tinta = NSImage(size: im.size)
        tinta.lockFocus()
        im.draw(in: NSRect(origin: .zero, size: im.size))
        NSColor.white.set()
        NSRect(origin: .zero, size: im.size).fill(using: .sourceAtop)
        tinta.unlockFocus()
        tinta.draw(in: rect)
    } else {
        im.draw(in: rect)
    }
    ctx.restoreGraphicsState()
}

func dibujar(_ b: Boton, x: CGFloat, ancho w: CGFloat, escenario: Escenario, contexto: String) {
    let rect = NSRect(x: x, y: 0, width: w, height: ALTO_PT)
    var titulo = b.titulo
    var imagen = b.imagen
    var nitido = false
    if b.dinamico, let e = escenario[b.clave] {
        if let t = e["titulo"] { titulo = t }
        if let ic = e["icono"], let im = b.alternativas[ic] { imagen = im }
    }
    if let im = imagen, let rep = im.representations.first {
        // MTMR reduce a 24x24 pt (SupportHelpers.swift:42-74); con 48 px el dibujo es 1:1 en la Touch Bar
        nitido = rep.pixelsWide == 48 && rep.pixelsHigh == 48
    }
    // con background siempre hay bisel de color (CustomButtonTouchBarItem.swift:107-111); sin él, un botón de AppleScript
    // queda sin bisel (AppleScriptTouchBarItem.swift:23-25) y los demás llevan el bisel gris del sistema salvo bordered:false
    let bisel = rect.insetBy(dx: MARGEN_BISEL, dy: 0)
    if let f = b.fondo {
        f.setFill()
        NSBezierPath(roundedRect: bisel, xRadius: RADIO, yRadius: RADIO).fill()
    } else if !(b.sinBisel || b.tipo == "appleScriptTitledButton") {
        GRIS_DEFECTO.setFill()
        NSBezierPath(roundedRect: bisel, xRadius: RADIO, yRadius: RADIO).fill()
    }
    let atr = texto(titulo)
    let tam = atr.size()
    let hay = imagen != nil
    let ladoImg: CGFloat = 24
    let hueco: CGFloat = (hay && !titulo.isEmpty) ? 4 : 0
    let margen: CGFloat = 4     // CustomButtonCell.drawingRect(forBounds:) devuelve todo el rectángulo (CustomButtonTouchBarItem.swift:195-197)
    let disponible = max(w - 2 * margen - (hay ? ladoImg + hueco : 0), 0)
    let anchoTexto = min(ceil(tam.width), disponible)
    // avisos: lo que el dibujo corta y lo que deja menos holgura que la regla del validador (ícono 24 pt + 5 pt + texto)
    let visible = titulo != ZWSP && !titulo.isEmpty
    if visible {
        if ceil(tam.width) > disponible + 0.01 {
            CORTES.append("\(contexto) · \(b.clave) '\(titulo)': el texto mide \(Int(ceil(tam.width))) pt y solo caben \(Int(disponible)): se corta")
        }
        let holgura = w - (hay ? ladoImg + 5 : 0) - ceil(tam.width)
        if holgura < HOLGURA_MINIMA {
            HOLGURAS.append(String(format: "%@ · %@ '%@': holgura %.1f pt (la regla pide %.0f)", contexto, b.clave, titulo, Double(holgura), Double(HOLGURA_MINIMA)))
        }
    }
    let grupo = (hay ? ladoImg + hueco : 0) + (titulo.isEmpty ? 0 : anchoTexto)
    var cursor = x + (w - grupo) / 2
    if let im = imagen {
        let r = NSRect(x: cursor, y: (ALTO_PT - ladoImg) / 2, width: ladoImg, height: ladoImg)
        pintarImagen(im, en: r, plantilla: b.plantilla, nitido: nitido)
        cursor += ladoImg + hueco
    }
    if !titulo.isEmpty {
        let r = NSRect(x: cursor, y: (ALTO_PT - ceil(tam.height)) / 2, width: anchoTexto, height: ceil(tam.height))
        atr.draw(with: r, options: [.truncatesLastVisibleLine, .usesLineFragmentOrigin])
    }
}

func disponer(_ botones: [Boton], escenario: Escenario, panel: Bool = false) -> [(Boton, CGFloat, CGFloat)] {
    let sep = panel ? SEP_PANEL : SEPARACION
    // BasicView.swift:28-31 pone izquierda + zona central + derecha en un NSStackView de 8 pt; la zona central es un
    // NSScrollView cuyos botones van a 1 pt entre sí (ScrollViewItem.swift:9). Una zona central vacía igual deja sus 8 pt a cada lado.
    var x: CGFloat = 0
    var salida: [(Boton, CGFloat, CGFloat)] = []
    let l = botones.filter { $0.alineacion == "left" }
    let c = botones.filter { $0.alineacion == "center" }
    let r = botones.filter { $0.alineacion == "right" }
    for b in l {
        let w = anchoDe(b, escenario: escenario)
        salida.append((b, x, w)); x += w + sep
    }
    if !c.isEmpty || !r.isEmpty {
        for (i, b) in c.enumerated() {
            let w = anchoDe(b, escenario: escenario)
            salida.append((b, x, w)); x += w + (i == c.count - 1 ? sep : 1)
        }
        if c.isEmpty { x += sep }
    }
    for b in r {
        let w = anchoDe(b, escenario: escenario)
        salida.append((b, x, w)); x += w + sep
    }
    return salida
}

func anchoTotal(_ botones: [Boton], escenario: Escenario, panel: Bool = false) -> CGFloat {
    let d = disponer(botones, escenario: escenario, panel: panel)
    guard let u = d.last else { return 0 }
    return u.1 + u.2
}

func nuevoLienzo(pixelsAncho: Int, pixelsAlto: Int) -> (NSBitmapImageRep, NSGraphicsContext) {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixelsAncho, pixelsHigh: pixelsAlto,
                               bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                               colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    return (rep, ctx)
}

func barra(_ botones: [Boton], escenario: Escenario, panel: Bool = false, contexto: String = "") -> NSBitmapImageRep {
    let (rep, ctx) = nuevoLienzo(pixelsAncho: Int(ANCHO_PT * PT), pixelsAlto: Int(ALTO_PT * PT))
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    ctx.cgContext.scaleBy(x: PT, y: PT)
    NSColor.black.setFill()
    NSRect(x: 0, y: 0, width: ANCHO_PT, height: ALTO_PT).fill()
    for (b, x, w) in disponer(botones, escenario: escenario, panel: panel) {
        dibujar(b, x: x, ancho: w, escenario: escenario, contexto: contexto)
    }
    NSGraphicsContext.restoreGraphicsState()
    return rep
}

func guardarPNG(_ rep: NSBitmapImageRep, _ ruta: String) {
    guard let data = rep.representation(using: .png, properties: [:]) else {
        FileHandle.standardError.write("no pude codificar el PNG \(ruta)\n".data(using: .utf8)!)
        exit(1)
    }
    do { try data.write(to: URL(fileURLWithPath: ruta)) } catch {
        FileHandle.standardError.write("no pude escribir \(ruta): \(error)\n".data(using: .utf8)!)
        exit(1)
    }
}

func cargarJSON(_ ruta: String) -> Any? {
    guard ruta != "-", let d = try? Data(contentsOf: URL(fileURLWithPath: ruta)) else { return nil }
    return try? JSONSerialization.jsonObject(with: d)
}

func cargarEscenario(_ ruta: String) -> Escenario {
    (cargarJSON(ruta) as? Escenario) ?? [:]
}

// MARK: lo que dice el modelo (modelo-v3.json)

let MODOS: [(clave: String, titulo: String, app: String)] = [
    ("terminal", "Terminal al frente", "Terminal"),
    ("chrome", "Chrome al frente", "Chrome"),
    ("otra", "Otra app al frente (Finder, por ejemplo)", "otra app"),
]

// El escenario de la barra principal con una app al frente: lo que devolvería cada ranura (texto e ícono de modelo-v3.json, por_modo).
func escenarioDelModo(_ base: Escenario, modelo: [String: Any], modo: String) -> Escenario {
    var esc = base
    guard let barras = modelo["barras"] as? [[String: Any]], let principal = barras.first(where: { ($0["ruta"] as? String) == "principal" }),
          let botones = principal["botones"] as? [[String: Any]] else {
        FileHandle.standardError.write("modelo-v3.json no trae la barra principal\n".data(using: .utf8)!)
        exit(1)
    }
    var hallados = 0
    for b in botones {
        guard let porModo = b["por_modo"] as? [String: Any], let m = porModo[modo] as? [String: Any], let rj = b["ruta_json"] as? String else { continue }
        var e: [String: String] = [:]
        e["titulo"] = (m["texto"] as? String) ?? ZWSP
        if let ic = m["icono"] as? String { e["icono"] = ic }
        esc["principal#" + rj] = e
        hallados += 1
    }
    if hallados != 3 {
        FileHandle.standardError.write("modelo-v3.json trae \(hallados) ranuras con modo '\(modo)' y se esperaban 3\n".data(using: .utf8)!)
        exit(1)
    }
    return esc
}

// Qué muestran las tres ranuras con esa app al frente, en palabras: '/clear · Cierre · ícono de Chrome'.
func descripcionDelModo(modelo: [String: Any], modo: String) -> String {
    guard let barras = modelo["barras"] as? [[String: Any]], let principal = barras.first(where: { ($0["ruta"] as? String) == "principal" }),
          let botones = principal["botones"] as? [[String: Any]] else { return "" }
    var partes: [String] = []
    for b in botones {
        guard let porModo = b["por_modo"] as? [String: Any], let m = porModo[modo] as? [String: Any] else { continue }
        if let t = m["texto"] as? String { partes.append(t) }
        else if let ic = m["icono"] as? String { partes.append("ícono de " + (ic == "ir-chrome" ? "Chrome" : ic == "ir-terminal" ? "Terminal" : ic)) }
    }
    return partes.joined(separator: " · ")
}

// MARK: medir el PNG ya dibujado

// Mira el bitmap de una barra: hasta dónde llega el último color, cuánto negro queda a la derecha y el tramo negro más largo entre dos botones.
func analizar(_ rep: NSBitmapImageRep) -> (ultimoColor: CGFloat, negroDerecha: CGFloat, mayorNegro: CGFloat) {
    let w = rep.pixelsWide, h = rep.pixelsHigh
    guard let datos = rep.bitmapData else { return (0, ANCHO_PT, ANCHO_PT) }
    var negra = [Bool](repeating: true, count: w)
    for y in stride(from: 0, to: h, by: 2) {
        let fila = datos + y * rep.bytesPerRow
        for x in 0..<w where negra[x] {
            let p = fila + x * rep.samplesPerPixel
            if max(p[0], p[1], p[2]) >= 16 { negra[x] = false }
        }
    }
    guard let primera = negra.firstIndex(of: false), let ultima = negra.lastIndex(of: false) else { return (0, ANCHO_PT, ANCHO_PT) }
    var mayor = 0, corrida = 0
    for x in primera...ultima {
        if negra[x] { corrida += 1; mayor = max(mayor, corrida) } else { corrida = 0 }
    }
    return (CGFloat(ultima + 1) / PT, CGFloat(w - 1 - ultima) / PT, CGFloat(mayor) / PT)
}

// MARK: las ocho barras

struct Fila {
    let ruta: String         // principal, claudes, control, control/musica...
    let archivo: String      // vista-v3-<...>.png
    let rotulo: String       // cómo se llama en las imágenes
    let detalle: String      // qué muestran las ranuras (solo la barra principal)
    let contexto: String     // cómo se nombra en los avisos (la principal no repite el aviso por cada app al frente)
    let botones: [Boton]
    let escenario: Escenario
    let panel: Bool
}

// Cada barra con su rótulo: principal y luego cada panel, en el orden del preset (Claudes, Control, y dentro de Control Música, Más y Capturas).
func paneles(_ botones: [Boton], ruta: String, rotulo: String, _ f: (String, String, [Boton]) -> Void) {
    for b in botones where b.esGrupo {
        let r = subruta(ruta, b.titulo)
        let rot = rotulo.isEmpty ? b.titulo : rotulo + " " + b.titulo
        f(r, rot, b.hijos)
        paneles(b.hijos, ruta: r, rotulo: rot, f)
    }
}

func armarFilas(raiz: [Boton], modelo: [String: Any], base: Escenario) -> [Fila] {
    var filas: [Fila] = []
    for m in MODOS {
        let esc = escenarioDelModo(base, modelo: modelo, modo: m.clave)
        filas.append(Fila(ruta: "principal", archivo: "vista-v3-principal-\(m.clave).png", rotulo: "Barra principal · \(m.titulo)",
                          detalle: descripcionDelModo(modelo: modelo, modo: m.clave), contexto: "Barra principal", botones: raiz, escenario: esc, panel: false))
    }
    paneles(raiz, ruta: "principal", rotulo: "") { ruta, rotulo, botones in
        filas.append(Fila(ruta: ruta, archivo: "vista-v3-" + ruta.replacingOccurrences(of: "/", with: "-") + ".png", rotulo: rotulo + " (panel)",
                          detalle: "", contexto: rotulo, botones: botones, escenario: base, panel: true))
    }
    return filas
}

// MARK: huecos y hoja

func escribir(_ s: String, _ f: NSFont, _ c: NSColor, x: CGFloat, y: CGFloat) {
    NSAttributedString(string: s, attributes: [.font: f, .foregroundColor: c]).draw(at: NSPoint(x: x, y: y))
}

// Rayas rojas sobre lo que queda sin botón (desde donde termina el último botón hasta 1085 pt).
func rayar(desde usado: CGFloat, xTira: CGFloat, yTira: CGFloat) {
    NSGraphicsContext.saveGraphicsState()
    let rojo = NSColor(srgbRed: 0.9, green: 0.15, blue: 0.15, alpha: 0.85)
    rojo.setStroke()
    let x0 = xTira + usado * PT, x1 = xTira + ANCHO_PT * PT
    NSBezierPath(rect: NSRect(x: x0, y: yTira, width: x1 - x0, height: ALTO_PT * PT)).addClip()
    var x = x0 - ALTO_PT * PT
    while x < x1 {
        let l = NSBezierPath(); l.lineWidth = 3
        l.move(to: NSPoint(x: x, y: yTira)); l.line(to: NSPoint(x: x + ALTO_PT * PT, y: yTira + ALTO_PT * PT)); l.stroke()
        x += 18
    }
    NSGraphicsContext.restoreGraphicsState()
}

// Los bordes de la barra (0 y 1085 pt) como dos rayitas.
func bordes(xTira: CGFloat, yTira: CGFloat) {
    NSColor.white.withAlphaComponent(0.55).setStroke()
    for xb in [xTira, xTira + ANCHO_PT * PT] {
        let l = NSBezierPath(); l.lineWidth = 2
        l.move(to: NSPoint(x: xb, y: yTira - 4)); l.line(to: NSPoint(x: xb, y: yTira + ALTO_PT * PT + 4)); l.stroke()
    }
}

struct Medida {
    let usado: CGFloat
    let hueco: CGFloat
    let ultimoColor: CGFloat
    let negroDerecha: CGFloat
    let mayorNegro: CGFloat
    let tira: NSBitmapImageRep
}

func linea(_ f: Fila, _ m: Medida) -> String {
    String(format: "%@ — %d botones — usa %.0f de %.0f pt — hueco negro %.0f pt", f.rotulo, f.botones.count, Double(m.usado), Double(ANCHO_PT), Double(max(m.hueco, 0)))
        + (m.hueco < -0.5 ? "  ¡SE PASA!" : "")
}

// vista-v3-huecos.png: las ocho barras una debajo de otra; lo que quedara sin botón sale rayado en rojo y cada una dice cuánto usa de 1085 pt.
func dibujarHuecos(_ filas: [Fila], _ medidas: [Medida], salida: String) {
    let altoFila: CGFloat = 172          // píxeles por barra: título, tira y aire
    let margen: CGFloat = 20
    let (rep, ctx) = nuevoLienzo(pixelsAncho: Int(ANCHO_PT * PT) + 40, pixelsAlto: Int(CGFloat(filas.count) * altoFila) + 20)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    FONDO_HOJA.setFill()
    NSRect(x: 0, y: 0, width: CGFloat(rep.pixelsWide), height: CGFloat(rep.pixelsHigh)).fill()
    let fuenteNota = NSFont.systemFont(ofSize: 20, weight: .semibold)
    for (i, (f, m)) in zip(filas, medidas).enumerated() {
        let yTop = CGFloat(rep.pixelsHigh) - 10 - CGFloat(i) * altoFila
        let yTira = yTop - 60 - 78
        m.tira.draw(in: NSRect(x: margen, y: yTira, width: ANCHO_PT * PT, height: ALTO_PT * PT))
        if m.hueco > 0.5 { rayar(desde: m.usado, xTira: margen, yTira: yTira) }
        bordes(xTira: margen, yTira: yTira)
        escribir(linea(f, m), fuenteNota, m.hueco > 0.5 ? ROJO_CLARO : VERDE, x: margen, y: yTira + 60 + 16)
    }
    NSGraphicsContext.restoreGraphicsState()
    guardarPNG(rep, salida)
}

// hoja-v3.png: todas las vistas en una sola imagen, para enseñarla de una vez.
func dibujarHoja(_ filas: [Fila], _ medidas: [Medida], huella: String, salida: String) {
    let margen: CGFloat = 40
    let ancho = Int(ANCHO_PT * PT + 2 * margen)
    let altoTitulo: CGFloat = 150
    let altoPie: CGFloat = 70
    let altoFila: (Fila) -> CGFloat = { $0.ruta == "principal" ? 60 + 74 + 40 : 60 + 74 + 14 }   // la principal lleva una cota de las ranuras
    let altoTotal = Int(altoTitulo + filas.map(altoFila).reduce(0, +) + altoPie)
    let (rep, ctx) = nuevoLienzo(pixelsAncho: ancho, pixelsAlto: altoTotal)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    FONDO_HOJA.setFill()
    NSRect(x: 0, y: 0, width: CGFloat(ancho), height: CGFloat(altoTotal)).fill()
    let fuenteTitulo = NSFont.systemFont(ofSize: 36, weight: .semibold)
    let fuenteSub = NSFont.systemFont(ofSize: 20, weight: .regular)
    let fuenteRotulo = NSFont.systemFont(ofSize: 24, weight: .semibold)
    let fuenteDetalle = NSFont.systemFont(ofSize: 20, weight: .regular)
    let gris = NSColor(white: 0.72, alpha: 1)
    var y = CGFloat(altoTotal) - 62
    escribir("Touch Bar v3: todas las vistas", fuenteTitulo, .white, x: margen, y: y)
    y -= 36
    escribir("items-v3.json · SHA-256 \(huella.prefix(8))… · letra de 15 pt y medidas reales de MTMR 0.27 (AppKit) · cada barra y cada panel mide 1085 pt (2170 px aquí)", fuenteSub, gris, x: margen, y: y)
    y -= 30
    escribir("Separación entre botones de un panel: 8 pt, SUPUESTO sin medir con la barra puesta · los nombres de los lugares de Claudes y los estados son ejemplos", fuenteSub, gris, x: margen, y: y)
    var yCursor = CGFloat(altoTotal) - altoTitulo
    for (f, m) in zip(filas, medidas) {
        let alto = altoFila(f)
        let yTira = yCursor - 36 - 60       // el rótulo va arriba (36 px), la tira de 60 px abajo
        escribir(f.rotulo, fuenteRotulo, .white, x: margen, y: yCursor - 30)
        let derecha = String(format: "usa %.0f de %.0f pt · hueco negro %.0f pt", Double(m.usado), Double(ANCHO_PT), Double(max(m.hueco, 0)))
        let atrDerecha = NSAttributedString(string: derecha, attributes: [.font: fuenteDetalle, .foregroundColor: m.hueco > 0.5 ? ROJO_CLARO : VERDE])
        atrDerecha.draw(at: NSPoint(x: margen + ANCHO_PT * PT - atrDerecha.size().width, y: yCursor - 28))
        if !f.detalle.isEmpty {
            let rotuloAncho = NSAttributedString(string: f.rotulo, attributes: [.font: fuenteRotulo]).size().width
            escribir("→  " + f.detalle, fuenteDetalle, gris, x: margen + rotuloAncho + 24, y: yCursor - 28)
        }
        m.tira.draw(in: NSRect(x: margen, y: yTira, width: ANCHO_PT * PT, height: ALTO_PT * PT))
        if m.hueco > 0.5 { rayar(desde: m.usado, xTira: margen, yTira: yTira) }
        if f.ruta == "principal" {
            // cota de las tres ranuras (del primer al último botón que cambia con la app)
            let pos = disponer(f.botones, escenario: f.escenario, panel: false)
            let ranuras = pos.filter { $0.0.clave == "principal#5" || $0.0.clave == "principal#7" }
            if let a = ranuras.first, let z = ranuras.last {
                let x0 = margen + (a.1 + 1) * PT, x1 = margen + (z.1 + z.2 - 1) * PT
                let amarillo = NSColor(srgbRed: 0.95, green: 0.72, blue: 0.25, alpha: 1)
                amarillo.setStroke()
                let l = NSBezierPath(); l.lineWidth = 3
                l.move(to: NSPoint(x: x0, y: yTira - 10)); l.line(to: NSPoint(x: x1, y: yTira - 10)); l.stroke()
                for xx in [x0, x1] {
                    let t = NSBezierPath(); t.lineWidth = 3
                    t.move(to: NSPoint(x: xx, y: yTira - 10)); t.line(to: NSPoint(x: xx, y: yTira - 2)); t.stroke()
                }
                escribir(String(format: "las 3 ranuras que cambian con la app al frente (%.0f a %.0f pt)", Double(a.1), Double(z.1 + z.2)), fuenteDetalle, amarillo, x: x0, y: yTira - 38)
            }
        }
        yCursor -= alto
    }
    let sinHuecos = medidas.allSatisfy { abs($0.hueco) <= 0.5 }
    let pie = sinHuecos ? "Sin huecos: las \(filas.count) barras usan 1085 de 1085 pt; ninguna tiene negro de más." : "HAY HUECOS: las rayas rojas marcan lo que quedaría sin botón."
    escribir(pie, NSFont.systemFont(ofSize: 24, weight: .semibold), sinHuecos ? VERDE : ROJO_CLARO, x: margen, y: 22)
    NSGraphicsContext.restoreGraphicsState()
    guardarPNG(rep, salida)
}

// MARK: ejecución

func sha256(_ ruta: String) -> String {
    guard let d = try? Data(contentsOf: URL(fileURLWithPath: ruta)) else { return "?" }
    return SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined()
}

func uso() -> Never {
    FileHandle.standardError.write("""
    uso: vista-v3 vistas <items-v3.json> <modelo-v3.json> <escenarios.json|-> <carpeta>
         vista-v3 anchos <items-v3.json> [<escenarios.json>]
         vista-v3 textos <texto>...\n
    """.data(using: .utf8)!)
    exit(2)
}

let args = CommandLine.arguments
guard args.count >= 3 else { uso() }
_ = NSApplication.shared
if args[1] == "textos" {
    for t in args.dropFirst(2) { print("\(Int(anchoTexto(t)))\t\(t)") }
    exit(0)
}
guard let crudo = cargarJSON(args[2]) as? [[String: Any]] else {
    FileHandle.standardError.write("no pude leer el JSON de botones\n".data(using: .utf8)!)
    exit(1)
}
let raiz = leer(crudo, ruta: "principal")

func recorrerBarras(_ botones: [Boton], ruta: String = "principal", _ f: (String, [Boton]) -> Void) {
    f(ruta, botones)
    for b in botones where b.esGrupo { recorrerBarras(b.hijos, ruta: subruta(ruta, b.titulo), f) }
}

switch args[1] {
case "vistas":
    guard args.count >= 6, let modelo = cargarJSON(args[3]) as? [String: Any] else { uso() }
    let base = cargarEscenario(args[4])
    let carpeta = args[5]
    try? FileManager.default.createDirectory(atPath: carpeta, withIntermediateDirectories: true)
    let filas = armarFilas(raiz: raiz, modelo: modelo, base: base)
    var medidas: [Medida] = []
    for f in filas {
        let tira = barra(f.botones, escenario: f.escenario, panel: f.panel, contexto: f.contexto)
        let usado = anchoTotal(f.botones, escenario: f.escenario, panel: f.panel)
        let a = analizar(tira)
        medidas.append(Medida(usado: usado, hueco: ANCHO_PT - usado, ultimoColor: a.ultimoColor, negroDerecha: a.negroDerecha, mayorNegro: a.mayorNegro, tira: tira))
        guardarPNG(tira, "\(carpeta)/\(f.archivo)")
    }
    dibujarHuecos(filas, medidas, salida: "\(carpeta)/vista-v3-huecos.png")
    dibujarHoja(filas, medidas, huella: sha256(args[2]), salida: "\(carpeta)/hoja-v3.png")
    print("barra\tbotones\tusa pt\thueco pt\tultimo color pt\tnegro a la derecha pt\tmayor negro entre botones pt")
    for (f, m) in zip(filas, medidas) {
        print(String(format: "%@\t%d\t%.0f\t%.0f\t%.1f\t%.1f\t%.1f", f.archivo, f.botones.count, Double(m.usado), Double(m.hueco), Double(m.ultimoColor), Double(m.negroDerecha), Double(m.mayorNegro)))
    }
    let tope = SEP_PANEL + 2 * MARGEN_BISEL   // el negro entre dos botones de un panel es la separación más los dos márgenes del bisel
    var malos = 0
    for (f, m) in zip(filas, medidas) {
        if abs(m.hueco) > 0.5 { print("HUECO: \(f.rotulo): usa \(m.usado) de \(ANCHO_PT) pt"); malos += 1 }
        if m.negroDerecha > MARGEN_BISEL + 0.01 { print("NEGRO A LA DERECHA: \(f.rotulo): \(m.negroDerecha) pt (el margen del bisel es \(MARGEN_BISEL))"); malos += 1 }
        if m.mayorNegro > tope + 0.01 { print("NEGRO ENTRE BOTONES: \(f.rotulo): \(m.mayorNegro) pt (lo normal llega a \(tope))"); malos += 1 }
    }
    var vistos = Set<String>()
    for c in CORTES where vistos.insert(c).inserted { print("TEXTO CORTADO: \(c)"); malos += 1 }
    for h in HOLGURAS where vistos.insert(h).inserted { print("AVISO: \(h)") }
    print(malos == 0 ? "sin huecos, sin negro de más y sin textos cortados en las \(filas.count) barras" : "\(malos) problema(s) arriba")
    exit(malos == 0 ? 0 : 1)
case "anchos":
    var salida: [String: Any] = [:]
    let escA = args.count >= 4 ? cargarEscenario(args[3]) : [:]
    recorrerBarras(raiz) { ruta, botones in
        var detalle: [[String: Any]] = []
        for (b, x, w) in disponer(botones, escenario: escA, panel: ruta != "principal") {
            detalle.append(["clave": b.clave, "titulo": b.titulo, "x": x, "ancho": w, "tipo": b.tipo, "contenido": contenidoDe(b, escenario: escA),
                            "conTexto": anchoTexto(escA[b.clave]?["titulo"] ?? b.titulo) >= 1])
        }
        salida[ruta] = ["total": anchoTotal(botones, escenario: escA, panel: ruta != "principal"), "botones": detalle]
    }
    if let d = try? JSONSerialization.data(withJSONObject: salida, options: [.prettyPrinted, .sortedKeys]) {
        print(String(data: d, encoding: .utf8)!)
    }
default:
    uso()
}
