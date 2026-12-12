"""Mide una foto de la Touch Bar (PNG 2170x60): tramos con botón y huecos negros, en pt (2 px = 1 pt)."""
import struct, subprocess, sys, os, tempfile
png = sys.argv[1]
tmp = os.path.join(os.path.dirname(png), ".medir.bmp")
subprocess.run(["/usr/bin/sips", "-s", "format", "bmp", png, "--out", tmp], capture_output=True, check=True)
b = open(tmp, "rb").read(); os.remove(tmp)
off = struct.unpack_from("<I", b, 10)[0]; w = struct.unpack_from("<i", b, 18)[0]; h = struct.unpack_from("<i", b, 22)[0]
bpp = struct.unpack_from("<H", b, 28)[0] // 8; fila = (w * bpp + 3) // 4 * 4
def px(x, y):   # y desde arriba
    yy = y if h < 0 else abs(h) - 1 - y
    i = off + yy * fila + x * bpp
    return b[i + 2], b[i + 1], b[i]
usado = [any(max(px(x, y)) > 40 for y in range(10, abs(h) - 10, 4)) for x in range(w)]
tramos = []; x = 0
while x < w:
    if usado[x]:
        s = x
        while x < w and usado[x]: x += 1
        tramos.append((s, x))
    else:
        x += 1
# junta tramos separados por menos de 6 px (letras y emoji dentro de un botón)
juntos = []
for s, e in tramos:
    if juntos and s - juntos[-1][1] < 6: juntos[-1] = (juntos[-1][0], e)
    else: juntos.append((s, e))
print("botones:", len(juntos))
for i, (s, e) in enumerate(juntos):
    hueco = (s - juntos[i - 1][1]) / 2 if i else s / 2
    print(f"  {i+1:2d}: {s/2:7.1f} a {e/2:7.1f} pt  ancho {(e-s)/2:6.1f}  hueco antes {hueco:5.1f}")
print(f"negro al final: {(w - juntos[-1][1]) / 2:.1f} pt de {w/2:.0f}")
