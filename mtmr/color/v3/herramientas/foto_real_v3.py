#!/usr/bin/python3
"""Foto de lo REAL que el ensayo no debe tocar: una línea por archivo con permisos, banderas (uchg), tamaño, fecha de modificación y huella. SOLO LEE, y solo dentro
de touchbar/: instalador/, mtmr/color/v2/, datos/, scripts/ y uso/ completos, y los archivos sueltos de la raíz de touchbar/, de mtmr/ y de mtmr/color/ (las carpetas
v3/ y el resto no entran: v3/ es donde se trabaja). No mira ~/Library ni el preset instalado de MTMR.
Uso: /usr/bin/python3 -I -B foto_real_v3.py > foto.txt        (la última línea es la huella de toda la foto; dos fotos iguales son dos archivos iguales)
Los archivos de más de 8 MB (el .dmg de MTMR) entran con tamaño y fecha, sin huella."""
import hashlib
import os
import stat
import sys

sys.dont_write_bytecode = True
TB = os.path.expanduser("~/touchbar")
CARPETAS = ["instalador", "mtmr/color/v2", "datos", "scripts", "uso"]
SUELTOS = ["", "mtmr", "mtmr/color"]
TOPE = 8 * 1024 * 1024


def linea(ruta):
    st = os.lstat(ruta)
    rel = os.path.relpath(ruta, TB)
    huella = "-"
    if stat.S_ISREG(st.st_mode) and st.st_size <= TOPE:
        h = hashlib.sha256()
        with open(ruta, "rb") as f:
            for bloque in iter(lambda: f.read(1 << 20), b""):
                h.update(bloque)
        huella = h.hexdigest()
    return "%s %s %d %d %s %s" % (stat.filemode(st.st_mode), "uchg" if st.st_flags & stat.UF_IMMUTABLE else "-", st.st_size, st.st_mtime_ns, huella, rel)


lineas = []
for c in CARPETAS:
    base = os.path.join(TB, c)
    for raiz, dirs, archivos in os.walk(base):
        dirs.sort()
        for n in sorted(archivos) + sorted(dirs):
            lineas.append(linea(os.path.join(raiz, n)))
for c in SUELTOS:
    base = os.path.join(TB, c) if c else TB
    for n in sorted(os.listdir(base)):
        ruta = os.path.join(base, n)
        if os.path.isfile(ruta) and not os.path.islink(ruta):
            lineas.append(linea(ruta))
lineas.sort(key=lambda l: l.split(" ", 5)[5])
for l in lineas:
    print(l)
print("huella de la foto: %s  (%d archivos y carpetas)" % (hashlib.sha256("\n".join(lineas).encode()).hexdigest(), len(lineas)))
