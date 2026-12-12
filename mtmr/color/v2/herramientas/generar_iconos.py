#!/usr/bin/python3
"""Íconos pixel art de la Touch Bar a color: PNG de 48x48 con fondo transparente. Python puro (zlib y struct).

El dibujo mide 24x24 celdas y cada celda son 2x2 píxeles: 48x48. MTMR 0.27 reduce cualquier imagen a 24x24 pt
(ItemsParsing.swift:791-793, SupportHelpers.swift:42-74) y la Touch Bar de 13" es de 2 px por pt (2170x60 px = 1085x30 pt),
así que 48 px se dibujan 1:1 y las celdas salen nítidas (con 44 px MTMR los ampliaba un 9 % y se veían borrosos).

Uso: /usr/bin/python3 -I -S generar-iconos.py <carpeta de salida>
"""
import os
import struct
import sys
import zlib

TAM = 24
ESCALA = 2

CORAL = (217, 119, 87, 255)       # #D97757, el coral de Claude
CORAL_OSC = (176, 88, 60, 255)
TINTA = (43, 24, 16, 255)         # contorno del muñequito: se ve sobre cualquier fondo
ROJO = (239, 68, 68, 255)
AMBAR = (255, 197, 61, 255)
BLANCO = (245, 245, 245, 255)
GRIS_PIN = (209, 213, 219, 255)
VERDE = (34, 197, 94, 255)
VERDE_OSC = (20, 83, 45, 255)
SPOTIFY = (30, 215, 96, 255)      # #1ED760, el verde vivo de Spotify
SPOTIFY_OSC = (29, 185, 84, 255)  # #1DB954
AMARILLO = (251, 191, 36, 255)
AMARILLO_OSC = (120, 53, 15, 255)
ROJO_VIVO = (239, 68, 68, 255)
ROJO_OSC = (127, 29, 29, 255)
ROJO_MUY_OSC = (69, 10, 10, 255)
GRIS = (107, 114, 128, 255)
GRIS_OSC = (55, 65, 81, 255)
SOL = (255, 214, 102, 255)


class Lienzo:
    def __init__(self, ox=0, oy=0):
        self.g = [[None] * TAM for _ in range(TAM)]
        self.ox, self.oy = ox, oy

    def pinta(self, c, r, color):
        c += self.ox
        r += self.oy
        if 0 <= c < TAM and 0 <= r < TAM:
            self.g[r][c] = color

    def rect(self, c0, r0, c1, r1, color):
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                self.pinta(c, r, color)

    def forma(self, c0, r0, celdas, color):
        for dr, dc in celdas:
            self.pinta(c0 + dc, r0 + dr, color)

    def contorno(self, color=TINTA):
        pintar = []
        for r in range(TAM):
            for c in range(TAM):
                if self.g[r][c] is None and any(
                    0 <= r + dr < TAM and 0 <= c + dc < TAM and self.g[r + dr][c + dc] is not None
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                ):
                    pintar.append((r, c))
        for r, c in pintar:
            self.g[r][c] = color

    def disco(self, cc, cr, radio, color):
        for r in range(TAM):
            for c in range(TAM):
                if (c + 0.5 - cc) ** 2 + (r + 0.5 - cr) ** 2 <= radio ** 2:
                    self.g[r][c] = color


def png(g):
    filas = []
    for fila in g:
        pixeles = b"".join(bytes(c) if c else bytes(4) for c in fila for _ in range(ESCALA))
        filas.extend([b"\x00" + pixeles] * ESCALA)
    lado = TAM * ESCALA

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    return (b"\x89PNG\r\n\x1a\n"
            + bloque(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 6, 0, 0, 0))
            + bloque(b"IDAT", zlib.compress(b"".join(filas), 9))
            + bloque(b"IEND", b""))


# ---------------------------------------------------------------- el muñequito
# Mismo personaje que scripts/generar-iconos.py (22x22 celdas); aquí en un lienzo de 24x24 con la figura a (1, 2).
EQUIS = [(0, 0), (0, 4), (1, 1), (1, 3), (2, 2), (3, 1), (3, 3), (4, 0), (4, 4)]
ZETA_GRANDE = [(0, c) for c in range(5)] + [(1, 3), (2, 2), (3, 1)] + [(4, c) for c in range(5)]
ZETA_MEDIA = [(0, 0), (0, 1), (0, 2), (0, 3), (1, 2), (2, 1), (3, 0), (3, 1), (3, 2), (3, 3)]
X_CHICA = [(0, 0), (0, 3), (1, 1), (1, 2), (2, 1), (2, 2), (3, 0), (3, 3)]   # relativa a (col 9, fila 2)


def chispa(lz, tipo):
    """La chispa del spinner de Claude, que gira (+ y x) y late (grande y chica)."""
    if tipo == "mas_g":
        lz.rect(10, 1, 11, 6, CORAL)
        lz.rect(8, 3, 13, 4, CORAL)
    elif tipo == "x_g":
        for c0, r0 in ((8, 1), (12, 1), (10, 3), (8, 5), (12, 5)):
            lz.rect(c0, r0, c0 + 1, r0 + 1, CORAL)
    elif tipo == "mas_p":
        lz.rect(10, 2, 11, 5, CORAL)
        lz.rect(9, 3, 12, 4, CORAL)
    elif tipo == "x_p":
        lz.forma(9, 2, X_CHICA, CORAL)


BALIZA_VIVA = (255, 59, 48, 255)
BALIZA_TENUE = (122, 28, 28, 255)
BALIZA_BRILLO = (255, 190, 180, 255)


def mascota(izq=12, der=12, ojos="abiertos", dx=0, dy=0, inhala=False, mano=None, extras=(), baliza=None):
    """izq y der son la fila de arriba del brazo (de 3 filas) o, con mano, el brazo levantado.
    dx y dy mueven solo el cuerpo (el temblor y el brinco); las extras (chispa, signo, zetas) se quedan donde están."""
    lz = Lienzo(1 + dx, 2 + dy)
    top = 7 if inhala else 8
    lz.rect(3, top, 18, 15, CORAL)
    lz.rect(3, 15, 18, 15, CORAL_OSC)
    for c0 in (4, 7, 13, 16):
        lz.rect(c0, 16, c0 + 1, 18, CORAL_OSC)
    sube = -1 if inhala else 0
    lz.rect(1, izq + sube, 2, izq + sube + 2, CORAL)
    if mano is None:
        lz.rect(19, der + sube, 20, der + sube + 2, CORAL)
    else:
        lz.rect(19, 6, 20, 14, CORAL)
        if mano == "A":
            lz.rect(18, 3, 20, 5, CORAL)
        else:
            lz.rect(19, 3, 21, 5, CORAL)
    if ojos == "abiertos":
        lz.rect(6, 10 + sube, 7, 13 + sube, TINTA)
        lz.rect(14, 10 + sube, 15, 13 + sube, TINTA)
    elif ojos == "cerrados":
        lz.rect(5, 12 + sube, 8, 12 + sube, TINTA)
        lz.rect(13, 12 + sube, 16, 12 + sube, TINTA)
    else:
        lz.forma(5, 9, EQUIS, TINTA)
        lz.forma(12, 9, EQUIS, TINTA)
    if baliza:
        color = BALIZA_VIVA if baliza == "viva" else BALIZA_TENUE
        lz.rect(9, 7, 12, 7, GRIS)
        lz.rect(9, 5, 12, 6, color)
        lz.rect(10, 4, 11, 4, color)
        if baliza == "viva":
            lz.pinta(10, 5, BALIZA_BRILLO)
    fijo = Lienzo(1, 2)
    fijo.g = lz.g          # las extras se pintan en el mismo lienzo, pero sin el desplazamiento del cuerpo
    for extra in extras:
        nombre = extra[0]
        if nombre == "chispa":
            chispa(fijo, extra[1])
        elif nombre == "signo":
            fijo.rect(10, 1, 11, 3, AMBAR)
            fijo.rect(10, 5, 11, 6, AMBAR)
        elif nombre == "zeta":
            fijo.forma(extra[1], extra[2], extra[3], BLANCO)
    lz.contorno()
    return lz.g


def cuadros_muequito():
    c = {}
    trabajando = [
        dict(izq=8, der=13, extras=[("chispa", "mas_g")]),
        dict(izq=11, der=10, extras=[("chispa", "x_g")]),
        dict(izq=13, der=8, extras=[("chispa", "mas_p")]),
        dict(izq=10, der=11, ojos="cerrados", extras=[("chispa", "x_p")]),
    ]
    for i, k in enumerate(trabajando, 1):
        c["trabajando-%d" % i] = mascota(**k)
    necesita = [
        dict(izq=12, mano="A", extras=[("signo",)]),
        dict(izq=12, mano="B", dy=-1, extras=[("signo",)]),
        dict(izq=12, mano="A", extras=[]),
        dict(izq=12, mano="B", dy=-1, extras=[("signo",)]),
    ]
    for i, k in enumerate(necesita, 1):
        c["te-necesita-%d" % i] = mascota(**k)
    listo = [
        dict(izq=12, der=12, ojos="cerrados", inhala=False, extras=[("zeta", 15, 5, ZETA_MEDIA)]),
        dict(izq=12, der=12, ojos="cerrados", inhala=True, extras=[("zeta", 14, 3, ZETA_MEDIA)]),
        dict(izq=12, der=12, ojos="cerrados", inhala=False,
             extras=[("zeta", 14, 0, ZETA_GRANDE), ("zeta", 10, 3, ZETA_MEDIA)]),
        dict(izq=12, der=12, ojos="cerrados", inhala=True, extras=[("zeta", 14, 0, ZETA_GRANDE)]),
    ]
    for i, k in enumerate(listo, 1):
        c["listo-%d" % i] = mascota(**k)
    temblor = [(-1, "viva"), (1, "tenue"), (-1, "viva"), (1, "tenue")]
    for i, (dx, baliza) in enumerate(temblor, 1):
        c["error-%d" % i] = mascota(izq=8, der=8, ojos="equis", dx=dx, baliza=baliza)
    return c


# ---------------------------------------------------------------- guardián de memoria: un chip
def chip(cuerpo, dado):
    lz = Lienzo()
    lz.rect(5, 5, 18, 18, cuerpo)
    lz.rect(8, 8, 15, 15, dado)
    for p in (7, 11, 15):
        lz.rect(2, p, 4, p, GRIS_PIN)      # patas izquierda y derecha
        lz.rect(19, p, 21, p, GRIS_PIN)
        lz.rect(p, 2, p, 4, GRIS_PIN)      # arriba y abajo
        lz.rect(p, 19, p, 21, GRIS_PIN)
    lz.rect(5, 5, 6, 6, dado)              # la muesca
    lz.contorno()
    return lz.g


def cuadros_guardian():
    return {
        "chip-ok": chip(VERDE, VERDE_OSC),
        "chip-aviso": chip(AMARILLO, AMARILLO_OSC),
        "chip-rojo-1": chip(ROJO_VIVO, ROJO_OSC),
        "chip-rojo-2": chip(ROJO_OSC, ROJO_MUY_OSC),
    }


# ---------------------------------------------------------------- luces de encendido y apagado
def luz(color, borde, brillo=None):
    lz = Lienzo()
    lz.disco(12, 12, 5.2, borde)
    lz.disco(12, 12, 4.0, color)
    if brillo:
        lz.rect(9, 9, 10, 10, brillo)
    return lz.g


# ---------------------------------------------------------------- música
ALTURAS_ECO = [(7, 15, 10, 4), (13, 5, 16, 9), (4, 12, 6, 17), (10, 17, 12, 6)]


def ecualizador(alturas, color=SPOTIFY, tapa=(200, 255, 220, 255)):
    lz = Lienzo()
    for i, h in enumerate(alturas):
        c0 = 3 + i * 5
        lz.rect(c0, 21 - h, c0 + 2, 21, color)
        lz.rect(c0, 21 - h, c0 + 2, 21 - h, tapa)
    return lz.g


def triangulo_derecha(lz, c0, r0, n, color):
    """Triángulo que mira a la derecha, de n filas (par) que crece 2 celdas por fila hasta el centro: pendiente limpia."""
    for i in range(n):
        ancho = 2 * min(i, n - 1 - i) + 2
        lz.rect(c0, r0 + i, c0 + ancho - 1, r0 + i, color)


def triangulo_izquierda(lz, c1, r0, n, color):
    for i in range(n):
        ancho = 2 * min(i, n - 1 - i) + 2
        lz.rect(c1 - ancho + 1, r0 + i, c1, r0 + i, color)


def icono_play(color=BLANCO):
    lz = Lienzo()
    triangulo_derecha(lz, 6, 6, 12, color)
    return lz.g


def icono_pausa(color=BLANCO):
    lz = Lienzo()
    lz.rect(7, 6, 10, 17, color)
    lz.rect(14, 6, 17, 17, color)
    return lz.g


def icono_anterior(color=BLANCO):
    lz = Lienzo()
    lz.rect(4, 6, 5, 17, color)
    triangulo_izquierda(lz, 18, 6, 12, color)
    return lz.g


def icono_siguiente(color=BLANCO):
    lz = Lienzo()
    lz.rect(18, 6, 19, 17, color)
    triangulo_derecha(lz, 5, 6, 12, color)
    return lz.g


def icono_playpause(color=BLANCO):
    lz = Lienzo()
    triangulo_derecha(lz, 3, 7, 10, color)
    lz.rect(15, 7, 16, 16, color)
    lz.rect(19, 7, 20, 16, color)
    return lz.g


def dibujo(filas, leyenda, ox=0, oy=0):
    """Dibujo en texto: cada letra de la leyenda es un color; el punto es vacío. Se centra en el lienzo."""
    alto = len(filas)
    ancho = max(len(f) for f in filas)
    lz = Lienzo((TAM - ancho) // 2 + ox, (TAM - alto) // 2 + oy)
    for r, fila in enumerate(filas):
        for c, ch in enumerate(fila):
            if ch in leyenda:
                lz.pinta(c, r, leyenda[ch])
    return lz.g


def icono_aleatorio(color):
    filas = [
        "....................",
        "..XXXX.......XX.....",
        "XX....XX....XXXX....",
        "X......XX..XXXXXX...",
        "........XX....XX....",
        ".........XX...XX....",
        "........XXXX........",
        ".......XX..XX.......",
        "......XX....XX..XX..",
        "..XXXX.......XXXXXX.",
        "XX............XXXX..",
        "....................",
    ]
    filas = [f for f in filas]
    return dibujo(filas, {"X": color})


def icono_repetir(color):
    lz = Lienzo()
    lz.rect(4, 6, 16, 7, color)            # barra de arriba
    lz.rect(4, 8, 5, 13, color)            # lado izquierdo
    for i, w in enumerate((1, 2, 3, 3, 2, 1)):
        lz.rect(17, 4 + i, 16 + w, 4 + i, color)           # punta de flecha que mira a la derecha
    lz.rect(7, 16, 19, 17, color)          # barra de abajo
    lz.rect(18, 10, 19, 15, color)         # lado derecho
    for i, w in enumerate((1, 2, 3, 3, 2, 1)):
        lz.rect(7 - w + 1, 14 + i, 7, 14 + i, color)       # punta de flecha que mira a la izquierda
    return lz.g


def bocina(lz, color):
    lz.rect(4, 9, 7, 14, color)
    for i, c in enumerate(range(8, 13)):
        lz.rect(c, 9 - (i + 1), c, 14 + (i + 1), color)


def icono_volumen(signo, color=BLANCO):
    lz = Lienzo()
    bocina(lz, color)
    if signo == "+":
        lz.rect(16, 11, 21, 12, color)
        lz.rect(18, 9, 19, 14, color)
    elif signo == "-":
        lz.rect(16, 11, 21, 12, color)
    elif signo == "x":
        lz.forma(15, 8, [(0, 0), (0, 5), (1, 1), (1, 4), (2, 2), (2, 3), (3, 2), (3, 3), (4, 1), (4, 4), (5, 0), (5, 5)], color)
    return lz.g


def icono_sol(grande, color=SOL):
    lz = Lienzo()
    lz.disco(12, 12, 4.0 if grande else 3.0, color)
    rectos = [(11, 2), (11, 20), (2, 11), (20, 11)] if grande else [(11, 4), (11, 18), (4, 11), (18, 11)]
    for c0, r0 in rectos:
        lz.rect(c0, r0, c0 + 1, r0 + 1, color)
    if grande:
        for c0, r0 in ((5, 5), (17, 5), (5, 17), (17, 17)):
            lz.rect(c0, r0, c0 + 1, r0 + 1, color)
    return lz.g


def cuadros_musica():
    c = {}
    for i, h in enumerate(ALTURAS_ECO, 1):
        c["eq-%d" % i] = ecualizador(h)
    c["eq-pausa"] = icono_pausa((200, 255, 220, 255))
    c["eq-play"] = icono_play((200, 255, 220, 255))
    c["anterior"] = icono_anterior()
    c["siguiente"] = icono_siguiente()
    c["playpause"] = icono_playpause()
    c["aleatorio-on"] = icono_aleatorio(SPOTIFY)
    c["aleatorio-off"] = icono_aleatorio(GRIS)
    c["repetir-on"] = icono_repetir(SPOTIFY)
    c["repetir-off"] = icono_repetir(GRIS)
    c["vol-menos"] = icono_volumen("-")
    c["vol-mas"] = icono_volumen("+")
    c["silencio"] = icono_volumen("x")
    return c


def cuadros_control():
    c = {}
    c["luz-on"] = luz((52, 211, 153, 255), (6, 78, 59, 255), (209, 250, 229, 255))
    c["luz-off"] = luz((107, 114, 128, 255), (31, 41, 55, 255))
    c["sol-menos"] = icono_sol(False)
    c["sol-mas"] = icono_sol(True)
    return c


def todos():
    d = {}
    d.update(cuadros_muequito())
    d.update(cuadros_guardian())
    d.update(cuadros_musica())
    d.update(cuadros_control())
    return d


def main():
    if len(sys.argv) != 2:
        sys.stderr.write(__doc__)
        return 2
    carpeta = sys.argv[1]
    os.makedirs(carpeta, exist_ok=True)
    for nombre, g in sorted(todos().items()):
        with open(os.path.join(carpeta, nombre + ".png"), "wb") as f:
            f.write(png(g))
        print(nombre + ".png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
