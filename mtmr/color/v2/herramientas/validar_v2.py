#!/usr/bin/python3
"""Valida items-v2.json como lo leería MTMR 0.27 y contra las reglas del encargo. Es validar_color.py (la v1) con estos cambios:
 - las acciones llaman al acciones.sh de la v2 (mtmr/color/v2/acciones.sh);
 - el margen mínimo de 40 pt se invierte: cada barra y cada panel deben llenar el ancho (1085 pt) sin pasarse; el hueco permitido es de 2 pt
   (--permite-hueco <ruta> deja una barra sin llenar, con aviso: por ejemplo control/musica mientras la música no cambia);
 - un botón de texto con width fijo debe dejar 17 pt de holgura al contenido (en la foto real cupo un texto de 113 pt en un bisel de 130);
 - ningún título de un botón estático es solo un emoji ni termina en uno fuera del plano básico: MTMR 0.27 lo dibuja vacío (CustomButtonTouchBarItem.swift:337);
 - los '▸' llevan width explícito;
 - los guiones pueden usar 'property tPregunta' (la música v2 pregunta por reloj) en lugar de cuadro y espera para correr cada 0.5 s sin lanzar procesos.

Uso: /usr/bin/python3 -I validar_v2.py <items-v2.json> <acciones.sh de la v2> <escenario.json> [--permite-hueco <ruta>]...

Repite las reglas de validar-mtmr.py (CRASH, DESCONOCIDO, REGLA; citas de ItemsParsing.swift de v0.27) y agrega las del diseño a color:
 - refreshInterval: 3 s o más, salvo en los guiones que animan por cuadros (property cuadro/espera) y solo si su `do shell script`
   cuelga de la cuenta atrás `espera` (así Python corre cada 3 s o más aunque el guion corra cada 0.5 s);
 - toda acción shellScript pasa por acciones.sh (y su acción existe en ese archivo);
 - todos los ícono son PNG de 48x48 en base64;
 - contraste del texto blanco contra el fondo de cada botón;
 - anchos de la barra principal y de cada panel medidos con AppKit (bin/vista anchos).
"""
import base64
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

aqui = os.path.dirname(os.path.abspath(__file__))
CASA = "__CASA__"
COLOR = CASA + "/touchbar/mtmr/color"
ACC = COLOR + "/v2/acciones.sh"
SCRIPTS = CASA + "/touchbar/scripts"
VISTA = os.environ.get("VISTA_V2") or os.path.join(aqui, "..", "compilados", "vista-v2")
ANCHO_BARRA = 1085
HUECO_MAXIMO = 2          # pt que se aceptan sin llenar
HOLGURA_MINIMA = 17       # pt entre el texto y el borde del botón [FOTO]
PERMITE_HUECO = set()

PREDEFINIDOS = {"escape", "delete", "brightnessUp", "brightnessDown", "illuminationUp", "illuminationDown", "volumeDown", "volumeUp",
                "mute", "previous", "play", "next", "sleep", "displaySleep", "exitTouchbar", "close"}
TIPOS = {"staticButton", "appleScriptTitledButton", "shellScriptTitledButton", "timeButton", "battery", "dock", "volume", "brightness",
         "weather", "yandexWeather", "currency", "inputsource", "music", "group", "nightShift", "dnd", "pomodoro", "network", "darkMode",
         "swipe", "upnext"}
PROHIBIDOS = {"weather", "yandexWeather", "currency", "upnext", "music", "dnd", "swipe", "network", "nightShift", "darkMode", "brightness",
              "volume", "dock", "battery", "timeButton", "inputsource", "pomodoro"}   # solo se usan los de este diseño
ALINEACIONES = {"left", "center", "right"}
DISPARADORES = {"singleTap", "doubleTap", "tripleTap", "longTap"}
ACCIONES_MTMR = {"hidKey", "keyPress", "appleScript", "shellScript", "openUrl"}

errores, avisos, info = [], [], []


def error(nivel, ruta, msg):
    errores.append("%-11s %s: %s" % (nivel, ruta, msg))


def aviso(ruta, msg):
    avisos.append("%s: %s" % (ruta, msg))


def es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---------------------------------------------------------------- color y contraste
def hex_color(texto):
    """SupportHelpers.swift:22-38: se quitan los símbolos y vale 3, 6 u 8 dígitos (8 = ARGB)."""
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


# ---------------------------------------------------------------- imágenes
def revisar_imagen(src, ruta, nivel="CRASH"):
    if not isinstance(src, dict):
        error(nivel, ruta, "debe ser un objeto con base64, filePath o inline (ItemsParsing.swift:707-743)")
        return
    for k in ("filePath", "base64", "inline"):
        if k in src and src[k] is not None and not isinstance(src[k], str):
            error(nivel, ruta + "." + k, "debe ser texto")
    if "filePath" in src:
        error("REGLA", ruta, "este preset lleva los ícono en base64 (una sola huella cubre todo); filePath no se usa")
    b = src.get("base64")
    if not isinstance(b, str):
        return
    try:
        datos = base64.b64decode(b, validate=True)
    except ValueError:
        error(nivel, ruta, "base64 inválido: Data(base64Encoded:) devolvería nil")
        return
    if datos[:8] != b"\x89PNG\r\n\x1a\n":
        error("REGLA", ruta, "no es un PNG")
        return
    ancho, alto, prof, tipo = struct.unpack(">IIBB", datos[16:26])
    if (ancho, alto) != (48, 48) or tipo != 6 or prof != 8:
        error("REGLA", ruta, "el PNG debe ser RGBA de 48x48 (MTMR lo reduce a 24 pt = 48 px): es %dx%d tipo %d" % (ancho, alto, tipo))


# ---------------------------------------------------------------- AppleScript
compilados = {}


def compila(texto, ruta):
    if texto in compilados:
        return
    with tempfile.TemporaryDirectory(dir=aqui) as d:
        fuente = os.path.join(d, "g.applescript")
        with open(fuente, "w", encoding="utf-8") as f:
            f.write(texto)
        r = subprocess.run(["/usr/bin/osacompile", "-o", os.path.join(d, "g.scpt"), fuente], capture_output=True)
        compilados[texto] = r.returncode == 0
        if r.returncode != 0:
            error("REGLA", ruta, "no compila: " + r.stderr.decode("utf-8", "replace").strip())


def etiquetas_posibles(guion):
    """Los nombres de ícono que el guion puede devolver (por lo que dice su texto)."""
    et = {e for e in re.findall(r'"((?:eq|luz|chip|aleatorio|repetir)-[a-z0-9-]+)"', guion) if not e.endswith("-")}
    if 'estado & "-" & n' in guion:
        et |= {"%s-%d" % (e, i) for e in ("trabajando", "te-necesita", "listo", "error") for i in range(1, 5)}
    if '"chip-rojo-" & cuadro' in guion:
        et |= {"chip-rojo-1", "chip-rojo-2", "chip-ok", "chip-aviso"}
    if '"eq-" & cuadro' in guion:
        et |= {"eq-%d" % i for i in range(1, 5)}
    if '"vacio"' in guion:
        et.add("vacio")
    return et


def revisar_guion(item, ruta):
    guion = (item.get("source") or {}).get("inline", "")
    compila(guion, ruta + ".source.inline")
    intervalo = item.get("refreshInterval")
    if not es_numero(intervalo):
        error("DESCONOCIDO", ruta + ".refreshInterval", "sin refreshInterval MTMR usaría 1800 s (ItemsParsing.swift:344)")
        return
    anima = ("property cuadro" in guion and "property espera" in guion) or "property tPregunta" in guion
    if intervalo < 3 and not anima:
        error("REGLA", ruta + ".refreshInterval", "%s s: nada se refresca más rápido que cada 3 s, salvo guiones con cuadro y espera" % intervalo)
    if intervalo < 0.5:
        error("REGLA", ruta + ".refreshInterval", "%s s: el piso medido para animar es 0.5 s" % intervalo)
    if "do shell script" in guion:
        i_do = guion.index("do shell script")
        i_cuenta = guion.find("if espera <= 0 then")
        i_resta = guion.find("set espera to espera - 1")
        if i_cuenta < 0 or i_resta < 0 or not (i_cuenta < i_do < i_resta):
            if intervalo < 3:
                error("REGLA", ruta, "el do shell script debe ir dentro de 'if espera <= 0 then ... set espera to espera - 1': a %s s correría Python en cada refresco" % intervalo)
        # espera inicial: cada cuántos refrescos corre el comando; con intervalo * espera < 3 s la regla se rompe
        m = re.search(r"set espera to (\d+)", guion)
        if m and intervalo * int(m.group(1)) < 3:
            error("REGLA", ruta, "el comando correría cada %.1f s (menos de 3 s)" % (intervalo * int(m.group(1))))
        elif m:
            info.append("%s: intervalo %s s, el comando corre cada %.1f s" % (ruta, intervalo, intervalo * int(m.group(1))))
    if re.search(r"return\s*\{\s*\}", guion):
        error("CRASH", ruta, "devolver una lista vacía rompe MTMR (Array(1...0) en AppleScriptTouchBarItem.swift:80)")
    if "application id" in guion and "tell application id" in guion and "with timeout" not in guion:
        error("REGLA", ruta, "toda consulta a otra app va dentro de 'with timeout': una app trabada congelaría la cola de AppleScript")
    alternativas = item.get("alternativeImages", {})
    for k, v in alternativas.items():
        revisar_imagen(v, "%s.alternativeImages.%s" % (ruta, k), "DESCONOCIDO")
    faltan = etiquetas_posibles(guion) - set(alternativas)
    if faltan:
        error("REGLA", ruta, "el guion puede devolver íconos que no están en alternativeImages: %s" % sorted(faltan))
    sobran = set(alternativas) - etiquetas_posibles(guion)
    if sobran:
        aviso(ruta, "alternativeImages trae íconos que el guion nunca devuelve: %s" % sorted(sobran))
    if "width" in item and re.search(r'return ""', guion):
        error("REGLA", ruta + ".width", "el botón puede quedar vacío (width 0, AppleScriptTouchBarItem.swift:52) y chocaría con width")


# ---------------------------------------------------------------- acciones
def acciones_del_script(ruta_script):
    try:
        texto = open(ruta_script, encoding="utf-8").read()
    except OSError as e:
        error("REGLA", "acciones.sh", "no se puede leer: %s" % e)
        return set()
    ini = texto.index("case $accion in")
    nombres = set()
    for m in re.finditer(r"^  ([a-z0-9|-]+)\)", texto[ini:], re.M):
        nombres |= set(m.group(1).split("|"))
    return nombres


usadas = set()


def revisar_accion(a, ruta, existentes):
    if not isinstance(a, dict):
        error("CRASH", ruta, "cada acción es un objeto")
        return
    if a.get("trigger") not in DISPARADORES:
        error("CRASH", ruta + ".trigger", "obligatorio, uno de %s (ItemsParsing.swift:497)" % sorted(DISPARADORES))
    tipo = a.get("action")
    if tipo is None:
        return
    if tipo not in ACCIONES_MTMR:
        error("CRASH", ruta + ".action", "valor desconocido %r (ItemsParsing.swift:473-479)" % (tipo,))
        return
    if tipo != "shellScript":
        error("REGLA", ruta, "toda acción pasa por acciones.sh (shellScript) para que un fallo nunca quede mudo; %s no" % tipo)
        return
    exe, args = a.get("executablePath"), a.get("shellArguments")
    if exe != "/bin/sh":
        error("REGLA", ruta, "executablePath debe ser /bin/sh (si faltara el ejecutable MTMR se cae: TouchBarController.swift:379-385)")
    if not (isinstance(args, list) and len(args) >= 2 and all(isinstance(x, str) for x in args) and args[0] == ACC):
        error("REGLA", ruta, "shellArguments debe ser [%s, <acción>, ...]" % ACC)
        return
    if args[1] not in existentes:
        error("REGLA", ruta, "acciones.sh no tiene la acción %r" % args[1])
    usadas.add(args[1])


# ---------------------------------------------------------------- elementos
CON_TEXTO_DINAMICO = {"appleScriptTitledButton", "shellScriptTitledButton"}


def revisar_item(item, ruta, profundidad, existentes):
    if not isinstance(item, dict):
        error("CRASH", ruta, "cada elemento es un objeto")
        return
    tipo = item.get("type")
    if not isinstance(tipo, str):
        error("CRASH", ruta + ".type", "obligatorio y de texto (ItemsParsing.swift:32)")
        return
    acciones = item.get("actions")
    if acciones is not None:
        if not isinstance(acciones, list):
            error("CRASH", ruta + ".actions", "debe ser una lista (ItemsParsing.swift:33)")
        else:
            for i, a in enumerate(acciones):
                revisar_accion(a, "%s.actions[%d]" % (ruta, i), existentes)
    # parámetros generales: un tipo mal puesto tumba la carga (ItemsParsing.swift:657-698)
    if "width" in item and not es_numero(item["width"]):
        error("CRASH", ruta + ".width", "debe ser número")
    if "image" in item:
        revisar_imagen(item["image"], ruta + ".image")
    if "align" in item and item["align"] not in ALINEACIONES:
        error("CRASH", ruta + ".align", "debe ser left, center o right")
    if "bordered" in item:
        error("REGLA", ruta + ".bordered", "no se usa: con background MTMR dibuja siempre el bisel de color (CustomButtonTouchBarItem.swift:107-111)")
    if "title" in item and not isinstance(item["title"], str):
        error("CRASH", ruta + ".title", "debe ser texto")
    if isinstance(item.get("title"), str) and item["title"] and item.get("type") != "group":
        titulo = item["title"]
        if ord(titulo[-1]) > 0xFFFF:
            error("REGLA", ruta + ".title", "el título %r termina en un emoji fuera del plano básico: MTMR 0.27 lo dibuja vacío (CustomButtonTouchBarItem.swift:337)" % titulo)
    if item.get("type") == "group" and "width" not in item:
        error("REGLA", ruta, "el '▸' %r debe llevar width explícito" % item.get("title"))
    fondo = item.get("background")
    if fondo is not None:
        rgb = hex_color(fondo) if isinstance(fondo, str) else None
        if rgb is None:
            error("DESCONOCIDO", ruta + ".background", "no es un color de 3, 6 u 8 dígitos hexadecimales: MTMR lo ignora sin avisar")
        else:
            lleva_texto = bool(item.get("title")) or tipo in CON_TEXTO_DINAMICO or tipo == "group"
            c = contraste_con_blanco(rgb)
            piso = 4.5 if lleva_texto else 3.0
            if c < piso:
                error("REGLA", ruta + ".background", "contraste del texto blanco %.2f:1 (mínimo %.1f:1) con %s" % (c, piso, fondo))
            contrastes.append((ruta, fondo, c, lleva_texto))
    if tipo in PREDEFINIDOS:
        if tipo == "exitTouchbar" and profundidad < 2:
            error("REGLA", ruta, "Salir va escondido en Control > Más, no en la barra principal ni en un panel de primer nivel")
        return
    if tipo not in TIPOS:
        error("DESCONOCIDO", ruta + ".type", "tipo %r no existe en 0.27 (saldría como botón 'unknown', ItemsParsing.swift:37-43)" % tipo)
        return
    if tipo in PROHIBIDOS:
        error("REGLA", ruta + ".type", "%s no se usa en este diseño (red, temporizadores sin parar o permisos de más)" % tipo)
    if tipo in ("appleScriptTitledButton", "shellScriptTitledButton"):
        if not isinstance(item.get("source"), dict) or not isinstance(item["source"].get("inline"), str):
            error("DESCONOCIDO", ruta + ".source", "obligatorio, con inline (ItemsParsing.swift:343,349)")
        elif tipo == "shellScriptTitledButton":
            error("REGLA", ruta, "no se usan botones de shell: su fondo solo admite los 16 colores ANSI de AMR_ANSIEscapeHelper (rojo y verde puros)")
        else:
            revisar_guion(item, ruta)
    elif tipo == "staticButton":
        if not isinstance(item.get("title"), str):
            error("DESCONOCIDO", ruta + ".title", "staticButton exige title (ItemsParsing.swift:354)")
    elif tipo == "group":
        sub = item.get("items")
        if not isinstance(sub, list):
            error("DESCONOCIDO", ruta + ".items", "group exige items (ItemsParsing.swift:405)")
            return
        if profundidad >= 2:
            error("REGLA", ruta, "grupos dentro de grupos de grupos: no se usan")
        if profundidad >= 1:
            anidados.append(item.get("title"))
        tipos = [s.get("type") for s in sub if isinstance(s, dict)]
        for obligatorio in ("close", "escape"):
            if obligatorio not in tipos:
                error("REGLA", ruta, "el panel %r no tiene %r" % (item.get("title"), obligatorio))
        for i, s in enumerate(sub):
            revisar_item(s, "%s.items[%d]" % (ruta, i), profundidad + 1, existentes)


def textos(valor, saltar_base64=True):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, list):
        for v in valor:
            yield from textos(v)
    elif isinstance(valor, dict):
        for k, v in valor.items():
            if saltar_base64 and k == "base64":
                continue
            yield from textos(v)


def revisar_textos(datos):
    for t in textos(datos):
        for patron in (r"(^|[;&|\s/])top(\s|$)", r"\bsudo\b", r"\bcurl\b", r"\bwget\b", r"https?:", r"\bnc\b", r"\bssh\b"):
            if re.search(patron, t):
                error("REGLA", "texto", "contiene %s: %s" % (patron, t[:60]))
        if "~" in t and "/" in t:
            error("REGLA", "texto", "ruta con ~ (todo va con ruta absoluta): %s" % t[:60])
        for ruta in re.findall(r"/Users/[^\s\"']+", t):
            if not ruta.startswith((CASA + "/touchbar/", CASA + "/Library/Caches/com.apple.python")):
                error("REGLA", "texto", "ruta fuera de touchbar/: %s" % ruta)


def anchos(ruta_items, ruta_escenario):
    r = subprocess.run([VISTA, "anchos", ruta_items, ruta_escenario], capture_output=True, text=True)
    if r.returncode != 0:
        error("REGLA", "anchos", "bin/vista anchos falló: " + r.stderr.strip())
        return {}
    return json.loads(r.stdout)


contrastes = []
anidados = []


def main(argv):
    argv = list(argv)
    while "--permite-hueco" in argv:
        i = argv.index("--permite-hueco")
        PERMITE_HUECO.add(argv[i + 1])
        del argv[i:i + 2]
    if len(argv) != 3:
        sys.stderr.write(__doc__)
        return 2
    ruta_items, ruta_acc, ruta_esc = argv
    texto = open(ruta_items, "rb").read().decode("utf-8")
    limpio = re.sub(r'((\s|,)/\*[\s\S]*?\*/)|(( |, ")//.*)', "", texto)    # SupportHelpers.swift:19
    if limpio != texto:
        error("REGLA", "archivo", "stripComments de MTMR cambiaría el texto (hay ' //' o '/*' dentro)")
    try:
        datos = json.loads(texto)
    except ValueError as e:
        error("CRASH", "archivo", "JSON inválido: %s" % e)
        datos = None
    existentes = acciones_del_script(ruta_acc)
    if datos is not None:
        if not isinstance(datos, list):
            error("CRASH", "archivo", "la raíz debe ser una lista (ItemsParsing.swift:6)")
        else:
            for i, item in enumerate(datos):
                revisar_item(item, "[%d]" % i, 0, existentes)
            revisar_textos(datos)
            medidas = anchos(ruta_items, ruta_esc)
            for barra, d in sorted(medidas.items()):
                total = d["total"]
                hueco = ANCHO_BARRA - total
                print("Barra %-16s %4d pt de %d (hueco %d)" % (barra, total, ANCHO_BARRA, hueco))
                if hueco < 0:
                    error("REGLA", "ancho " + barra, "se pasa %d pt del ancho de la barra: AppKit esconde botones enteros (NSTouchBarItem.h:48-51)" % -hueco)
                elif hueco > HUECO_MAXIMO:
                    if barra in PERMITE_HUECO:
                        aviso("ancho " + barra, "queda un hueco negro de %d pt (permitido en esta revisión)" % hueco)
                    else:
                        error("REGLA", "ancho " + barra, "queda un hueco negro de %d pt: cada barra y cada panel deben llenar los %d pt" % (hueco, ANCHO_BARRA))
                for b in d["botones"]:
                    if b.get("conTexto") and b.get("tipo") not in ("escape", "close"):
                        holgura = b["ancho"] - b["contenido"]
                        if holgura < HOLGURA_MINIMA:
                            aviso("holgura " + b["clave"], "%r: width %d y contenido %.1f (holgura %.1f, mínimo recomendado %d): el texto podría cortarse" %
                                  (b["titulo"], b["ancho"], b["contenido"], holgura, HOLGURA_MINIMA))
            n_items = sum(1 for _ in _recorre(datos))
            print("Elementos: %d en total; grupos anidados: %s" % (n_items, anidados))
    sobran = existentes - usadas - {"estado"}
    if sobran:
        aviso("acciones.sh", "acciones que ningún botón llama: %s" % sorted(sobran))
    bajos = sorted(contrastes, key=lambda x: x[2])[:3]
    print("Contraste más bajo del texto blanco: " + "; ".join("%s %.2f:1" % (f, c) for _, f, c, _ in bajos))
    print("Guiones de AppleScript compilados sin correr (osacompile): %d distintos" % len(compilados))
    for i in info:
        print("INFO       ", i)
    for a in avisos:
        print("AVISO      ", a)
    for e in errores:
        print("ERROR      ", e)
    print("%d error(es), %d aviso(s)" % (len(errores), len(avisos)))
    return 1 if errores else 0


def _recorre(items):
    for it in items:
        yield it
        if isinstance(it, dict) and it.get("type") == "group":
            yield from _recorre(it.get("items", []))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
