// Vista previa de la Touch Bar de MTMR 0.27 con AppKit.
// Lee un items.json tal como lo leería MTMR y dibuja la barra principal y cada panel en PNG de 2170x60 px
// (1085x30 pt a 2 px por pt, la Touch Bar de 13").
//
//   vista barras  <items.json> <escenarios.json|-> <carpeta> <prefijo>      PNG de la barra principal y de cada panel
//   vista gif     <items.json> <cuadros.json> <salida.gif> [pt por cuadro]  GIF animado de la barra principal
//   vista anchos  <items.json> [escenarios.json]                            anchos medidos (JSON) de cada barra
//   vista chips   <items.json> <cuadros.json> <salida.png> <clave> [escala]   un botón en varios instantes
//   vista hoja    <hoja.json> <iconos> <salida.png> [escala]                  hoja de cuadros de animación
//   vista textos  <texto>...                                                ancho de cada texto a 15 pt
//
// Un escenario dice qué título e ícono tiene un botón que cambia solo (appleScriptTitledButton):
//   { "principal#1": {"titulo": "✻3 💤1", "icono": "trabajando-1"}, ... }  (clave = barra#lugar dentro de la barra)
// Las medidas salen de un NSButton real (fuente de 15 pt, bisel redondeado), igual que en DISENO.md.
//
// Versión de la v2 (cambios respecto a la de la v1, todos con su fuente):
//   - el bisel visible mide width − 2 pt (1 pt de margen por lado) [FOTO real de la barra instalada, 2026-10-24];
//   - los tres '▸' de la v1 que no llevan width miden lo que se midió en la foto real: 110, 110 y 128 pt [FOTO];
//   - la separación entre botones de un panel (los que se alinean a la izquierda) es un parámetro: VISTA_SEP_PANEL (8 por omisión). En la barra
//     principal es 8 pt (BasicView.swift:29) y 1 pt entre los del centro (ScrollViewItem.swift:9), medido en la foto; en un panel la pone el
//     sistema (Widgets/GroupBarItem.swift:51-59) y NO está medida [SUPUESTO 8 pt];
//   - `huecos` dibuja todas las barras en una hoja y dice cuánto ancho usa cada una y cuánto queda negro.
import AppKit
import ImageIO
import UniformTypeIdentifiers

let PT: CGFloat = 2            // píxeles por punto
let ALTO_PT: CGFloat = 30
let ANCHO_PT: CGFloat = 1085
let SEPARACION: CGFloat = 8    // BasicView.swift:29
let SEP_PANEL: CGFloat = {
    if let v = ProcessInfo.processInfo.environment["VISTA_SEP_PANEL"], let d = Double(v) { return CGFloat(d) }
    return 8
}()
let MARGEN_BISEL: CGFloat = 1   // el bisel visible es width − 2 pt [FOTO]
let FLECHAS_REALES: [String: CGFloat] = ["🟧 Claudes ▸": 110, "🟦 Control ▸": 110, "🟪 Capturas ▸": 128]   // [FOTO] de la v1
let RADIO: CGFloat = 6
let FUENTE = NSFont.systemFont(ofSize: 15, weight: .regular)   // CustomButtonTouchBarItem.swift:336
let GRIS_DEFECTO = NSColor(srgbRed: 0.235, green: 0.235, blue: 0.243, alpha: 1)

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
// Se usa el segundo salvo que VISTA_RELLENO diga otra cosa: es la medida prudente para el presupuesto de ancho.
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

func anchoDe(_ b: Boton, escenario: [String: [String: String]]) -> CGFloat {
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

// Ancho del contenido de un botón (texto + ícono de 24 pt + 4 pt entre los dos), para comprobar que el width le deja holgura.
// En la foto real un texto de 113 pt cupo en un bisel de 130 pt (holgura 17) y los '▸' naturales traen 19; con menos se arriesga a que se corte.
func contenidoDe(_ b: Boton, escenario: [String: [String: String]]) -> CGFloat {
    var titulo = b.titulo
    var hayImagen = b.imagen != nil
    if b.dinamico, let e = escenario[b.clave] {
        if let t = e["titulo"] { titulo = t }
        if e["icono"] != nil { hayImagen = true }
    }
    let texto = anchoTexto(titulo)
    return texto + (hayImagen ? 24 + (texto < 1 ? 0 : 4) : 0)
}

func ordenar(_ lista: [Boton]) -> [Boton] {
    let l = lista.filter { $0.alineacion == "left" }
    let c = lista.filter { $0.alineacion == "center" }
    let r = lista.filter { $0.alineacion == "right" }
    return l + c + r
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

func dibujar(_ b: Boton, x: CGFloat, ancho w: CGFloat, escenario: [String: [String: String]]) {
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

func disponer(_ botones: [Boton], escenario: [String: [String: String]], panel: Bool = false) -> [(Boton, CGFloat, CGFloat)] {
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

func anchoTotal(_ botones: [Boton], escenario: [String: [String: String]], panel: Bool = false) -> CGFloat {
    let d = disponer(botones, escenario: escenario, panel: panel)
    guard let u = d.last else { return 0 }
    return u.1 + u.2
}

func lienzo() -> (NSBitmapImageRep, NSGraphicsContext) {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(ANCHO_PT * PT), pixelsHigh: Int(ALTO_PT * PT),
                               bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
                               colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    return (rep, ctx)
}

func barra(_ botones: [Boton], escenario: [String: [String: String]], panel: Bool = false) -> NSBitmapImageRep {
    let (rep, ctx) = lienzo()
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    ctx.cgContext.scaleBy(x: PT, y: PT)
    NSColor.black.setFill()
    NSRect(x: 0, y: 0, width: ANCHO_PT, height: ALTO_PT).fill()
    for (b, x, w) in disponer(botones, escenario: escenario, panel: panel) {
        dibujar(b, x: x, ancho: w, escenario: escenario)
    }
    NSGraphicsContext.restoreGraphicsState()
    return rep
}

func guardarPNG(_ rep: NSBitmapImageRep, _ ruta: String) {
    if let data = rep.representation(using: .png, properties: [:]) {
        try? data.write(to: URL(fileURLWithPath: ruta))
    }
}

func cargarJSON(_ ruta: String) -> Any? {
    guard ruta != "-", let d = try? Data(contentsOf: URL(fileURLWithPath: ruta)) else { return nil }
    return try? JSONSerialization.jsonObject(with: d)
}

func cargarEscenario(_ ruta: String) -> [String: [String: String]] {
    (cargarJSON(ruta) as? [String: [String: String]]) ?? [:]
}

func recorrerBarras(_ raiz: [Boton], ruta: String = "principal", _ f: (String, [Boton]) -> Void) {
    f(ruta, raiz)
    for b in raiz where b.esGrupo {
        recorrerBarras(b.hijos, ruta: subruta(ruta, b.titulo), f)
    }
}


// MARK: hoja de cuadros (vista-animacion.png)

func dibujarHoja(_ ruta: String, iconos: String, salida: String, escala: CGFloat) {
    guard let j = cargarJSON(ruta) as? [String: Any], let filas = j["filas"] as? [[String: Any]] else { exit(1) }
    let titulo = j["titulo"] as? String ?? ""
    let lado = 48 * escala
    let relleno: CGFloat = 14
    let celda = lado + 2 * relleno
    let hueco: CGFloat = 10
    let anchoEtiqueta: CGFloat = 430
    let maxCuadros = filas.map { ($0["cuadros"] as? [[String: Any]])?.count ?? 0 }.max() ?? 1
    let altoFila = celda + 46
    let ancho = anchoEtiqueta + CGFloat(maxCuadros) * (celda + hueco) + 20
    let alto = 70 + CGFloat(filas.count) * (altoFila + 14) + 10
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(ancho), pixelsHigh: Int(alto), bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    NSColor.black.setFill()
    NSRect(x: 0, y: 0, width: ancho, height: alto).fill()
    let fuenteTitulo = NSFont.systemFont(ofSize: 30, weight: .semibold)
    let fuenteEtiqueta = NSFont.systemFont(ofSize: 24, weight: .semibold)
    let fuentePie = NSFont.systemFont(ofSize: 17, weight: .regular)
    func escribe(_ t: String, _ f: NSFont, _ c: NSColor, _ x: CGFloat, _ y: CGFloat, ancho: CGFloat) {
        let p = NSMutableParagraphStyle(); p.lineBreakMode = .byTruncatingTail
        NSAttributedString(string: t, attributes: [.font: f, .foregroundColor: c, .paragraphStyle: p]).draw(with: NSRect(x: x, y: y, width: ancho, height: f.pointSize * 1.5),
                                                                                                            options: [.usesLineFragmentOrigin, .truncatesLastVisibleLine])
    }
    escribe(titulo, fuenteTitulo, .white, 20, alto - 56, ancho: ancho - 40)
    for (i, fila) in filas.enumerated() {
        let y = alto - 70 - CGFloat(i + 1) * (altoFila + 14) + 14
        escribe(fila["titulo"] as? String ?? "", fuenteEtiqueta, .white, 20, y + celda / 2 + 14, ancho: anchoEtiqueta - 30)
        escribe(fila["nota"] as? String ?? "", fuentePie, NSColor(white: 0.65, alpha: 1), 20, y + celda / 2 - 18, ancho: anchoEtiqueta - 30)
        let fondo = hexColor(fila["fondo"] as? String ?? "#2B2D33") ?? .darkGray
        for (k, c) in ((fila["cuadros"] as? [[String: Any]]) ?? []).enumerated() {
            let x = anchoEtiqueta + CGFloat(k) * (celda + hueco)
            let rect = NSRect(x: x, y: y + 42, width: celda, height: celda)
            fondo.setFill()
            NSBezierPath(roundedRect: rect, xRadius: 18, yRadius: 18).fill()
            if let nombre = c["icono"] as? String, let data = try? Data(contentsOf: URL(fileURLWithPath: "\(iconos)/\(nombre).png")), let im = NSImage(data: data) {
                ctx.saveGraphicsState()
                ctx.imageInterpolation = .none
                im.draw(in: NSRect(x: x + relleno, y: y + 42 + relleno, width: lado, height: lado))
                ctx.restoreGraphicsState()
            }
            if let pie = c["pie"] as? String {
                escribe(pie, fuentePie, NSColor(white: 0.8, alpha: 1), x, y + 8, ancho: celda)
            }
        }
    }
    NSGraphicsContext.restoreGraphicsState()
    guardarPNG(rep, salida)
    print("hoja de \(filas.count) filas en \(salida)")
}

// MARK: ejecución

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("uso: vista barras|gif|anchos ...\n".data(using: .utf8)!)
    exit(2)
}
_ = NSApplication.shared
if args[1] == "hoja" {
    guard args.count >= 5 else { exit(2) }
    _ = NSApplication.shared
    dibujarHoja(args[2], iconos: args[3], salida: args[4], escala: args.count >= 6 ? CGFloat(Double(args[5]) ?? 4) : 4)
    exit(0)
}
if args[1] == "textos" {
    for t in args.dropFirst(2) { print("\(Int(anchoTexto(t)))\t\(t)") }
    exit(0)
}
guard let crudo = cargarJSON(args[2]) as? [[String: Any]] else {
    FileHandle.standardError.write("no pude leer el JSON de botones\n".data(using: .utf8)!)
    exit(1)
}
let raiz = leer(crudo, ruta: "principal")
switch args[1] {
case "barras":
    guard args.count >= 6 else { exit(2) }
    let esc = cargarEscenario(args[3])
    let carpeta = args[4], prefijo = args[5]
    try? FileManager.default.createDirectory(atPath: carpeta, withIntermediateDirectories: true)
    recorrerBarras(raiz) { ruta, botones in
        let nombre = ruta == "principal" ? "principal" : ruta.replacingOccurrences(of: "/", with: "-")
        let archivo = "\(carpeta)/\(prefijo)-\(nombre).png"
        guardarPNG(barra(botones, escenario: esc, panel: ruta != "principal"), archivo)
        let w = anchoTotal(botones, escenario: esc, panel: ruta != "principal")
        print(String(format: "%@ %.0f pt de %.0f", archivo, w, ANCHO_PT))
    }
case "huecos":
    // vista huecos <items.json> <escenarios.json|-> <salida.png>: todas las barras en una hoja; lo que queda sin botón sale rayado en rojo.
    // Imprime una línea por barra: ruta, botones, ancho usado (fin del último marco), hueco hasta 1085 pt.
    guard args.count >= 5 else { exit(2) }
    let esc = cargarEscenario(args[3])
    var filas: [(String, [Boton], CGFloat)] = []
    recorrerBarras(raiz) { ruta, botones in
        filas.append((ruta, botones, anchoTotal(botones, escenario: esc, panel: ruta != "principal")))
    }
    let altoFila: CGFloat = 60 + 26
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(ANCHO_PT * PT) + 40, pixelsHigh: Int(CGFloat(filas.count) * altoFila * PT / PT * 2) + 20,
                               bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    NSColor(srgbRed: 0.09, green: 0.1, blue: 0.13, alpha: 1).setFill()
    NSRect(x: 0, y: 0, width: CGFloat(rep.pixelsWide), height: CGFloat(rep.pixelsHigh)).fill()
    let fuenteNota = NSFont.systemFont(ofSize: 20, weight: .semibold)
    for (i, fila) in filas.enumerated() {
        let (ruta, botones, usado) = fila
        let hueco = ANCHO_PT - usado
        let yTop = CGFloat(rep.pixelsHigh) - 10 - CGFloat(i) * altoFila * 2
        let tira = barra(botones, escenario: esc, panel: ruta != "principal")
        let yTira = yTop - 60 * 2 - 38
        NSGraphicsContext.saveGraphicsState()
        tira.draw(in: NSRect(x: 20, y: yTira, width: ANCHO_PT * PT, height: ALTO_PT * PT))
        if hueco > 0.5 {   // lo que queda sin botón: rayas rojas sobre el negro
            let rojo = NSColor(srgbRed: 0.9, green: 0.15, blue: 0.15, alpha: 0.85)
            rojo.setStroke()
            let x0 = 20 + usado * PT, x1 = 20 + ANCHO_PT * PT
            NSBezierPath(rect: NSRect(x: x0, y: yTira, width: x1 - x0, height: ALTO_PT * PT)).addClip()
            var x = x0 - ALTO_PT * PT
            while x < x1 {
                let l = NSBezierPath(); l.lineWidth = 3
                l.move(to: NSPoint(x: x, y: yTira)); l.line(to: NSPoint(x: x + ALTO_PT * PT, y: yTira + ALTO_PT * PT)); l.stroke()
                x += 18
            }
        }
        NSGraphicsContext.restoreGraphicsState()
        // bordes de la barra: 0 y 1085 pt
        NSColor.white.withAlphaComponent(0.55).setStroke()
        for xb in [20.0, 20.0 + ANCHO_PT * PT] {
            let l = NSBezierPath(); l.lineWidth = 2
            l.move(to: NSPoint(x: xb, y: yTira - 4)); l.line(to: NSPoint(x: xb, y: yTira + ALTO_PT * PT + 4)); l.stroke()
        }
        let texto = String(format: "%@ — %d botones — usa %.0f de %.0f pt — hueco negro %.0f pt", ruta, botones.count, Double(usado), Double(ANCHO_PT), Double(max(hueco, 0)))
        let color: NSColor = hueco > 0.5 ? NSColor(srgbRed: 1, green: 0.55, blue: 0.55, alpha: 1) : NSColor(srgbRed: 0.6, green: 1, blue: 0.7, alpha: 1)
        NSAttributedString(string: texto + (hueco < -0.5 ? "  ¡SE PASA!" : ""), attributes: [.font: fuenteNota, .foregroundColor: color]).draw(at: NSPoint(x: 20, y: yTira + 60 + 16))
        print(String(format: "%@\t%d\t%.0f\t%.0f", ruta, botones.count, Double(usado), Double(hueco)))
    }
    NSGraphicsContext.restoreGraphicsState()
    guardarPNG(rep, args[4])
case "chips":
    // vista chips <items.json> <cuadros.json> <salida.png> <clave> [escala]: un botón en varios instantes, uno al lado del otro
    guard args.count >= 6, let cuadros = cargarJSON(args[3]) as? [[String: [String: String]]] else { exit(2) }
    let clave = args[5]
    let k: CGFloat = args.count >= 7 ? CGFloat(Double(args[6]) ?? 3) : 3
    var objetivo: Boton?
    recorrerBarras(raiz) { _, botones in for b in botones where b.clave == clave { objetivo = b } }
    guard let b = objetivo else { print("no hay botón \(clave)"); exit(1) }
    let w = anchoDe(b, escenario: cuadros.first ?? [:])
    let hueco: CGFloat = 6
    let anchoPx = Int((w * k + hueco) * CGFloat(cuadros.count) + hueco)
    let altoPx = Int(ALTO_PT * k + 2 * hueco)
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: anchoPx, pixelsHigh: altoPx, bitsPerSample: 8, samplesPerPixel: 4,
                               hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = ctx
    NSColor.black.setFill()
    NSRect(x: 0, y: 0, width: anchoPx, height: altoPx).fill()
    for (i, esc) in cuadros.enumerated() {
        ctx.saveGraphicsState()
        ctx.cgContext.translateBy(x: hueco + CGFloat(i) * (w * k + hueco), y: hueco)
        ctx.cgContext.scaleBy(x: k, y: k)
        dibujar(b, x: 0, ancho: w, escenario: esc)
        ctx.restoreGraphicsState()
    }
    NSGraphicsContext.restoreGraphicsState()
    guardarPNG(rep, args[4])
    print("\(cuadros.count) cuadros de \(clave) en \(args[4])")
case "textos":
    for t in args.dropFirst(2) { print("\(Int(anchoTexto(t)))\t\(t)") }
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
case "gif":
    guard args.count >= 5, let cuadros = cargarJSON(args[3]) as? [[String: [String: String]]] else { exit(2) }
    let demora = args.count >= 6 ? (Double(args[5]) ?? 0.5) : 0.5
    let url = URL(fileURLWithPath: args[4]) as CFURL
    guard let dest = CGImageDestinationCreateWithURL(url, UTType.gif.identifier as CFString, cuadros.count, nil) else { exit(1) }
    CGImageDestinationSetProperties(dest, [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFLoopCount: 0]] as CFDictionary)
    for esc in cuadros {
        let rep = barra(raiz, escenario: esc)
        if let cg = rep.cgImage {
            CGImageDestinationAddImage(dest, cg, [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFDelayTime: demora]] as CFDictionary)
        }
    }
    CGImageDestinationFinalize(dest)
    print("GIF de \(cuadros.count) cuadros")
default:
    exit(2)
}
