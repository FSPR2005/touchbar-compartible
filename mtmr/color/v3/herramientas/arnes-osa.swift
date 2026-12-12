// Arnés que repite lo que hace MTMR 0.27 con un botón appleScriptTitledButton
// (AppleScriptTouchBarItem.swift:15-37 y 72-92): UN NSAppleScript, compilado UNA vez, ejecutado N veces.
// Uso: arnes-osa archivo.applescript N [tsv-de-salida]
// Imprime por tick: n | título | etiqueta de ícono | microsegundos de reloj | microsegundos de CPU.
import Foundation

func reloj() -> UInt64 { clock_gettime_nsec_np(CLOCK_UPTIME_RAW) }
func cpu() -> UInt64 {
    var ts = timespec()
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts)
    return UInt64(ts.tv_sec) * 1_000_000_000 + UInt64(ts.tv_nsec)
}

let args = CommandLine.arguments
guard args.count >= 3, let n = Int(args[2]) else {
    FileHandle.standardError.write("uso: arnes-osa archivo.applescript N [salida.tsv]\n".data(using: .utf8)!)
    exit(2)
}
guard let fuente = try? String(contentsOfFile: args[1], encoding: .utf8) else {
    FileHandle.standardError.write("no pude leer \(args[1])\n".data(using: .utf8)!)
    exit(2)
}
guard let script = NSAppleScript(source: fuente) else { print("NSAppleScript(source:) devolvió nil"); exit(1) }
var error: NSDictionary?
let t0 = reloj()
guard script.compileAndReturnError(&error) else { print("NO COMPILA: \(error?.description ?? "?")"); exit(1) }
let tCompila = reloj() - t0

var lineas: [String] = []
var totalReloj: UInt64 = 0
var totalCpu: UInt64 = 0
for i in 1...n {
    var e: NSDictionary?
    let a = reloj(), c = cpu()
    let salida = script.executeAndReturnError(&e)
    let dr = reloj() - a, dc = cpu() - c
    totalReloj += dr
    totalCpu += dc
    var titulo = "", etiqueta = ""
    if let e = e {
        titulo = "ERROR: \(e)"
    } else if salida.descriptorType == typeAEList {
        // igual que AppleScriptTouchBarItem.execute (líneas 79-90)
        if salida.numberOfItems >= 1 {
            let arr = Array(1...salida.numberOfItems).compactMap { salida.atIndex($0)!.stringValue ?? "" }
            titulo = arr[0]
            if arr.count > 1 { etiqueta = arr[1] }
        } else {
            titulo = "<<lista vacía: MTMR 0.27 se caería aquí>>"
        }
    } else {
        titulo = salida.stringValue ?? ""
    }
    lineas.append("\(i)\t\(titulo)\t\(etiqueta)\t\(dr / 1000)\t\(dc / 1000)")
}
let texto = lineas.joined(separator: "\n") + "\n"
if args.count >= 4 {
    try? texto.write(toFile: args[3], atomically: true, encoding: .utf8)
} else {
    print(texto, terminator: "")
}
var uso = rusage()
getrusage(RUSAGE_CHILDREN, &uso)
let hijosUs = Double(uso.ru_utime.tv_sec) * 1e6 + Double(uso.ru_utime.tv_usec) + Double(uso.ru_stime.tv_sec) * 1e6 + Double(uso.ru_stime.tv_usec)
let medReloj = Double(totalReloj) / Double(n) / 1000.0
let medCpu = Double(totalCpu) / Double(n) / 1000.0
FileHandle.standardError.write(String(format: "compilación %.0f us; %d ejecuciones: reloj medio %.1f us, CPU propia media %.1f us, CPU de procesos hijos total %.0f us (%.1f us por ejecución)\n",
                                      Double(tCompila) / 1000.0, n, medReloj, medCpu, hijosUs, hijosUs / Double(n)).data(using: .utf8)!)
