#!/usr/bin/python3
"""Íconos nuevos de la v2 (PNG de 48x48 con fondo transparente, mismo estilo de celdas de 2x2 px que la v1):
saltos de 10 y de 30 segundos (anillo con flecha y el número), portapapeles, paleta de color y candado.

Los tres últimos reemplazan a los botones de 40 pt que solo llevaban un emoji (📋, 🎨, 🔒): MTMR 0.27 los dibuja vacíos
(CustomButtonTouchBarItem.swift:337; ver RESPUESTAS-MTMR.md, sección 6).

Uso: /usr/bin/python3 -I -S iconos_v2.py <carpeta de salida>            escribe los PNG
     /usr/bin/python3 -I -S iconos_v2.py --hoja <salida.png>             hoja ampliada para revisarlos a ojo
Necesita generar_iconos.py (el de la v1) en la misma carpeta.
"""
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generar_iconos as gi      # noqa: E402

BLANCO = gi.BLANCO
GRIS_CLARO = (209, 213, 219, 255)
GRIS_MEDIO = (140, 146, 158, 255)
GRIS_OSC = (84, 90, 104, 255)
PAPEL = (244, 244, 246, 255)
RAYA = (150, 154, 166, 255)

# fuente de 3x5 celdas para los números del anillo
FUENTE = {
    "0": ["XXX", "X.X", "X.X", "X.X", "XXX"],
    "1": [".X.", "XX.", ".X.", ".X.", "XXX"],
    "3": ["XXX", "..X", "XXX", "..X", "XXX"],
}


def en_triangulo(px, py, a, b, c):
    def signo(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    p = (px, py)
    d1, d2, d3 = signo(p, a, b), signo(p, b, c), signo(p, c, a)
    negativo = d1 < 0 or d2 < 0 or d3 < 0
    positivo = d1 > 0 or d2 > 0 or d3 > 0
    return not (negativo and positivo)


def salto(segundos, adelante):
    """Anillo con una flecha (↻ adelante, ↺ atrás) y el número de segundos en el centro."""
    lz = gi.Lienzo()
    cx = cy = 12.0
    r_ext, r_int = 10.4, 7.7
    r_med = (r_ext + r_int) / 2
    arco = []   # celdas del anillo: del ángulo 45° al 335° (0° = arriba, crece hacia la derecha), el resto queda abierto
    for r in range(24):
        for c in range(24):
            dx, dy = c + 0.5 - cx, r + 0.5 - cy
            if r_int <= math.hypot(dx, dy) <= r_ext:
                ang = math.degrees(math.atan2(dx, -dy)) % 360
                if 45 <= ang <= 335:
                    arco.append((c, r))
    # punta de flecha dibujada a mano (7x7 celdas, apunta a la derecha) sobre el extremo del arco, arriba a la izquierda
    CABEZA = ["X......",
              "XXX....",
              "XXXXX..",
              "XXXXXXX",
              "XXXXX..",
              "XXX....",
              "X......"]
    cabeza = [(8 + col, 1 + fila) for fila, patron in enumerate(CABEZA) for col, v in enumerate(patron) if v == "X"]
    celdas = set(arco) | set(cabeza)
    if not adelante:                              # atrás = el espejo
        celdas = {(23 - c, r) for c, r in celdas}
    for c, r in celdas:
        lz.pinta(c, r, BLANCO)
    # número
    texto = str(segundos)
    c0, r0 = 8, 9
    for i, ch in enumerate(texto):
        for fila, patron in enumerate(FUENTE[ch]):
            for col, v in enumerate(patron):
                if v == "X":
                    lz.pinta(c0 + i * 4 + col, r0 + fila, BLANCO)
    return lz.g


def portapapeles():
    lz = gi.Lienzo()
    lz.rect(5, 4, 18, 21, PAPEL)                       # la hoja
    for r in (9, 12, 15):
        lz.rect(8, r, 15, r, RAYA)                     # renglones
    lz.rect(8, 18, 12, 18, RAYA)
    lz.rect(9, 2, 14, 5, GRIS_MEDIO)                   # el broche
    lz.rect(10, 3, 13, 3, GRIS_OSC)
    lz.contorno((40, 44, 56, 255))
    return lz.g


def paleta():
    lz = gi.Lienzo()
    for r in range(24):
        for c in range(24):
            if ((c + 0.5 - 12) / 10.6) ** 2 + ((r + 0.5 - 12.4) / 8.6) ** 2 <= 1:
                lz.g[r][c] = (234, 198, 152, 255)
    for r in range(24):                                 # el hueco del pulgar
        for c in range(24):
            if (c + 0.5 - 16.8) ** 2 + (r + 0.5 - 16.0) ** 2 <= 2.3 ** 2:
                lz.g[r][c] = None
    lz.contorno((120, 78, 40, 255))
    for (cc, cr), color in (((7.0, 10.0), (239, 68, 68, 255)), ((11.5, 7.0), (251, 191, 36, 255)),
                            ((16.5, 9.0), (59, 130, 246, 255)), ((7.0, 15.5), (34, 197, 94, 255))):
        lz.disco(cc, cr, 1.9, color)
    return lz.g


def candado():
    lz = gi.Lienzo()
    for r in range(24):                                 # el arco del candado
        for c in range(24):
            d = math.hypot(c + 0.5 - 12, r + 0.5 - 9.0)
            if 3.4 <= d <= 5.8 and r + 0.5 <= 9.0:
                lz.g[r][c] = GRIS_CLARO
    lz.rect(6, 9, 8, 11, GRIS_CLARO)                    # patas
    lz.rect(15, 9, 17, 11, GRIS_CLARO)
    lz.rect(5, 11, 18, 21, (251, 191, 36, 255))         # el cuerpo
    lz.rect(5, 20, 18, 21, (217, 150, 20, 255))
    lz.rect(11, 14, 12, 15, (69, 26, 3, 255))           # el ojo de la llave
    lz.rect(11, 16, 12, 18, (69, 26, 3, 255))
    lz.contorno((40, 28, 6, 255))
    return lz.g


def vacio():
    """Lugar libre del panel Claudes: un anillo claro y translúcido (el botón dice 'libre')."""
    lz = gi.Lienzo()
    for r in range(24):
        for c in range(24):
            d = math.hypot(c + 0.5 - 12, r + 0.5 - 12)
            if 5.0 <= d <= 7.4:
                lz.g[r][c] = (255, 235, 225, 150)
    return lz.g


def todos():
    return {
        "atras10": salto(10, False), "adelante10": salto(10, True),
        "atras30": salto(30, False), "adelante30": salto(30, True),
        "portapapeles": portapapeles(), "paleta": paleta(), "candado": candado(), "vacio": vacio(),
    }


def hoja(ruta, escala=6):
    """Hoja ampliada: cada ícono sobre el verde de la música, el morado de Capturas y el azul de Control."""
    d = todos()
    nombres = sorted(d)
    fondos = [(0x0E, 0x5A, 0x2B), (0x47, 0x2A, 0x8F), (0x1F, 0x4E, 0x9E)]
    lado = 24 * escala
    marco = 10
    ancho = len(nombres) * (lado + marco) + marco
    alto = len(fondos) * (lado + marco) + marco
    filas = []
    for y in range(alto):
        fila = bytearray()
        for x in range(ancho):
            fila += bytes((0, 0, 0, 255))
        filas.append(fila)
    for fi, fondo in enumerate(fondos):
        for ni, nombre in enumerate(nombres):
            x0 = marco + ni * (lado + marco)
            y0 = marco + fi * (lado + marco)
            g = d[nombre]
            for y in range(lado):
                for x in range(lado):
                    px = g[y // escala][x // escala]
                    if px is None or px[3] == 0:
                        rgb = fondo
                    else:
                        rgb = px[:3]
                    i = (x0 + x) * 4
                    filas[y0 + y][i:i + 4] = bytes((rgb[0], rgb[1], rgb[2], 255))

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    crudo = b"".join(b"\x00" + bytes(f) for f in filas)
    with open(ruta, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 6, 0, 0, 0))
                + bloque(b"IDAT", zlib.compress(crudo, 9)) + bloque(b"IEND", b""))
    print("hoja:", ruta, ancho, "x", alto)


def main(argv):
    if len(argv) == 3 and argv[1] == "--hoja":
        hoja(argv[2])
        return 0
    if len(argv) != 2:
        sys.stderr.write(__doc__)
        return 2
    os.makedirs(argv[1], exist_ok=True)
    for nombre, g in sorted(todos().items()):
        with open(os.path.join(argv[1], nombre + ".png"), "wb") as f:
            f.write(gi.png(g))
        print(nombre + ".png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
