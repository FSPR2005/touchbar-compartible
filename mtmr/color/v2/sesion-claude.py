#!/usr/bin/python3
"""Dice en qué estado está la sesión de Claude Code que corre en una pestaña de Terminal, a partir de su tty.

Uso: sesion-claude.py ttysNNN        imprime UNA palabra: trabajando, te-necesita, error, listo o ninguna

Lo usan los botones '/clear' y 'Cierre' de la Touch Bar (acciones.sh de la v2) para no teclear nunca en una pestaña que no sea
una sesión de Claude, ni borrar una sesión que está trabajando. Lee /tmp/claude-estado-<uid>/<uuid>.json con las mismas reglas que
scripts/claude-barra.py (solo archivos con nombre de UUID, estado conocido, pid vivo y tty que coincida exactamente) y solo imprime el estado:
nunca la carpeta ni nada del contenido. Si varias sesiones vivas comparten la tty, gana la más urgente (trabajando antes que listo).
CLAUDE_ESTADO_DIR existe solo para pruebas.
"""
import json
import os
import re
import sys

DIR_ESTADO = os.environ.get("CLAUDE_ESTADO_DIR") or "/tmp/claude-estado-%d" % os.getuid()
RE_TTY = re.compile(r"ttys[0-9]+")
RE_SESION = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\.json")
ESTADOS = ("trabajando", "te-necesita", "error", "listo")   # de más a menos 'ocupada': la primera que coincida es la que se informa


def pid_vivo(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True   # existe, solo que no es de este usuario
    return True


def main(argv):
    if len(argv) != 2 or not RE_TTY.fullmatch(argv[1]):
        sys.stderr.write("uso: sesion-claude.py ttysNNN (solo 'ttys' y dígitos)\n")
        return 2
    tty = argv[1]
    encontrados = set()
    try:
        nombres = sorted(n for n in os.listdir(DIR_ESTADO) if RE_SESION.fullmatch(n))
    except FileNotFoundError:
        nombres = []
    for nombre in nombres:
        try:
            with open(os.path.join(DIR_ESTADO, nombre), encoding="utf-8") as f:
                datos = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(datos, dict) or datos.get("tty") != tty or datos.get("estado") not in ESTADOS:
            continue
        pid = datos.get("pid")
        if type(pid) is not int or not 0 < pid < 2 ** 31 or not pid_vivo(pid):
            continue
        encontrados.add(datos["estado"])
    print(next((e for e in ESTADOS if e in encontrados), "ninguna"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
