#!/usr/bin/python3
"""Compara la foto de una barra de la Touch Bar con lo que el preset dice que debería verse: dónde empieza y termina cada botón, cuánto queda
negro al final y si algún botón falta (lo escondió el sistema) o se cortó.

Uso: /usr/bin/python3 -I -S comparar-foto.py <foto.png> <items.json> <escenario.json|-> <barra> <vista-v2>

  foto        PNG de 2170x60 px de la barra puesta, por ejemplo:  screencapture -x -b ~/foto.png   (sin permisos ni diálogos)
  barra       la ruta de la barra en el preset: principal, claudes, control, control/mas, control/musica, capturas
  vista-v2    el programa compilado de herramientas/vista-v2.swift (el que dice dónde debe caer cada botón)

Cómo se mide (igual que el medir_barra.py del coordinador): en cada columna de la foto se mira si hay algo más claro que el negro; los tramos
con algo son los botones (los que se tocan a menos de 3 pt se juntan: son las letras de un mismo botón). El bisel visible de un botón mide
width − 2 pt y empieza 1 pt después de su marco [FOTO real, 2026-10-24]. Con un tramo por botón, el parte dice la diferencia de cada uno en pt.
Si hay menos tramos que botones, el parte lo dice: o el sistema escondió botones (la barra se pasa del ancho) o se juntaron dos.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

if len(sys.argv) != 6:
    sys.stderr.write(__doc__)
    sys.exit(2)
foto, items, escenario, barra, vista = sys.argv[1:6]

# 1) lo esperado
r = subprocess.run([vista, "anchos", items, escenario], capture_output=True, text=True)
if r.returncode != 0:
    sys.exit("vista-v2 anchos falló: " + r.stderr.strip())
barras = json.loads(r.stdout)
if barra not in barras:
    sys.exit("no hay una barra '%s'; las que hay: %s" % (barra, ", ".join(sorted(barras))))
esperados = [(b["clave"], b["titulo"], b["x"] + 1.0, b["x"] + b["ancho"] - 1.0) for b in barras[barra]["botones"]]
total = barras[barra]["total"]

# 2) lo medido
with tempfile.TemporaryDirectory() as d:
    tmp = os.path.join(d, "m.bmp")
    subprocess.run(["/usr/bin/sips", "-s", "format", "bmp", foto, "--out", tmp], capture_output=True, check=True)
    b = open(tmp, "rb").read()
off = struct.unpack_from("<I", b, 10)[0]
w = struct.unpack_from("<i", b, 18)[0]
h = struct.unpack_from("<i", b, 22)[0]
bpp = struct.unpack_from("<H", b, 28)[0] // 8
fila = (w * bpp + 3) // 4 * 4


def px(x, y):
    yy = y if h < 0 else abs(h) - 1 - y
    i = off + yy * fila + x * bpp
    return b[i + 2], b[i + 1], b[i]


usado = [any(max(px(x, y)) > 40 for y in range(10, abs(h) - 10, 4)) for x in range(w)]
tramos, x = [], 0
while x < w:
    if usado[x]:
        s = x
        while x < w and usado[x]:
            x += 1
        tramos.append((s, x))
    else:
        x += 1
juntos = []
for s, e in tramos:
    if juntos and s - juntos[-1][1] < 6:
        juntos[-1] = (juntos[-1][0], e)
    else:
        juntos.append((s, e))
medidos = [(s / 2, e / 2) for s, e in juntos]

# 3) el parte
print("Barra %s: el preset espera %d botones y %.0f pt de ancho; la foto trae %d tramos y %d px de ancho (%.0f pt)." % (barra, len(esperados), total, len(medidos), w, w / 2))
peor = 0.0
if len(medidos) == len(esperados):
    for (clave, titulo, e0, e1), (m0, m1) in zip(esperados, medidos):
        d0, d1 = m0 - e0, m1 - e1
        peor = max(peor, abs(d0), abs(d1))
        marca = "" if abs(d0) <= 1.0 and abs(d1) <= 1.0 else "   <-- no coincide"
        print("  %-18s esperado %7.1f a %7.1f   medido %7.1f a %7.1f   diferencia %+5.1f / %+5.1f%s" % (clave, e0, e1, m0, m1, d0, d1, marca))
    print("Mayor diferencia: %.1f pt (hasta 1.0 pt se considera igual: el borde de un bisel redondeado)." % peor)
else:
    print("  esperado:", ", ".join("%.0f-%.0f" % (e0, e1) for _, _, e0, e1 in esperados))
    print("  medido:  ", ", ".join("%.0f-%.0f" % m for m in medidos))
    falta = len(esperados) - len(medidos)
    if falta > 0:
        print("  >> faltan %d botón(es): el sistema los escondió porque la barra se pasa del ancho (NSTouchBarItem.h:48-51), o se juntaron dos (separación menor de 3 pt)." % falta)
    else:
        print("  >> sobran %d tramo(s): algo del fondo o de un botón que no es un botón del preset." % -falta)
negro = (w / 2) - (medidos[-1][1] if medidos else 0)
print("Negro al final: %.1f pt de %.0f (1.0 pt es el margen del bisel del último botón; más es hueco)." % (negro, w / 2))
sys.exit(0 if len(medidos) == len(esperados) and peor <= 1.0 else 1)
