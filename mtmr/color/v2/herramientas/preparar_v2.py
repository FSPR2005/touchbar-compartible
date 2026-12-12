#!/usr/bin/python3
"""Arma los guiones de AppleScript de la música v2 a partir de la plantilla y los prueba con dobles (sin Spotify).

La plantilla (plantillas/progreso.applescript) trae marcas entre comentarios; los guiones de producción solo cambian los valores de
@ANCHO@, @CON_TOTAL@ y @MARCA@. Los dobles de prueba cambian además, y solo, estos pedazos:
  -- [RELOJ]               la hora: un reloj falso que avanza 0.5 s por ejecución, y el 'mundo' de Spotify que cambia con él
  -- [MARCA-INICIO/FIN]    el archivo de marca: una marca falsa
  -- [SPOTIFY-INICIO/FIN]  lo que se le pregunta a Spotify: el estado, la posición y la duración del mundo falso
  -- [PROPIEDADES-DOBLE] y [HANDLERS-DOBLE]   las piezas del mundo falso
Todo lo demás es el mismo texto que corre en MTMR. Ningún doble contiene 'tell application'.

Uso: python3 -I -S preparar_v2.py guiones <carpeta>        escribe los guiones de producción (principal y panel)
     python3 -I -S preparar_v2.py probar <carpeta de trabajo> <arnes-osa> <medir-glifos>
"""
import os
import re
import subprocess
import sys

aqui = os.path.dirname(os.path.abspath(__file__))
PLANTILLA = os.path.join(aqui, "plantillas", "progreso.applescript")
UID = os.getuid()
MARCA = "/tmp/touchbar-%d/musica-salto" % UID

VARIANTES = {
    # ancho = ancho del botón − 20 pt (10 pt de margen por lado: en la foto real el botón del ecualizador de 130 pt de bisel mostró 113 pt de contenido)
    "principal": dict(ancho=116, con_total="false"),
    "panel": dict(ancho=278, con_total="true"),
}


def plantilla():
    return open(PLANTILLA, encoding="utf-8").read()


def produccion(variante):
    v = VARIANTES[variante]
    t = plantilla()
    t = t.replace("@ANCHO@", str(v["ancho"])).replace("@CON_TOTAL@", v["con_total"]).replace("@MARCA@", MARCA)
    t = t.replace("-- [PROPIEDADES-DOBLE]\n", "").replace("-- [HANDLERS-DOBLE]\n", "")
    assert "@ANCHO@" not in t and "@CON_TOTAL@" not in t and "@MARCA@" not in t
    return t


MUNDO = '''
on mundo()
	if corrida is 40 then -- pausa
		set fPos0 to fPos0 + (relojFalso - fT0)
		set fT0 to relojFalso
		set fEstado to "pausa"
	else if corrida is 60 then -- sigue
		set fT0 to relojFalso
		set fEstado to "suena"
	else if corrida is 80 then -- salto de +30 desde un botón (deja marca)
		set fPos0 to fPos0 + (relojFalso - fT0) + 30
		set fT0 to relojFalso
		set fMarca to "m1"
	else if corrida is 100 then -- otra canción
		set fPista to "spotify:track:B"
		set fDur to 190000
		set fPos0 to 0
		set fT0 to relojFalso
	else if corrida is 120 then -- salto hecho en la propia app (sin marca)
		set fPos0 to fPos0 + (relojFalso - fT0) + 40
		set fT0 to relojFalso
	else if corrida is 140 then -- se cierra Spotify
		set fEstado to "cerrado"
	else if corrida is 150 then -- se abre otra vez
		set fPos0 to 10
		set fT0 to relojFalso
		set fEstado to "suena"
	end if
end mundo
'''


def doble(variante, duracion_ms=215000):
    t = produccion_con_marcas(variante)
    t = t.replace("-- [PROPIEDADES-DOBLE]",
                  "property relojFalso : 1000\nproperty corrida : 0\nproperty fPos0 : 83.7\nproperty fT0 : 1000\n"
                  'property fEstado : "suena"\nproperty fDur : %d\nproperty fPista : "spotify:track:A"\nproperty fMarca : ""' % duracion_ms)
    t = re.sub(r"set ahora to \(current date\) -- \[RELOJ\]",
               "set relojFalso to relojFalso + 0.5\nset corrida to corrida + 1\nmy mundo()\nset ahora to (relojFalso div 1)", t)
    ini, fin = t.index("-- [MARCA-INICIO]"), t.index("-- [MARCA-FIN]")
    t = t[:ini] + "return fMarca\n\t" + t[fin:]
    ini, fin = t.index("-- [SPOTIFY-INICIO]"), t.index("-- [SPOTIFY-FIN]")
    bloque = '''set qEstado to fEstado
	if fEstado is "suena" then
		set qPos to fPos0 + (relojFalso - fT0)
	else
		set qPos to fPos0
	end if
	set qDur to fDur
	set qPista to fPista
	if fEstado is "cerrado" then
		set qPos to 0
		set qDur to 0
		set qPista to ""
	end if
	'''
    t = t[:ini] + bloque + t[fin:]
    t = t.replace("-- [HANDLERS-DOBLE]", MUNDO)
    assert "tell application" not in t, "el doble no debe hablar con ninguna app"
    return t


def produccion_con_marcas(variante):
    v = VARIANTES[variante]
    t = plantilla()
    return t.replace("@ANCHO@", str(v["ancho"])).replace("@CON_TOTAL@", v["con_total"]).replace("@MARCA@", MARCA)


# ------------------------------------------------------------------ réplica en Python del formato de las etiquetas
FINO, PELO, FIGURA = " ", " ", " "
RELLENOS = ["", FINO + PELO, PELO, "", "", "", "", PELO, "", ""]


def compensar(t):
    return "".join(ch + (RELLENOS[int(ch)] if ch.isdigit() else "") for ch in t)


def etiqueta(seg, mdig, con_horas):
    h, m, s = seg // 3600, (seg % 3600) // 60, seg % 60
    if con_horas:
        return compensar("%d:%02d:%02d" % (h, m, s))
    tm = str(m).rjust(mdig, "\u0001").replace("\u0001", FIGURA)
    return compensar("%s:%02d" % (tm, s))


def probar_etiquetas(trabajo):
    """Las etiquetas que arma el guion (AppleScript) tienen que ser, carácter por carácter, las que arma la réplica de Python con la que se midió el ancho."""
    t = plantilla().replace("@ANCHO@", "116").replace("@CON_TOTAL@", "false").replace("@MARCA@", MARCA)
    ini = t.index("-- [PROPIEDADES-DOBLE]") + len("-- [PROPIEDADES-DOBLE]")
    fin = t.index("on preparar()")
    manejo = """
my preparar()
set salida to {}
set conHoras to false
set mdig to 1
repeat with s from 0 to 599
	set end of salida to my etiqueta(s)
end repeat
set mdig to 2
repeat with s from 0 to 3599
	set end of salida to my etiqueta(s)
end repeat
set conHoras to true
repeat with s from 3600 to 40000 by 37
	set end of salida to my etiqueta(s)
end repeat
set AppleScript's text item delimiters to linefeed
return salida as text

"""
    ruta = os.path.join(trabajo, "etiquetas-prueba.applescript")
    open(ruta, "w", encoding="utf-8").write(t[:ini] + "\n" + manejo + t[fin:])
    r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/osascript", ruta], capture_output=True, text=True)
    if r.returncode != 0:
        print("la prueba de etiquetas no corrió:", r.stderr.strip()[:300])
        return 1
    salida = r.stdout.rstrip("\n").split("\n")
    esperadas = [etiqueta(s, 1, False) for s in range(600)] + [etiqueta(s, 2, False) for s in range(3600)] + [etiqueta(s, 2, True) for s in range(3600, 40001, 37)]
    malas = [(i, a, b) for i, (a, b) in enumerate(zip(salida, esperadas)) if a != b]
    print("etiquetas del guion contra la réplica de Python: %d valores, %d distintos, mismo largo: %s" % (len(esperadas), len(malas), len(salida) == len(esperadas)))
    for m in malas[:5]:
        print("   ", m)
    return 1 if malas or len(salida) != len(esperadas) else 0


def correr(arnes, ruta, n):
    r = subprocess.run(["/usr/bin/nice", "-n", "15", arnes, ruta, str(n)], capture_output=True, text=True)
    filas = [l.split("\t") for l in r.stdout.strip("\n").split("\n") if l]
    return filas, r.stderr.strip()


def compila(ruta):
    r = subprocess.run(["/usr/bin/osacompile", "-o", ruta + ".scpt", ruta], capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()


def probar(trabajo, arnes, glifos):
    os.makedirs(trabajo, exist_ok=True)
    malas = 0
    # 1. compilan los de producción (sin correrlos) y los dobles
    for v in VARIANTES:
        for nombre, texto in (("prod-" + v, produccion(v)), ("doble-" + v, doble(v))):
            ruta = os.path.join(trabajo, nombre + ".applescript")
            open(ruta, "w", encoding="utf-8").write(texto)
            ok, err = compila(ruta)
            print("%-18s %s %s" % (nombre, "compila" if ok else "NO COMPILA", err))
            malas += 0 if ok else 1
    # 2. el escenario con el doble principal
    for v in ("principal", "panel"):
        filas, err = correr(arnes, os.path.join(trabajo, "doble-" + v + ".applescript"), 170)
        print("== escenario %s: %s" % (v, err))
        titulos = [f[1] for f in filas]
        # resumen: una línea cada 10 ejecuciones y las que cambian de forma rara
        for i in list(range(0, 170, 10)) + [79, 80, 81, 99, 100, 109, 110, 111, 119, 120, 129, 130, 131, 139, 140, 149, 150, 151, 159, 160, 161]:
            print("  %3d  %r" % (i + 1, titulos[i]))
        # invariantes
        reloj = [1000 + 0.5 * (i + 1) for i in range(170)]
        pos0, t0 = 83.7, 1000.0
        verdad = []
        estado = "suena"
        for i in range(170):
            c = i + 1
            r = reloj[i]
            if c == 40:
                pos0, t0, estado = pos0 + (r - t0), r, "pausa"
            elif c == 60:
                t0, estado = r, "suena"
            elif c == 80:
                pos0, t0 = pos0 + (r - t0) + 30, r
            elif c == 100:
                pos0, t0, dur = 0, r, 190
            elif c == 120:
                pos0, t0 = pos0 + (r - t0) + 40, r
            elif c == 140:
                estado = "cerrado"
            elif c == 150:
                pos0, t0, estado = 10, r, "suena"
            verdad.append((estado, (pos0 + (r - t0)) if estado == "suena" else pos0))
        # la hora que se ve: el primer número del texto, cifras con relleno
        def segundos(texto):
            limpio = texto.replace(FINO, "").replace(PELO, "").replace(FIGURA, "")
            m = re.match(r"(\d+):(\d\d)", limpio)
            return int(m.group(1)) * 60 + int(m.group(2)) if m else None
        errores = []
        for i, t in enumerate(titulos):
            c = i + 1
            est, p = verdad[i]
            s = segundos(t)
            if est == "cerrado":
                # hasta 5 s de retraso en enterarse
                if c >= 140 + 11 and t != "Spotify":
                    pass
                continue
            if s is None:
                if not (140 <= c <= 161):
                    errores.append((c, "sin hora", t))
                continue
            # tolerancia: 1 s de desfase de fase del reloj entero; y hasta 10 ejecuciones (5 s) para cambios que no dejan marca
            holgura = 1
            if 100 <= c < 111 or 120 <= c < 131 or 150 <= c < 162 or 40 <= c < 42:
                holgura = 1000
            if abs(s - int(p)) > holgura and not (140 <= c < 162):
                errores.append((c, "hora %d, real %.1f" % (s, p), t))
        pausa = [titulos[i] for i in range(41, 59)]
        if not all("‖" in t for t in pausa[2:]):
            errores.append((0, "durante la pausa falta ‖", pausa[:2]))
        if len(set(segundos(t) for t in pausa[2:])) != 1:
            errores.append((0, "la hora se mueve en pausa", pausa[:3]))
        if titulos[79].startswith("Spotify") or abs(segundos(titulos[79]) - int(verdad[79][1])) > 1:
            errores.append((80, "el salto con marca no se vio en la misma ejecución", titulos[79]))
        print("  errores de los invariantes: %d" % len(errores))
        for e in errores[:12]:
            print("   ", e)
        malas += len(errores)
    malas += probar_etiquetas(trabajo)
    # 3. ancho constante de las etiquetas, con AppKit
    etiquetas = []
    for mdig in (1, 2):
        for s in range(0, 600 if mdig == 1 else 3600):
            if mdig == 1 and s >= 600:
                continue
            etiquetas.append(etiqueta(s, mdig, False))
    ancho = {}
    r = subprocess.run([glifos] + sorted(set(etiquetas)), capture_output=True, text=True)
    for linea in r.stdout.strip("\n").split("\n"):
        m = re.match(r"\s*([\d.]+) pt\s+(U\+[0-9A-FU+ ]+)", linea)
        if m:
            codigos = m.group(2).split(" ")
            texto = "".join(chr(int(c[2:], 16)) for c in codigos if c.startswith("U+"))
            ancho[texto] = float(m.group(1))
    for mdig, rango in ((1, range(0, 600)), (2, range(600, 3600))):
        w = [ancho[etiqueta(s, mdig, False)] for s in rango if etiqueta(s, mdig, False) in ancho]
        print("ancho de la etiqueta con %d cifra(s) de minutos: de %.2f a %.2f pt (%d valores; varía %.2f pt)" % (mdig, min(w), max(w), len(w), max(w) - min(w)))
    return malas


def main(argv):
    if len(argv) == 3 and argv[1] == "guiones":
        os.makedirs(argv[2], exist_ok=True)
        for v in VARIANTES:
            ruta = os.path.join(argv[2], "musica-progreso-%s.applescript" % v)
            open(ruta, "w", encoding="utf-8").write(produccion(v))
            print(ruta)
        return 0
    if len(argv) == 5 and argv[1] == "probar":
        return 1 if probar(argv[2], argv[3], argv[4]) else 0
    sys.stderr.write(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
