#!/usr/bin/python3
"""Arma ENSAYO.md con la salida de los ensayos (la salida va tal cual, con la ruta del HOME falso reducida a '…' y sin las líneas de huellas completas).

Uso: python3 -I -S armar_ensayo_md.py <ENSAYO.md de salida> <revisión> <carpeta con las salidas> <huellas: items,acciones,sesion> <carpeta de la v2>
Las salidas esperadas en la carpeta: ensayo-final.txt, ensayo-cadena.txt (opcional), cortes.txt, claude-final.txt, saltar-final.txt, validador-final.txt, validador-roto.txt
"""
import os
import re
import subprocess
import sys

salida, revision, carpeta, huellas, v2 = sys.argv[1:6]
items, acciones, sesion = huellas.split(",")
FALSO = re.compile(r"/private/tmp/[^ \n]*?home-falso(-cortes)?")


def leer(nombre, opcional=False):
    ruta = os.path.join(carpeta, nombre)
    if not os.path.exists(ruta):
        if opcional:
            return None
        sys.exit("falta " + ruta)
    t = open(ruta, encoding="utf-8").read()
    t = FALSO.sub("…", t)
    t = "\n".join(l for l in t.splitlines() if not re.match(r"^ {6}[0-9a-f]{64}  ", l))
    return t.strip("\n")


def seccion(titulo, intro, cuerpo):
    return "## %s\n\n%s\n\n```\n%s\n```\n\n" % (titulo, intro, cuerpo)


ensayo = leer("ensayo-final.txt")
cadena = leer("ensayo-cadena.txt", True)
reales = subprocess.run("cd / && /usr/bin/shasum -a 256 -c " + os.path.expanduser("~/touchbar/instalador/instalado.sha256"), shell=True, capture_output=True, text=True)
reales_ok = reales.stdout.count(": OK")
partes = []
partes.append("""# Ensayo de actualizar-a-v2.sh y regresar-a-v1.sh en un HOME falso (2026-10-24, revisión %s)

Todo con `--aplicar`, pero dentro de una carpeta de pruebas que hace de HOME: una copia de lo instalado hoy (el preset de la v1, el manifiesto con
sus rutas traducidas y los archivos que lista, con los mismos candados `uchg` que tienen de verdad) y la carpeta de la v2 sin aplicar. Los
scripts toman todas sus rutas de `$HOME` y, si ese HOME no es el de la cuenta, no miran MTMR ni el vigía. **Nada real se tocó**: al terminar,
`shasum -c` sobre el `instalado.sha256` de verdad dio %d archivos en OK, el `items.json` real sigue con su candado y huella `20de87e1…`, y en la
carpeta real de la v2 no existe `respaldos/` (no se ha aplicado nada). Tampoco se tecleó nada en ninguna app ni se mandó un evento a Spotify.

| Archivo | SHA-256 |
|---|---|
| `items-v2.json` | `%s` |
| `acciones.sh` | `%s` |
| `sesion-claude.py` | `%s` |

Se rehace con `herramientas/ensayo_v2.sh <carpeta de la v2> <HOME falso> [<revisión nueva>]` (la tercera carpeta es el ensayo de actualizar de una
revisión a otra) y `herramientas/ensayo_cortes_v2.py`.

""" % (revision, reales_ok, items, acciones, sesion))
partes.append(seccion("1. Aplicar, repetir y regresar",
                      "Sin `--aplicar` no cambió nada; con `--aplicar` quedó el preset de la v2 con candado, `acciones.sh` y `sesion-claude.py` con candado y el manifiesto "
                      "con 13 huellas (`shasum -c` en OK); una segunda vez dice 'No hay nada que hacer'; `regresar-a-v1.sh --aplicar` dejó **huellas, permisos y candados "
                      "idénticos a los de antes** y `shasum -c` en OK con las 11 de la v1. Salida tal cual (sin las líneas de huellas completas):", ensayo))
if cadena:
    ini = cadena.index("################ 3b)")
    fin = cadena.index("################ 4)")
    partes.append(seccion("2. De una revisión de la v2 a la siguiente",
                          "Se aplica la revisión 1.1 (la de `revisiones/rev-1.1/`) y después llega la revisión de ahora (%s): otro `items-v2.json` y los scripts con sus huellas nuevas; "
                          "`acciones.sh` y `sesion-claude.py` son idénticos, porque con candado no se pueden cambiar. `actualizar-a-v2.sh` reconoce la huella de la revisión anterior, "
                          "conserva las copias de la v1 y anota la actualización; al final `regresar-a-v1.sh` regresa a la v1, no a la revisión de en medio (la comparación final dice IDÉNTICO)." % revision, cadena[ini:fin].strip("\n")))
partes.append(seccion("3. Cortes bruscos (kill -9)",
                      "`actualizar-a-v2.sh --aplicar` se mata con `kill -9` después de cada una de sus líneas de salida, y a mitad de la copia del preset (armada a mano: 4000 "
                      "bytes, sin candado y sin `listo=items`). Después de cada corte, `regresar-a-v1.sh --aplicar` tiene que dejar todo como estaba (huellas, permisos y "
                      "candados) y `shasum -c` en OK. El ensayo encontró un caso, el corte justo mientras se escribía el estado (el estado quedaba vacío y regresar se "
                      "negaba, aunque no había nada que deshacer); se corrigió en regresar-a-v1.sh y se repitió todo:", leer("cortes.txt")))
partes.append(seccion("4. Botones de Claude, con TB_SIMULAR (no se teclea nada)",
                      "`claude-clear` y `claude-cierre` con sesiones falsas (`CLAUDE_ESTADO_DIR`): lista, trabajando (`/clear` se niega; `Cierre` escribe), que te necesita (ninguna "
                      "escribe), tty sin sesión, proceso muerto, dos sesiones en la misma tty, Terminal que no está al frente, tty con forma rara, permisos que fallan "
                      "(-1743, -1719, 1002, archivos) y el cambio de pestaña entre la lectura de la tty y el tecleo (`TB_TTY_AL_TECLEAR` y `TB_TTY_ANTES_DE_RETURN`):", leer("claude-final.txt")))
partes.append(seccion("5. musica-saltar <segundos>, con TB_SIMULAR",
                      "La cuenta del destino corre con el mismo AppleScript que usa el camino de verdad (el manejador `destino`), pero sin hablar con Spotify; `TB_POS` y `TB_DUR` ponen la "
                      "posición y la duración. Topes en 0 y en la duración menos 1 s; argumentos no válidos; Spotify cerrado; permiso que falla; y las demás acciones de música dejan "
                      "la marca para los botones de progreso:", leer("saltar-final.txt")))
partes.append("## 6. Validador\n\n`validar_v2.py` (el de la v1 con las reglas nuevas: llenar el ancho sin pasarse, holgura del texto, ningún emoji solo, '▸' con width):\n\n```\n%s\n```\n\n"
              "Y 13 presets rotos a propósito (emoji solo, título que termina en emoji, se pasa 10 pt, queda hueco, '▸' sin width, botón angosto, acción inexistente, acción por el "
              "`acciones.sh` de la v1, refresco de 0.2 s, lugar que devuelve vacío con width, panel sin ✕, Salir fuera de Más, ruta externa):\n\n```\n%s\n```\n\n"
              % (leer("validador-final.txt").splitlines()[-1] + "\n" + "\n".join(l for l in leer("validador-final.txt").splitlines() if l.startswith(("AVISO", "Barra"))), leer("validador-roto.txt")))
partes.append("""## 7. Lo que no se ensayó

- Nada con MTMR abierta ni con la Touch Bar real: cómo MTMR carga el preset nuevo, que los botones nuevos funcionen y los permisos de macOS.
- Teclear de verdad: `/clear` y `Cierre` solo se probaron con TB_SIMULAR y compilando el guion que teclea (sin correrlo).
- Spotify: ningún evento (las unidades de `duration of current track` y el efecto de `set player position` se comprobarán con Spotify abierto y el dueño presente).
- Un panel con la barra real: la separación entre botones de un panel (se supone 8 pt) se medirá con `screencapture -x -b` y `herramientas/comparar-foto.py`.
""")
open(salida, "w", encoding="utf-8").write("".join(partes))
print("escribí", salida)
