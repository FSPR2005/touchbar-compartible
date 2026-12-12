#!/usr/bin/python3
"""Sesiones de Claude Code en la Touch Bar (MTMR; BetterTouchTool con --json).

COPIA DE LA V3 de scripts/claude-barra.py (el original tiene candado y la huella 05966f35…: no se toca). La arma herramientas/armar_v3.py; no se edita a mano.
Dos cambios respecto al original. 1) Si la carpeta de una sesión o su ámbito son de la empresa (el filtro de 'empresa' de uso/uso_nucleo.py, importado: su
lista no se copia), el lugar muestra 'trabajo·<número de terminal>' en lugar de la carpeta; las demás carpetas se ven igual. Si el filtro no se puede cargar
no se sabe qué es de la empresa y no se muestra ninguna carpeta: todas salen como 'sesión·<número de terminal>'. Regla del dueño: nada de la empresa entra a
la barra. CLAUDE_BARRA_USO (la carpeta de uso_nucleo.py) existe solo para pruebas, igual que CLAUDE_ESTADO_DIR. 2) DIR_ICONOS sigue siendo scripts/iconos
(solo el modo --json, el de BetterTouchTool, usa esos íconos): una ruta absoluta, no una carpeta iconos/ junto a esta copia.

Lee /tmp/claude-estado-<uid>/<session_id>.json (solo archivos con nombre de UUID, como los nombra Claude Code),
cuenta solo las sesiones con el proceso vivo y las ordena por tty, para que cada botón conserve su lugar.
Forma de correrlo y de medirlo: README.md.

  claude-barra.py slot N [--json]    una línea: ícono del estado y carpeta (máx. 12 letras, con el número de
                                     terminal si otra sesión comparte carpeta); vacío si no hay
  claude-barra.py resumen [--json]   conteo por estado, por ejemplo "✻2 ✋1 💤1"; vacío si no hay sesiones
  claude-barra.py ir N               lleva a la pestaña de Terminal de la sesión N
                                     (con IR_SIMULAR=1 solo dice a cuál iría)
"""
import json
import os
import re
import sys
import unicodedata

# CLAUDE_ESTADO_DIR existe solo para pruebas: así no hace falta escribir estados falsos en la carpeta real
DIR_ESTADO = os.environ.get("CLAUDE_ESTADO_DIR") or "/tmp/claude-estado-%d" % os.getuid()
DIR_ICONOS = "__CASA__/touchbar/scripts/iconos"   # v3: los de scripts/iconos, como en el original (ruta absoluta, como las demás del proyecto)
MAX_CARPETA = 12
RE_TTY = re.compile(r"ttys([0-9]+)")   # se usa con fullmatch: equivale a ^ttys[0-9]+$ sin aceptar un "\n" al final
RE_SESION = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\.json")   # el nombre de cada sesión; nada más cuenta
USO = "uso: claude-barra.py slot N [--json] | resumen [--json] | ir N"

# MTMR no puede pintar el fondo: el estado va en el texto. U+FE0F pide el dibujo de color de ⚠.
ICONOS = {"trabajando": "✻", "te-necesita": "✋", "error": "⚠\ufe0f", "listo": "💤"}
ORDEN_RESUMEN = ("trabajando", "te-necesita", "error", "listo")
URGENCIA = ("te-necesita", "error", "trabajando", "listo")   # de más a menos urgente: manda en el color

# Solo para --json (BetterTouchTool): fondo y texto de cada estado, en el "R,G,B,A" de BTT.
COLORES = {
    "te-necesita": ("214,40,40,255", "255,255,255,255"),
    "error": ("127,29,29,255", "255,255,255,255"),
    "trabajando": ("217,119,87,255", "43,24,16,255"),
    "listo": ("107,114,128,255", "255,255,255,255"),
}
BARRITA = {"empresa": "empresa", "personal-separado": "personal", "personal": "personal"}

# Solo ASCII: el guion va por stdin y la tty por argumento, nunca dentro del texto del guion.
# Algunas ventanas de Terminal no tienen pestañas (por ejemplo, la de Configuración) y `tabs of` falla en ellas:
# la búsqueda va en un try por ventana, y la selección va fuera del try para que sus errores sí se vean.
GUION_IR = """on run argv
    set objetivo to item 1 of argv
    tell application "Terminal"
        set ventana to missing value
        set pestana to missing value
        repeat with w in windows
            try
                repeat with t in tabs of w
                    if (tty of t) is objetivo then
                        set ventana to contents of w
                        set pestana to contents of t
                        exit repeat
                    end if
                end repeat
            end try
            if pestana is not missing value then exit repeat
        end repeat
        if pestana is missing value then return "no-encontrada"
        set selected tab of ventana to pestana
        if miniaturized of ventana then set miniaturized of ventana to false
        set index of ventana to 1
        activate
        return "ok"
    end tell
end run
"""


class Falla(Exception):
    """Algo que impide cumplir la orden; el mensaje va a stderr."""


def aviso(mensaje):
    sys.stderr.write("claude-barra: %s\n" % mensaje)


def escribir(texto):
    """Una línea en UTF-8, sin depender del idioma del entorno. Un texto vacío no escribe nada."""
    if texto:
        sys.stdout.buffer.write((texto + "\n").encode("utf-8"))


def pid_vivo(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True   # el proceso existe, solo que no es de este usuario
    return True


def motivo_invalido(datos):
    """Por qué el contenido de un archivo de estado no sirve, o None si está bien."""
    if not isinstance(datos, dict):
        return "no es un objeto JSON"
    if datos.get("estado") not in tuple(ICONOS):
        return "estado desconocido: %r" % (datos.get("estado"),)
    pid = datos.get("pid")
    if type(pid) is not int or not 0 < pid < 2 ** 31:
        return "pid inválido: %r" % (pid,)
    if not isinstance(datos.get("tty"), str):
        return "tty inválida: %r" % (datos.get("tty"),)
    return None


def leer_sesion(ruta):
    """La sesión de un archivo de estado, o None si no se puede leer (en ese caso lo avisa)."""
    nombre = os.path.basename(ruta)
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except FileNotFoundError:
        return None   # la sesión terminó justo ahora y borró su archivo
    except (OSError, ValueError) as error:
        aviso("%s ilegible: %s" % (nombre, error))
        return None
    motivo = motivo_invalido(datos)
    if motivo:
        aviso("%s descartado: %s" % (nombre, motivo))
        return None
    desde = datos.get("desde")
    return {
        "archivo": nombre,
        "estado": datos["estado"],
        "ambito": datos["ambito"] if isinstance(datos.get("ambito"), str) else "",
        "carpeta": datos["carpeta"] if isinstance(datos.get("carpeta"), str) else "",
        "tty": datos["tty"],
        "pid": datos["pid"],
        "desde": desde if type(desde) in (int, float) else 0,
    }


def orden(sesion):
    """Por número de tty (ttys2 antes que ttys10); las que no tienen una tty válida van al final."""
    m = RE_TTY.fullmatch(sesion["tty"])
    return (int(m.group(1)) if m else sys.maxsize, sesion["desde"], sesion["archivo"])


def cargar_sesiones():
    try:
        nombres = sorted(n for n in os.listdir(DIR_ESTADO) if RE_SESION.fullmatch(n))
    except FileNotFoundError:
        return []   # ninguna sesión ha escrito su estado todavía
    sesiones = [leer_sesion(os.path.join(DIR_ESTADO, n)) for n in nombres]
    return sorted((s for s in sesiones if s and pid_vivo(s["pid"])), key=orden)


def carpeta_corta(carpeta):
    # una sola línea, sin caracteres de control (ni el ESC de un código ANSI) y con el acento en un solo carácter
    limpia = "".join(c for c in " ".join(carpeta.split()) if c.isprintable())
    return unicodedata.normalize("NFC", limpia)[:MAX_CARPETA].rstrip()


_filtro = []


def filtro_empresa():
    """uso/uso_nucleo.py (el filtro de 'empresa' del contador), importado una sola vez; None si no se puede cargar."""
    if not _filtro:
        try:
            carpeta = os.environ.get("CLAUDE_BARRA_USO") or "__CASA__/touchbar/uso"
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
    if repetida:
        m = RE_TTY.fullmatch(sesion["tty"])
        numero = str(int(m.group(1))) if m else "?"
        carpeta = carpeta[:MAX_CARPETA - len(numero) - 1].rstrip() + "·" + numero
    return (ICONOS[sesion["estado"]] + " " + carpeta).rstrip()


def texto_resumen(sesiones):
    cuenta = {}
    for s in sesiones:
        cuenta[s["estado"]] = cuenta.get(s["estado"], 0) + 1
    return " ".join("%s%d" % (ICONOS[e], cuenta[e]) for e in ORDEN_RESUMEN if e in cuenta)


def json_btt(texto, estado, ambito=None):
    """El JSON que BetterTouchTool acepta de un widget de script: texto, colores e ícono del muñequito."""
    import base64   # aquí y no arriba: el modo de texto, el de MTMR, corre cada pocos segundos y no lo necesita
    import time
    fondo, color_texto = COLORES[estado]
    datos = {"text": texto, "BTTTouchBarButtonColor": fondo, "BTTTouchBarFontColor": color_texto}
    icono = "trabajando-%d" % (int(time.time()) % 2 + 1) if estado == "trabajando" else estado
    if ambito in BARRITA:
        icono += "-" + BARRITA[ambito]
    try:
        with open(os.path.join(DIR_ICONOS, icono + ".png"), "rb") as f:
            datos["BTTIconData"] = base64.b64encode(f.read()).decode("ascii")
        datos["BTTTouchBarItemIconType"] = 0   # 0 = datos de imagen (1 = símbolo SF)
    except OSError as error:
        aviso("sin ícono: %s" % error)
    return json.dumps(datos, ensure_ascii=False)


def mostrar_slot(sesiones, n, como_json):
    if n > len(sesiones):
        return
    sesion = sesiones[n - 1]
    etiqueta = carpeta_corta(sesion["carpeta"])
    texto = texto_sesion(sesion, sum(1 for s in sesiones if carpeta_corta(s["carpeta"]) == etiqueta) > 1)
    escribir(json_btt(texto, sesion["estado"], sesion["ambito"]) if como_json else texto)


def mostrar_resumen(sesiones, como_json):
    texto = texto_resumen(sesiones)
    if texto and como_json:
        dominante = next(e for e in URGENCIA if any(s["estado"] == e for s in sesiones))
        texto = json_btt(texto, dominante)
    escribir(texto)


def ir(sesiones, n):
    """Salta a la pestaña de Terminal del lugar N, con las sesiones tal como están en este momento."""
    if n > len(sesiones):
        raise Falla("no hay sesión en el lugar %d" % n)
    tty = sesiones[n - 1]["tty"]
    if not RE_TTY.fullmatch(tty):
        raise Falla("la sesión %d no tiene una tty válida: %r" % (n, tty))
    ruta = "/dev/" + tty
    if os.environ.get("IR_SIMULAR") == "1":
        escribir("simulado: seleccionaría la pestaña " + ruta)
        return
    import subprocess   # aquí y no arriba: solo este camino lo necesita
    # 120 s: la primera vez macOS espera a que se acepte el permiso de Automatización
    try:
        resultado = subprocess.run(["/usr/bin/osascript", "-", ruta], input=GUION_IR.encode("ascii"),
                                   capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Falla("no pude correr osascript: %s" % error)
    if resultado.returncode != 0:
        raise Falla("osascript falló: %s" % resultado.stderr.decode("utf-8", "replace").strip())
    if resultado.stdout.strip() != b"ok":
        raise Falla("no hay una pestaña de Terminal con %s" % ruta)


def analizar(argv):
    """(orden, N, como_json) o None si los argumentos no son válidos."""
    como_json = argv[-1:] == ["--json"]
    args = argv[:-1] if como_json else argv
    if args == ["resumen"]:
        return "resumen", None, como_json
    if len(args) == 2 and args[0] in ("slot", "ir") and args[1].isascii() and args[1].isdigit() and int(args[1]) > 0:
        if args[0] == "ir" and como_json:
            return None
        return args[0], int(args[1]), como_json
    return None


def main(argv):
    pedido = analizar(argv)
    if pedido is None:
        aviso(USO)
        return 2
    comando, n, como_json = pedido
    try:
        sesiones = cargar_sesiones()
        if comando == "slot":
            mostrar_slot(sesiones, n, como_json)
        elif comando == "resumen":
            mostrar_resumen(sesiones, como_json)
        else:
            ir(sesiones, n)
    except (Falla, OSError) as error:
        aviso(str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
