#!/usr/bin/python3
"""Valida la Touch Bar v3 como la leería MTMR 0.27 y contra las reglas del diseño (DISENO-V3.md). Solo lee: no escribe nada y no manda eventos a ninguna app.

Uso: /usr/bin/python3 -B -I validar_v3.py [--detalle] [--sep-panel N] [--medidor <programa>] [--rev2 <items-v2.json de la revisión 2>] [--carpeta <v3>]
  --detalle       además lista la holgura de cada botón (no solo los que están por debajo de la meta)
  --sin-pruebas-barra   no corre probar_claude_barra_v3.py (solo lo usan las pruebas del propio validador, para no repetirlo decenas de veces)
  --sep-panel N   separación entre botones de un panel (8 por omisión: SUPUESTO 1, la pone el sistema y se mide en vivo). Con otra, dice cuánto se
                  pasa o falta cada panel
  --medidor       un medir-glifos ya compilado; si no, compila herramientas/medir-glifos.swift en una carpeta temporal (≈ 5 s, con nice -n 15)
  --rev2          la revisión 2 (por omisión, la de v2/revisiones/rev-2): compara cada botón heredado y lista lo que cambió
Lee de la carpeta v3: items-v3.json, modelo-v3.json, universo-v3.json, acciones.sh, guiones/ e iconos/.

Qué comprueba (cada una sale como OK, AVISO o ERROR):
  1. estructura del preset como la lee MTMR (tipos, anchos, alineaciones, íconos PNG de 48 x 48, acciones solo por acciones.sh con el lugar al final);
  2. 1085 pt en la barra y en cada panel, con el modelo de anchos del diseño (y dónde cae cada botón de la barra principal);
  3. holgura del texto medida con AppKit a 15 pt (la letra de MTMR): 19 pt o más (mínimo 17) en cada texto posible de cada botón;
  4. guiones: compilan con osacompile (no se guarda nada), ninguno devuelve "", cada 'do shell script' va detrás de su cuenta de 3 s;
  5. acciones.sh: sintaxis, que tenga cada acción que llama el preset y cada una que resuelven las ranuras (y que coincidan con la tabla);
  6. universo-v3.json: los nombres que registrará uso/registrar.py, en el formato que lee uso/revisar-uso.py;
  7. nada de la empresa en el preset ni en acciones.sh (el filtro de uso/uso_nucleo.py, importado: su lista no se copia), tampoco en los guiones, el modelo,
     el universo ni las salidas de prueba guardadas en registro/;
  8. claude-barra.py de la v3 (el panel Claudes no muestra la carpeta de una sesión de la empresa): es la copia que arma la tabla, la usan el preset y
     acciones.sh, y sus pruebas con estados falsos (probar_claude_barra_v3.py) pasan sin que ninguna salida mencione un término de la empresa;
  9. contraste del texto blanco, rutas, perfil de Chrome y, si se pide, la comparación con la revisión 2;
 10. el botón 🎯 Goal: prompts/goal.md existe, no está vacío ni pasa de 8 KB (8,192 bytes) y no menciona la empresa; pegar.applescript (el guion que lo pega con ⌘V y devuelve
     el portapapeles) compila, solo teclea ⌘V y se niega a tocar el portapapeles general en simulación; acciones.sh lo llama desde claude-goal;
 11. ram.py: la lectura del guardián de memoria (cada 30 s, el título del botón) sigue con el original de scripts/ (la copia de la v3 cuesta de 11 a 20 ms más de CPU por llamada)
     y SOLO 'liberar' usa la copia de la v3 (mtmr/color/v3/ram.py); modelo-v3.json lo dice igual. Si la copia todavía no existe lo marca como PENDIENTE (aviso, no error); si existe, que compile.
"""
import base64
import hashlib
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
DIR_V3 = os.path.dirname(AQUI)
CASA = "__CASA__"
TB = CASA + "/touchbar"
ACC = TB + "/mtmr/color/v3/acciones.sh"
RAM_ORIGINAL = TB + "/scripts/ram.py"           # lo que llama el guardián cada 30 s (el título del botón): la copia de la v3 cuesta de 11 a 20 ms más de CPU por llamada
RAM_V3 = TB + "/mtmr/color/v3/ram.py"          # la copia propia de la v3 (DISENO-V3.md §10.1): SOLO la usa 'liberar'. La escribe otro ayudante: si aún no existe, el validador la marca PENDIENTE
GOAL_MAX_BYTES = 8192                           # 8 KB: lo que pasa de aquí, acciones.sh se niega a pegarlo
PY_CACHE = CASA + "/Library/Caches/com.apple.python"
REV2 = TB + "/mtmr/color/v2/revisiones/rev-2/items-v2.json"
ANCHO_BARRA = 1085
SEP_PRINCIPAL, SEP_CENTRO = 8, 1
HOLGURA_META, HOLGURA_MINIMA = 19, 17
PT_ICONO, PT_ENTRE = 24, 5            # contenido de un botón con ícono y texto: ícono 24 + 5 pt + texto (DISENO-V3.md §3.2)
LUGARES = ("barra", "claudes", "control", "musica", "mas", "capturas")

PREDEFINIDOS = {"escape", "delete", "brightnessUp", "brightnessDown", "illuminationUp", "illuminationDown", "volumeDown", "volumeUp",
                "mute", "previous", "play", "next", "sleep", "displaySleep", "exitTouchbar", "close"}
TIPOS = {"staticButton", "appleScriptTitledButton", "shellScriptTitledButton", "timeButton", "battery", "dock", "volume", "brightness",
         "weather", "yandexWeather", "currency", "inputsource", "music", "group", "nightShift", "dnd", "pomodoro", "network", "darkMode",
         "swipe", "upnext"}
PROHIBIDOS = {"weather", "yandexWeather", "currency", "upnext", "music", "dnd", "swipe", "network", "nightShift", "darkMode", "brightness",
              "volume", "dock", "battery", "timeButton", "inputsource", "pomodoro"}
ALINEACIONES = {"left", "center", "right"}
DISPARADORES = {"singleTap", "doubleTap", "tripleTap", "longTap"}

resultados = []   # (nivel, sección, texto)


def reporta(nivel, seccion, texto):
    resultados.append((nivel, seccion, texto))


def ok(seccion, texto):
    reporta("OK", seccion, texto)


def aviso(seccion, texto):
    reporta("AVISO", seccion, texto)


def error(seccion, texto):
    reporta("ERROR", seccion, texto)


def es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def cargar_modulo(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- color y contraste (como validar_v2)
def hex_color(texto):
    h = "".join(c for c in texto if c.isalnum())
    if len(h) not in (3, 6, 8) or not all(c in "0123456789abcdefABCDEF" for c in h):
        return None
    v = int(h, 16)
    if len(h) == 3:
        return ((v >> 8) * 17, (v >> 4 & 15) * 17, (v & 15) * 17)
    if len(h) == 6:
        return (v >> 16, v >> 8 & 255, v & 255)
    return (v >> 16 & 255, v >> 8 & 255, v & 255)


def luminancia(rgb):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste_con_blanco(rgb):
    return 1.05 / (luminancia(rgb) + 0.05)


# ---------------------------------------------------------------- 1. estructura del preset
def revisar_imagen(src, ruta):
    if not isinstance(src, dict) or not isinstance(src.get("base64"), str):
        error("estructura", "%s: la imagen debe ser un objeto con base64 (este preset no usa filePath)" % ruta)
        return
    try:
        datos = base64.b64decode(src["base64"], validate=True)
    except ValueError:
        error("estructura", "%s: base64 inválido" % ruta)
        return
    if datos[:8] != b"\x89PNG\r\n\x1a\n":
        error("estructura", "%s: no es un PNG" % ruta)
        return
    ancho, alto, prof, tipo = struct.unpack(">IIBB", datos[16:26])
    if (ancho, alto) != (48, 48) or tipo != 6 or prof != 8:
        error("estructura", "%s: el PNG debe ser RGBA de 48x48 y es %dx%d tipo %d profundidad %d" % (ruta, ancho, alto, tipo, prof))


def acciones_del_script(texto):
    """Los nombres de acción que atiende acciones.sh: las etiquetas del case de la función despachar."""
    ini = texto.index("despachar() {")
    fin = texto.index("\n}\n", ini)
    nombres = set()
    for m in re.finditer(r"^    ([a-z0-9|-]+)\)", texto[ini:fin], re.M):
        nombres |= set(m.group(1).split("|"))
    return nombres


def revisar_accion(a, ruta, existentes, lugar_barra, usadas):
    if not isinstance(a, dict):
        error("estructura", "%s: cada acción es un objeto" % ruta)
        return None
    if a.get("trigger") not in DISPARADORES:
        error("estructura", "%s.trigger: obligatorio, uno de %s" % (ruta, sorted(DISPARADORES)))
    if a.get("action") != "shellScript":
        error("estructura", "%s: toda acción pasa por acciones.sh (shellScript) para que un fallo nunca quede mudo" % ruta)
        return None
    if a.get("executablePath") != "/bin/sh":
        error("estructura", "%s: executablePath debe ser /bin/sh" % ruta)
    args = a.get("shellArguments")
    if not (isinstance(args, list) and len(args) >= 3 and all(isinstance(x, str) for x in args) and args[0] == ACC):
        error("estructura", "%s: shellArguments debe ser [%s, <acción>, ..., <lugar>]" % (ruta, ACC))
        return None
    if args[-1] not in LUGARES:
        error("estructura", "%s: el último argumento debe ser el lugar (%s) y es %r" % (ruta, "/".join(LUGARES), args[-1]))
        return None
    if lugar_barra and args[-1] != lugar_barra:
        error("estructura", "%s: el lugar es %r y este botón está en %r" % (ruta, args[-1], lugar_barra))
    if args[1] not in existentes:
        error("acciones", "%s: acciones.sh no tiene la acción %r" % (ruta, args[1]))
    usadas.add(args[1])
    return args[1:]


contrastes = []
guiones_vistos = []   # (ruta, item)


def revisar_item(item, ruta, profundidad, existentes, usadas, lugar_de):
    if not isinstance(item, dict):
        error("estructura", "%s: cada elemento es un objeto" % ruta)
        return
    tipo = item.get("type")
    if not isinstance(tipo, str):
        error("estructura", "%s.type: obligatorio y de texto" % ruta)
        return
    for a in item.get("actions") or []:
        revisar_accion(a, ruta + ".actions", existentes, lugar_de(ruta), usadas)
    if "width" in item and not es_numero(item["width"]):
        error("estructura", "%s.width: debe ser número" % ruta)
    if "image" in item:
        revisar_imagen(item["image"], ruta + ".image")
    for k, v in (item.get("alternativeImages") or {}).items():
        revisar_imagen(v, "%s.alternativeImages.%s" % (ruta, k))
    if "align" in item and item["align"] not in ALINEACIONES:
        error("estructura", "%s.align: debe ser left, center o right" % ruta)
    if "bordered" in item:
        error("estructura", "%s.bordered: no se usa (con background MTMR dibuja siempre el bisel de color)" % ruta)
    if "title" in item and not isinstance(item["title"], str):
        error("estructura", "%s.title: debe ser texto" % ruta)
    if isinstance(item.get("title"), str) and item["title"] and tipo != "group" and ord(item["title"][-1]) > 0xFFFF:
        error("estructura", "%s.title %r termina en un emoji fuera del plano básico: MTMR 0.27 lo dibuja vacío" % (ruta, item["title"]))
    if tipo == "group" and "width" not in item:
        error("estructura", "%s: el '▸' %r debe llevar width explícito" % (ruta, item.get("title")))
    fondo = item.get("background")
    if fondo is not None:
        rgb = hex_color(fondo) if isinstance(fondo, str) else None
        if rgb is None:
            error("estructura", "%s.background: no es un color de 3, 6 u 8 dígitos hexadecimales: MTMR lo ignora sin avisar" % ruta)
        else:
            lleva_texto = bool(item.get("title")) or tipo in ("appleScriptTitledButton", "shellScriptTitledButton", "group")
            c = contraste_con_blanco(rgb)
            if c < (4.5 if lleva_texto else 3.0):
                error("contraste", "%s: el texto blanco tiene contraste %.2f:1 con %s (mínimo %.1f:1)" % (ruta, c, fondo, 4.5 if lleva_texto else 3.0))
            contrastes.append((ruta, fondo, c))
    if tipo in PREDEFINIDOS:
        if tipo == "exitTouchbar" and profundidad < 2:
            error("estructura", "%s: Salir va escondido en Control ▸ Más, no en la barra principal ni en un panel de primer nivel" % ruta)
        return
    if tipo not in TIPOS:
        error("estructura", "%s.type: tipo %r no existe en MTMR 0.27" % (ruta, tipo))
        return
    if tipo in PROHIBIDOS:
        error("estructura", "%s.type: %s no se usa en este diseño" % (ruta, tipo))
    if tipo == "shellScriptTitledButton":
        error("estructura", "%s: no se usan botones de shell (su fondo solo admite los colores ANSI)" % ruta)
    if tipo == "appleScriptTitledButton":
        if not isinstance(item.get("source"), dict) or not isinstance(item["source"].get("inline"), str):
            error("estructura", "%s.source: obligatorio, con inline" % ruta)
        else:
            guiones_vistos.append((ruta, item))
    elif tipo == "staticButton":
        if not isinstance(item.get("title"), str):
            error("estructura", "%s.title: staticButton exige title" % ruta)
    elif tipo == "group":
        sub = item.get("items")
        if not isinstance(sub, list):
            error("estructura", "%s.items: group exige items" % ruta)
            return
        if profundidad >= 2:
            error("estructura", "%s: grupos dentro de grupos de grupos: no se usan" % ruta)
        tipos = [s.get("type") for s in sub if isinstance(s, dict)]
        for obligatorio in ("close", "escape"):
            if obligatorio not in tipos:
                error("estructura", "%s: el panel %r no tiene %r" % (ruta, item.get("title"), obligatorio))
        for i, s in enumerate(sub):
            revisar_item(s, "%s.%d" % (ruta, i), profundidad + 1, existentes, usadas, lugar_de)


def textos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, list):
        for v in valor:
            yield from textos(v)
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if k != "base64":
                yield from textos(v)


def revisar_textos_del_preset(datos):
    for t in textos(datos):
        for patron in (r"(^|[;&|\s/])top(\s|$)", r"\bsudo\b", r"\bcurl\b", r"\bwget\b", r"https?:", r"\bnc\b", r"\bssh\b"):
            if re.search(patron, t):
                error("estructura", "un texto del preset contiene %s: %s" % (patron, t[:60]))
        if "~" in t and "/" in t:
            error("estructura", "ruta con ~ (todo va con ruta absoluta): %s" % t[:60])
        for ruta in re.findall(r"/Users/[^\s\"']+", t):
            if not ruta.startswith((TB + "/", PY_CACHE)):
                error("estructura", "ruta fuera de touchbar/: %s" % ruta)


# ---------------------------------------------------------------- 2. anchos
def ancho_de(it):
    return 30 if it.get("type") == "close" else it["width"]


def modelo_de_anchos(items, panel, sep_panel):
    """Devuelve (fin del último marco, [(x, ancho) de cada elemento en orden de aparición izquierda → centro])."""
    sep = sep_panel if panel else SEP_PRINCIPAL
    izq = [i for i in items if i.get("align", "center") == "left"]
    cen = [i for i in items if i.get("align", "center") == "center"]
    der = [i for i in items if i.get("align", "center") == "right"]
    marcos, x = [], 0
    for k, i in enumerate(izq):
        marcos.append((i, x, ancho_de(i)))
        x += ancho_de(i) + sep
    if cen or der:
        if not izq:
            x = 0
        for k, i in enumerate(cen):
            marcos.append((i, x, ancho_de(i)))
            x += ancho_de(i) + (SEP_CENTRO if k < len(cen) - 1 else 0)
        fin = x
        if der:
            fin += SEP_PRINCIPAL
            for k, i in enumerate(der):
                marcos.append((i, fin, ancho_de(i)))
                fin += ancho_de(i) + (SEP_PRINCIPAL if k < len(der) - 1 else 0)
        return fin, marcos
    return x - sep, marcos


def recorre_barras(items, ruta):
    """Cada barra o panel: (ruta de la barra, lista de elementos). La ruta es 'principal', 'claudes', 'control', 'control/musica'..."""
    yield ruta, items
    for it in items:
        if isinstance(it, dict) and it.get("type") == "group":
            nombre = re.sub(r"[^\wáéíóúñ]+", " ", it["title"], flags=re.U).strip().split()[0].lower()
            nombre = {"música": "musica", "más": "mas"}.get(nombre, nombre)
            yield from recorre_barras(it["items"], (ruta + "/" if ruta != "principal" else "") + nombre)


# ---------------------------------------------------------------- 3. medidas con AppKit
def compilar_medidor(medidor_dado):
    if medidor_dado:
        return medidor_dado, None
    tmp = tempfile.mkdtemp(prefix="medir-v3-")
    destino = os.path.join(tmp, "medir-glifos")
    r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/swiftc", "-O", os.path.join(AQUI, "medir-glifos.swift"), "-o", destino],
                       capture_output=True, text=True)
    if r.returncode != 0:
        error("holgura", "no pude compilar medir-glifos.swift: %s" % r.stderr.strip()[:200])
        return None, tmp
    return destino, tmp


def medir(medidor, cadenas):
    cadenas = sorted(set(cadenas))
    if not cadenas:
        return {}
    r = subprocess.run([medidor] + cadenas, capture_output=True, text=True)
    lineas = r.stdout.strip("\n").split("\n")
    if r.returncode != 0 or len(lineas) != len(cadenas):
        error("holgura", "medir-glifos devolvió %d líneas para %d textos (código %d)" % (len(lineas), len(cadenas), r.returncode))
        return {}
    return {c: float(l.split()[0]) for c, l in zip(cadenas, lineas)}


# ---------------------------------------------------------------- 4. guiones
def compila(texto, nombre):
    with tempfile.TemporaryDirectory() as d:
        fuente = os.path.join(d, "g.applescript")
        with open(fuente, "w", encoding="utf-8") as f:
            f.write(texto)
        r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/osacompile", "-o", os.path.join(d, "g.scpt"), fuente], capture_output=True)
        if r.returncode != 0:
            error("guiones", "%s no compila: %s" % (nombre, r.stderr.decode("utf-8", "replace").strip().replace(d, "<carpeta temporal>")))
            return False
    return True


def cuentas_de_do_shell(guion, intervalo):
    """Para cada 'do shell script': (línea, cuenta que lo protege, segundos entre dos corridas) o None si no tiene cuenta."""
    lineas = guion.split("\n")
    salida = []
    for n, linea in enumerate(lineas):
        if "do shell script" not in linea or linea.strip().startswith("--"):
            continue
        guarda = None
        for k in range(n - 1, -1, -1):
            m = re.match(r"\s*if\s+(\w+)\s*(<=\s*0|is\s+(\d+))\b", lineas[k])
            if m:
                guarda = m
                break
        if not guarda:
            salida.append((n + 1, None, None))
            continue
        var = guarda.group(1)
        if guarda.group(3):                       # 'if seguidas is 3 and ...': una vez por racha de N ejecuciones seguidas
            cada = int(guarda.group(3)) * intervalo
        else:                                     # 'if espera <= 0 then ... set espera to N': cada N ejecuciones
            valores = [int(v) for v in re.findall(r"set\s+%s\s+to\s+(\d+)\b" % re.escape(var), guion)]
            cada = (min(valores) * intervalo) if valores else None
        salida.append((n + 1, var, cada))
    return salida


def revisar_guion(ruta, item, clave):
    guion = item["source"]["inline"]
    intervalo = item.get("refreshInterval")
    if not es_numero(intervalo):
        error("guiones", "%s: sin refreshInterval MTMR usaría 1800 s" % clave)
        return
    if intervalo < 0.5:
        error("guiones", "%s: %s s: el piso medido para animar es 0.5 s" % (clave, intervalo))
    if re.search(r'return\s+\(?\s*""', guion):
        error("guiones", "%s: devuelve \"\": MTMR encogería el botón a ancho 0 (AppleScriptTouchBarItem.swift:52)" % clave)
    if re.search(r"return\s*\{\s*\}", guion):
        error("guiones", "%s: devolver una lista vacía rompe MTMR (AppleScriptTouchBarItem.swift:80)" % clave)
    if "tell application id" in guion and "with timeout" not in guion:
        error("guiones", "%s: toda consulta a otra app va dentro de 'with timeout'" % clave)
    cuentas = cuentas_de_do_shell(guion, intervalo)
    for linea, var, cada in cuentas:
        if intervalo >= 3:
            continue
        if var is None:
            error("guiones", "%s: el 'do shell script' de la línea %d corre en cada ejecución (cada %s s): debe ir detrás de una cuenta de 3 s o más" % (clave, linea, intervalo))
        elif cada is None or cada < 3:
            error("guiones", "%s: el 'do shell script' de la línea %d correría cada %s s (cuenta '%s'): menos de 3 s" % (clave, linea, cada, var))
    if cuentas:
        if intervalo >= 3:
            ok("guiones", "%s: %d 'do shell script' y el guion corre cada %g s (su propio refreshInterval ya es la cuenta de 3 s)" % (clave, len(cuentas), intervalo))
        else:
            resumen = ", ".join("línea %d cada %s s" % (l, ("%g" % c) if c is not None else "?") for l, v, c in cuentas)
            ok("guiones", "%s: %d 'do shell script' detrás de su cuenta (%s)" % (clave, len(cuentas), resumen))
    alt = item.get("alternativeImages", {})
    devueltas = set(re.findall(r'"((?:eq|luz|chip|aleatorio|repetir|ir)-[a-z0-9-]+)"', guion))
    if '"vacio"' in guion:
        devueltas.add("vacio")
    if 'estado & "-" & n' in guion:
        devueltas |= {"%s-%d" % (e, i) for e in ("trabajando", "te-necesita", "listo", "error") for i in range(1, 5)}
    if '"chip-rojo-" & cuadro' in guion:
        devueltas |= {"chip-rojo-1", "chip-rojo-2", "chip-ok", "chip-aviso"}
    if '"eq-" & cuadro' in guion:
        devueltas |= {"eq-%d" % i for i in range(1, 5)}
    devueltas = {d for d in devueltas if not d.endswith("-")}
    falta = devueltas - set(alt)
    if falta:
        error("guiones", "%s: el guion puede devolver íconos que no están en alternativeImages: %s" % (clave, sorted(falta)))


# ---------------------------------------------------------------- 7. empresa
def textos_con_ruta(valor, ruta="preset"):
    if isinstance(valor, str):
        yield ruta, valor
    elif isinstance(valor, list):
        for i, v in enumerate(valor):
            yield from textos_con_ruta(v, "%s[%d]" % (ruta, i))
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if k != "base64":
                yield from textos_con_ruta(v, "%s.%s" % (ruta, k))


def revisar_empresa(menciona_empresa, preset_texto, acc_texto, otros):
    """El filtro de uso_nucleo.py sobre el preset (sin las imágenes), acciones.sh y los demás archivos de texto. Dice dónde, nunca qué texto."""
    hallazgos = 0
    for donde, t in textos_con_ruta(json.loads(preset_texto)):
        if menciona_empresa(t):
            error("empresa", "un texto del preset menciona un término de la empresa (en %s)" % donde)
            hallazgos += 1
    for n, linea in enumerate(acc_texto.split("\n"), 1):
        if menciona_empresa(linea):
            error("empresa", "acciones.sh, línea %d, menciona un término de la empresa" % n)
            hallazgos += 1
    for nombre, texto in otros:
        for n, linea in enumerate(texto.split("\n"), 1):
            if menciona_empresa(linea):
                error("empresa", "%s, línea %d, menciona un término de la empresa" % (nombre, n))
                hallazgos += 1
    return hallazgos


def revisar_barra(carpeta, modelo, nucleo, textos_a_revisar, con_pruebas=True):
    """claude-barra.py de la v3: la copia que no muestra la carpeta de una sesión de la empresa. Que exista, que sea la que arma la tabla, que el preset y
    acciones.sh la usen (y no el original de scripts/), y que sus pruebas con estados falsos pasen sin que ninguna salida mencione un término de la empresa."""
    copia = os.path.join(carpeta, "claude-barra.py")
    info = modelo.get("claude_barra") or {}
    if info.get("modo") == "carpeta":   # decisión del dueño: las sesiones se ven con su carpeta, como hoy; el preset llama al original de scripts/
        for nombre, t in textos_a_revisar:
            if "v3/claude-barra.py" in t:
                error("barra", "%s llama a la copia de la v3 y los parámetros dicen 'carpeta' (el original)" % nombre)
        if os.path.exists(copia):
            error("barra", "sobra claude-barra.py: con 'carpeta' no hay copia")
        aviso("barra", "nombres_de_sesiones = carpeta: el panel Claudes muestra la carpeta de cada sesión, también las de la empresa (decisión del dueño; la recomendada es 'trabajo')")
        return
    if not os.path.isfile(copia):
        error("barra", "falta claude-barra.py junto al preset")
        return
    texto = leer(copia)
    try:
        compile(texto, "claude-barra.py", "exec")
    except SyntaxError as e:
        error("barra", "claude-barra.py no compila: %s" % e)
        return
    if hashlib.sha256(texto.encode("utf-8")).hexdigest() != info.get("huella_copia"):
        error("barra", "claude-barra.py no es el que arma la tabla (su huella no es la de modelo-v3.json): vuelve a armar con armar_v3.py")
    original = TB + "/scripts/claude-barra.py"
    with open(original, "rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != info.get("huella_original"):
            error("barra", "scripts/claude-barra.py cambió desde que se hizo la copia: la copia de la v3 ya no sale de él")
    llaman = 0
    for nombre, t in textos_a_revisar:
        if "scripts/claude-barra.py" in t:
            error("barra", "%s llama al claude-barra.py original de scripts/ y no a la copia de la v3" % nombre)
        llaman += info.get("copia", "?") in t
    if llaman < 3:
        error("barra", "solo %d archivos llaman a la copia de la v3 (se esperaban el preset, los guiones de los lugares y acciones.sh)" % llaman)
    if not con_pruebas:   # --sin-pruebas-barra: para las pruebas del propio validador, que lo corre decenas de veces con la misma copia
        ok("barra", "claude-barra.py: sintaxis, huella y quién la llama comprobados; sus pruebas con estados falsos no se corrieron (--sin-pruebas-barra)")
        return
    r = subprocess.run(["/usr/bin/python3", "-B", "-I", os.path.join(AQUI, "probar_claude_barra_v3.py"), "--carpeta", carpeta], capture_output=True, text=True)
    salida = r.stdout + r.stderr
    resumen = re.search(r"(\d+) comprobaciones, (\d+) con error", r.stdout)
    for n, linea in enumerate(salida.split("\n"), 1):
        if nucleo.menciona_empresa(linea):
            error("barra", "la salida de probar_claude_barra_v3.py, línea %d, menciona un término de la empresa" % n)
    if r.returncode != 0 or not resumen or resumen.group(2) != "0":
        error("barra", "probar_claude_barra_v3.py no pasó: %s" % ("; ".join(l.strip() for l in r.stdout.split("\n") if l.startswith("ERROR"))[:200] or r.stderr.strip()[:200]))
    else:
        ok("barra", "claude-barra.py de la v3: sintaxis correcta, huella igual a la del modelo (original %s…, copia %s…), la usan el preset y acciones.sh, y sus %s pruebas con estados falsos pasan "
                    "(la carpeta de la empresa sale 'trabajo·<terminal>', las demás igual; ninguna salida menciona un término de la empresa)" % (info["huella_original"][:8], info["huella_copia"][:8], resumen.group(1)))


def revisar_registro(carpeta, nucleo):
    """Las salidas de prueba guardadas en registro/ tampoco mencionan un término de la empresa. Dice archivo y línea, nunca el texto."""
    ruta = os.path.join(carpeta, "registro")
    if not os.path.isdir(ruta):
        return
    archivos, malos = 0, 0
    for nombre in sorted(os.listdir(ruta)):
        p = os.path.join(ruta, nombre)
        if not os.path.isfile(p):
            continue
        archivos += 1
        for n, linea in enumerate(leer(p).split("\n"), 1):
            if nucleo.menciona_empresa(linea):
                error("empresa", "registro/%s, línea %d, menciona un término de la empresa" % (nombre, n))
                malos += 1
    if archivos and not malos:
        ok("empresa", "las %d salidas de prueba guardadas en registro/ tampoco mencionan un término de la empresa" % archivos)


def revisar_ram(modelo, texto_items, acc_texto, guiones):
    """ram.py: la lectura del guardián de memoria (cada 30 s, el título del botón: items-v3.json y su guion) sigue con el original de scripts/, porque la copia de la v3 cuesta de
    11 a 20 ms más de CPU por llamada; SOLO 'liberar' (acciones.sh) usa la copia de la v3. Ningún otro guion llama a ram.py y modelo-v3.json lo dice igual. La copia la escribe otro
    ayudante: mientras no exista es PENDIENTE (aviso); si existe, que compile. guiones = {nombre sin extensión: texto}."""
    problemas = 0
    for nombre, texto in (("items-v3.json", texto_items), ("guiones/principal-guardian.applescript", guiones.get("principal-guardian", ""))):
        if RAM_V3 in texto:
            error("ram", "%s llama a la copia de la v3 de ram.py: la lectura del guardián debe seguir con el original de scripts/ (la copia cuesta de 11 a 20 ms más de CPU por llamada)" % nombre)
            problemas += 1
        elif RAM_ORIGINAL not in texto:
            error("ram", "%s no llama al ram.py original de scripts/ (la lectura del guardián cada 30 s)" % nombre)
            problemas += 1
    if "scripts/ram.py" in acc_texto:
        error("ram", "acciones.sh llama al ram.py original de scripts/: 'liberar' debe usar la copia de la v3 (\"$aqui/ram.py\")")
        problemas += 1
    if not re.search(r'^    liberar\) correr \$py "\$aqui/ram\.py" liberar', acc_texto, re.M):
        error("ram", "la acción 'liberar' de acciones.sh no llama a la copia de la v3 de ram.py (\"$aqui/ram.py\")")
        problemas += 1
    for nombre, texto in sorted(guiones.items()):
        if nombre != "principal-guardian" and "ram.py" in texto:
            error("ram", "guiones/%s.applescript menciona ram.py: solo el guardián y 'liberar' lo llaman" % nombre)
            problemas += 1
    if (modelo.get("ram") or {}) != {"guardian": RAM_ORIGINAL, "liberar": RAM_V3}:
        error("ram", "modelo-v3.json no dice que el guardián usa scripts/ram.py y 'liberar' la copia de la v3 (bloque 'ram': %s)" % (modelo.get("ram"),))
        problemas += 1
    if not os.path.isfile(RAM_V3):
        aviso("ram", "PENDIENTE: todavía no existe %s (la copia con la limpieza de procesos, DISENO-V3.md §10.1). 'Liberar' ya la llama y, sin ella, no abriría nada hasta que exista; "
                     "la lectura del guardián (el chip) no depende de ella. Cuando esté, vuelve a validar" % RAM_V3.replace(CASA, "~"))
        return
    try:
        compile(leer(RAM_V3), "ram.py", "exec")
    except SyntaxError as e:
        error("ram", "v3/ram.py no compila: %s" % e)
        return
    if not problemas:
        ok("ram", "la lectura del guardián (items-v3.json y su guion) sigue con scripts/ram.py y SOLO 'liberar' llama a mtmr/color/v3/ram.py, que existe y compila; ningún otro guion llama a ram.py "
                  "y modelo-v3.json lo dice igual")


def revisar_goal(carpeta, nucleo, acc_texto):
    """El botón 🎯 Goal: su prompt (prompts/goal.md) y lo que lo pega (pegar.applescript, llamado desde claude-goal de acciones.sh)."""
    ruta = os.path.join(carpeta, "prompts", "goal.md")
    m = re.search(r"^goal_max_bytes=([0-9]+)", acc_texto, re.M)
    if not m or int(m.group(1)) != GOAL_MAX_BYTES:
        error("goal", "goal_max_bytes de acciones.sh (%s) no es el límite del validador (%d)" % (m.group(1) if m else "falta", GOAL_MAX_BYTES))
    if not os.path.isfile(ruta):
        error("goal", "falta prompts/goal.md: el botón 🎯 Goal no tiene qué pegar")
    else:
        with open(ruta, "rb") as f:
            datos = f.read()
        problemas = 0
        if not datos.strip():
            error("goal", "prompts/goal.md está vacío: el botón 🎯 Goal se negaría a pegar")
            problemas += 1
        elif len(datos) > GOAL_MAX_BYTES:
            error("goal", "prompts/goal.md mide %d bytes y pasa de 8 KB (%d): el botón 🎯 Goal se negaría a pegarlo" % (len(datos), GOAL_MAX_BYTES))
            problemas += 1
        try:
            texto = datos.decode("utf-8")
        except UnicodeDecodeError:
            error("goal", "prompts/goal.md no es UTF-8 válido")
            problemas += 1
            texto = ""
        for n, linea in enumerate(texto.split("\n"), 1):
            if nucleo.menciona_empresa(linea):
                error("empresa", "prompts/goal.md, línea %d, menciona un término de la empresa" % n)
                problemas += 1
        if not problemas:
            ok("goal", "prompts/goal.md: %d bytes (el límite es 8 KB = %d), %d líneas, UTF-8 válido y sin términos de la empresa" % (len(datos), GOAL_MAX_BYTES, texto.count("\n") + (0 if texto.endswith("\n") else 1)))
    ruta = os.path.join(carpeta, "pegar.applescript")
    if not os.path.isfile(ruta):
        error("pegar", "falta pegar.applescript junto a acciones.sh (lo usa claude-goal)")
        return
    texto = leer(ruta)
    problemas = 0
    if not compila(texto, "pegar.applescript"):
        problemas += 1
    teclas = re.findall(r"^[^\n-]*\b(keystroke|key code)\b(.*)$", texto, re.M)   # lo que manda teclas, sin contar los comentarios (--)
    permitidas = {("keystroke", ' "v" using command down'), ("key code", " 36")}
    if not teclas or any((k, resto.rstrip()) not in permitidas for k, resto in teclas):
        error("pegar", "pegar.applescript manda teclas que no son solo ⌘V y Return (key code 36): %s" % sorted({"%s%s" % (k, r) for k, r in teclas} - {"%s%s" % p for p in permitidas}))
        problemas += 1
    if "la simulacion nunca toca el portapapeles general" not in texto or 'simulado and nombre is ""' not in texto:
        error("pegar", "pegar.applescript ya no se niega a tocar el portapapeles general en simulación")
        problemas += 1
    if "generalPasteboard" not in texto or "writeObjects" not in texto or "pasteboardItems" not in texto:
        error("pegar", "pegar.applescript no guarda y devuelve todos los elementos del portapapeles (pasteboardItems / writeObjects)")
        problemas += 1
    if texto.count("with timeout of") < 2:
        error("pegar", "pegar.applescript: las llamadas a System Events y a Terminal deben ir dentro de 'with timeout' (con el portapapeles ya cambiado, una llamada colgada lo dejaría con el prompt)")
        problemas += 1
    if "tomar_candado_goal || return 1" not in acc_texto:
        error("pegar", "acciones.sh: claude_pegar no toma el candado goal.candado (un segundo toque guardaría como original el portapapeles que ya trae el prompt)")
        problemas += 1
    antes_del_return = texto[texto.rindex('keystroke "v" using command down'):texto.rindex("key code 36")] if 'keystroke "v" using command down' in texto and "key code 36" in texto else ""
    if "revisarSesion" not in antes_del_return:
        error("pegar", "pegar.applescript no vuelve a revisar la sesión de Claude (viva y sin 'te necesita') entre el pegado y el Return")
        problemas += 1
    if "sesion-claude.py $_tty" not in acc_texto or '"$_cmd_estado"' not in acc_texto:
        error("pegar", "acciones.sh no le pasa a pegar.applescript el comando que da el estado de la sesión (sesion-claude.py)")
        problemas += 1
    caso = re.search(r"^    claude-goal\)(.*)$", acc_texto, re.M)   # la línea de claude-goal en despachar()
    if '"$aqui/pegar.applescript"' not in acc_texto or not caso or "claude_pegar" not in caso.group(1):
        error("pegar", "acciones.sh no llama a pegar.applescript desde claude-goal (con claude_pegar)")
        problemas += 1
    if caso and "claude_teclear" in caso.group(1):
        error("pegar", "claude-goal de acciones.sh teclea el texto en lugar de pegarlo")
        problemas += 1
    if not problemas:
        ok("pegar", "pegar.applescript compila, solo manda ⌘V y Return (key code 36), con 5 s de tope por llamada a otra app, revisa la pestaña y la sesión justo antes del Return, se niega a tocar el portapapeles general en simulación y guarda y devuelve "
                    "todos los elementos del portapapeles; claude-goal de acciones.sh lo llama y toma el candado de un solo pegado a la vez")


# ---------------------------------------------------------------- principal
def main(argv):
    sep_panel, medidor_dado, ruta_rev2, carpeta, detalle, con_pruebas_barra = 8, None, REV2, DIR_V3, False, True
    a = list(argv)
    while a:
        k = a.pop(0)
        if k == "--detalle":
            detalle = True
        elif k == "--sin-pruebas-barra":
            con_pruebas_barra = False
        elif k == "--sep-panel":
            sep_panel = int(a.pop(0))
        elif k == "--medidor":
            medidor_dado = a.pop(0)
        elif k == "--rev2":
            ruta_rev2 = a.pop(0)
        elif k == "--carpeta":
            carpeta = a.pop(0)
        else:
            sys.stderr.write(__doc__)
            return 2
    ruta_items, ruta_acc = os.path.join(carpeta, "items-v3.json"), os.path.join(carpeta, "acciones.sh")
    ruta_modelo, ruta_universo = os.path.join(carpeta, "modelo-v3.json"), os.path.join(carpeta, "universo-v3.json")
    nucleo = cargar_modulo("uso_nucleo", TB + "/uso/uso_nucleo.py")
    revisar = cargar_modulo("revisar_uso", TB + "/uso/revisar-uso.py")

    texto_items = leer(ruta_items)
    acc_texto = leer(ruta_acc)
    limpio = re.sub(r'((\s|,)/\*[\s\S]*?\*/)|(( |, ")//.*)', "", texto_items)   # SupportHelpers.swift:19
    if limpio != texto_items:
        error("estructura", "stripComments de MTMR cambiaría el texto (hay ' //' o '/*' dentro)")
    datos = json.loads(texto_items)
    modelo = json.loads(leer(ruta_modelo))
    if not isinstance(datos, list):
        error("estructura", "la raíz debe ser una lista")
        datos = []
    existentes = acciones_del_script(acc_texto)
    usadas = set()
    barras_json = dict(recorre_barras(datos, "principal"))
    lugar_de_ruta = {}
    for b in modelo["barras"]:
        for e in b["botones"]:
            lugar_de_ruta[e["ruta_json"]] = b["lugar"]
    lugar_de = lambda ruta: lugar_de_ruta.get(ruta)    # noqa: E731
    for i, it in enumerate(datos):
        revisar_item(it, str(i), 0, existentes, usadas, lugar_de)
    revisar_textos_del_preset(datos)
    ok("estructura", "%d elementos de primer nivel; %d guiones de AppleScript; %d acciones distintas llamadas por el preset" % (len(datos), len(guiones_vistos), len(usadas)))

    # ---- 2. anchos
    sep_txt = "" if sep_panel == 8 else " (separación de panel %d pt en lugar de 8)" % sep_panel
    for ruta, items in barras_json.items():
        panel = ruta != "principal"
        fin, marcos = modelo_de_anchos(items, panel, sep_panel)
        dif = fin - ANCHO_BARRA
        etiqueta = "%-17s %4d pt de %d (%s)%s" % (ruta, fin, ANCHO_BARRA, "exacto" if dif == 0 else ("se pasa %d pt" % dif if dif > 0 else "faltan %d pt" % -dif), sep_txt if panel else "")
        if dif == 0:
            ok("anchos", etiqueta)
        else:
            error("anchos", etiqueta + (": un panel que se pasa esconde botones enteros" if dif > 0 else ": queda negro a la derecha"))
        if ruta == "principal":
            # dónde cae cada botón: las tres ranuras ocupan 532-743 y ⏮ empieza en 744 (DISENO-V3.md §3.1)
            por_ruta = {id(i): (x, w) for i, x, w in marcos}
            ranuras = [(it, por_ruta[id(it)]) for it in items if it.get("type") == "appleScriptTitledButton" and it["actions"][0]["shellArguments"][1] == "ranura"]
            if len(ranuras) == 3:
                x0 = ranuras[0][1][0]
                x_fin = ranuras[-1][1][0] + ranuras[-1][1][1]
                primero_musica = next((por_ruta[id(i)] for i in items if i.get("type") == "staticButton" and i["actions"][0]["shellArguments"][1] == "musica-anterior"), None)
                if (x0, x_fin) == (532, 743) and primero_musica and primero_musica[0] == 744:
                    ok("anchos", "las tres ranuras ocupan 532-743 y ⏮ empieza en 744: lo demás de la barra principal queda donde estaba en la v2")
                else:
                    error("anchos", "las ranuras ocupan %d-%d y ⏮ empieza en %s (debían ser 532-743 y 744)" % (x0, x_fin - 1, primero_musica[0] if primero_musica else "?"))
            else:
                error("anchos", "la barra principal debe tener exactamente 3 ranuras y tiene %d" % len(ranuras))

    # ---- cruce del modelo con el preset
    porruta = {}

    def indexa(items, pref):
        for i, it in enumerate(items):
            porruta[pref + str(i)] = it
            if it.get("type") == "group":
                indexa(it["items"], pref + str(i) + ".")
    indexa(datos, "")
    entradas = [(b, e) for b in modelo["barras"] for e in b["botones"]]
    if len(entradas) != len(porruta):
        error("modelo", "el modelo tiene %d botones y el preset %d" % (len(entradas), len(porruta)))
    discrepancias = 0
    for b, e in entradas:
        it = porruta.get(e["ruta_json"])
        if it is None:
            error("modelo", "%s: no hay elemento en la ruta %s del preset" % (e["clave"], e["ruta_json"]))
            discrepancias += 1
            continue
        for campo_modelo, valor in (("tipo", it.get("type")), ("align", it.get("align", "center")), ("ancho", ancho_de(it)), ("fondo", it.get("background")), ("refresco", it.get("refreshInterval"))):
            if e[campo_modelo] != valor:
                error("modelo", "%s: %s del modelo (%r) no coincide con el preset (%r)" % (e["clave"], campo_modelo, e[campo_modelo], valor))
                discrepancias += 1
        if e["guion"]:
            ruta_g = os.path.join(carpeta, "guiones", e["guion"] + ".applescript")
            try:
                if leer(ruta_g) != it["source"]["inline"]:
                    error("modelo", "guiones/%s.applescript no es el guion que va dentro del preset" % e["guion"])
                    discrepancias += 1
            except (OSError, KeyError):
                error("modelo", "falta guiones/%s.applescript" % e["guion"])
                discrepancias += 1
        # los nombres de los toques, recalculados del propio preset
        if e["botones"] and not e["clave"].startswith("principal/ranura"):
            args = it["actions"][0]["shellArguments"][1:]
            nombre = args[0] + ((":" + args[1]) if len(args) == 3 else "") + "." + args[-1]
            if e["botones"] != [nombre]:
                error("modelo", "%s: el modelo dice %s y el preset llama %s" % (e["clave"], e["botones"], nombre))
                discrepancias += 1
    guiones_dir = os.path.join(carpeta, "guiones")
    en_disco = sorted(n[:-len(".applescript")] for n in os.listdir(guiones_dir) if n.endswith(".applescript"))
    en_modelo = sorted(e["guion"] for _, e in entradas if e["guion"])
    if en_disco != en_modelo:
        error("modelo", "guiones/ tiene %s y el modelo %s" % (sorted(set(en_disco) ^ set(en_modelo)), "otra lista"))
        discrepancias += 1
    if not discrepancias:
        ok("modelo", "los %d botones del modelo coinciden con el preset (tipo, alineación, ancho, fondo, refresco, nombre del toque) y los %d guiones de guiones/ son los del preset" % (len(entradas), len(en_disco)))

    # ---- 3. holgura
    medidor, tmp = compilar_medidor(medidor_dado)
    if medidor:
        cadenas = [t for _, e in entradas for t in e["textos"] + e.get("textos_error", [])]
        anchos_texto = medir(medidor, cadenas)
        peor = None
        for b, e in entradas:
            if e["tipo"] in ("escape", "close") or not (e["textos"] or e["con_icono"]):
                continue
            candidatos = e["textos"] or [None]
            lista = []
            for t in candidatos:
                w = anchos_texto.get(t, 0.0) if t else 0.0
                contenido = (PT_ICONO + (PT_ENTRE + w if t else 0)) if e["con_icono"] else w
                lista.append((e["ancho"] - contenido, t, contenido))
            h, t, contenido = min(lista)
            documentado = e.get("contenido_rev2")
            if documentado and e["ancho"] - documentado < h:   # el peor caso medido en la revisión 2 (la etiqueta real lleva espacios finos que esta muestra no tiene)
                h, contenido = e["ancho"] - documentado, documentado
            sello = "%s: ancho %d, %s %.2f → holgura %.1f" % (e["clave"], e["ancho"], ("'%s'" % t) if t else "ícono", contenido, h)
            if detalle:
                reporta("INFO", "holgura", sello)
            if not e["textos"]:   # solo ícono: no hay texto que se pueda cortar
                continue
            if peor is None or h < peor[0]:
                peor = (h, e["clave"])
            if h < HOLGURA_MINIMA:
                (aviso if e["heredado"] else error)("holgura", sello + ("; heredado de la v2, ya fotografiado en la barra real" if e["heredado"] else "; mínimo %d" % HOLGURA_MINIMA))
            elif h < HOLGURA_META:
                aviso("holgura", sello + "; entre el mínimo (%d) y la meta (%d)%s" % (HOLGURA_MINIMA, HOLGURA_META, "; ancho natural medido en la foto de la v2" if e["tipo"] == "group" else ""))
        for b, e in entradas:
            for t in e.get("textos_error", []):
                w = anchos_texto.get(t, 0.0)
                contenido = (PT_ICONO + PT_ENTRE + w) if e["con_icono"] else w
                if e["ancho"] - contenido < HOLGURA_MINIMA:
                    reporta("INFO", "holgura", "%s: el texto de error '%s' (%.1f pt) no cabe con holgura (%.1f); heredado de la v2 (aparece solo si ram.py falla)" % (e["clave"], t, contenido, e["ancho"] - contenido))
        medidos = sum(1 for _, e in entradas if e["tipo"] not in ("escape", "close") and e["textos"])
        if peor:
            ok("holgura", "%d botones con texto medidos con AppKit a 15 pt (los de solo ícono no tienen texto que cortar); la holgura más baja es %.1f pt (%s)" % (medidos, peor[0], peor[1]))
        if tmp:
            for n in os.listdir(tmp):
                os.remove(os.path.join(tmp, n))
            os.rmdir(tmp)

    # ---- 4. guiones
    distintos = {}
    for ruta, it in guiones_vistos:
        distintos.setdefault(it["source"]["inline"], []).append(ruta)
    compiladas = sum(1 for texto in distintos if compila(texto, "el guion de " + distintos[texto][0]))
    if compiladas == len(distintos):
        ok("guiones", "los %d guiones distintos compilan con osacompile (no se guardó ningún .scpt)" % compiladas)
    for ruta, it in guiones_vistos:
        clave = next((e["clave"] for _, e in entradas if e["ruta_json"] == ruta), ruta)
        revisar_guion(ruta, it, clave)
    ok("guiones", "ninguno devuelve \"\" (se buscó 'return \"\"' en los %d guiones) y las ranuras no tienen ruta que lo permita" % len(guiones_vistos))

    p = modelo["parametros"]
    for _, e in entradas:
        if e["guion"] in ("principal-muequito", "principal-guardian"):
            guion = leer(os.path.join(guiones_dir, e["guion"] + ".applescript"))
            tiene = "my sinMirar()" in guion and "on sinMirar()" in guion
            i_mira, i_do = guion.find("my sinMirar()"), guion.find("do shell script")
            if p["p1"] and not (tiene and 0 <= i_mira < i_do):
                error("guiones", "%s: P-1 está encendido en los parámetros y el guion no mira la app al frente antes de lanzar Python" % e["guion"])
            elif not p["p1"] and tiene:
                error("guiones", "%s: P-1 está apagado en los parámetros y el guion lo trae" % e["guion"])
            else:
                ok("guiones", "%s: P-1 %s, como dicen los parámetros" % (e["guion"], "encendido (mira loginwindow y ScreenSaverEngine antes de lanzar Python)" if p["p1"] else "apagado"))
            if e["guion"] == "principal-muequito":
                con_claudes = "registrar.py claudes" in guion
                if con_claudes != bool(p["registrar_claudes"]):
                    error("guiones", "principal-muequito: registrar.py claudes %s y el parámetro dice %s" % ("está" if con_claudes else "no está", p["registrar_claudes"]))
                else:
                    ok("guiones", "principal-muequito: registrar.py claudes %s, como dicen los parámetros" % ("cada 10 min" if con_claudes else "apagado"))
        if e["clave"].startswith("principal/ranura") and e["refresco"] != p["refresco_ranuras"]:
            error("guiones", "%s: refresca cada %s s y el parámetro dice %s" % (e["clave"], e["refresco"], p["refresco_ranuras"]))

    # ---- 5. acciones.sh
    r = subprocess.run(["/bin/sh", "-n", ruta_acc], capture_output=True, text=True)
    if r.returncode == 0:
        ok("acciones", "acciones.sh pasa sh -n (sintaxis)")
    else:
        error("acciones", "sh -n: %s" % r.stderr.strip()[:200])
    for nombre in ("sesion-claude.py",):
        if not os.path.isfile(os.path.join(carpeta, nombre)):
            error("acciones", "falta %s junto a acciones.sh" % nombre)
    for ruta in (TB + "/uso/registrar.py", TB + "/scripts/claude-barra.py", RAM_ORIGINAL, TB + "/mtmr/color/forzar.sh", TB + "/mtmr/color/brillo.py"):
        if not os.path.isfile(ruta):
            error("acciones", "falta un archivo que usa acciones.sh: %s" % ruta.replace(CASA, "~"))
    parametros = modelo["parametros"]
    for var, esperado in (("candado_s", parametros["candado_s"]), ("doble_toque", 1 if parametros["doble_toque"] else 0), ("doble_s", parametros["doble_toque_s"])):
        m = re.search(r"^%s=([0-9.]+)" % var, acc_texto, re.M)
        if not m or float(m.group(1)) != float(esperado):
            error("acciones", "%s de acciones.sh (%s) no coincide con el modelo (%s)" % (var, m.group(1) if m else "falta", esperado))
    m = re.search(r"^perfil_chrome='([^']*)'", acc_texto, re.M)
    if not m or m.group(1) != parametros["perfil_chrome"]:
        error("acciones", "perfil_chrome de acciones.sh no coincide con el modelo")
    # lo que resuelven las ranuras, en acciones.sh y en la tabla
    bloque = acc_texto[acc_texto.index("case $argumento:$_modo in"):]
    bloque = bloque[:bloque.index("esac")]
    en_script = {}
    for m in re.finditer(r"^\s+([123]:\w+(?:\|[123]:\w+)*)\) _res=([a-z0-9-]+) ;;", bloque, re.M):
        for par in m.group(1).split("|"):
            en_script[par] = m.group(2)
    en_tabla = {}
    resueltas = set()
    for _, e in entradas:
        if e["por_modo"]:
            n = e["clave"][-1]
            for modo, v in e["por_modo"].items():
                accion = v["boton"].rsplit(".", 1)[0]
                en_tabla["%s:%s" % (n, modo)] = accion
                resueltas.add(accion)
    if en_script == en_tabla and len(en_tabla) == 9:
        ok("acciones", "las 9 combinaciones ranura × modo de acciones.sh coinciden con la tabla: " + ", ".join("%s→%s" % kv for kv in sorted(en_tabla.items())))
    else:
        error("acciones", "las ranuras de acciones.sh y las de la tabla no coinciden: %s contra %s" % (en_script, en_tabla))
    for accion in sorted(resueltas):
        if accion not in existentes:
            error("acciones", "una ranura resuelve %r y acciones.sh no la tiene" % accion)
    sin_uso = existentes - usadas - resueltas - {"estado", "frente"}
    if sin_uso:
        aviso("acciones", "acciones que ningún botón llama (se conservan de la v2 por si se vuelven a poner): %s" % ", ".join(sorted(sin_uso)))
    ok("acciones", "el preset llama %d acciones y las ranuras resuelven %d más; todas existen en acciones.sh (que atiende %d)" % (len(usadas), len(resueltas - usadas), len(existentes)))

    # ---- 5b. el botón 🎯 Goal, ram.py y quién los llama
    revisar_goal(carpeta, nucleo, acc_texto)
    revisar_ram(modelo, texto_items, acc_texto, {n[:-len(".applescript")]: leer(os.path.join(guiones_dir, n)) for n in sorted(os.listdir(guiones_dir)) if n.endswith(".applescript")})

    # ---- 6. universo
    esperados = []
    for _, e in entradas:
        for n in e["botones"]:
            if n not in esperados:
                esperados.append(n)
    universo = json.loads(leer(ruta_universo))
    pares_ok = isinstance(universo, list) and all(isinstance(p, list) and len(p) == 2 and p[0] == ACC and isinstance(p[1], str) for p in universo)
    nombres_universo = [p[1] for p in universo] if pares_ok else []
    if not pares_ok:
        error("universo", "universo-v3.json debe ser una lista de pares ['%s', <botón>]" % ACC)
    if nombres_universo != esperados:
        error("universo", "los nombres de universo-v3.json no son los del modelo (%d contra %d)" % (len(nombres_universo), len(esperados)))
    via_revisar = revisar.botones_del_preset(ruta_universo)
    if via_revisar != set(esperados):
        error("universo", "uso/revisar-uso.py lee %s nombres de universo-v3.json y se esperaban %d" % (len(via_revisar) if via_revisar else 0, len(set(esperados))))
    malos = [n for n in esperados if nucleo.etiqueta_boton(n) != n or len(n) > 40]
    if malos:
        error("universo", "uso_nucleo.etiqueta_boton cambiaría estos nombres (o pasan de 40 caracteres): %s" % malos)
    if len(set(esperados)) != len(esperados):
        error("universo", "hay nombres repetidos")
    if pares_ok and nombres_universo == esperados and via_revisar == set(esperados) and not malos:
        ok("universo", "%d nombres de botón; uso/revisar-uso.py los lee todos (botones_del_preset) y uso_nucleo.etiqueta_boton no cambia ninguno (≤ 40 caracteres)" % len(esperados))

    # ---- 7. empresa
    otros = [("modelo-v3.json", leer(ruta_modelo)), ("universo-v3.json", leer(ruta_universo))]
    otros += [("guiones/" + n, leer(os.path.join(guiones_dir, n))) for n in sorted(os.listdir(guiones_dir))]
    if os.path.isfile(os.path.join(carpeta, "pegar.applescript")):
        otros.append(("pegar.applescript", leer(os.path.join(carpeta, "pegar.applescript"))))
    hallazgos = revisar_empresa(nucleo.menciona_empresa, texto_items, acc_texto, otros)
    if not hallazgos:
        ok("empresa", "ningún texto del preset, de acciones.sh, del modelo, del universo ni de los guiones menciona un término de la empresa (filtro de uso/uso_nucleo.py, %d términos)" % len(nucleo.EMPRESA))
    revisar_registro(carpeta, nucleo)
    revisar_barra(carpeta, modelo, nucleo, [("items-v3.json", texto_items), ("acciones.sh", acc_texto)] + [("guiones/" + n, t) for n, t in otros if n.startswith("guiones/")], con_pruebas_barra)

    # ---- 8. perfil de Chrome
    perfil = parametros["perfil_chrome"]
    if not perfil:
        aviso("perfil", "Insta/Gmail sin perfil de Chrome fijado: el botón avisa 'no tiene fijado el perfil personal' y no abre nada hasta que se fije con armar_v3.py --perfil-chrome")
    else:
        if not re.fullmatch(r"Default|Profile [0-9]{1,3}", perfil):
            error("perfil", "el perfil %r no es 'Default' ni 'Profile N'" % perfil)
        else:
            try:
                info = json.loads(leer(os.path.expanduser("~/Library/Application Support/Google/Chrome/Local State")))["profile"]["info_cache"]
                if perfil not in info:
                    error("perfil", "la carpeta %r no está en profile.info_cache de Local State" % perfil)
                elif nucleo.menciona_empresa(perfil) or nucleo.menciona_empresa(info[perfil].get("name", "")) or nucleo.menciona_empresa(info[perfil].get("user_name", "")):
                    error("perfil", "el perfil %r parece de la empresa (el filtro de uso_nucleo.py lo marca)" % perfil)
                else:
                    ok("perfil", "el perfil %r existe en Local State y el filtro de empresa no lo marca" % perfil)
            except (OSError, ValueError, KeyError):
                aviso("perfil", "no pude leer Local State para comprobar el perfil %r" % perfil)
    bajos = sorted(contrastes, key=lambda x: x[2])[:3]
    ok("contraste", "contraste más bajo del texto blanco: " + "; ".join("%s %.2f:1" % (f, c) for _, f, c in bajos) + " (mínimo 4.5:1 con texto, 3:1 sin él)")

    # ---- comparación con la revisión 2
    if ruta_rev2 and os.path.isfile(ruta_rev2):
        comparar_rev2(entradas, porruta, json.loads(leer(ruta_rev2)))
    else:
        aviso("rev2", "no se comparó con la revisión 2 (no está %s)" % ruta_rev2)

    # ---- salida
    orden = {"estructura": 1, "anchos": 2, "modelo": 3, "holgura": 4, "contraste": 5, "guiones": 6, "acciones": 7, "universo": 8, "pegar": 7.5, "goal": 7.6, "empresa": 9, "barra": 10, "ram": 10.5, "perfil": 11, "rev2": 12}
    n_err = n_av = 0
    for nivel, sec, texto in sorted(resultados, key=lambda r: (orden.get(r[1], 99), {"OK": 0, "AVISO": 1, "ERROR": 2, "INFO": 3}[r[0]])):
        print("%-6s %-10s %s" % (nivel, sec, texto))
        n_err += nivel == "ERROR"
        n_av += nivel == "AVISO"
    print("\n%d error(es), %d aviso(s)" % (n_err, n_av))
    return 1 if n_err else 0


def comparar_rev2(entradas, porruta, d2):
    """Cada botón que viene de la revisión 2: qué quedó idéntico y qué cambió. Un cambio en un botón 'heredado' que no sea de los esperados es ERROR."""
    def en_rev2(ruta):
        x = d2
        for p in ruta.split("."):
            x = x[int(p)] if isinstance(x, list) else x["items"][int(p)]
        return x
    idem = cambios = 0
    detalle = []
    for b, e in entradas:
        if not e["rev2"]:
            continue
        v3, v2 = porruta[e["ruta_json"]], en_rev2(e["rev2"])
        difs = []
        for k in ("type", "title", "align", "width", "background", "refreshInterval", "image", "alternativeImages"):
            if v3.get(k) != v2.get(k):
                difs.append(k)
        s3, s2 = (v3.get("source") or {}).get("inline"), (v2.get("source") or {}).get("inline")
        if s3 != s2:
            if s2 and s3 and s3 == s2.replace("/mtmr/color/v2/acciones.sh", "/mtmr/color/v3/acciones.sh").replace("/touchbar/scripts/claude-barra.py", "/touchbar/mtmr/color/v3/claude-barra.py"):
                pass   # las rutas de acciones.sh y de claude-barra.py son las de la v3: lo único que cambia
            else:
                difs.append("guion")
        a3 = [x["shellArguments"][1:-1] for x in v3.get("actions", [])]
        a2 = [x["shellArguments"][1:] for x in v2.get("actions", [])]
        if a3 != a2:
            difs.append("acción")
        esperados = {"principal/muequito": {"guion"}, "principal/memoria": {"guion"}, "principal/progreso": {"acción"},
                     "control/musica/progreso": {"acción"}, "control/musica/titulo": {"acción"}}
        cuales = esperados.get(e["clave"], set())
        if difs:
            cambios += 1
            detalle.append("%s: cambia %s" % (e["clave"], ", ".join(difs)))
            inesperado = set(difs) - cuales - ({"width"} if not e["heredado"] else set())
            if e["heredado"] and inesperado:
                error("rev2", "%s es 'heredado' y cambió %s respecto a la revisión 2" % (e["clave"], sorted(inesperado)))
        else:
            idem += 1
    ok("rev2", "%d botones vienen de la revisión 2: %d idénticos (tipo, texto, alineación, ancho, fondo, refresco, íconos, guion con las rutas de acciones.sh y claude-barra.py de la v3, y acción sin el lugar) y %d con cambios" % (idem + cambios, idem, cambios))
    for linea in detalle:
        reporta("INFO", "rev2", linea)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
