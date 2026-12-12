#!/usr/bin/python3
"""Prueba EN PROCESO, como lo hace MTMR (un NSAppleScript compilado una vez y ejecutado muchas veces), los guiones nuevos de la v3: las tres ranuras y la
P-1 del muñequito y del guardián. Nunca toca la barra ni /tmp/touchbar-<uid> ni manda eventos a ninguna app.

Uso: /usr/bin/python3 -B -I probar_guiones_v3.py [--carpeta <v3>] [--sin-tiempos]
Lo que cambia en una COPIA de cada guion (el resto corre tal cual, y el arnés es arnes-osa.swift de la v2):
  - 'POSIX path of (path to frontmost application)' pasa a leer una secuencia simulada: un valor por ejecución (Terminal, Chrome, otra app, un fallo,
    la ventana de inicio de sesión...);
  - la carpeta del archivo de modo y el comando que lanza procesos (acciones.sh frente, claude-barra.py, ram.py, registrar.py claudes) pasan a
    escribir una línea con el número de ejecución en un archivo de prueba, para saber cuándo y cuántas veces se habrían lanzado.
Comprueba: el texto y el ícono de cada ranura en cada modo (los de modelo-v3.json), que ninguna devuelve texto vacío, cuándo escribe el archivo de modo y qué
dice, cuándo lanza `frente`, que sin carpeta no falla, y que con la pantalla bloqueada ni el muñequito ni el guardián lanzan Python.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import armar_v3 as A      # noqa: E402

TERMINAL = "/System/Applications/Utilities/Terminal.app/"
CHROME = "/Applications/Google Chrome.app/"
FINDER = "/System/Library/CoreServices/Finder.app/"
BLOQUEO = "/System/Library/CoreServices/loginwindow.app/"
ERR = "ERR"
ZW = "​"
resultados = []


def chequea(nombre, condicion, detalle=""):
    resultados.append((condicion, nombre, detalle))


def compilar_arnes(tmp):
    destino = os.path.join(tmp, "arnes-osa")
    r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/swiftc", "-O", os.path.join(AQUI, "arnes-osa.swift"), "-o", destino], capture_output=True, text=True)
    if r.returncode != 0:
        print("no pude compilar arnes-osa.swift:", r.stderr[:300])
        sys.exit(2)
    return destino


def reemplaza(texto, viejo, nuevo, veces=1):
    assert texto.count(viejo) == veces, "se esperaba %d vez/veces '%s' y hay %d" % (veces, viejo[:60], texto.count(viejo))
    return texto.replace(viejo, nuevo)


def con_secuencia(texto, rutas):
    """Pone una secuencia simulada de apps al frente: un valor por ejecución (la ejecución es el 'tick', que cuenta una propiedad nueva)."""
    if "POSIX path of (path to frontmost application)" in texto:   # sin P-1 el guion no pregunta la app: solo se cuenta la ejecución
        texto = reemplaza(texto, "POSIX path of (path to frontmost application)", "(my frenteSimulado())")
    lineas = texto.split("\n")
    i = next(k for k, l in enumerate(lineas) if l.strip() and not l.strip().startswith(("--", "property")) and not l.strip().startswith("on "))
    lineas.insert(i, "set tick to tick + 1")
    texto = "property tick : 0\n" + "\n".join(lineas)
    lista = ", ".join('"%s"' % r for r in rutas)
    return texto.rstrip("\n") + '''

on frenteSimulado()
	set secuencia to {%s}
	set r to item tick of secuencia
	if r is "ERR" then error "app al frente no disponible"
	return r
end frenteSimulado
''' % lista


def corre(arnes, tmp, texto, n):
    for m in re.finditer(r"do shell script", texto):   # seguro: el arnés solo corre guiones cuyos 'do shell script' son un 'echo' a un archivo de prueba
        resto = texto[m.end():m.end() + 14]
        if not (resto.startswith((' ("echo ', ' "echo ', ' ("true")'))):
            sys.exit("el arnés se negó a correr un guion con un 'do shell script' de verdad: " + texto[m.start():m.start() + 60].split("\n")[0])
    fuente = os.path.join(tmp, "g.applescript")
    with open(fuente, "w", encoding="utf-8") as f:
        f.write(texto)
    r = subprocess.run([arnes, fuente, str(n)], capture_output=True, text=True)
    if r.returncode != 0:
        print("el arnés falló:", r.stdout[:300], r.stderr[:300])
        sys.exit(2)
    filas = []
    for linea in r.stdout.strip("\n").split("\n"):
        c = linea.split("\t")
        filas.append((int(c[0]), c[1], c[2]))
    return filas, r.stderr.strip()


def leer_log(ruta):
    try:
        with open(ruta) as f:
            return [int(x) for x in f.read().split()]
    except OSError:
        return []


def borra(*rutas):
    for r in rutas:
        try:
            os.remove(r)
        except OSError:
            pass


def probar_ranura_texto(arnes, tmp, n, guion, modelo_e):
    secuencia = [TERMINAL, TERMINAL, CHROME, CHROME, FINDER, FINDER, ERR, TERMINAL]
    por_modo = modelo_e["por_modo"]
    esperado = [por_modo[m]["texto"] for m in ("terminal", "terminal", "chrome", "chrome", "otra", "otra", "otra", "terminal")]
    filas, _ = corre(arnes, tmp, con_secuencia(guion, secuencia), len(secuencia))
    titulos = [f[1] for f in filas]
    chequea("ranura %d: textos por app al frente (Terminal, Terminal, Chrome, Chrome, otra, otra, fallo, Terminal)" % n, titulos == esperado, "dio %s, esperaba %s" % (titulos, esperado))
    chequea("ranura %d: ninguna ejecución devolvió texto vacío ni error" % n, all(t and not t.startswith("ERROR") for t in titulos), str(titulos))
    chequea("ranura %d: nunca devuelve ícono (solo texto)" % n, all(f[2] == "" for f in filas))
    # sin sustituir nada: con la app que esté al frente de verdad, 200 ejecuciones
    filas, resumen = corre(arnes, tmp, guion, 200)
    chequea("ranura %d: sin sustituciones (app real al frente), 200 ejecuciones sin error y sin texto vacío" % n, all(f[1] and not f[1].startswith("ERROR") for f in filas), resumen)
    return resumen


def cpu_de(resumen):
    return float(re.search(r"CPU propia media ([0-9.]+) us", resumen).group(1))


def medir_tiempos(arnes, tmp, guion):
    """CPU por ejecución, como el diseño (DISENO-V3.md §2: 0.72 ms por ranura, 3 corridas de 3000): con la app que esté al frente de verdad. A la ranura 3 solo se le
    cambian la ruta del archivo de modo y el comando de `frente` (por un archivo de prueba); en régimen, sin cambiar de app, no escribe ni lanza nada."""
    lineas = []
    for n in (1, 2):
        cpu = [cpu_de(corre(arnes, tmp, guion("principal-ranura-%d" % n), 3000)[1]) for _ in range(3)]
        lineas.append("ranura %d, 3 corridas de 3000 ejecuciones: CPU por ejecución %s us (media %.0f)" % (n, ", ".join("%.0f" % c for c in cpu), sum(cpu) / 3))
    texto = reemplaza(guion("principal-ranura-3"), 'POSIX file "%s"' % A.MODO, 'POSIX file "%s"' % os.path.join(tmp, "modo-t"))
    texto = reemplaza(texto, 'do shell script "/bin/sh %s frente >/dev/null 2>&1 &"' % A.ACC, 'do shell script "echo x >> \'%s\'"' % os.path.join(tmp, "frente-t.log"))
    cpu = [cpu_de(corre(arnes, tmp, texto, 3000)[1]) for _ in range(3)]
    lineas.append("ranura 3 en régimen, 3 corridas de 3000 ejecuciones: CPU por ejecución %s us (media %.0f)" % (", ".join("%.0f" % c for c in cpu), sum(cpu) / 3))
    return lineas


def lanzamientos_esperados(secuencia, seguidas_necesarias):
    """Modelo de referencia de la ranura 3: `frente` sale la ejecución en que la misma app suma las ejecuciones seguidas que se piden y no es la última registrada."""
    salida, anterior, cuenta, registrada = [], None, 0, None
    for i, ruta in enumerate(secuencia, 1):
        ruta = "" if ruta == ERR else ruta
        cuenta, anterior = (cuenta + 1, anterior) if ruta == anterior else (1, ruta)
        if cuenta == seguidas_necesarias and ruta != registrada:
            salida.append(i)
            registrada = ruta
    return salida


def probar_ranura3(arnes, tmp, guion, p, modelo_e):
    modo, log, escrituras = os.path.join(tmp, "modo"), os.path.join(tmp, "frente.log"), os.path.join(tmp, "escrituras.log")
    asegura = A.MODO
    texto = reemplaza(guion, 'POSIX file "%s"' % asegura, 'POSIX file "%s"' % modo)
    texto = reemplaza(texto, 'do shell script "/bin/sh %s frente >/dev/null 2>&1 &"' % A.ACC, 'do shell script "echo " & tick & " >> \'%s\'"' % log)
    texto = reemplaza(texto, "set escrito to modo", "set escrito to modo\n\t\tdo shell script \"echo \" & tick & \" >> '%s'\"" % escrituras)
    secuencia = [TERMINAL] * 4 + [CHROME] * 4 + [FINDER] * 4 + [ERR] + [TERMINAL] * 7
    pm = modelo_e["por_modo"]
    icono = {"terminal": pm["terminal"]["icono"], "chrome": pm["chrome"]["icono"], "otra": pm["otra"]["icono"]}
    borra(modo, log, escrituras)
    filas, resumen = corre(arnes, tmp, con_secuencia(texto, secuencia), len(secuencia))
    etiquetas = {f[0]: f[2] for f in filas if f[2]}
    esperadas = {1: icono["terminal"], 5: icono["chrome"], 14: icono["terminal"]}
    chequea("ranura 3: el texto siempre es U+200B (un botón de AppleScript no puede devolver vacío)", all(f[1] == ZW for f in filas), str([f[1] for f in filas][:5]))
    chequea("ranura 3: el ícono solo se devuelve cuando cambia (ejecuciones 1, 5 y 14)", etiquetas == esperadas, "dio %s, esperaba %s" % (etiquetas, esperadas))
    esperado_frente = lanzamientos_esperados(secuencia, p["seguidas_registro"])
    chequea("ranura 3: `frente` se lanza una vez por cada app que lleva %d ejecuciones seguidas (ejecuciones %s)" % (p["seguidas_registro"], ", ".join(map(str, esperado_frente))),
            leer_log(log) == esperado_frente, "dio %s" % leer_log(log))
    chequea("ranura 3: el archivo de modo se escribe solo cuando cambia el modo (ejecuciones 1, 5, 9 y 14)", leer_log(escrituras) == [1, 5, 9, 14], "dio %s" % leer_log(escrituras))
    finales = []
    for k, esperado in ((4, "terminal"), (8, "chrome"), (12, "otra"), (13, "otra"), (20, "terminal")):
        corre(arnes, tmp, con_secuencia(texto, secuencia[:k]), k)
        with open(modo, encoding="utf-8") as f:
            finales.append((k, f.read()))
        borra(log, escrituras)
    chequea("ranura 3: el archivo de modo dice terminal, chrome u otra según la última app (ejecuciones 4, 8, 12, 13 y 20)", [c for _, c in finales] == ["terminal", "chrome", "otra", "otra", "terminal"], str(finales))
    # sin la carpeta del archivo de modo
    sin_carpeta = reemplaza(texto, 'POSIX file "%s"' % modo, 'POSIX file "%s"' % os.path.join(tmp, "no-existe", "modo"))
    borra(log, escrituras)
    filas, _ = corre(arnes, tmp, con_secuencia(sin_carpeta, secuencia), len(secuencia))
    chequea("ranura 3: sin la carpeta del archivo de modo no falla, sigue devolviendo ícono y texto, y no escribe nada",
            all(f[1] == ZW and not f[1].startswith("ERROR") for f in filas) and {f[0]: f[2] for f in filas if f[2]} == esperadas and leer_log(escrituras) == [],
            "escrituras %s" % leer_log(escrituras))
    return resumen


def probar_p1(arnes, tmp, nombre, guion, ejecuciones, con_p1, extra=None):
    py = os.path.join(tmp, "py.log")
    borra(py)
    texto = guion
    orden = 'do shell script orden as «class utf8»'
    texto = reemplaza(texto, orden, 'do shell script ("echo " & tick & " >> \'%s\'") as «class utf8»' % py)
    if "do shell script ordenClaudes" in texto:   # el muñequito con registrar.py claudes encendido: tampoco se llama de verdad
        texto = reemplaza(texto, "do shell script ordenClaudes", 'do shell script ("echo " & tick & " >> \'%s\'")' % os.path.join(tmp, "claudes-p1.log"))
    n = 6 * ejecuciones + 40
    secuencia = [TERMINAL] * ejecuciones + [BLOQUEO] * (2 * ejecuciones) + [TERMINAL] * (n - 3 * ejecuciones)
    filas, _ = corre(arnes, tmp, con_secuencia(texto, secuencia), n)
    lanzamientos = leer_log(py)
    esperado = [1] + [k for k in range(ejecuciones + 1, n + 1, ejecuciones) if not (ejecuciones < k <= 3 * ejecuciones)]
    if not con_p1:
        esperado = [1] + list(range(ejecuciones + 1, n + 1, ejecuciones))
    chequea("%s (%s): Python se lanza cada %d ejecuciones%s" % (nombre, "con P-1" if con_p1 else "sin P-1", ejecuciones,
                                                                  " y no mientras al frente está la ventana de inicio de sesión" if con_p1 else ""),
            lanzamientos == esperado, "dio %s, esperaba %s" % (lanzamientos, esperado))
    chequea("%s (%s): ninguna ejecución devolvió error" % (nombre, "con P-1" if con_p1 else "sin P-1"), all(not f[1].startswith("ERROR") for f in filas))


def main(argv):
    carpeta, con_tiempos = A.DIR_V3, True
    while argv:
        k = argv.pop(0)
        if k == "--carpeta":
            carpeta = argv.pop(0)
        elif k == "--sin-tiempos":   # sin las 3 corridas de 3000 ejecuciones que miden la CPU (las pruebas de variantes no las necesitan)
            con_tiempos = False
        else:
            sys.exit("uso: probar_guiones_v3.py [--carpeta <v3>] [--sin-tiempos]")
    modelo = json.load(open(os.path.join(carpeta, "modelo-v3.json"), encoding="utf-8"))
    p = modelo["parametros"]
    entradas = {e["clave"]: e for b in modelo["barras"] for e in b["botones"]}
    guion = lambda nombre: open(os.path.join(carpeta, "guiones", nombre + ".applescript"), encoding="utf-8").read()   # noqa: E731
    with tempfile.TemporaryDirectory(prefix="guiones-v3-") as tmp:
        arnes = compilar_arnes(tmp)
        for n in (1, 2):
            probar_ranura_texto(arnes, tmp, n, guion("principal-ranura-%d" % n), entradas["principal/ranura%d" % n])
        probar_ranura3(arnes, tmp, guion("principal-ranura-3"), p, entradas["principal/ranura3"])
        probar_p1(arnes, tmp, "muñequito", guion("principal-muequito"), p["muequito_ejecuciones"], p["p1"])
        probar_p1(arnes, tmp, "guardián", guion("principal-guardian"), p["guardian_ejecuciones"], p["p1"])
        # las variantes que no están puestas en la carpeta: P-1 apagado y registrar.py claudes encendido
        for sin in (False, True):
            v = dict(A.PARAMETROS)
            v["p1"] = not sin
            d = A.derivar(v)
            probar_p1(arnes, tmp, "muñequito", A.guion_muequito(d), d["muequito_ejecuciones"], not sin)
            probar_p1(arnes, tmp, "guardián", A.guion_guardian(d), d["guardian_ejecuciones"], not sin)
        v = A.derivar(dict(A.PARAMETROS, registrar_claudes=True))
        texto = A.guion_muequito(v)
        cl = os.path.join(tmp, "claudes.log")
        borra(cl)
        texto = reemplaza(texto, "do shell script ordenClaudes", 'do shell script ("echo " & tick & " >> \'%s\'")' % cl)
        texto = reemplaza(texto, 'do shell script orden as «class utf8»', 'do shell script ("true") as «class utf8»')
        filas, _ = corre(arnes, tmp, con_secuencia(texto, [TERMINAL] * 1300), 1300)
        chequea("muñequito con registrar.py claudes encendido: lo lanza en la ejecución 1 y cada 1200 ejecuciones (10 min a 0.5 s)", leer_log(cl) == [1, 1201], "dio %s" % leer_log(cl))
        tiempos = medir_tiempos(arnes, tmp, guion) if con_tiempos else []
    malos = 0
    for ok, nombre, detalle in resultados:
        print("%-5s %s" % ("OK" if ok else "ERROR", nombre))
        if not ok:
            print("        %s" % detalle)
            malos += 1
    print()
    for t in tiempos:
        print("tiempo  %s" % t)
    print("\n%d comprobaciones, %d con error" % (len(resultados), malos))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
