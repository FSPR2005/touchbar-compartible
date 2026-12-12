#!/usr/bin/python3
"""Valida un items.json como lo leería MTMR 0.27 y contra las reglas del encargo.

Uso: /usr/bin/python3 -I validar-mtmr.py <items.json>
Reproduce a mano las reglas de ItemsParsing.swift (v0.27); las citas archivo:línea son de ese código.
Tres niveles: CRASH (MTMR se cae al cargar: try! en ItemsParsing.swift:6), DESCONOCIDO (el botón sale como
"unknown", ItemsParsing.swift:37-43) y REGLA (incumple una condición del encargo o del consejo).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HOME = "__CASA__"
SCRIPTS = HOME + "/touchbar/scripts"
ICONOS = SCRIPTS + "/iconos"
PYFLAGS = ["-I", "-S", "-X", "pycache_prefix=" + HOME + "/Library/Caches/com.apple.python"]

# ItemsParsing.swift:57-225 (predefinidos) y TouchBarController.swift:95-117 (exitTouchbar y close)
PREDEFINIDOS = {"escape", "delete", "brightnessUp", "brightnessDown", "illuminationUp", "illuminationDown",
                "volumeDown", "volumeUp", "mute", "previous", "play", "next", "sleep", "displaySleep",
                "exitTouchbar", "close"}
# ItemsParsing.swift:314-336
TIPOS = {"staticButton", "appleScriptTitledButton", "shellScriptTitledButton", "timeButton", "battery", "dock",
         "volume", "brightness", "weather", "yandexWeather", "currency", "inputsource", "music", "group",
         "nightShift", "dnd", "pomodoro", "network", "darkMode", "swipe", "upnext"}
PROHIBIDOS_POR_RED = {"weather", "yandexWeather", "currency", "upnext"}   # URLSession o ubicacion (README y codigo)
ALINEACIONES = {"left", "center", "right"}                                # ItemsParsing.swift:796-800
DISPARADORES = {"singleTap", "doubleTap", "tripleTap", "longTap"}         # ItemsParsing.swift:456-461
ACCIONES = {"hidKey", "keyPress", "appleScript", "shellScript", "openUrl"}  # ItemsParsing.swift:473-479
# Widgets que fijan su propio ancho en el init: un "width" del JSON se suma como segunda restriccion
# (DarkModeBarItem.swift:12, DnDBarItem.swift:17, NightShiftBarItem.swift:32)
ANCHO_PROPIO = {"darkMode", "dnd", "nightShift"}
# Anchos medidos con AppKit (NSButton rounded, fuente de sistema de 15 pt) para los botones sin "width"
ANCHO_AUTO = {"Claudes ▸": 87, "Control ▸": 82, "Capturas ▸": 94,
              "🔕 No molestar": 129, "🔔 Avisos": 90, "🔒 Bloquear": 107, "Área → portapapeles": 163,
              "Área → archivo": 123, "Ventana": 76, "Pantalla": 74, "Grabar": 67}
# El ultimo es el boton de sesion: icono de 24 pt + 12 letras de carpeta (medido: 143 a 173)
ANCHO_POR_TIPO = {"close": 30, "darkMode": 24, "nightShift": 28, "appleScriptTitledButton": 165}
ANCHO_OFICIAL_BARRA = 1085   # Touch Bar de 13": 2170x60 px = 1085x30 pt
SEPARACION = 8               # BasicView.swift:29

errores = []
avisos = []
comandos_py = []
compilados = [0]


def error(nivel, ruta, mensaje):
    errores.append("%-11s %s: %s" % (nivel, ruta, mensaje))


def aviso(ruta, mensaje):
    avisos.append("%s: %s" % (ruta, mensaje))


def es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def es_entero(v):
    return isinstance(v, int) and not isinstance(v, bool)


def cadena_opcional(d, clave):
    return clave not in d or d[clave] is None or isinstance(d[clave], str)


# ---------- Source (ItemsParsing.swift:707-743) ----------
def revisar_source(v, ruta, nivel):
    if not isinstance(v, dict):
        error(nivel, ruta, "debe ser un objeto con filePath, base64 o inline")
        return False
    ok = True
    for k in ("filePath", "base64", "inline"):
        if not cadena_opcional(v, k):
            error(nivel, ruta + "." + k, "debe ser texto")
            ok = False
    return ok


# ---------- Action (ItemsParsing.swift:455-530) ----------
def revisar_accion(a, ruta, nivel):
    if not isinstance(a, dict):
        error(nivel, ruta, "cada accion es un objeto")
        return
    if a.get("trigger") not in DISPARADORES:
        error(nivel, ruta + ".trigger", "obligatorio, uno de %s" % sorted(DISPARADORES))
    tipo = a.get("action")
    if tipo is None:
        return
    if tipo not in ACCIONES:
        error(nivel, ruta + ".action", "valor desconocido %r" % (tipo,))
        return
    if tipo == "hidKey":
        if not es_entero(a.get("keycode")):
            error(nivel, ruta + ".keycode", "hidKey pide un keycode entero (Int32)")
    elif tipo == "keyPress":
        if not es_entero(a.get("keycode")):
            error(nivel, ruta + ".keycode", "keyPress pide un keycode entero")
    elif tipo == "appleScript":
        if "actionAppleScript" not in a:
            error(nivel, ruta, "appleScript pide actionAppleScript")
        else:
            revisar_source(a["actionAppleScript"], ruta + ".actionAppleScript", nivel)
    elif tipo == "shellScript":
        if not isinstance(a.get("executablePath"), str):
            error(nivel, ruta + ".executablePath", "shellScript pide executablePath (texto)")
        else:
            revisar_ejecutable(a["executablePath"], ruta + ".executablePath")
        args = a.get("shellArguments")
        if args is not None and not (isinstance(args, list) and all(isinstance(x, str) for x in args)):
            error(nivel, ruta + ".shellArguments", "debe ser una lista de textos")
        if a.get("executablePath") == "/usr/bin/python3" and isinstance(args, list):
            comandos_py.append((ruta, ["/usr/bin/python3"] + args))
    elif tipo == "openUrl":
        if not isinstance(a.get("url"), str):
            error(nivel, ruta + ".url", "openUrl pide url (texto)")


def revisar_ejecutable(ruta_exe, ruta):
    if not ruta_exe.startswith("/"):
        error("REGLA", ruta, "ruta no absoluta: %s" % ruta_exe)
    elif not (os.path.isfile(ruta_exe) and os.access(ruta_exe, os.X_OK)):
        aviso(ruta, "no existe o no es ejecutable ahora: %s" % ruta_exe)


# ---------- parametros generales (ItemsParsing.swift:657-698): un tipo mal puesto aqui TUMBA a MTMR ----------
def revisar_generales(item, ruta):
    if "width" in item and item["width"] is not None and not es_numero(item["width"]):
        error("CRASH", ruta + ".width", "debe ser numero (CGFloat); un texto tumba la carga")
    if "image" in item and item["image"] is not None:
        revisar_source(item["image"], ruta + ".image", "CRASH")
    if "align" in item and item["align"] is not None and item["align"] not in ALINEACIONES:
        error("CRASH", ruta + ".align", "debe ser left, center o right; otro valor tumba la carga")
    if "bordered" in item and item["bordered"] is not None and not isinstance(item["bordered"], bool):
        error("CRASH", ruta + ".bordered", "debe ser true/false sin comillas; un texto tumba la carga (el README se equivoca)")
    if "background" in item and item["background"] is not None and not isinstance(item["background"], str):
        error("CRASH", ruta + ".background", "debe ser texto")
    if "title" in item and item["title"] is not None and not isinstance(item["title"], str):
        error("CRASH", ruta + ".title", "debe ser texto")


# ---------- acciones heredadas (ItemsParsing.swift:532-646) ----------
def revisar_heredadas(item, ruta):
    for prefijo, claves in (("", ("action", "keycode", "actionAppleScript", "executablePath", "shellArguments", "url")),
                            ("long", ("longAction", "longKeycode", "longActionAppleScript", "longExecutablePath",
                                      "longShellArguments", "longUrl"))):
        clave_tipo = claves[0]
        tipo = item.get(clave_tipo)
        if tipo is None:
            continue
        if tipo not in ACCIONES:
            error("DESCONOCIDO", ruta + "." + clave_tipo, "valor desconocido %r" % (tipo,))
            continue
        if tipo in ("hidKey", "keyPress") and not es_entero(item.get(claves[1])):
            error("DESCONOCIDO", ruta + "." + claves[1], "falta el keycode entero")
        if tipo == "appleScript" and claves[2] not in item:
            error("DESCONOCIDO", ruta + "." + claves[2], "falta")
        if tipo == "shellScript" and not isinstance(item.get(claves[3]), str):
            error("DESCONOCIDO", ruta + "." + claves[3], "falta el ejecutable")
        if tipo == "openUrl" and not isinstance(item.get(claves[5]), str):
            error("DESCONOCIDO", ruta + "." + claves[5], "falta la url")


def revisar_item(item, ruta, anidado=False):
    if not isinstance(item, dict):
        error("CRASH", ruta, "cada elemento es un objeto")
        return
    tipo = item.get("type")
    if not isinstance(tipo, str):
        error("CRASH", ruta + ".type", "obligatorio y de texto (ItemsParsing.swift:32)")
        return
    # ItemsParsing.swift:33: "actions" se decodifica con try: si esta mal, tumba la carga
    if "actions" in item and item["actions"] is not None:
        if not isinstance(item["actions"], list):
            error("CRASH", ruta + ".actions", "debe ser una lista")
        else:
            for i, a in enumerate(item["actions"]):
                revisar_accion(a, "%s.actions[%d]" % (ruta, i), "CRASH")
    revisar_generales(item, ruta)

    if tipo in PREDEFINIDOS:
        return
    if tipo not in TIPOS:
        error("DESCONOCIDO", ruta + ".type", "tipo %r no existe en 0.27: saldria como boton 'unknown'" % tipo)
        return
    if tipo in PROHIBIDOS_POR_RED:
        error("REGLA", ruta + ".type", "%s usa la red o la ubicacion" % tipo)
    revisar_heredadas(item, ruta)
    if tipo in ("appleScriptTitledButton", "shellScriptTitledButton"):
        if "source" not in item or not revisar_source(item["source"], ruta + ".source", "DESCONOCIDO"):
            error("DESCONOCIDO", ruta + ".source", "obligatorio (ItemsParsing.swift:343, 349)")
        iv = item.get("refreshInterval")
        if iv is not None and not es_numero(iv):
            error("DESCONOCIDO", ruta + ".refreshInterval", "debe ser numero")
        if es_numero(iv) and iv < 3:
            error("REGLA", ruta + ".refreshInterval", "%s s: nada se refresca mas rapido que cada 3 s" % iv)
        if "refreshInterval" not in item:
            error("REGLA", ruta, "sin refreshInterval: MTMR usaria 1800 s (ItemsParsing.swift:344, 350)")
        if tipo == "appleScriptTitledButton":
            alt = item.get("alternativeImages", {})
            if not isinstance(alt, dict):
                error("DESCONOCIDO", ruta + ".alternativeImages", "debe ser un diccionario etiqueta -> imagen")
            else:
                for etiqueta, src in alt.items():
                    revisar_source(src, "%s.alternativeImages.%s" % (ruta, etiqueta), "DESCONOCIDO")
                    revisar_png(src, "%s.alternativeImages.%s" % (ruta, etiqueta))
            inline = (item.get("source") or {}).get("inline", "")
            for etiqueta in set(re.findall(r'"((?:trabajando-|te-necesita|error|listo)[^"]*)"', inline)):
                etiqueta = etiqueta.rstrip("-")
                if etiqueta in ("trabajando",):
                    continue
                if etiqueta.startswith("trabajando-"):
                    nombres = ["trabajando-1", "trabajando-2"]
                else:
                    nombres = [etiqueta]
                for n in nombres:
                    if n not in alt:
                        error("REGLA", ruta, "el guion puede devolver la etiqueta %r y no esta en alternativeImages" % n)
            if "width" in item:
                if re.search(r'return \{"", ', inline):
                    error("REGLA", ruta + ".width", "el boton puede quedar vacio (se oculta con width 0, "
                          "ShellScriptTouchBarItem.swift:49 / AppleScriptTouchBarItem.swift:52) y chocaria con width")
            if item.get("bordered") is True:
                aviso(ruta, "bordered se ignora en appleScriptTitledButton (AppleScriptTouchBarItem.swift:24)")
            revisar_compilacion(inline, ruta + ".source.inline")
        if tipo == "shellScriptTitledButton":
            if "background" in item:
                aviso(ruta, "background se pisa con el color ANSI de la salida (ShellScriptTouchBarItem.swift:41-46)")
            inline = (item.get("source") or {}).get("inline", "")
            comandos_py.append((ruta + ".source.inline", inline.split()))
    elif tipo == "staticButton":
        if not isinstance(item.get("title"), str):
            error("DESCONOCIDO", ruta + ".title", "staticButton exige title (ItemsParsing.swift:354)")
    elif tipo == "group":
        sub = item.get("items")
        if not isinstance(sub, list):
            error("DESCONOCIDO", ruta + ".items", "group exige items (ItemsParsing.swift:405)")
        else:
            if anidado:
                error("REGLA", ruta, "grupo dentro de grupo: no probado")
            for i, s in enumerate(sub):
                revisar_item(s, "%s.items[%d]" % (ruta, i), anidado=True)
            tipos = [s.get("type") for s in sub if isinstance(s, dict)]
            for obligatorio in ("close", "escape"):
                if obligatorio not in tipos:
                    error("REGLA", ruta, "el panel no tiene %r" % obligatorio)
    elif tipo in ("brightness",):
        iv = item.get("refreshInterval")
        if iv is not None and not es_numero(iv):
            error("DESCONOCIDO", ruta + ".refreshInterval", "debe ser numero")
        if iv is None or (es_numero(iv) and iv < 3):
            error("REGLA", ruta + ".refreshInterval", "brightness usa 0.5 s por omision (ItemsParsing.swift:375): fijalo en 3 o mas")
    if tipo in ANCHO_PROPIO and "width" in item:
        error("REGLA", ruta + ".width", "%s ya fija su ancho: otro width choca" % tipo)


def revisar_png(src, ruta):
    if isinstance(src, dict) and isinstance(src.get("filePath"), str):
        p = src["filePath"]
        if not p.startswith(ICONOS + "/") or not p.endswith(".png"):
            error("REGLA", ruta, "filePath fuera de %s o que no es .png: %s" % (ICONOS, p))
        elif not os.path.isfile(p):
            error("REGLA", ruta, "no existe el icono %s" % p)


def revisar_compilacion(guion, ruta):
    """Compila el AppleScript sin correrlo (osacompile no envia eventos a ninguna app)."""
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__))) as d:
        fuente = os.path.join(d, "g.applescript")
        with open(fuente, "w", encoding="utf-8") as f:
            f.write(guion)
        r = subprocess.run(["/usr/bin/osacompile", "-o", os.path.join(d, "g.scpt"), fuente], capture_output=True)
        compilados[0] += 1
        if r.returncode != 0:
            error("REGLA", ruta, "no compila: " + r.stderr.decode("utf-8", "replace").strip())


def recorrer(items, ruta, funcion):
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        funcion(item, "%s[%d]" % (ruta, i))
        if item.get("type") == "group" and isinstance(item.get("items"), list):
            recorrer(item["items"], "%s[%d].items" % (ruta, i), funcion)


def revisar_osascript_y_python(item, ruta):
    for i, a in enumerate(item.get("actions") or []):
        if isinstance(a, dict) and a.get("action") == "shellScript" and a.get("executablePath") == "/usr/bin/osascript":
            args = a.get("shellArguments") or []
            lineas = [args[j + 1] for j in range(0, len(args) - 1, 2) if args[j] == "-e"]
            if not lineas or len(lineas) * 2 != len(args):
                error("REGLA", "%s.actions[%d]" % (ruta, i), "osascript solo con pares -e <linea>")
            else:
                revisar_compilacion("\n".join(lineas), "%s.actions[%d]" % (ruta, i))


def revisar_python(ruta, argv):
    """Regla 1 del consejo: /usr/bin/python3 -I -S -X pycache_prefix=<cache> <script absoluto>."""
    if "/usr/bin/python3" not in argv:
        return
    i = argv.index("/usr/bin/python3")
    esperado = PYFLAGS
    if argv[i + 1:i + 1 + len(esperado)] != esperado:
        error("REGLA", ruta, "la llamada a Python no es /usr/bin/python3 %s" % " ".join(esperado))
        return
    guion = argv[i + 1 + len(esperado)] if len(argv) > i + 1 + len(esperado) else ""
    if not guion.startswith(SCRIPTS + "/") or not guion.endswith(".py"):
        error("REGLA", ruta, "el guion no es uno de %s: %r" % (SCRIPTS, guion))
    elif not os.path.isfile(guion):
        aviso(ruta, "todavia no existe %s" % guion)


def textos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, list):
        for v in valor:
            yield from textos(v)
    elif isinstance(valor, dict):
        for v in valor.values():
            yield from textos(v)


def revisar_texto_prohibido(items):
    for t in textos(items):
        for palabra in (r"(^|[;&|\s/])top(\s|$)", r"\bsudo\b", r"\bcurl\b", r"\bwget\b", r"https?:", r"\bnc\b", r"\bssh\b"):
            if re.search(palabra, t):
                error("REGLA", "texto", "contiene %s: %s" % (palabra, t[:60]))
        if "~" in t and "/" in t:
            error("REGLA", "texto", "ruta con ~ (todo va con ruta absoluta): %s" % t[:60])


def presupuesto(items):
    """Estima el ancho de la barra principal: ancho fijo o medido de cada boton, mas la separacion de 8 pt."""
    clusteres = {"left": [], "center": [], "right": []}
    for it in items:
        ancho = it.get("width")
        if ancho is None:
            ancho = ANCHO_AUTO.get(it.get("title"))
        if ancho is None:
            aviso("presupuesto", "sin ancho conocido para %r: se cuenta 80" % (it.get("title") or it.get("type")))
            ancho = 80
        alineacion = it.get("align", "center")
        clusteres[alineacion if alineacion in clusteres else "center"].append(ancho)
    izq, cen, der = (sum(c) + SEPARACION * max(len(c) - 1, 0) for c in (clusteres["left"], clusteres["center"], clusteres["right"]))
    cen += max(len(clusteres["center"]) - 1, 0) * (1 - SEPARACION)   # ScrollViewItem.swift:9: separacion de 1 pt
    total = izq + cen + der + SEPARACION * 2
    return izq, cen, der, total


def ancho_panel(panel):
    sub = panel["items"]
    return sum(s.get("width", ANCHO_AUTO.get(s.get("title"), ANCHO_POR_TIPO.get(s.get("type"), 90))) for s in sub) + SEPARACION * (len(sub) - 1)


def main(argv):
    if len(argv) != 1:
        sys.stderr.write(__doc__)
        return 2
    with open(argv[0], "rb") as f:
        crudo = f.read()
    texto = crudo.decode("utf-8")
    # SupportHelpers.swift:19: stripComments borra " //..." y "/*...*/"; el archivo no debe contener nada de eso
    limpio = re.sub(r'((\s|,)/\*[\s\S]*?\*/)|(( |, ")//.*)', "", texto)
    if limpio != texto:
        error("REGLA", "archivo", "stripComments de MTMR cambiaria el texto (hay ' //' o '/*' dentro)")
    try:
        datos = json.loads(texto)
    except ValueError as e:
        error("CRASH", "archivo", "JSON invalido: %s" % e)
        datos = None
    if datos is not None:
        if not isinstance(datos, list):
            error("CRASH", "archivo", "la raiz debe ser una lista (ItemsParsing.swift:6)")
        else:
            for i, item in enumerate(datos):
                revisar_item(item, "[%d]" % i)
            recorrer(datos, "", revisar_osascript_y_python)
            for ruta, argv_py in comandos_py:
                revisar_python(ruta, argv_py)
            revisar_texto_prohibido(datos)
            izq, cen, der, total = presupuesto(datos)
            print("Barra principal: izquierda %d + centro %d + derecha %d + separaciones = %d pt de %d (margen %d)"
                  % (izq, cen, der, total, ANCHO_OFICIAL_BARRA, ANCHO_OFICIAL_BARRA - total))
            if total > ANCHO_OFICIAL_BARRA - 60:
                error("REGLA", "presupuesto", "menos de 60 pt de margen")
            for it in datos:
                if it.get("type") == "group":
                    w = ancho_panel(it)
                    print("Panel %-12s %d pt de %d" % (it.get("title"), w, ANCHO_OFICIAL_BARRA))
                    if w > ANCHO_OFICIAL_BARRA - 60:
                        error("REGLA", "panel " + str(it.get("title")), "no cabe")
            print("Elementos de primer nivel: %d; con los de los paneles: %d"
                  % (len(datos), sum(1 + (len(x["items"]) if x.get("type") == "group" else 0) for x in datos)))
    print("AppleScript compilados sin correr (osacompile): %d" % compilados[0])
    for a in avisos:
        print("AVISO      ", a)
    for e in errores:
        print("ERROR      ", e)
    print("%d error(es), %d aviso(s)" % (len(errores), len(avisos)))
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
