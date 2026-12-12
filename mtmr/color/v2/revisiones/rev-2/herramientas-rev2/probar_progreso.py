#!/usr/bin/python3
"""Prueba el guion de progreso de la música (el de producción, con tres pedazos cambiados por dobles) con un reloj falso y un Spotify falso.

Nada habla con Spotify: el único pedazo que lo hace (entre '-- [SPOTIFY-INICIO]' y '-- [SPOTIFY-FIN]') se cambia por un doble que conserva el mismo
try / on error, y la hora '(current date)' (línea '-- [RELOJ]') por un reloj que da el conductor. El archivo de marca se lee de verdad (lo escribe el conductor).
El guion se compila una vez y se ejecuta muchas veces con `load script` + `run`, que conserva las property como lo hace NSAppleScript en MTMR.

Uso: /usr/bin/python3 -I -S probar_progreso.py <guion de producción .applescript> <carpeta de trabajo>
"""
import math
import os
import re
import subprocess
import sys

guion, trabajo = sys.argv[1:3]
os.makedirs(trabajo, exist_ok=True)
MARCA = os.path.join(trabajo, "marca", "musica-salto")
os.makedirs(os.path.dirname(MARCA), exist_ok=True)

TEXTO = open(guion, encoding="utf-8").read()
PROPS = """property baseFija : missing value
property relojDesfase : 0
property spModo : "suena"
property spPos : 0
property spDur : 215
property spId : "A"
property spConsultas : 0
"""
DOBLE = """	-- [SPOTIFY-INICIO]
	set my spConsultas to (my spConsultas) + 1
	try
		if my spModo is not "cerrado" then
			if my spModo is "permiso" then error "no autorizado" number -1743
			if my spModo is "falla" then error "tiempo agotado" number -1712
			if my spModo is "parado" then
				set qEstado to "parado"
			else
				set qPos to my spPos
				set qDur to my spDur
				set qPista to my spId
				set qEstado to my spModo
			end if
		end if
	on error errMsg number errNum
		if errNum is -1743 then
			set qEstado to "permiso"
		else
			set qEstado to "cerrado"
		end if
	end try
	-- [SPOTIFY-FIN]"""


def doble(t):
    assert "set ahora to (current date) -- [RELOJ]" in t
    t = t.replace("set ahora to (current date) -- [RELOJ]", "set ahora to (my baseFija) + (my relojDesfase)")
    i, f = t.index("\t-- [SPOTIFY-INICIO]"), t.index("-- [SPOTIFY-FIN]") + len("-- [SPOTIFY-FIN]")
    t = t[:i] + DOBLE + t[f:]
    t = re.sub(r'property marcaRuta : "[^"]*"', 'property marcaRuta : "%s"' % MARCA, t)
    # las property del doble van antes del primer 'property ancho'
    k = t.index("property ancho")
    t = t[:k] + PROPS + t[k:]
    assert "tell application" not in t, "el doble no debe hablar con ninguna app"
    return t


def compila(t, nombre):
    fuente = os.path.join(trabajo, nombre + ".applescript")
    obj = os.path.join(trabajo, nombre + ".scpt")
    open(fuente, "w", encoding="utf-8").write(t)
    r = subprocess.run(["/usr/bin/osacompile", "-o", obj, fuente], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("no compila " + nombre + ": " + r.stderr)
    return obj


OBJ = compila(doble(TEXTO), "doble")


def conductor(ticks, marca_previa):
    """ticks: lista de (desfase, modo, pos, dur, id, escribir_marca). Devuelve las filas 'i|desfase|texto|consultas'."""
    filas = []
    for (d, m, p, du, i, mk) in ticks:
        filas.append('{%d, "%s", %.4f, %d, "%s", %s}' % (d, m, p, du, i, "true" if mk else "false"))
    lista = ", ".join(filas)
    previa = ""
    if marca_previa:
        previa = 'do shell script "printf previa > " & quoted form of "%s"' % MARCA
    else:
        previa = 'do shell script "rm -f " & quoted form of "%s"' % MARCA
    return """on run
	%s
	set objGuion to load script (POSIX file "%s")
	set baseFija of objGuion to (current date)
	set escenarioTicks to {%s}
	set salidaFilas to {}
	set nTick to 0
	repeat with filaTick in escenarioTicks
		set nTick to nTick + 1
		set relojDesfase of objGuion to (item 1 of filaTick)
		set spModo of objGuion to (item 2 of filaTick)
		set spPos of objGuion to (item 3 of filaTick)
		set spDur of objGuion to (item 4 of filaTick)
		set spId of objGuion to (item 5 of filaTick)
		if (item 6 of filaTick) then do shell script "printf '%%s' " & nTick & " > " & quoted form of "%s"
		set textoTick to run objGuion
		set end of salidaFilas to (nTick as text) & "|" & (item 1 of filaTick) & "|" & textoTick & "|" & (spConsultas of objGuion)
	end repeat
	set AppleScript's text item delimiters to linefeed
	return salidaFilas as text
end run
""" % (previa, OBJ, lista, MARCA)


def correr(ticks, marca_previa=True):
    c = os.path.join(trabajo, "conductor.applescript")
    open(c, "w", encoding="utf-8").write(conductor(ticks, marca_previa))
    r = subprocess.run(["/usr/bin/osascript", c], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("el conductor falló: " + r.stderr)
    filas = []
    for l in r.stdout.rstrip("\n").split("\n"):
        n, d, texto, q = l.split("|", 3)
        filas.append((int(n), int(d), texto, int(q)))
    return filas


ESP = "   "   # espacio fino, espacio de pelo y espacio normal


def limpio(texto):
    return texto.replace(" ", "").replace(" ", "").replace(" ", "").replace(" ", "")


def segundos(texto):
    """El primer 'm:ss' (o 'h:mm:ss') del texto, en segundos; None si no hay."""
    t = limpio(texto)
    m = re.search(r"(?:(\d+):)?(\d+):(\d\d)", t)
    if not m:
        return None
    h = int(m.group(1) or 0)
    if m.group(1) is None:
        return int(m.group(2)) * 60 + int(m.group(3))
    return h * 3600 + int(m.group(2)) * 60 + int(m.group(3))


class Mundo:
    """Lo que Spotify diría en cada instante real r (segundos, con decimales)."""

    def __init__(self, pos0=83.7, dur=215, pid="A"):
        self.ev = []            # (r, accion, valor)
        self.pos0, self.dur, self.pid = pos0, dur, pid

    def en(self, r, accion, valor=None):
        self.ev.append((r, accion, valor))
        self.ev.sort(key=lambda x: x[0])
        return self

    def estado(self, r):
        modo, pos, ref, dur, pid = "suena", self.pos0, 0.0, self.dur, self.pid
        for (er, a, v) in self.ev:
            if er > r:
                break
            if modo == "suena":
                pos += er - ref
            ref = er
            if a == "pausa":
                modo = "pausa"
            elif a == "reanuda":
                modo = "suena"
            elif a == "salto":
                pos = max(0.0, min(dur - 1, pos + v))
            elif a == "pista":
                pid, dur, pos = v[0], v[1], 0.0
            elif a == "modo":
                modo = v
        if modo == "suena":
            pos += r - ref
        return modo, pos, dur, pid


def escenario(mundo, segundos_total, inicio_frac, intervalo=0.7, marcas=(), ms=False):
    """Un tick cada `intervalo` s de reloj real; la hora que ve el guion es la parte entera. marcas: instantes en que un botón escribe la marca."""
    ticks = []
    n = int(segundos_total / intervalo)
    marcas = sorted(marcas)
    prev = -1.0
    for i in range(n):
        r = inicio_frac + intervalo * i
        modo, pos, dur, pid = mundo.estado(r)
        mk = any(prev < m <= r for m in marcas)
        prev = r
        ticks.append((int(math.floor(r)), modo, pos, dur * 1000 if ms else dur, pid, mk))
    return ticks


def revisa_continuidad(filas, desde=0, hasta=10 ** 9):
    """Entre dos filas seguidas que muestran segundos, el contador sube de a 1 (o se queda). Devuelve (saltos de más de 1, retrocesos)."""
    saltos, retro, anterior = 0, 0, None
    for (n, d, texto, q) in filas:
        if not (desde <= d <= hasta):
            continue
        s = segundos(texto)
        if s is None:
            anterior = None
            continue
        if anterior is not None:
            if s - anterior > 1:
                saltos += 1
            if s < anterior:
                retro += 1
        anterior = s
    return saltos, retro


def primera_fila(filas, cond):
    for f in filas:
        if cond(f):
            return f
    return None


resultados = []


def reporta(nombre, ok, detalle):
    resultados.append((nombre, ok, detalle))
    print("%s %-62s %s" % ("OK    " if ok else "FALLÓ ", nombre, detalle))


# ---------------------------------------------------------------- 1. suena sin tocar nada, 60 s, cuatro fases del reloj
for frac in (0.0, 0.25, 0.5, 0.75):
    for ms in (False, True):
        m = Mundo(83.7, 215, "A")
        filas = correr(escenario(m, 60, frac, ms=ms))
        saltos, retro = revisa_continuidad(filas)
        consultas = filas[-1][3]
        # lo mostrado contra la posición real: el desfase no pasa de 1 s (resolución de 1 s del reloj) más lo que tarde en corregirse
        peor = 0.0
        for (n, d, texto, q) in filas:
            s = segundos(texto)
            if s is not None:
                _, pos, _, _ = m.estado(frac + 0.7 * (n - 1))
                peor = max(peor, abs(s - math.floor(pos)))
        reporta("suena 60 s, fase %.2f, duración en %s" % (frac, "ms" if ms else "s"), saltos == 0 and retro == 0 and peor <= 1 and 12 <= consultas <= 14,
                "saltos=%d retrocesos=%d diferencia máxima con la real=%d s consultas a Spotify=%d (en 60 s: 1 + 60/5 = 13)" % (saltos, retro, peor, consultas))

# ---------------------------------------------------------------- 2. el total y las celdas llegan bien con la duración en milisegundos
m = Mundo(83.7, 215, "A")
filas = correr(escenario(m, 3, 0.0, ms=True))
reporta("duración 215000 (ms) se toma como 215 s", "▮" in filas[0][2] or "Spotify" not in filas[0][2], "primer texto: '%s'" % limpio(filas[0][2]))

def tr(fila, frac):
    """Instante real (s) del tick de esa fila."""
    return frac + 0.7 * (fila[0] - 1)


def latencia(filas, frac, evento, cond):
    """Segundos reales desde el evento hasta la primera fila (ya sucedido el evento) que cumple cond; None si nunca."""
    for f in filas:
        if tr(f, frac) >= evento - 1e-9 and cond(f):
            return tr(f, frac) - evento
    return None


# ---------------------------------------------------------------- 3. pausa desde Spotify (sin botón): se nota en la siguiente pregunta, nunca después de 5 s
for frac in (0.0, 0.3, 0.6, 0.9):
    m = Mundo(83.7, 215, "A").en(17.3, "pausa")
    filas = correr(escenario(m, 40, frac))
    lat = latencia(filas, frac, 17.3, lambda x: "\u2016" in x[2])
    quietas = [segundos(x[2]) for x in filas if "\u2016" in x[2]]
    reporta("pausa hecha en Spotify (fase %.1f)" % frac, lat is not None and lat <= 5.7 and len(set(quietas)) == 1,
            "se vio como pausa a los %.1f s (tope 5 s + 0.7 s); contador quieto en %s" % (lat if lat is not None else -1, quietas[0] if quietas else None))

# ---------------------------------------------------------------- 4. pausa con el botón ⏯ (marca): se nota en el tick siguiente
for frac in (0.0, 0.5):
    m = Mundo(83.7, 215, "A").en(17.3, "pausa")
    filas = correr(escenario(m, 40, frac, marcas=[17.3]))
    lat = latencia(filas, frac, 17.3, lambda x: "\u2016" in x[2])
    reporta("pausa con el botón (deja la marca), fase %.1f" % frac, lat is not None and lat <= 0.7 + 1e-6, "se vio a los %.1f s (un intervalo de 0.7 s como mucho)" % (lat if lat is not None else -1))

# ---------------------------------------------------------------- 5. reanuda
m = Mundo(83.7, 215, "A").en(10.2, "pausa").en(22.4, "reanuda")
filas = correr(escenario(m, 45, 0.0, marcas=[10.2, 22.4]))
saltos, retro = revisa_continuidad(filas, desde=24)
antes_p = [segundos(x[2]) for x in filas if "\u2016" in x[2]]
despues = [segundos(x[2]) for x in filas if tr(x, 0.0) >= 22.4 and "\u2016" not in x[2]]
reporta("pausa y reanuda con el botón: sigue desde donde quedó", saltos == 0 and retro == 0 and despues and despues[0] - antes_p[0] <= 2,
        "quieto en %s; al reanudar muestra %s; saltos=%d retrocesos=%d" % (antes_p[0], despues[0], saltos, retro))

# ---------------------------------------------------------------- 6. salto de +10 con el botón: con la marca ya creada, el contador salta en el tick siguiente
for previa in (True, False):
    for frac in (0.0, 0.5):
        m = Mundo(83.7, 215, "A").en(25.2, "salto", 10)
        filas = correr(escenario(m, 45, frac, marcas=[25.2]), marca_previa=previa)
        s0 = segundos([x for x in filas if tr(x, frac) < 25.2 - 1e-9][-1][2])
        lat = latencia(filas, frac, 25.2, lambda x: segundos(x[2]) - s0 >= 9)
        tope = 0.7 + 1e-6 if previa else 7.7 + 1e-6
        reporta("salto de +10 con el botón, %s, fase %.1f" % ("la marca ya existía" if previa else "primera acción (no había marca)", frac),
                lat is not None and lat <= tope, "el contador mostró el salto a los %.1f s (tope %.1f s)" % (lat if lat is not None else -1, tope))

# ---------------------------------------------------------------- 7. cambio de canción sin botón (acaba una y empieza otra): se nota en la siguiente pregunta
for frac in (0.0, 0.5):
    m = Mundo(205.0, 215, "A").en(10.0, "pista", ("B", 262))
    filas = correr(escenario(m, 40, frac))
    lat = latencia(filas, frac, 10.0, lambda x: segundos(x[2]) is not None and segundos(x[2]) < 30)
    reporta("cambio de canción sin botón: el contador vuelve a cerca de 0, fase %.1f" % frac, lat is not None and lat <= 5.7, "se vio a los %.1f s (tope 5 s + 0.7 s)" % (lat if lat is not None else -1))
    mostrado_fin = [segundos(x[2]) for x in filas if tr(x, frac) <= 10.0 and segundos(x[2]) is not None]
    reporta("al final de la canción el contador no pasa de la duración, fase %.1f" % frac, max(mostrado_fin) <= 215, "máximo mostrado antes del cambio: %s de 215" % max(mostrado_fin))

# ---------------------------------------------------------------- 8. Spotify cerrado, sin permiso, error de tiempo
m = Mundo().en(0.0, "modo", "cerrado")
filas = correr(escenario(m, 10, 0.0))
reporta("Spotify cerrado", all(limpio(x[2]) == "Spotify" for x in filas), "texto: '%s'; consultas=%d en 10 s" % (limpio(filas[0][2]), filas[-1][3]))
m = Mundo().en(0.0, "modo", "permiso")
filas = correr(escenario(m, 10, 0.0))
reporta("sin permiso de Automatización (-1743)", all(limpio(x[2]) == "Dar permiso" for x in filas), "texto: '%s'" % limpio(filas[0][2]))
m = Mundo().en(0.0, "modo", "falla")
filas = correr(escenario(m, 10, 0.0))
reporta("error de tiempo agotado (-1712) se muestra como Spotify", all(limpio(x[2]) == "Spotify" for x in filas), "texto: '%s'" % limpio(filas[0][2]))
m = Mundo().en(0.0, "modo", "parado")
filas = correr(escenario(m, 10, 0.0))
reporta("Spotify abierto pero parado (sin canción)", all(limpio(x[2]) == "Spotify" for x in filas), "texto: '%s'" % limpio(filas[0][2]))

# ---------------------------------------------------------------- 9. nunca devuelve texto vacío (MTMR encogería el botón a ancho 0)
todos = []
for frac in (0.0, 0.5):
    for modo in ("cerrado", "permiso", "falla", "parado", "pausa", "suena"):
        m = Mundo().en(0.0, "modo", modo)
        todos += correr(escenario(m, 12, frac))
reporta("ningún texto vacío en 12 corridas de estados distintos", all(len(x[2].strip()) > 0 for x in todos), "%d textos revisados" % len(todos))

# ---------------------------------------------------------------- 10. el usuario mueve la posición en la app de Spotify (sin botón): se corrige en la siguiente pregunta
for frac in (0.0, 0.5):
    m = Mundo(83.7, 215, "A").en(20.0, "salto", 60)
    filas = correr(escenario(m, 40, frac))
    lat = latencia(filas, frac, 20.0, lambda x: segundos(x[2]) >= 130)
    reporta("salto hecho en la app de Spotify (sin botón), fase %.1f" % frac, lat is not None and lat <= 5.7, "se vio a los %.1f s (tope 5 s + 0.7 s)" % (lat if lat is not None else -1))

# ---------------------------------------------------------------- 11. canción de más de una hora y de más de 10 minutos: las etiquetas y el texto no cambian de forma cada segundo
for dur in (754, 4000):
    m = Mundo(100.2, dur, "L")
    filas = correr(escenario(m, 20, 0.0))
    saltos, retro = revisa_continuidad(filas)
    reporta("canción de %d s: sin saltos ni retrocesos" % dur, saltos == 0 and retro == 0, "primer texto '%s'" % limpio(filas[0][2]))

# ---------------------------------------------------------------- 12. al terminar la canción se pregunta cada segundo, pero solo mientras el reloj diga que sigue sonando
def consultas_entre(filas, frac, r0, r1):
    a = [f for f in filas if tr(f, frac) <= r0][-1][3]
    b = [f for f in filas if tr(f, frac) <= r1][-1][3]
    return b - a

for frac in (0.0, 0.5):
    # a) Spotify queda parado al terminar (fin de la lista): se ve 'Spotify' pronto y después se pregunta cada 5 s, no cada segundo
    m = Mundo(203.8, 215, "A").en(11.2, "modo", "parado")     # termina a los 11.2 s: justo después de una pregunta por reloj (la siguiente, a los 15 s)
    filas = correr(escenario(m, 40, frac))
    lat = latencia(filas, frac, 11.2, lambda x: limpio(x[2]) == "Spotify")
    q = consultas_entre(filas, frac, 14.0, 34.0)
    reporta("termina la última canción y Spotify queda parado, fase %.1f" % frac, lat is not None and lat <= 2.5 and q <= 5,
            "se vio 'Spotify' a los %.1f s; %d preguntas en los 20 s siguientes (cada 5 s: 4)" % (lat if lat is not None else -1, q))
    # b) Spotify sigue diciendo 'suena' en la última posición durante 40 s (no debería pasar): se pregunta cada segundo, nada más
    m = Mundo(205.0, 215, "A")
    tk = [(d, mo, min(pos, 215.0), du, i, mk) for (d, mo, pos, du, i, mk) in escenario(m, 40, frac)]
    filas = correr(tk)
    q = consultas_entre(filas, frac, 12.0, 32.0)
    reporta("Spotify se queda 'sonando' en el final de la canción, fase %.1f" % frac, 15 <= q <= 21,
            "%d preguntas en 20 s (esperado: una por segundo, tope de 15 a 21; con solo la pregunta por reloj serían 4)" % q)
    # c) pausa justo antes del final: nada de preguntas extra
    m = Mundo(205.0, 215, "A").en(5.0, "pausa")
    filas = correr(escenario(m, 40, frac))
    q = consultas_entre(filas, frac, 12.0, 32.0)
    reporta("pausa antes del final, fase %.1f: sin preguntas de más" % frac, q <= 5, "%d preguntas en 20 s (cada 5 s: 4)" % q)

fallos = [r for r in resultados if not r[1]]
print("\n%d pruebas, %d fallaron" % (len(resultados), len(fallos)))
sys.exit(1 if fallos else 0)
