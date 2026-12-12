#!/usr/bin/python3
"""Los dos íconos de la ranura 3 de la v3 (PNG de 48x48 con fondo transparente, celdas de 2x2 px como los demás):
ir-chrome.png (un globo: ir al navegador) e ir-terminal.png (una ventana con el indicador ">_": ir a Terminal).

Son dibujos propios: no usan los íconos de las apps (marcas de sus dueños). armar_v3.py los mete en el preset en base64.

Uso: /usr/bin/python3 -I -S iconos_ir.py <carpeta de salida>      escribe ir-chrome.png e ir-terminal.png
Necesita generar_iconos.py (el de la v1) en la misma carpeta.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generar_iconos as gi      # noqa: E402

AZUL_CLARO = (147, 197, 253, 255)
AZUL = (59, 130, 246, 255)
AZUL_OSC = (30, 58, 138, 255)
MARCO = (209, 213, 219, 255)
BARRA = (107, 114, 128, 255)
FONDO = (24, 24, 27, 255)
VERDE = (74, 222, 128, 255)


def globo():
    """Un globo: disco azul con su contorno, el ecuador, dos paralelos y un meridiano en forma de elipse."""
    lz = gi.Lienzo()
    cx = cy = 12.0
    for r in range(24):
        for c in range(24):
            dx, dy = c + 0.5 - cx, r + 0.5 - cy
            d = math.hypot(dx, dy)
            if d <= 10.2:
                lz.g[r][c] = AZUL_OSC
            if 9.0 <= d <= 10.2:
                lz.g[r][c] = AZUL_CLARO                              # contorno
            elif d < 9.0:
                if abs(dy) < 0.6 or abs(abs(dy) - 4.5) < 0.5:        # ecuador y dos paralelos
                    lz.g[r][c] = AZUL
                if abs(math.hypot(dx / 4.2, dy / 9.0) - 1.0) < 0.12:  # meridiano (elipse)
                    lz.g[r][c] = AZUL
                if abs(dx) < 0.6:                                     # meridiano central
                    lz.g[r][c] = AZUL
    return lz


def terminal():
    """Una ventana oscura con marco claro, su barra de título y el indicador ">_" en verde."""
    lz = gi.Lienzo()
    lz.rect(2, 3, 21, 20, MARCO)          # marco
    lz.rect(3, 4, 20, 19, FONDO)          # pantalla
    lz.rect(3, 4, 20, 5, BARRA)           # barra de título
    for k, (c, r) in enumerate([(6, 9), (7, 10), (8, 11), (7, 12), (6, 13)]):   # ">"
        lz.rect(c, r, c, r, VERDE)
        if k in (1, 2, 3):
            lz.rect(c - 1, r, c - 1, r, VERDE)
    lz.rect(10, 15, 15, 15, VERDE)        # "_"
    return lz


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    carpeta = argv[0]
    os.makedirs(carpeta, exist_ok=True)
    for nombre, lz in (("ir-chrome", globo()), ("ir-terminal", terminal())):
        with open(os.path.join(carpeta, nombre + ".png"), "wb") as f:
            f.write(gi.png(lz.g))
    print("escribí ir-chrome.png e ir-terminal.png en", carpeta)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
