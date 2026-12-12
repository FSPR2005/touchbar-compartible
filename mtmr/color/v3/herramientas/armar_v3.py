#!/usr/bin/python3
"""Arma la Touch Bar v3 desde UNA tabla: items-v3.json, universo-v3.json, modelo-v3.json, acciones.sh y guiones/.

Uso:  /usr/bin/python3 -B -I armar_v3.py [--salida <carpeta>] [--comprobar] [opciones de PARAMETROS]
  --salida <carpeta>   dónde escribe (por omisión, la carpeta v3/ de este script); crea guiones/ ahí
  --comprobar          no escribe nada: dice si lo que hay en la carpeta es exactamente lo que armaría hoy la tabla (sale 1 si no)
Todo lo que el dueño puede decidir está en PARAMETROS (justo abajo) y en las opciones de la línea de comandos (--refresco 2, --sin-p1,
--clear-cierre-en-claudes, --va claudes, --chrome-ranura2 Gmail, --registrar-claudes, --doble-toque, --nombres-sesiones carpeta, --perfil-chrome "Profile N"): se cambia ahí y
se vuelve a armar; no hay que reescribir nada más. La tabla de botones (los paneles, más abajo) es la única fuente de los anchos, las acciones y los textos.
(--clear-cierre-en-claudes ya no cabe: con el botón 🎯 Goal en el panel Claudes los lugares quedarían de 129 pt, y se rechaza con su motivo.)

Qué sale de qué:
  - los anchos, los textos, las acciones y los íconos de cada botón: la función de cada barra (principal, claudes, control, musica, mas, capturas);
  - los guiones de AppleScript: herramientas/plantillas/ (los del muñequito, el guardián y las ranuras, con sus opciones; el resto son los de la
    revisión 2 sin cambios, copiados a plantillas/rev2/, y aquí va la huella que debe tener cada uno);
  - acciones.sh: herramientas/plantillas/acciones.sh.in (el de la v2 con lo nuevo) con los parámetros puestos;
  - universo-v3.json: cada nombre de botón ya resuelto, como lo guarda uso/registrar.py (el formato que lee uso/revisar-uso.py);
  - modelo-v3.json: lo que necesitan el validador y las vistas: parámetros, anchos, textos posibles por botón y por modo, nombres de los toques;
  - claude-barra.py: la copia propia de la v3 de scripts/claude-barra.py (el original, con candado, se lee y se comprueba por su huella): el panel
    Claudes muestra 'trabajo·<terminal>' en lugar de la carpeta cuando es de la empresa (filtro de uso/uso_nucleo.py, importado);
  - ram.py de la v3 NO sale de aquí: es una copia propia (DISENO-V3.md §10.1) que se escribe aparte. SOLO la acción 'liberar' de acciones.sh la llama ('$aqui/ram.py');
    la lectura del guardián de memoria (cada 30 s, el título del botón) sigue con el ram.py original de scripts/, porque la copia cuesta de 11 a 20 ms más de CPU por
    llamada. El validador comprueba las dos rutas (y marca como pendiente que la copia aún no exista); modelo-v3.json las deja en el bloque 'ram';
  - prompts/goal.md y pegar.applescript tampoco salen de aquí: el primero es el prompt (de varias líneas, hasta 8 KB) que pega el botón 🎯 Goal (acción claude-goal) y el
    segundo es el guion que lo pega con ⌘V y devuelve el portapapeles tal como estaba; el prompt se cambia sin tocar el preset y el validador revisa los dos.
Los íconos son los de la v2 (generar_iconos.py e iconos_v2.py, copiados sin cambios) más iconos/ir-chrome.png e ir-terminal.png (48 x 48, dibujados con iconos_ir.py).
Modelo de anchos (DISENO-V3.md §3): bisel = width − 2; 8 pt entre botones a la izquierda y entre los de un panel, 1 pt entre los del centro, el centro
empieza 8 pt después del último de la izquierda, el botón close mide 30 pt.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import generar_iconos as gi      # noqa: E402
import iconos_v2 as iv           # noqa: E402

# =====================================================================================================================================
# PARÁMETROS: lo que decide el dueño (DISENO-V3.md §9). Los valores de aquí son las recomendaciones de esa sección.
# =====================================================================================================================================
PARAMETROS = {
    "refresco_ranuras": 1,              # s entre dos lecturas de la app al frente: 1 o 2 (§9: 1; con 2 el candado sube a 2.5 s)
    "p1": True,                         # P-1: el muñequito y el guardián no lanzan Python con la pantalla bloqueada o con el protector (§9: sí)
    "clear_cierre_en_claudes": False,   # /clear y Cierre también en el panel Claudes, además de la ranura (§9: fuera, solo en la ranura). Con 🎯 Goal (§10.2) ya no caben: True se rechaza
    "va": "no",                         # 'va' en la barra: "no" o "claudes" (botón en el panel Claudes, siempre con doble toque) (§9: no)
    "chrome_ranura2": "Insta",          # qué hace la ranura 2 con Chrome al frente: "Insta" o "Gmail" (§9: Insta)
    "registrar_claudes": False,         # el muñequito llama registrar.py claudes cada 10 min (§9: apagado)
    "doble_toque": False,               # /clear y Cierre piden dos toques seguidos (§9: no)
    "nombres_de_sesiones": "trabajo",   # panel Claudes: "trabajo" = 'trabajo·<terminal>' cuando la carpeta o el ámbito son de la empresa (copia propia de claude-barra.py);
                                        # "carpeta" = la carpeta de cada sesión, como hoy (el claude-barra.py original de scripts/) (§9: trabajo)
    # ajuste fino (no son decisiones del §9)
    "candado_s": None,                  # segundos que el modo 'terminal' debe llevar para que /clear y Cierre escriban; None = refresco + 0.5 (SUPUESTO 8)
    "registro_app_s": 3,                # una app se registra tras estos segundos al frente (SUPUESTO 9)
    "doble_toque_s": 2,                 # ventana del doble toque
    "color_ranuras": "#8A5B00",         # fondo de las tres ranuras (distinto de los demás; el contraste con el texto blanco lo comprueba el validador)
    # Carpeta del perfil personal de Chrome para Insta/Gmail ("Default", "Profile N"...). Vacío = sin perfil: el botón avisa y no abre nada.
    # 2026-10-27: Local State trae DOS perfiles con el mismo nombre visible y dos cuentas personales distintas; no se puede saber cuál es sin
    # preguntarle al dueño (ver LEEME.md). Se fija con --perfil-chrome o aquí.
    "perfil_chrome": "",
}
SITIOS = {   # lo que cambia entre 'Insta' y 'Gmail'
    "Insta": {"accion": "sitio-instagram", "url": "https://www.instagram.com/", "etiqueta": "Insta"},
    "Gmail": {"accion": "sitio-gmail", "url": "https://mail.google.com/", "etiqueta": "Gmail"},
}

# =====================================================================================================================================
CASA = "__CASA__"
TB = CASA + "/touchbar"
V3 = TB + "/mtmr/color/v3"
ACC = V3 + "/acciones.sh"
PY = "/usr/bin/python3 -I -S -X pycache_prefix=" + CASA + "/Library/Caches/com.apple.python"
BARRA = V3 + "/claude-barra.py"                       # la copia propia de la v3 (oculta lo de la empresa); el original de scripts/ tiene candado y no se usa
BARRA_ORIGINAL = TB + "/scripts/claude-barra.py"
HUELLA_BARRA_ORIGINAL = "05966f35776d0f5d720f1392403818680b5c3cb1e306976df9d3a4c9e09fca7f"   # el original que se copió (11,055 bytes)
RAM = TB + "/scripts/ram.py"                          # la lectura del guardián (cada 30 s, el título del botón) sigue con el original: la copia de la v3 cuesta de 11 a 20 ms más de CPU por llamada
RAM_LIBERAR = V3 + "/ram.py"                          # SOLO 'liberar' (acciones.sh la llama como '$aqui/ram.py') usa la copia propia de la v3 (DISENO-V3.md §10.1: 'Liberar' también cierra procesos que no se usan)
REGISTRAR = TB + "/uso/registrar.py"
ESTADO = "/tmp/touchbar-%d" % os.getuid()
MODO = ESTADO + "/modo"
DIR_V3 = os.path.dirname(AQUI)

ANCHO = 1085
SEP_PRINCIPAL = 8     # BasicView.swift:29 y [FOTO]
SEP_CENTRO = 1        # ScrollViewItem.swift:9 y [FOTO]
SEP_PANEL = 8         # SUPUESTO 1 (DISENO-V3.md §3.2): la pone el sistema; el validador la trae como parámetro
ANCHO_CLOSE = 30      # TouchBarController.swift:105-117
MODOS = ("terminal", "chrome", "otra")

# paleta: la de la v1/v2 (todo el texto va en blanco, MTMR no deja cambiar su color); el de las ranuras viene de PARAMETROS
P = dict(grafito="#2B2D33", coral="#92432C", pizarra="#1D3A45", rojo="#B3262C", azul="#1F4E9E", azul_osc="#173B78",
         azul_gris="#2D4A6D", salir="#3A3C42", verde="#12843C", verde_osc="#0E5A2B", verde_pantalla="#0C3F20",
         morado="#5B34B8", morado_2="#472A8F", morado_3="#3A2578")

# Los guiones que no cambian respecto a la revisión 2: se copiaron tal cual a plantillas/rev2/ y aquí va la huella que debe tener cada uno.
BASE_REV2 = {
    "claudes-lugar-1": "968292f026808d5ea9321b41e03ab8e2cda35083131740086ce98f8636655744",
    "claudes-lugar-2": "e53afd03cc8c1e3d312847b97464563864cfcf0e4ff594d6585f0a2165173dac",
    "claudes-lugar-3": "b5bacf318c47c2ce0b471ebc97dfb83cdad5039a3cf42a5dbb0c84ee2ec8b0e7",
    "claudes-lugar-4": "49d07211c4503c43f0f203fc068ad77fe3de3f18779a3861310050f28e41510a",
    "control-luz-despierto": "1eb4e4481edcd033ab3636321fdae9461ec53c8b5977accfcdf84104e8bf12b2",
    "control-luz-oscuro": "36db58709ac567910e377e35f49b9265154520718a96bb4d57f6deb6a9ca288f",
    "control-luz-wifi": "bc46dd568ee39de295fa7b479dbedd088d701982fe2ec841eb1c65878a5310ad",
    "musica-aleatorio": "688933f2578e5792493ea31ed3506563d38f32bc00951b226b9adbe03c517eb0",
    "musica-progreso-panel": "4b954c74dc4d9b19f5af5eb0b38329d6fc5efe73a493532b948b5964544c0e91",
    "musica-repetir": "c773eb3ee502e30b3ab915da87cef19d92084289a4186140ce86def535b032b4",
    "musica-titulo": "cf7cc4b9c36097106bbc7b8daef0fbef33170cfc0a246016f36edd6807c8fb7c",
    "principal-musica-progreso": "0e698c78f6bd3c88977b3b25fb55833efd59ddf0813525ed985bc31edd710b3a",
}
MUEQUITO = ["%s-%d" % (e, i) for e in ("trabajando", "te-necesita", "listo", "error") for i in range(1, 5)]
CHIPS = ["chip-ok", "chip-aviso", "chip-rojo-1", "chip-rojo-2"]
ECO = ["eq-1", "eq-2", "eq-3", "eq-4", "eq-pausa", "eq-play"]
ICONOS_EXTERNOS = ("ir-chrome", "ir-terminal")   # PNG de 48 x 48 de iconos/ (los dibuja iconos_ir.py)


class Error(Exception):
    pass


# ---------------------------------------------------------------- íconos y plantillas
_iconos = {}


def png_de(nombre):
    if nombre not in _iconos:
        if nombre in ICONOS_EXTERNOS:
            with open(os.path.join(DIR_V3, "iconos", nombre + ".png"), "rb") as f:
                _iconos[nombre] = f.read()
        else:
            todos = dict(gi.todos())
            todos.update(iv.todos())
            _iconos[nombre] = gi.png(todos[nombre])
    return _iconos[nombre]


def src(nombre):
    return {"base64": base64.b64encode(png_de(nombre)).decode("ascii")}


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def condicionales(texto, banderas):
    """-- {{si X}} ... -- {{fin}}: el bloque solo queda si X es verdadera; -- {{indentar si X}} ... -- {{fin}}: el bloque queda y, si X, con un tab más."""
    salida, modo, activo = [], None, True
    for linea in texto.split("\n"):
        s = linea.strip()
        m = re.fullmatch(r"-- \{\{(si|indentar si) (\w+)\}\}", s)
        if m:
            assert modo is None, "bloques anidados en la plantilla"
            if m.group(2) not in banderas:
                raise Error("la plantilla pide la bandera %s" % m.group(2))
            modo, activo = m.group(1), bool(banderas[m.group(2)])
            continue
        if s == "-- {{fin}}":
            assert modo is not None, "{{fin}} sin abrir"
            modo, activo = None, True
            continue
        if modo == "si" and not activo:
            continue
        if modo == "indentar si" and activo and linea:
            linea = "\t" + linea
        salida.append(linea)
    assert modo is None, "bloque sin cerrar en la plantilla"
    return "\n".join(salida)


def poner(texto, marcas, donde):
    for k, v in marcas.items():
        texto = texto.replace("@%s@" % k, str(v))
    sobra = re.findall(r"@[A-Z][A-Z_0-9]*@", texto)
    if sobra:
        raise Error("marcadores sin sustituir en %s: %s" % (donde, sorted(set(sobra))))
    if "{{" in texto:
        raise Error("condicional sin resolver en " + donde)
    return texto


def formato_s(x):
    """1 -> '1', 0.5 -> '0.5', 1.5 -> '1.5' (para textos de guiones y de acciones.sh)."""
    return ("%d" % x) if float(x) == int(x) else ("%g" % x)


def num(x):
    return int(x) if float(x) == int(x) else x


# ---------------------------------------------------------------- parámetros derivados
def derivar(p):
    p = dict(p)
    if not 0.5 <= p["refresco_ranuras"] <= 5:
        raise Error("refresco_ranuras fuera de 0.5 a 5 s: %r" % p["refresco_ranuras"])
    if p["va"] not in ("no", "claudes"):
        raise Error("va debe ser 'no' o 'claudes'")
    if p["chrome_ranura2"] not in SITIOS:
        raise Error("chrome_ranura2 debe ser una de %s" % sorted(SITIOS))
    if p["clear_cierre_en_claudes"]:
        # DISENO-V3.md §3.2 daba lugares de 150 pt para /clear y Cierre en Claudes; el botón 🎯 Goal (§10.2, 76 pt más una separación de 8) los baja a 129 pt:
        # el texto de un lugar ('✻ touchbar·2', 89.1 pt, medido con AppKit) quedaría con 10.9 pt de holgura (mínimo 17). Además, ningún otro botón del panel tiene ancho de sobra.
        raise Error("clear_cierre_en_claudes: con el botón 🎯 Goal en el panel Claudes, /clear y Cierre ya no caben (los 4 lugares quedarían de 129 pt, con menos de 17 pt de "
                    "holgura para su texto): quedan solo en las ranuras de la barra principal")
    if p["nombres_de_sesiones"] not in ("trabajo", "carpeta"):
        raise Error("nombres_de_sesiones debe ser 'trabajo' o 'carpeta'")
    if p["perfil_chrome"] and not re.fullmatch(r"Default|Profile [0-9]{1,3}", p["perfil_chrome"]):
        raise Error("perfil_chrome debe ser 'Default' o 'Profile N': %r" % p["perfil_chrome"])
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", p["color_ranuras"]):
        raise Error("color_ranuras debe ser #RRGGBB")
    if p["candado_s"] is None:
        p["candado_s"] = p["refresco_ranuras"] + 0.5
    if p["candado_s"] < 0.5:
        raise Error("candado_s demasiado corto")
    p["muequito_ejecuciones"] = 20      # el muñequito corre cada 0.5 s y lanza Python cada 10 s
    p["guardian_ejecuciones"] = 30      # el guardián corre cada 1 s y lanza Python cada 30 s
    p["claudes_ejecuciones"] = 1200     # el muñequito, cuando se enciende registrar.py claudes: cada 1200 ejecuciones de 0.5 s = 10 min
    p["seguidas_registro"] = max(1, int(-(-p["registro_app_s"] // p["refresco_ranuras"])))   # ejecuciones seguidas que ya son registro_app_s s
    p["sitio"] = dict(SITIOS[p["chrome_ranura2"]])
    p["barra"] = BARRA if p["nombres_de_sesiones"] == "trabajo" else BARRA_ORIGINAL   # el claude-barra.py que llaman el preset y acciones.sh
    return p


# ---------------------------------------------------------------- guiones
def guion_base(nombre):
    texto = leer(os.path.join(AQUI, "plantillas", "rev2", nombre + ".applescript"))
    real = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    if real != BASE_REV2[nombre]:
        raise Error("la copia de %s ya no es la de la revisión 2 (huella %s…, debía ser %s…)" % (nombre, real[:12], BASE_REV2[nombre][:12]))
    return texto


def guion_luz(clave):
    t = guion_base("control-luz-" + clave)
    viejo = "/mtmr/color/v2/acciones.sh"
    assert t.count(viejo) == 1
    return t.replace(viejo, "/mtmr/color/v3/acciones.sh")


def guion_muequito(p):
    t = condicionales(leer(os.path.join(AQUI, "plantillas", "muequito.applescript")), {"P1": p["p1"], "CLAUDES": p["registrar_claudes"]})
    return poner(t, {"PY": PY, "BARRA": p["barra"], "REGISTRAR": REGISTRAR, "ESPERA": p["muequito_ejecuciones"], "SEGUNDOS": 10,
                     "ESPERA_CLAUDES": p["claudes_ejecuciones"], "MINUTOS_CLAUDES": 10}, "muequito")


def guion_guardian(p):
    t = condicionales(leer(os.path.join(AQUI, "plantillas", "guardian.applescript")), {"P1": p["p1"]})
    return poner(t, {"PY": PY, "RAM": RAM, "ESPERA": p["guardian_ejecuciones"], "SEGUNDOS": 30}, "guardian")


def guion_ranura(n, p):
    t = leer(os.path.join(AQUI, "plantillas", "ranura-%d.applescript" % n))
    return poner(t, {"REFRESCO_S": formato_s(p["refresco_ranuras"]), "ETIQUETA_SITIO": p["sitio"]["etiqueta"], "MODO": MODO, "ACC": ACC,
                     "SEGUIDAS": p["seguidas_registro"], "REGISTRO_APP_S": formato_s(p["registro_app_s"])}, "ranura-%d" % n)


def guion_lugar(n, p):
    """El lugar n del panel Claudes: el de la revisión 2 con una sola diferencia, que llama a la copia de la v3 de claude-barra.py (o al original, si el dueño elige 'carpeta')."""
    t = guion_base("claudes-lugar-%d" % n)
    viejo = TB + "/scripts/claude-barra.py slot %d" % n
    assert t.count(viejo) == 1, "el lugar %d no llama a %s" % (n, viejo)
    return t.replace(viejo, p["barra"] + " slot %d" % n)


def guion_progreso(variante):
    return guion_base("principal-musica-progreso" if variante == "principal" else "musica-progreso-panel")


# ---------------------------------------------------------------- tabla: constructores de botones
def nombre_boton(accion, arg, lugar):
    """El nombre con que uso/registrar.py guarda un toque: acción, ':' y el argumento si lo hay, '.' y el lugar (letras, números y . _ : + -; hasta 40)."""
    return accion + ((":" + arg) if arg is not None else "") + "." + lugar


def acciones_json(lugar, accion, arg=None):
    args = [ACC, accion] + ([arg] if arg is not None else []) + [lugar]
    return [{"trigger": "singleTap", "action": "shellScript", "executablePath": "/bin/sh", "shellArguments": args}]


class Barra:
    """Una barra o un panel: sus elementos de MTMR y, aparte, el modelo de cada uno (ancho, textos posibles, nombres de los toques)."""

    def __init__(self, ruta, lugar, panel):
        self.ruta, self.lugar, self.panel = ruta, lugar, panel
        self.items, self.entradas, self.por_item = [], [], {}

    def agrega(self, item, clave, *, textos=(), con_icono=False, heredado=False, rev2=None, botones=(), por_modo=None, guion=None, extra=None):
        e = {"clave": "%s/%s" % (self.ruta, clave), "tipo": item["type"], "align": item.get("align", "center"),
             "ancho": ANCHO_CLOSE if item["type"] == "close" else item["width"], "fondo": item.get("background"), "refresco": item.get("refreshInterval"),
             "textos": list(textos), "con_icono": bool(con_icono), "heredado": bool(heredado), "rev2": rev2, "botones": list(botones),
             "por_modo": por_modo, "guion": guion}
        if item["type"] == "group":
            e["titulo"] = item["title"]
        if extra:
            e.update(extra)
        self.items.append(item)
        self.entradas.append(e)
        self.por_item[id(item)] = e


def esc():
    return {"type": "escape", "width": 48, "align": "left", "background": P["grafito"]}


def cerrar():
    return {"type": "close", "align": "left", "background": P["grafito"]}


def estatico(titulo, fondo, ancho, imagen=None, align="left", accion=None, lugar=None, arg=None):
    d = {"type": "staticButton", "title": titulo, "align": align, "width": ancho, "background": fondo}
    if imagen:
        d["image"] = src(imagen)
    if accion:
        d["actions"] = acciones_json(lugar, accion, arg)
    return d


def con_icono(imagen, fondo, ancho, align="left", accion=None, lugar=None, arg=None):
    return estatico("", fondo, ancho, imagen, align, accion, lugar, arg)


def osa(texto, ancho, fondo, refresco, *, align="left", imagen=None, etiquetas=None, accion=None, lugar=None, arg=None):
    d = {"type": "appleScriptTitledButton", "align": align, "width": ancho, "background": fondo, "refreshInterval": refresco, "source": {"inline": texto}}
    if imagen:
        d["image"] = src(imagen)
    if etiquetas:
        d["alternativeImages"] = {e: src(e) for e in etiquetas}
    if accion:
        d["actions"] = acciones_json(lugar, accion, arg)
    return d


def grupo(titulo, items, ancho):
    return {"type": "group", "title": titulo, "align": "left", "width": ancho, "items": items}


# ---------------------------------------------------------------- tabla: los paneles
def panel_claudes(p):
    b = Barra("claudes", "claudes", True)
    L = "claudes"
    # anchos: DISENO-V3.md §3.2 y §10.2. El botón 🎯 Goal mide 76 pt ('🎯 Goal' da 56.18 pt con AppKit: holgura 19.8; con los 72 pt de §10.2 serían 15.8, menos de 17) y entra
    # después de 'Opus 5.5'; los 4 lugares ceden su ancho más una separación de 8 pt: 176 → 155. Suma: 48 + 30 + 4 × 155 + 76 + 78 + 85 + 76 + 9 × 8 = 1085.
    # Con 'va' (un botón de 40 pt más y una separación de 8 más) los lugares quedan de 143. /clear y Cierre también aquí ya no caben: derivar() lo rechaza.
    if p["va"] == "claudes":
        w = dict(lugar=143, effort=76, model=78, opus=85, goal=76, va=40)
    else:
        w = dict(lugar=155, effort=76, model=78, opus=85, goal=76, va=0)
    b.agrega(esc(), "esc", heredado=True, rev2="2.0")
    b.agrega(cerrar(), "cerrar", heredado=True, rev2="2.1")
    muestras = ["✻ touchbar·2", "💤 notas·3", "✋ trabajo·5", "libre"]   # cómo se vería un lugar en cada estado (los nombres son de ejemplo; 'trabajo·5' es una sesión de la empresa)
    for n in range(1, 5):
        g = "claudes-lugar-%d" % n
        b.agrega(osa(guion_lugar(n, p), w["lugar"], P["coral"], 0.5, imagen="listo-1", etiquetas=MUEQUITO + ["vacio"], accion="ir-lugar", lugar=L, arg=str(n)),
                 "lugar%d" % n, textos=[muestras[n - 1]], con_icono=True, rev2="2.%d" % (n + 1),   # no heredado: el ancho ya no es el de la v2 (176)
                 botones=[nombre_boton("ir-lugar", str(n), L)], guion=g)
    b.agrega(estatico("/effort", P["coral"], w["effort"], accion="claude-effort", lugar=L), "effort", textos=["/effort"], botones=[nombre_boton("claude-effort", None, L)])
    b.agrega(estatico("/model", P["coral"], w["model"], accion="claude-model", lugar=L), "model", textos=["/model"], botones=[nombre_boton("claude-model", None, L)])
    b.agrega(estatico("Opus 5.5", P["coral"], w["opus"], accion="claude-opus", lugar=L), "opus", textos=["Opus 5.5"], botones=[nombre_boton("claude-opus", None, L)])
    b.agrega(estatico("🎯 Goal", P["coral"], w["goal"], accion="claude-goal", lugar=L), "goal", textos=["🎯 Goal"], botones=[nombre_boton("claude-goal", None, L)])
    if p["va"] == "claudes":
        b.agrega(estatico("va", P["coral"], w["va"], accion="claude-va", lugar=L), "va", textos=["va"], botones=[nombre_boton("claude-va", None, L)])
    return b


def panel_musica():
    b = Barra("control/musica", "musica", True)
    L = "musica"
    b.agrega(esc(), "esc", heredado=True, rev2="4.9.0")
    b.agrega(cerrar(), "cerrar", heredado=True, rev2="4.9.1")
    transporte = (("anterior", "musica-anterior", None, P["verde"], "4.9.2"), ("atras30", "musica-saltar", "-30", P["verde_osc"], "4.9.3"),
                  ("atras10", "musica-saltar", "-10", P["verde_osc"], "4.9.4"), ("playpause", "musica", None, P["verde"], "4.9.5"),
                  ("adelante10", "musica-saltar", "10", P["verde_osc"], "4.9.6"), ("adelante30", "musica-saltar", "30", P["verde_osc"], "4.9.7"),
                  ("siguiente", "musica-siguiente", None, P["verde"], "4.9.8"))
    for icono, acc, arg, fondo, r in transporte:
        b.agrega(con_icono(icono, fondo, 44, accion=acc, lugar=L, arg=arg), icono, con_icono=True, heredado=True, rev2=r, botones=[nombre_boton(acc, arg, L)])
    for g, prop, r in (("musica-aleatorio", "aleatorio", "4.9.9"), ("musica-repetir", "repetir", "4.9.10")):
        b.agrega(osa(guion_base(g), 44, P["verde_osc"], 3, imagen=prop + "-off", etiquetas=[prop + "-on", prop + "-off"], accion=g, lugar=L),
                 prop, con_icono=True, heredado=True, rev2=r, botones=[nombre_boton(g, None, L)], guion=g)
    b.agrega(con_icono("vol-menos", P["verde_osc"], 44, accion="musica-vol-menos", lugar=L), "vol-menos", con_icono=True, heredado=True, rev2="4.9.11",
             botones=[nombre_boton("musica-vol-menos", None, L)])
    b.agrega(con_icono("vol-mas", P["verde_osc"], 44, accion="musica-vol-mas", lugar=L), "vol-mas", con_icono=True, heredado=True, rev2="4.9.12",
             botones=[nombre_boton("musica-vol-mas", None, L)])
    b.agrega(estatico("Abrir", P["verde"], 64, accion="musica-abrir", lugar=L), "abrir", textos=["Abrir"], heredado=True, rev2="4.9.13",
             botones=[nombre_boton("musica-abrir", None, L)])
    b.agrega(osa(guion_base("musica-titulo"), 132, P["verde_pantalla"], 0.5, imagen="eq-play", etiquetas=ECO, accion="musica-titulo", lugar=L), "titulo",
             textos=["Ella Baila So", "Spotify", "Dar permiso"], con_icono=True, heredado=True, rev2="4.9.14", botones=[nombre_boton("musica-titulo", None, L)],
             guion="musica-titulo")
    b.agrega(osa(guion_progreso("panel"), 207, P["verde_pantalla"], 0.7, accion="musica-progreso", lugar=L), "progreso",
             textos=["1:47 ▮▮▮▮▮▮▯▯▯▯▯▯ 3:35"], heredado=True, rev2="4.9.15", botones=[nombre_boton("musica-progreso", None, L)], guion="musica-progreso-panel",
             extra={"contenido_rev2": 184.78})   # el peor caso medido con AppKit en la revisión 2 (DISENO-V2.md §3.3): la etiqueta real lleva espacios finos
    return b


def panel_mas():
    b = Barra("control/mas", "mas", True)
    L = "mas"
    b.agrega(esc(), "esc", heredado=True, rev2="4.10.0")
    b.agrega(cerrar(), "cerrar", heredado=True, rev2="4.10.1")
    # DISENO-V3.md §3.2: cada texto cede 9 pt (8 × 9 = 72 = Forzar 64 + una separación de 8); Forzar viene de la barra principal
    for titulo, acc, ancho, r in (("Mission Control", "mission-control", 127, "4.10.2"), ("🚀 Launchpad", "launchpad", 122, "4.10.3"),
                                  ("🖥 Escritorio", "escritorio", 110, "4.10.4"), ("🌌 Protector", "protector", 110, "4.10.5"),
                                  ("🌑 Apagar pantalla", "pantalla", 153, "4.10.6"), ("😴 Dormir", "dormir", 92, "4.10.7"), ("😀 Emoji", "emoji", 82, "4.10.8")):
        b.agrega(estatico(titulo, P["azul_gris"], ancho, accion=acc, lugar=L), acc, textos=[titulo], rev2=r, botones=[nombre_boton(acc, None, L)])
    b.agrega(estatico("Forzar", P["rojo"], 64, accion="forzar", lugar=L), "forzar", textos=["Forzar"], rev2="6", botones=[nombre_boton("forzar", None, L)])
    b.agrega({"type": "exitTouchbar", "title": "⏏ Salir", "width": 67, "align": "left", "background": P["salir"]}, "salir", textos=["⏏ Salir"], rev2="4.10.9")
    return b


def panel_capturas():
    b = Barra("control/capturas", "capturas", True)
    L = "capturas"
    b.agrega(esc(), "esc", heredado=True, rev2="5.0")
    b.agrega(cerrar(), "cerrar", heredado=True, rev2="5.1")
    for titulo, acc, fondo, ancho, icono, r in (
            ("Área", "cap-area", P["morado"], 62, None, "5.2"), ("📋 Área", "cap-area-portapapeles", P["morado_2"], 87, None, "5.3"),
            ("Ventana", "cap-ventana", P["morado"], 86, None, "5.4"), ("", "cap-ventana-portapapeles", P["morado_2"], 52, "portapapeles", "5.5"),
            ("Pantalla", "cap-pantalla", P["morado"], 84, None, "5.6"), ("", "cap-pantalla-portapapeles", P["morado_2"], 52, "portapapeles", "5.7"),
            ("🎥 Grabar", "cap-grabar", P["morado"], 103, None, "5.8"), ("📱 Touch Bar", "cap-touchbar", P["morado_3"], 124, None, "5.9"),
            ("📂 Carpeta", "cap-carpeta", P["morado_3"], 110, None, "5.10"), ("🖼 Última", "cap-ultima", P["morado_3"], 99, None, "5.11"),
            ("", "medidor-color", P["morado_3"], 52, "paleta", "5.12")):
        b.agrega(estatico(titulo, fondo, ancho, imagen=icono, accion=acc, lugar=L), acc, textos=[titulo] if titulo else [], con_icono=bool(icono), heredado=True,
                 rev2=r, botones=[nombre_boton(acc, None, L)])
    return b


def panel_control(musica, mas, capturas):
    b = Barra("control", "control", True)
    L = "control"
    b.agrega(esc(), "esc", heredado=True, rev2="4.0")
    b.agrega(cerrar(), "cerrar", heredado=True, rev2="4.1")
    # DISENO-V3.md §3.2: entra Capturas ▸ (128) y los anchos de la v2 ceden (íconos 72 → 52; Oscuro 135 → 115; Wi-Fi 115 → 99; Despierto 150 → 130)
    b.agrega({"type": "illuminationDown", "align": "left", "width": 52, "background": P["azul"]}, "luz-menos", con_icono=True, rev2="4.2")
    b.agrega({"type": "illuminationUp", "align": "left", "width": 52, "background": P["azul"]}, "luz-mas", con_icono=True, rev2="4.3")
    b.agrega(con_icono("silencio", P["azul"], 52, accion="silencio", lugar=L), "silencio", con_icono=True, rev2="4.4", botones=[nombre_boton("silencio", None, L)])
    for rotulo, clave, acc, ancho, r in (("Oscuro", "oscuro", "modo-oscuro", 115, "4.5"), ("Wi-Fi", "wifi", "wifi", 99, "4.6"), ("Despierto", "despierto", "despierto", 130, "4.7")):
        b.agrega(osa(guion_luz(clave), ancho, P["azul_osc"], 3, imagen="luz-off", etiquetas=["luz-on", "luz-off"], accion=acc, lugar=L), clave, textos=[rotulo],
                 con_icono=True, rev2=r, botones=[nombre_boton(acc, None, L)], guion="control-luz-" + clave)
    b.agrega(con_icono("candado", P["azul"], 52, accion="bloquear", lugar=L), "candado", con_icono=True, rev2="4.8", botones=[nombre_boton("bloquear", None, L)])
    b.agrega(grupo("🟩 Música ▸", musica.items, 120), "g-musica", textos=["🟩 Música ▸"], heredado=True, rev2="4.9")
    b.agrega(grupo("Más ▸", mas.items, 119), "g-mas", textos=["Más ▸"], heredado=True, rev2="4.10")
    b.agrega(grupo("🟪 Capturas ▸", capturas.items, 128), "g-capturas", textos=["🟪 Capturas ▸"], rev2="5")
    return b


def ranuras(p):
    """Las tres ranuras de la barra principal (DISENO-V3.md §2): para cada una, su ancho y qué dice y qué hace según la app que está al frente."""
    s = p["sitio"]
    return [
        {"n": 1, "ancho": 76, "textos": {"terminal": "/clear", "chrome": "📋 Área", "otra": "📋 Área"},
         "acciones": {"terminal": "claude-clear", "chrome": "cap-area-portapapeles", "otra": "cap-area-portapapeles"}},
        {"n": 2, "ancho": 74, "textos": {"terminal": "Cierre", "chrome": s["etiqueta"], "otra": "Chrome"},
         "acciones": {"terminal": "claude-cierre", "chrome": s["accion"], "otra": "ir-chrome"}},
        {"n": 3, "ancho": 59, "textos": None, "iconos": {"terminal": "ir-chrome", "chrome": "ir-terminal", "otra": "ir-terminal"},
         "acciones": {"terminal": "ir-chrome", "chrome": "ir-terminal", "otra": "ir-terminal"}},
    ]


def principal(p, claudes, control):
    b = Barra("principal", "barra", False)
    L = "barra"
    b.agrega(esc(), "esc", heredado=True, rev2="0")
    b.agrega(osa(guion_muequito(p), 124, P["coral"], 0.5, imagen="listo-1", etiquetas=MUEQUITO, accion="ir", lugar=L), "muequito", textos=["✻3 💤1"], con_icono=True,
             heredado=True, rev2="1", botones=[nombre_boton("ir", None, L)], guion="principal-muequito")
    b.agrega(grupo("🟧 Claudes ▸", claudes.items, 110), "g-claudes", textos=["🟧 Claudes ▸"], heredado=True, rev2="2")
    b.agrega(osa(guion_guardian(p), 100, P["pizarra"], 1, imagen="chip-ok", etiquetas=CHIPS, accion="liberar", lugar=L), "memoria", textos=["RAM OK", "Liberar"],
             con_icono=True, heredado=True, rev2="3", botones=[nombre_boton("liberar", None, L)], guion="principal-guardian", extra={"textos_error": ["RAM sin datos"]})
    b.agrega(grupo("🟦 Control ▸", control.items, 110), "g-control", textos=["🟦 Control ▸"], heredado=True, rev2="4")
    refresco = num(p["refresco_ranuras"])
    for r in ranuras(p):
        n = r["n"]
        por_modo = {m: {"texto": (r["textos"] or {}).get(m), "icono": (r.get("iconos") or {}).get(m), "boton": nombre_boton(r["acciones"][m], None, L)} for m in MODOS}
        botones = sorted({v["boton"] for v in por_modo.values()})
        g = "principal-ranura-%d" % n
        if n == 3:
            item = osa(guion_ranura(3, p), r["ancho"], p["color_ranuras"], refresco, align="center", imagen="ir-terminal", etiquetas=["ir-chrome", "ir-terminal"],
                       accion="ranura", lugar=L, arg="3")
            b.agrega(item, "ranura3", con_icono=True, botones=botones, por_modo=por_modo, guion=g)
        else:
            item = osa(guion_ranura(n, p), r["ancho"], p["color_ranuras"], refresco, align="center", accion="ranura", lugar=L, arg=str(n))
            b.agrega(item, "ranura%d" % n, textos=sorted(set(r["textos"].values())), botones=botones, por_modo=por_modo, guion=g)
    for icono, acc, arg, fondo, r in (("anterior", "musica-anterior", None, P["verde"], "7"), ("atras10", "musica-saltar", "-10", P["verde_osc"], "8"),
                                      ("playpause", "musica", None, P["verde"], "9"), ("adelante10", "musica-saltar", "10", P["verde_osc"], "10"),
                                      ("siguiente", "musica-siguiente", None, P["verde"], "11")):
        b.agrega(con_icono(icono, fondo, 40, align="center", accion=acc, lugar=L, arg=arg), icono, con_icono=True, heredado=True, rev2=r,
                 botones=[nombre_boton(acc, arg, L)])
    b.agrega(osa(guion_progreso("principal"), 136, P["verde_pantalla"], 0.7, align="center", accion="musica-progreso", lugar=L), "progreso", textos=["1:47 ▮▮▮▮▯▯▯▯"],
             heredado=True, rev2="12", botones=[nombre_boton("musica-progreso", None, L)], guion="principal-musica-progreso",
             extra={"contenido_rev2": 112.52})
    return b


# ---------------------------------------------------------------- armado
def construir(p):
    musica, mas, capturas = panel_musica(), panel_mas(), panel_capturas()
    control = panel_control(musica, mas, capturas)
    claudes = panel_claudes(p)
    raiz = principal(p, claudes, control)
    barras = [raiz, claudes, control, musica, mas, capturas]
    por_item = {}
    for b in barras:
        por_item.update(b.por_item)

    def recorre(items, pref):   # la ruta de cada elemento dentro del JSON, para cruzar el modelo con el preset
        for i, it in enumerate(items):
            por_item[id(it)]["ruta_json"] = pref + str(i)
            if it.get("type") == "group":
                recorre(it["items"], pref + str(i) + ".")
    recorre(raiz.items, "")
    return barras


def suma_barra(entradas, panel, sep_panel=SEP_PANEL):
    """Fin del último marco según el modelo: izquierda con 8 pt (o sep_panel en un panel), el centro empieza 8 pt después y lleva 1 pt entre sus botones."""
    sep = sep_panel if panel else SEP_PRINCIPAL
    izq = [e["ancho"] for e in entradas if e["align"] == "left"]
    cen = [e["ancho"] for e in entradas if e["align"] == "center"]
    if panel and cen:
        raise Error("un panel con botones al centro: el modelo no lo cubre")
    x = sum(izq) + sep * max(len(izq) - 1, 0)
    if cen:
        x += SEP_PRINCIPAL + sum(cen) + SEP_CENTRO * (len(cen) - 1)
    return x


def texto_json(datos):
    return json.dumps(datos, ensure_ascii=False, indent=2) + "\n"


ENCABEZADO_BARRA = '''"""Sesiones de Claude Code en la Touch Bar (MTMR; BetterTouchTool con --json).

COPIA DE LA V3 de scripts/claude-barra.py (el original tiene candado y la huella %s…: no se toca). La arma herramientas/armar_v3.py; no se edita a mano.
Dos cambios respecto al original. 1) Si la carpeta de una sesión o su ámbito son de la empresa (el filtro de 'empresa' de uso/uso_nucleo.py, importado: su
lista no se copia), el lugar muestra 'trabajo·<número de terminal>' en lugar de la carpeta; las demás carpetas se ven igual. Si el filtro no se puede cargar
no se sabe qué es de la empresa y no se muestra ninguna carpeta: todas salen como 'sesión·<número de terminal>'. Regla del dueño: nada de la empresa entra a
la barra. CLAUDE_BARRA_USO (la carpeta de uso_nucleo.py) existe solo para pruebas, igual que CLAUDE_ESTADO_DIR. 2) DIR_ICONOS sigue siendo scripts/iconos
(solo el modo --json, el de BetterTouchTool, usa esos íconos): una ruta absoluta, no una carpeta iconos/ junto a esta copia.
'''

FUNCIONES_BARRA = '''_filtro = []


def filtro_empresa():
    """uso/uso_nucleo.py (el filtro de 'empresa' del contador), importado una sola vez; None si no se puede cargar."""
    if not _filtro:
        try:
            carpeta = os.environ.get("CLAUDE_BARRA_USO") or "@USO@"
            sys.path.append(os.path.abspath(carpeta))   # al final: nada de esa carpeta puede tapar a la biblioteca estándar
            import uso_nucleo
            if not (callable(uso_nucleo.menciona_empresa) and callable(uso_nucleo._ambito)):
                raise TypeError("uso_nucleo no trae el filtro")
            _filtro.append(uso_nucleo)
        except Exception as error:   # no carga (archivo borrado, con un error...): la barra no debe mostrar nada que pueda ser de la empresa
            aviso("no pude cargar el filtro de la empresa (%s); no muestro ninguna carpeta" % type(error).__name__)
            _filtro.append(None)
    return _filtro[0]


def nombre_oculto(sesion):
    """None si la carpeta se puede mostrar; si no, lo que se muestra en su lugar: 'trabajo·<terminal>' para la empresa (la carpeta se juzga entera,
    no recortada a 12 letras) y 'sesión·<terminal>' si el filtro no carga."""
    filtro = filtro_empresa()
    if filtro is None:
        rotulo = "sesión"
    elif filtro.menciona_empresa(sesion["carpeta"]) or filtro._ambito(sesion["ambito"]) == "empresa":
        rotulo = "trabajo"
    else:
        return None
    m = RE_TTY.fullmatch(sesion["tty"])
    numero = str(int(m.group(1))) if m else "?"
    return rotulo[:MAX_CARPETA - len(numero) - 1] + "·" + numero


def texto_sesion(sesion, repetida=False):
    """Ícono y carpeta; si otra sesión tiene la misma carpeta, se agrega el número de su terminal. Si es de la empresa (v3): 'trabajo·<terminal>' en lugar de la carpeta."""
    oculto = nombre_oculto(sesion)
    if oculto is not None:
        return (ICONOS[sesion["estado"]] + " " + oculto).rstrip()
    carpeta = carpeta_corta(sesion["carpeta"])
'''


def claude_barra_v3():
    """La copia propia de la v3 de scripts/claude-barra.py: el original (se comprueba su huella) con un solo cambio, que el panel Claudes no muestre la
    carpeta de una sesión de la empresa. Cada reemplazo se comprueba una sola vez; si el original cambia, se detiene."""
    with open(BARRA_ORIGINAL, "rb") as f:
        crudo = f.read()
    real = hashlib.sha256(crudo).hexdigest()
    if real != HUELLA_BARRA_ORIGINAL:
        raise Error("scripts/claude-barra.py ya no es el original que copió la v3 (huella %s…, debía ser %s…): revisa qué cambió y actualiza HUELLA_BARRA_ORIGINAL"
                    % (real[:12], HUELLA_BARRA_ORIGINAL[:12]))
    texto = crudo.decode("utf-8")

    def una(viejo, nuevo):
        nonlocal texto
        if texto.count(viejo) != 1:
            raise Error("claude-barra.py: se esperaba una vez %r y está %d veces" % (viejo[:60], texto.count(viejo)))
        texto = texto.replace(viejo, nuevo)

    una('"""Sesiones de Claude Code en la Touch Bar (MTMR; BetterTouchTool con --json).\n', ENCABEZADO_BARRA % HUELLA_BARRA_ORIGINAL[:8])
    una('DIR_ICONOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iconos")\n',
        'DIR_ICONOS = "%s/scripts/iconos"   # v3: los de scripts/iconos, como en el original (ruta absoluta, como las demás del proyecto)\n' % (TB))
    una('''def texto_sesion(sesion, repetida=False):
    """Ícono y carpeta; si otra sesión tiene la misma carpeta, se agrega el número de su terminal."""
    carpeta = carpeta_corta(sesion["carpeta"])
''', FUNCIONES_BARRA.replace("@USO@", TB + "/uso"))
    return texto


def acciones_sh(p):
    t = leer(os.path.join(AQUI, "plantillas", "acciones.sh.in"))
    s = p["sitio"]
    caso_va = ("    claude-va)         if confirmar_doble claude-va 'va' forzar; then claude_teclear 'va' no; fi ;;   # escribe 'va'; siempre pide dos toques"
               if p["va"] == "claudes" else None)
    caso_sitio = "    %s) abrir_sitio '%s' ;;   # Chrome con el perfil personal; sin perfil fijado avisa y no abre nada" % (s["accion"], s["url"])
    for marca, contenido in (("@CASO_VA@", caso_va), ("@CASO_SITIO@", caso_sitio)):
        patron = re.compile(r"^[ \t]*%s\n" % re.escape(marca), re.M)
        assert len(patron.findall(t)) == 1, marca
        t = patron.sub(lambda m: (contenido + "\n") if contenido else "", t)
    viejo = '$casa/touchbar/scripts/claude-barra.py'
    assert t.count(viejo) == 1, "ir-lugar ya no llama a scripts/claude-barra.py"
    if p["nombres_de_sesiones"] == "trabajo":
        t = t.replace(viejo, '$aqui/claude-barra.py')   # ir-lugar llama a la copia de la v3, que vive junto a acciones.sh
    return poner(t, {"ACC": ACC, "CANDADO_S": formato_s(p["candado_s"]), "PERFIL_CHROME": p["perfil_chrome"], "SITIO_ACCION": s["accion"], "SITIO_ROTULO": s["etiqueta"],
                     "DOBLE_TOQUE": 1 if p["doble_toque"] else 0, "DOBLE_S": formato_s(p["doble_toque_s"]), "REGISTRO_APP_S": formato_s(p["registro_app_s"]),
                     "REFRESCO_S": formato_s(p["refresco_ranuras"]), "CLAUDE_VA_TITULO": ", claude-va" if p["va"] == "claudes" else ""}, "acciones.sh")


def guiones_del_preset(items, barras):
    """{nombre del guion: texto}, en el orden del preset: el texto sale del propio elemento de MTMR, el nombre del modelo."""
    nombre_por_ruta = {e["ruta_json"]: e["guion"] for b in barras for e in b.entradas if e["guion"]}
    salida = {}

    def recorre(lista, pref):
        for i, it in enumerate(lista):
            ruta = pref + str(i)
            if it.get("type") == "appleScriptTitledButton":
                nombre = nombre_por_ruta[ruta]
                assert nombre not in salida, "guion repetido: " + nombre
                salida[nombre] = it["source"]["inline"]
            if it.get("type") == "group":
                recorre(it["items"], ruta + ".")
    recorre(items, "")
    return salida


def todo(p):
    """Todo lo que se escribe: ({ruta relativa: texto}, barras, parámetros ya derivados)."""
    p = derivar(p)
    barras = construir(p)
    raiz = barras[0]
    for b in barras:
        total = suma_barra(b.entradas, b.panel)
        if total != ANCHO:
            raise Error("%s suma %d pt y no %d" % (b.ruta, total, ANCHO))
    nombres = []
    for b in barras:
        for e in b.entradas:
            nombres.extend(n for n in e["botones"] if n not in nombres)
    barra = claude_barra_v3() if p["nombres_de_sesiones"] == "trabajo" else None
    modelo = {"version": "v3", "ancho_barra": ANCHO, "parametros": {k: v for k, v in p.items() if k != "sitio"}, "sitio": p["sitio"],
              "ram": {"guardian": RAM, "liberar": RAM_LIBERAR},
              "claude_barra": {"modo": p["nombres_de_sesiones"], "usa": p["barra"], "huella_original": HUELLA_BARRA_ORIGINAL,
                               "copia": BARRA if barra else None, "huella_copia": hashlib.sha256(barra.encode("utf-8")).hexdigest() if barra else None},
              "barras": [{"ruta": b.ruta, "lugar": b.lugar, "panel": b.panel, "botones": b.entradas} for b in barras]}
    archivos = {"items-v3.json": texto_json(raiz.items), "universo-v3.json": texto_json([[ACC, n] for n in nombres]),
                "modelo-v3.json": texto_json(modelo), "acciones.sh": acciones_sh(p)}
    if barra:
        archivos["claude-barra.py"] = barra
    for nombre, texto in guiones_del_preset(raiz.items, barras).items():
        archivos["guiones/%s.applescript" % nombre] = texto
    return archivos, barras, p


def escribir(archivos, carpeta):
    os.makedirs(os.path.join(carpeta, "guiones"), exist_ok=True)
    previos = {"guiones/" + n for n in os.listdir(os.path.join(carpeta, "guiones")) if n.endswith(".applescript")}
    for sobra in sorted(previos - set(archivos)):
        os.remove(os.path.join(carpeta, sobra))
    if "claude-barra.py" not in archivos and os.path.exists(os.path.join(carpeta, "claude-barra.py")):
        os.remove(os.path.join(carpeta, "claude-barra.py"))   # con nombres_de_sesiones = carpeta no hay copia: la que quedó de antes sobra
    for ruta, texto in archivos.items():
        destino = os.path.join(carpeta, ruta)
        with open(destino, "w", encoding="utf-8") as f:
            f.write(texto)
        os.chmod(destino, 0o644)


def comprobar(archivos, carpeta):
    malos = []
    for ruta, texto in archivos.items():
        try:
            if leer(os.path.join(carpeta, ruta)) != texto:
                malos.append("%s: distinto de lo que arma la tabla" % ruta)
        except OSError:
            malos.append("%s: no existe" % ruta)
    if "claude-barra.py" not in archivos and os.path.exists(os.path.join(carpeta, "claude-barra.py")):
        malos.append("claude-barra.py: sobra (los nombres de las sesiones son los de la carpeta: se usa el original)")
    guiones = os.path.join(carpeta, "guiones")
    if os.path.isdir(guiones):
        malos.extend("guiones/%s: sobra" % n for n in sorted(os.listdir(guiones)) if n.endswith(".applescript") and "guiones/" + n not in archivos)
    return malos


def main(argv):
    ap = argparse.ArgumentParser(prog="armar_v3.py", description="Arma la Touch Bar v3 desde una sola tabla.")
    ap.add_argument("--salida", default=DIR_V3)
    ap.add_argument("--comprobar", action="store_true")
    ap.add_argument("--refresco", type=float)
    ap.add_argument("--sin-p1", action="store_true")
    ap.add_argument("--clear-cierre-en-claudes", action="store_true")
    ap.add_argument("--va", choices=("no", "claudes"))
    ap.add_argument("--chrome-ranura2", choices=sorted(SITIOS))
    ap.add_argument("--registrar-claudes", action="store_true")
    ap.add_argument("--doble-toque", action="store_true")
    ap.add_argument("--perfil-chrome")
    ap.add_argument("--nombres-sesiones", choices=("trabajo", "carpeta"))
    ap.add_argument("--candado", type=float)
    ap.add_argument("--registro-app", type=float)
    a = ap.parse_args(argv)
    p = dict(PARAMETROS)
    if a.refresco is not None:
        p["refresco_ranuras"] = num(a.refresco)
    if a.sin_p1:
        p["p1"] = False
    if a.clear_cierre_en_claudes:
        p["clear_cierre_en_claudes"] = True
    if a.va:
        p["va"] = a.va
    if a.chrome_ranura2:
        p["chrome_ranura2"] = a.chrome_ranura2
    if a.registrar_claudes:
        p["registrar_claudes"] = True
    if a.doble_toque:
        p["doble_toque"] = True
    if a.perfil_chrome is not None:
        p["perfil_chrome"] = a.perfil_chrome
    if a.nombres_sesiones:
        p["nombres_de_sesiones"] = a.nombres_sesiones
    if a.candado is not None:
        p["candado_s"] = a.candado
    if a.registro_app is not None:
        p["registro_app_s"] = num(a.registro_app)
    try:
        archivos, barras, _ = todo(p)
    except Error as e:
        sys.stderr.write("armar_v3: %s\n" % e)
        return 2
    for b in barras:
        print("%-16s %2d botones  suma %4d pt de %d" % (b.ruta, len(b.entradas), suma_barra(b.entradas, b.panel), ANCHO))
    if a.comprobar:
        malos = comprobar(archivos, a.salida)
        for m in malos:
            print("DISTINTO  ", m)
        print("comprobar: %s" % ("todo coincide con la tabla" if not malos else "%d diferencia(s)" % len(malos)))
        return 1 if malos else 0
    escribir(archivos, a.salida)
    print("escrito en %s: %s y %d guiones" % (a.salida, ", ".join(sorted(k for k in archivos if "/" not in k)), sum(1 for k in archivos if k.startswith("guiones/"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
