#!/usr/bin/python3
"""Genera los íconos del muñequito de la Touch Bar: PNG de 44x44, fondo transparente.

Python puro (solo zlib y struct, sin PIL). Escribe en la carpeta iconos/ junto a este archivo:
  trabajando-1, trabajando-2, te-necesita, listo, error     el muñequito solo (en trabajando, con la chispa + o x)
  <nombre>-empresa, <nombre>-personal                       lo mismo con una barrita azul o morada abajo

Uso: /usr/bin/python3 generar-iconos.py
"""
import os
import struct
import zlib

TAM = 22      # el dibujo mide 22x22 celdas...
ESCALA = 2    # ...y cada celda son 2x2 píxeles: 44x44

CORAL = (217, 119, 87, 255)      # cuerpo (#D97757, el coral de Claude)
CORAL_OSC = (176, 88, 60, 255)   # sombra del cuerpo y patas
TINTA = (43, 24, 16, 255)        # ojos y contorno: se ve sobre el fondo coral, rojo o gris del botón
ROJO = (229, 57, 53, 255)        # signo de admiración
BLANCO = (245, 245, 245, 255)    # la "z"
AZUL = (59, 130, 246, 255)       # barrita del ámbito empresa
MORADO = (168, 85, 247, 255)     # barrita del ámbito personal

# Formas pequeñas como (fila, columna) relativas a su esquina superior izquierda.
EQUIS = [(0, 0), (0, 4), (1, 1), (1, 3), (2, 2), (3, 1), (3, 3), (4, 0), (4, 4)]
ZETA_GRANDE = [(0, c) for c in range(5)] + [(1, 3), (2, 2), (3, 1)] + [(4, c) for c in range(5)]
ZETA_CHICA = [(0, 0), (0, 1), (0, 2), (1, 1), (2, 0), (2, 1), (2, 2)]

# Brazos: columnas de cada lado y filas según la posición.
BRAZO_IZQ, BRAZO_DER = (1, 2), (19, 20)
FILAS_BRAZO = {"alto": (9, 11), "bajo": (12, 14), "arriba": (6, 14)}

VARIANTES = {
    "trabajando-1": dict(izq="alto", der="bajo", ojos="abiertos", extra="chispa-mas"),
    "trabajando-2": dict(izq="bajo", der="alto", ojos="abiertos", extra="chispa-equis"),
    "te-necesita": dict(izq="bajo", der="arriba", ojos="abiertos", extra="signo"),
    "listo": dict(izq="bajo", der="bajo", ojos="cerrados", extra="zeta"),
    "error": dict(izq="alto", der="alto", ojos="equis"),
}
BARRITAS = {"empresa": AZUL, "personal": MORADO}


def rect(g, c0, r0, c1, r1, color):
    """Pinta el rectángulo de celdas (c0, r0) a (c1, r1), ambas incluidas."""
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            g[r][c] = color


def forma(g, c0, r0, celdas, color):
    for dr, dc in celdas:
        g[r0 + dr][c0 + dc] = color


def brazo(g, columnas, posicion):
    c0, c1 = columnas
    r0, r1 = FILAS_BRAZO[posicion]
    rect(g, c0, r0, c1, r1, CORAL)
    if posicion == "arriba":
        # la mano levantada es una celda más ancha, hacia adentro del dibujo
        m0, m1 = (c0 - 1, c1) if c0 > TAM // 2 else (c0, c1 + 1)
        rect(g, m0, 3, m1, 5, CORAL)


def contorno(g):
    """Rodea de tinta las celdas vacías que tocan una celda pintada (arriba, abajo, izquierda o derecha)."""
    pintar = []
    for r in range(TAM):
        for c in range(TAM):
            if g[r][c] is None and any(
                0 <= r + dr < TAM and 0 <= c + dc < TAM and g[r + dr][c + dc] is not None
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            ):
                pintar.append((r, c))
    for r, c in pintar:
        g[r][c] = TINTA


def dibujar(izq, der, ojos, extra=None, barrita=None):
    g = [[None] * TAM for _ in range(TAM)]
    rect(g, 3, 8, 18, 15, CORAL)                       # cuerpo
    rect(g, 3, 15, 18, 15, CORAL_OSC)                  # sombra del cuerpo
    for c0 in (4, 7, 13, 16):                          # cuatro patas
        rect(g, c0, 16, c0 + 1, 18, CORAL_OSC)
    brazo(g, BRAZO_IZQ, izq)
    brazo(g, BRAZO_DER, der)
    if ojos == "abiertos":
        rect(g, 6, 10, 7, 13, TINTA)
        rect(g, 14, 10, 15, 13, TINTA)
    elif ojos == "cerrados":
        rect(g, 5, 12, 8, 12, TINTA)
        rect(g, 13, 12, 16, 12, TINTA)
    else:
        forma(g, 5, 9, EQUIS, TINTA)
        forma(g, 12, 9, EQUIS, TINTA)
    if extra == "signo":
        rect(g, 10, 1, 11, 3, ROJO)
        rect(g, 10, 5, 11, 6, ROJO)
    elif extra == "zeta":
        forma(g, 14, 1, ZETA_GRANDE, BLANCO)
        forma(g, 10, 4, ZETA_CHICA, BLANCO)
    elif extra == "chispa-mas":                        # la chispa del spinner de Claude, en dos cuadros: + y x
        rect(g, 10, 1, 11, 6, CORAL)
        rect(g, 8, 3, 13, 4, CORAL)
    elif extra == "chispa-equis":
        for c0, r0 in ((8, 1), (12, 1), (10, 3), (8, 5), (12, 5)):
            rect(g, c0, r0, c0 + 1, r0 + 1, CORAL)
    contorno(g)
    if barrita:
        rect(g, 3, 20, 18, 21, barrita)                # va después del contorno: sin borde
    return g


def png(g):
    """Codifica la cuadrícula como PNG RGBA de 8 bits, ampliada ESCALA veces."""
    filas = []
    for fila in g:
        pixeles = b"".join(bytes(c) if c else bytes(4) for c in fila for _ in range(ESCALA))
        filas.extend([b"\x00" + pixeles] * ESCALA)     # cada fila lleva su byte de filtro (0 = sin filtro)
    lado = TAM * ESCALA

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    return (b"\x89PNG\r\n\x1a\n"
            + bloque(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 6, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(b"".join(filas), 9))
            + bloque(b"IEND", b""))


def main():
    carpeta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "iconos")
    os.makedirs(carpeta, exist_ok=True)
    for nombre, partes in VARIANTES.items():
        for sufijo, color in [(None, None)] + list(BARRITAS.items()):
            archivo = nombre + ("-" + sufijo if sufijo else "") + ".png"
            with open(os.path.join(carpeta, archivo), "wb") as f:
                f.write(png(dibujar(barrita=color, **partes)))
            print(archivo)


if __name__ == "__main__":
    main()
