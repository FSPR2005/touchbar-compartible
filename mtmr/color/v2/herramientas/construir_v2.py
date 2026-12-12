#!/usr/bin/python3
"""Construye items-v2.json (el preset de la v2), el escenario de las vistas previas y los guiones legibles.

Uso: /usr/bin/python3 -I -S construir_v2.py <carpeta de salida> [--rev 1|2] [--sep-panel N] [--ancho N]

  --rev 1   Claudes con /clear y Cierre, Control sin volumen ni brillo, todas las barras y paneles llenos (menos Música), sin tocar la música
  --rev 2   lo anterior más la música v2 (progreso, saltos de 10 y 30 s) en la barra principal y en el panel Música
  --sep-panel N   la separación entre botones de un panel (8 por omisión: SUPUESTO, la pone el sistema y no está medida)
  --ancho N       el ancho que se llena (1085 por omisión: 2170 px / 2)

Qué es medido y qué es supuesto (ver DISENO-V2.md):
  - barra principal: botones a la izquierda 8 pt entre sí, los del centro 1 pt, el centro empieza 8 pt después del último de la izquierda,
    el primer botón en x = 0 y el bisel visible mide width − 2 pt [FOTO real de la v1];
  - los tres '▸' de la barra principal miden 110, 110 y 128 pt [FOTO]; aquí llevan ese width explícito (si MTMR lo aplica queda igual;
    si no, el botón mide lo mismo por sí solo);
  - un panel (los '▸' anidados y los grupos) pone el sistema la separación entre botones de la izquierda [SUPUESTO sep_panel].
Todo ancho es explícito (width): nada baila cuando cambia un título o el progreso.
"""
import base64
import json
import os
import subprocess
import sys

aqui = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, aqui)
import generar_iconos as gi      # noqa: E402
import iconos_v2 as iv           # noqa: E402

CASA = "__CASA__"
TB = CASA + "/touchbar"
V2 = TB + "/mtmr/color/v2"
ACC = V2 + "/acciones.sh"
PY = "/usr/bin/python3 -I -S -X pycache_prefix=%s/Library/Caches/com.apple.python" % CASA
BARRA = TB + "/scripts/claude-barra.py"
RAM = TB + "/scripts/ram.py"
MARCA = "/tmp/touchbar-%d/musica-salto" % os.getuid()
VISTA = os.environ.get("VISTA_V2") or os.path.join(aqui, "..", "compilados", "vista-v2")

ANCHO = 1085
SEP_PRINCIPAL = 8      # BasicView.swift:29 y [FOTO]
SEP_CENTRO = 1         # ScrollViewItem.swift:9 y [FOTO]
SEP_PANEL = 8          # SUPUESTO
REV = 2

# ---------------------------------------------------------------- paleta (la de la v1: todo el texto va en blanco, MTMR no deja cambiarlo)
P = dict(grafito="#2B2D33", coral="#92432C", pizarra="#1D3A45", rojo="#B3262C", azul="#1F4E9E", azul_osc="#173B78",
         azul_gris="#2D4A6D", salir="#3A3C42", verde="#12843C", verde_osc="#0E5A2B", verde_pantalla="#0C3F20",
         morado="#5B34B8", morado_2="#472A8F", morado_3="#3A2578")

_iconos = {}


def png(nombre):
    if nombre not in _iconos:
        todos = dict(gi.todos())
        todos.update(iv.todos())
        _iconos[nombre] = gi.png(todos[nombre])
    return _iconos[nombre]


def src(nombre):
    return {"base64": base64.b64encode(png(nombre)).decode("ascii")}


def plantilla(nombre):
    return open(os.path.join(aqui, "plantillas", nombre + ".applescript"), encoding="utf-8").read()


def listo(nombre, **extra):
    t = plantilla(nombre)
    for k, v in dict(PY=PY, BARRA=BARRA, RAM=RAM, ACC=ACC, **extra).items():
        t = t.replace("@%s@" % k, str(v))
    assert "@" not in t.replace("@PY@", ""), "quedó un marcador sin sustituir en " + nombre
    return t


GUIONES = {}   # nombre legible -> texto, para guiones/


def accion(*args):
    return [{"trigger": "singleTap", "action": "shellScript", "executablePath": "/bin/sh", "shellArguments": [ACC] + list(args)}]


class Barra:
    """Una lista de botones y, aparte, lo que la vista previa pinta en los que cambian solos."""

    def __init__(self, ruta, panel):
        self.ruta, self.panel = ruta, panel
        self.items, self.escenario = [], {}

    def agrega(self, item, escenario=None):
        if escenario:
            self.escenario["%s#%d" % (self.ruta, len(self.items))] = escenario
        self.items.append(item)
        return item


def estatico(titulo, acc, fondo, ancho, imagen=None, align="left"):
    d = {"type": "staticButton", "title": titulo, "align": align, "width": ancho, "background": fondo}
    if imagen:
        d["image"] = src(imagen)
    d["actions"] = accion(*acc) if isinstance(acc, (list, tuple)) else accion(acc)
    return d


def con_icono(imagen, acc, fondo, ancho):
    return estatico("", acc, fondo, ancho, imagen)


def esc(fondo=None):
    return {"type": "escape", "width": 48, "align": "left", "background": fondo or P["grafito"]}


def cerrar():
    return {"type": "close", "align": "left", "background": P["grafito"]}


def osa(nombre_guion, plantilla_nombre, intervalo, fondo, etiquetas, inicial, ancho, acc=None, _texto=None, **extra):
    texto = _texto if _texto is not None else listo(plantilla_nombre, **extra)
    GUIONES.setdefault(nombre_guion, texto)
    d = {"type": "appleScriptTitledButton", "align": "left", "width": ancho, "background": fondo, "refreshInterval": intervalo,
         "source": {"inline": texto}, "image": src(inicial), "alternativeImages": {e: src(e) for e in etiquetas}}
    if acc:
        d["actions"] = accion(*acc) if isinstance(acc, (list, tuple)) else accion(acc)
    return d


def osa_texto(nombre_guion, texto, intervalo, fondo, ancho, acc=None):
    """Botón de AppleScript que solo lleva texto (sin ícono: así el texto cabe y el ancho es fijo)."""
    GUIONES.setdefault(nombre_guion, texto)
    d = {"type": "appleScriptTitledButton", "align": "left", "width": ancho, "background": fondo, "refreshInterval": intervalo, "source": {"inline": texto}}
    if acc:
        d["actions"] = accion(*acc) if isinstance(acc, (list, tuple)) else accion(acc)
    return d


def progreso(variante):
    """El guion de progreso de la música v2 (plantillas/progreso.applescript) con el ancho de su botón."""
    ancho_boton = {"principal": 136, "panel": 207}[variante]
    t = plantilla("progreso")
    t = t.replace("@ANCHO@", str(ancho_boton - 20)).replace("@CON_TOTAL@", "true" if variante == "panel" else "false").replace("@MARCA@", MARCA)
    t = t.replace("-- [PROPIEDADES-DOBLE]\n", "").replace("-- [HANDLERS-DOBLE]\n", "")
    assert "@ANCHO@" not in t and "@MARCA@" not in t and "@CON_TOTAL@" not in t
    return t


def grupo(titulo, items, ancho=None):
    d = {"type": "group", "title": titulo, "align": "left"}
    if ancho:
        d["width"] = ancho
    d["items"] = items
    return d


MUEQUITO = ["%s-%d" % (e, i) for e in ("trabajando", "te-necesita", "listo", "error") for i in range(1, 5)]
CHIPS = ["chip-ok", "chip-aviso", "chip-rojo-1", "chip-rojo-2"]
ECO = ["eq-1", "eq-2", "eq-3", "eq-4", "eq-pausa", "eq-play"]


def lugar(n):
    """El lugar n del panel Claudes: igual que el de la v1 salvo que un lugar libre ya no esconde el botón (ancho 0): dice 'libre'."""
    t = listo("mascota-lugar", N=n)
    viejo = '''if texto is "" then return ""\n'''
    nuevo = '''if texto is "" then
	-- lugar libre: el botón conserva su ancho fijo (MTMR encoge a ancho 0 un botón de AppleScript cuyo guion devuelve "": AppleScriptTouchBarItem.swift:52)
	if puesto is "vacio" then return "libre"
	set puesto to "vacio"
	return {"libre", "vacio"}
end if
'''
    assert t.count(viejo) == 1
    t = t.replace(viejo, nuevo)
    t = t.replace("-- Si el lugar está vacío devuelve texto vacío y MTMR esconde el botón (AppleScriptTouchBarItem.swift:52).",
                  "-- Si el lugar está libre devuelve 'libre' con el ícono apagado (en la v1 devolvía texto vacío y MTMR escondía el botón).")
    return t


# ---------------------------------------------------------------- paneles
def panel_claudes():
    b = Barra("claudes", True)
    b.agrega(esc())
    b.agrega(cerrar())
    estados = [("✻ biblioteca·2", "trabajando-1"), ("💤 biblioteca·3", "listo-1"), ("✋ contexto", "te-necesita-1"), ("libre", "vacio")]
    for n in range(1, 5):
        t, ic = estados[n - 1]
        b.agrega(osa("claudes-lugar-%d" % n, "mascota-lugar", 0.5, P["coral"], MUEQUITO + ["vacio"], "listo-1", 176, acc=("ir-lugar", str(n)),
                     _texto=lugar(n)), {"titulo": t, "icono": ic})
    b.agrega(estatico("🧹 /clear", "claude-clear", P["coral"], 124))
    b.agrega(estatico("📦 Cierre", "claude-cierre", P["coral"], 123))
    return b


def panel_control(mas, musica):   # mas y musica ya son grupos '▸'
    b = Barra("control", True)
    b.agrega(esc())
    b.agrega(cerrar())
    # sin brillo ni volumen (decisión del dueño, 2026-10-24: usa los gestos de MTMR); se quedan la luz del teclado y el silencio
    b.agrega({"type": "illuminationDown", "align": "left", "width": 72, "background": P["azul"]})
    b.agrega({"type": "illuminationUp", "align": "left", "width": 72, "background": P["azul"]})
    b.agrega(con_icono("silencio", "silencio", P["azul"], 72))
    for rotulo, clave, acc, ancho in (("Oscuro", "oscuro", "modo-oscuro", 135), ("Wi-Fi", "wifi", "wifi", 115), ("Despierto", "despierto", "despierto", 150)):
        b.agrega(osa("control-luz-" + clave, "luz-estado", 3, P["azul_osc"], ["luz-on", "luz-off"], "luz-off", ancho, acc=acc, CLAVE=clave, ROTULO=rotulo),
                 {"titulo": rotulo, "icono": "luz-on" if clave in ("oscuro", "wifi") else "luz-off"})
    b.agrega(con_icono("candado", "bloquear", P["azul"], 72))
    b.agrega(musica)
    b.agrega(mas)
    return b


def panel_mas():
    b = Barra("control/mas", True)
    b.agrega(esc())
    b.agrega(cerrar())
    for titulo, acc, ancho in (("Mission Control", "mission-control", 136), ("🚀 Launchpad", "launchpad", 131), ("🖥 Escritorio", "escritorio", 119),
                               ("🌌 Protector", "protector", 119), ("🌑 Apagar pantalla", "pantalla", 162), ("😴 Dormir", "dormir", 101),
                               ("😀 Emoji", "emoji", 91)):
        b.agrega(estatico(titulo, acc, P["azul_gris"], ancho))
    b.agrega({"type": "exitTouchbar", "title": "⏏ Salir", "width": 76, "align": "left", "background": P["salir"]})
    return b


def panel_musica_v1():
    """El de la v1 (rev 1 todavía no cambia la música): botones con el ancho de la v1; no llena la barra."""
    b = Barra("control/musica", True)
    b.agrega(esc())
    b.agrega(cerrar())
    b.agrega(con_icono("anterior", "musica-anterior", P["verde"], 44))
    b.agrega(con_icono("playpause", "musica", P["verde"], 44))
    b.agrega(con_icono("siguiente", "musica-siguiente", P["verde"], 44))
    b.agrega(osa("musica-aleatorio", "spotify-interruptor", 3, P["verde_osc"], ["aleatorio-on", "aleatorio-off"], "aleatorio-off", 110,
                 acc="musica-aleatorio", PROPIEDAD="shuffling", ROTULO="Aleatorio", ICONO="aleatorio"), {"titulo": "Aleatorio", "icono": "aleatorio-on"})
    b.agrega(osa("musica-repetir", "spotify-interruptor", 3, P["verde_osc"], ["repetir-on", "repetir-off"], "repetir-off", 98,
                 acc="musica-repetir", PROPIEDAD="repeating", ROTULO="Repetir", ICONO="repetir"), {"titulo": "Repetir", "icono": "repetir-off"})
    b.agrega(con_icono("vol-menos", "musica-vol-menos", P["verde_osc"], 44))
    b.agrega(con_icono("vol-mas", "musica-vol-mas", P["verde_osc"], 44))
    b.agrega(estatico("Abrir Spotify", "musica-abrir", P["verde"], 114))
    return b


def panel_musica_v2():
    """Transporte completo, saltos de 10 y 30 s, progreso con el total, aleatorio y repetir (solo ícono), volumen de Spotify, el título que se desplaza
    y 'Abrir'. Todo a la izquierda, como los demás paneles; el progreso toma lo que sobra para llegar a 1085 pt."""
    b = Barra("control/musica", True)
    b.agrega(esc())
    b.agrega(cerrar())
    b.agrega(con_icono("anterior", "musica-anterior", P["verde"], 44))
    b.agrega(con_icono("atras30", ("musica-saltar", "-30"), P["verde_osc"], 44))
    b.agrega(con_icono("atras10", ("musica-saltar", "-10"), P["verde_osc"], 44))
    b.agrega(con_icono("playpause", "musica", P["verde"], 44))
    b.agrega(con_icono("adelante10", ("musica-saltar", "10"), P["verde_osc"], 44))
    b.agrega(con_icono("adelante30", ("musica-saltar", "30"), P["verde_osc"], 44))
    b.agrega(con_icono("siguiente", "musica-siguiente", P["verde"], 44))
    ZW = "\u200b"   # título invisible: un botón de AppleScript no puede devolver "" (se encoge a ancho 0), así el ícono queda solo y centrado
    b.agrega(osa("musica-aleatorio", "spotify-interruptor", 3, P["verde_osc"], ["aleatorio-on", "aleatorio-off"], "aleatorio-off", 44,
                 acc="musica-aleatorio", PROPIEDAD="shuffling", ROTULO=ZW, ICONO="aleatorio"), {"titulo": ZW, "icono": "aleatorio-on"})
    b.agrega(osa("musica-repetir", "spotify-interruptor", 3, P["verde_osc"], ["repetir-on", "repetir-off"], "repetir-off", 44,
                 acc="musica-repetir", PROPIEDAD="repeating", ROTULO=ZW, ICONO="repetir"), {"titulo": ZW, "icono": "repetir-off"})
    b.agrega(con_icono("vol-menos", "musica-vol-menos", P["verde_osc"], 44))
    b.agrega(con_icono("vol-mas", "musica-vol-mas", P["verde_osc"], 44))
    b.agrega(estatico("Abrir", "musica-abrir", P["verde"], 64))
    b.agrega(osa("musica-titulo", "musica", 0.5, P["verde_pantalla"], ECO, "eq-play", 132, acc="musica"), {"titulo": "Ella Baila So", "icono": "eq-2"})
    b.agrega(osa_texto("musica-progreso-panel", progreso("panel"), 0.7, P["verde_pantalla"], 207, acc="musica"),
             {"titulo": "1:47 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:35"})
    return b


def panel_capturas():
    b = Barra("capturas", True)
    b.agrega(esc())
    b.agrega(cerrar())
    # los tres botones de 40 pt que solo llevaban un emoji salían vacíos (CustomButtonTouchBarItem.swift:337): ahora llevan un ícono PNG
    b.agrega(estatico("Área", "cap-area", P["morado"], 62))
    b.agrega(estatico("📋 Área", "cap-area-portapapeles", P["morado_2"], 87))
    b.agrega(estatico("Ventana", "cap-ventana", P["morado"], 86))
    b.agrega(con_icono("portapapeles", "cap-ventana-portapapeles", P["morado_2"], 52))
    b.agrega(estatico("Pantalla", "cap-pantalla", P["morado"], 84))
    b.agrega(con_icono("portapapeles", "cap-pantalla-portapapeles", P["morado_2"], 52))
    b.agrega(estatico("🎥 Grabar", "cap-grabar", P["morado"], 103))
    b.agrega(estatico("📱 Touch Bar", "cap-touchbar", P["morado_3"], 124))
    b.agrega(estatico("📂 Carpeta", "cap-carpeta", P["morado_3"], 110))
    b.agrega(estatico("🖼 Última", "cap-ultima", P["morado_3"], 99))
    b.agrega(con_icono("paleta", "medidor-color", P["morado_3"], 52))
    return b


def principal(claudes, control, capturas):
    b = Barra("principal", False)
    b.agrega(esc())
    b.agrega(osa("principal-muequito", "mascota-resumen", 0.5, P["coral"], MUEQUITO, "listo-1", 124, acc="ir"), {"titulo": "✻3 💤1", "icono": "trabajando-1"})
    b.agrega(grupo("🟧 Claudes ▸", claudes.items, 110))
    b.agrega(osa("principal-guardian", "guardian", 1, P["pizarra"], CHIPS, "chip-ok", 100, acc="liberar"), {"titulo": "RAM OK", "icono": "chip-ok"})
    b.agrega(grupo("🟦 Control ▸", control.items, 110))
    b.agrega(grupo("🟪 Capturas ▸", capturas.items, 128))
    b.agrega(estatico("Forzar", "forzar", P["rojo"], 68))
    # música (centro de la barra; MTMR lo pone dentro de un NSScrollView, con 1 pt entre botones)
    if REV >= 2:
        # ⏮ −10 ⏯ +10 ⏭ y el progreso: 5 × 40 + 136 + 5 × 1 = 341 pt, justo lo que queda después de los 744 de la izquierda
        for imagen, acc, fondo in (("anterior", "musica-anterior", P["verde"]), ("atras10", ("musica-saltar", "-10"), P["verde_osc"]),
                                   ("playpause", "musica", P["verde"]), ("adelante10", ("musica-saltar", "10"), P["verde_osc"]),
                                   ("siguiente", "musica-siguiente", P["verde"])):
            d = con_icono(imagen, acc, fondo, 40)
            d["align"] = "center"
            b.agrega(d)
        m = osa_texto("principal-musica-progreso", progreso("principal"), 0.7, P["verde_pantalla"], 136, acc="musica")
        m["align"] = "center"
        b.agrega(m, {"titulo": "1:47 ▮▮▮▮▯▯▯▯"})   # una canción de 3:35 a la mitad
        return b
    for imagen, acc in (("anterior", "musica-anterior"), ("playpause", "musica"), ("siguiente", "musica-siguiente")):
        d = con_icono(imagen, acc, P["verde"], 40)
        d["align"] = "center"
        b.agrega(d)
    texto = listo("musica").replace("property ventana : 13", "property ventana : 19")
    assert "property ventana : 19" in texto
    m = osa("principal-musica-titulo", "musica", 0.5, P["verde_pantalla"], ECO, "eq-play", 218, acc="musica", _texto=texto)
    m["align"] = "center"
    b.agrega(m, {"titulo": "Ella Baila Sola – P", "icono": "eq-2"})
    return b


# ---------------------------------------------------------------- cuentas
def texto_ancho(*cadenas):
    r = subprocess.run([VISTA, "textos"] + list(cadenas), capture_output=True, text=True, check=True)
    return {linea.split("\t", 1)[1]: int(linea.split("\t", 1)[0]) for linea in r.stdout.strip("\n").split("\n")}


def suma_barra(items, panel):
    """Fin del último marco según el modelo medido (los '▸' sin width no entran en la v2: todos llevan width)."""
    izq = [i for i in items if i.get("align", "center") == "left"]
    cen = [i for i in items if i.get("align", "center") == "center"]
    der = [i for i in items if i.get("align", "center") == "right"]

    def ancho(i):
        if i["type"] == "close":
            return 30
        return i["width"]
    sep = SEP_PANEL if panel else SEP_PRINCIPAL
    x = 0
    for i in izq:
        x += ancho(i) + sep
    if cen or der:
        for k, i in enumerate(cen):
            x += ancho(i) + (sep if k == len(cen) - 1 else SEP_CENTRO)
        for i in der:
            x += ancho(i) + sep
        return x - sep
    return x - sep


def main(salida):
    global SEP_PANEL, ANCHO, REV
    os.makedirs(salida, exist_ok=True)
    claudes = panel_claudes()
    mas = panel_mas()
    musica = panel_musica_v2() if REV >= 2 else panel_musica_v1()
    capturas = panel_capturas()
    # los '▸' anidados de Control llevan width explícito (su ancho natural no está medido; ver DISENO-V2.md)
    control = panel_control(grupo("Más ▸", mas.items, 119), grupo("🟩 Música ▸", musica.items, 120))
    raiz = principal(claudes, control, capturas)
    escenario = {}
    for barra in (raiz, claudes, control, mas, musica, capturas):
        escenario.update(barra.escenario)
    with open(os.path.join(salida, "items-v2.json"), "w", encoding="utf-8") as f:
        json.dump(raiz.items, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(salida, "escenario-vista.json"), "w", encoding="utf-8") as f:
        json.dump(escenario, f, ensure_ascii=False, indent=1)
    if REV >= 2:
        estados = [("principal#%d" % (len(raiz.items) - 1), ["0:04 ▮▯▯▯▯▯▯▯", "1:47 ▮▮▮▮▯▯▯▯", "1:47‖▮▮▮▮▯▯▯▯", "3:31 ▮▮▮▮▮▮▮▮", "Spotify", "Dar permiso"]),
                   ("control/musica#%d" % (len(musica.items) - 1), ["0:04 ▮▯▯▯▯▯▯▯▯▯▯▯▯ 3:35", "1:47 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:35", "1:47‖▮▮▮▮▮▮▯▯▯▯▯▯ 3:35", "3:31 ▮▮▮▮▮▮▮▮▮▮▮▮ 3:35", "Spotify", "Dar permiso"])]
        for clave, titulos in estados:
            nombre = "estados-" + ("principal" if clave.startswith("principal") else "panel") + ".json"
            with open(os.path.join(salida, nombre), "w", encoding="utf-8") as f:
                json.dump([{clave: {"titulo": tt}} for tt in titulos], f, ensure_ascii=False, indent=1)
            with open(os.path.join(salida, nombre + ".clave"), "w", encoding="utf-8") as f:
                f.write(clave)
    os.makedirs(os.path.join(salida, "guiones"), exist_ok=True)
    for nombre, texto in sorted(GUIONES.items()):
        with open(os.path.join(salida, "guiones", nombre + ".applescript"), "w", encoding="utf-8") as f:
            f.write(texto)
    # cuentas del modelo (la comprobación con vista.swift va aparte, en validar_v2.py)
    for nombre, barra in (("principal", raiz), ("claudes", claudes), ("control", control), ("control/mas", mas), ("control/musica", musica), ("capturas", capturas)):
        total = suma_barra(barra.items, barra.panel)
        print("%-16s modelo: %4d pt de %d (hueco %d)" % (nombre, total, ANCHO, ANCHO - total))
    print("items-v2.json:", os.path.getsize(os.path.join(salida, "items-v2.json")), "bytes")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0].startswith("--"):
        sys.stderr.write(__doc__)
        sys.exit(2)
    salida = args.pop(0)
    while args:
        a = args.pop(0)
        if a == "--rev":
            REV = int(args.pop(0))
        elif a == "--sep-panel":
            SEP_PANEL = int(args.pop(0))
        elif a == "--ancho":
            ANCHO = int(args.pop(0))
        else:
            sys.stderr.write(__doc__)
            sys.exit(2)
    sys.exit(main(salida))
