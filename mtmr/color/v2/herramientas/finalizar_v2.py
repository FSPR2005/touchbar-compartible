#!/usr/bin/python3
"""Arma la carpeta de la v2: copia items-v2.json, acciones.sh y sesion-claude.py, calcula sus huellas y escribe actualizar-a-v2.sh y regresar-a-v1.sh
con esas huellas fijadas (a partir de las plantillas .in).

Uso: /usr/bin/python3 -I -S finalizar_v2.py <items-v2.json> <acciones.sh> <sesion-claude.py> <carpeta de la v2> [--anteriores huella,huella...]
Las huellas de revisiones anteriores de items-v2.json que ya se hayan aplicado van en --anteriores: así actualizar-a-v2.sh sabe que puede
actualizar desde ellas y regresar-a-v1.sh sabe que son del mismo origen.
"""
import hashlib
import os
import shutil
import sys

aqui = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
anteriores = ""
if "--anteriores" in args:
    i = args.index("--anteriores")
    anteriores = " ".join(h for h in args[i + 1].split(",") if h)
    del args[i:i + 2]
items, acciones, sesion, destino = args


def sha(ruta):
    return hashlib.sha256(open(ruta, "rb").read()).hexdigest()


os.makedirs(destino, exist_ok=True)
for origen, nombre in ((items, "items-v2.json"), (acciones, "acciones.sh"), (sesion, "sesion-claude.py")):
    d = os.path.join(destino, nombre)
    if os.path.exists(d) and (os.path.samefile(origen, d) or open(origen, "rb").read() == open(d, "rb").read()):
        continue   # igual: no se toca (puede tener candado desde que se aplicó)
    if os.path.exists(d):
        os.chmod(d, 0o644)   # si tiene candado, esto falla a propósito: un archivo bloqueado no se reemplaza
    shutil.copyfile(origen, d)
    os.chmod(d, 0o644)
pines = {"@SHA_ITEMS@": sha(os.path.join(destino, "items-v2.json")), "@SHA_ACCIONES@": sha(os.path.join(destino, "acciones.sh")),
         "@SHA_SESION@": sha(os.path.join(destino, "sesion-claude.py")), "@ANTERIORES@": anteriores}
for plantilla, salida in (("actualizar-a-v2.sh.in", "actualizar-a-v2.sh"), ("regresar-a-v1.sh.in", "regresar-a-v1.sh")):
    t = open(os.path.join(aqui, plantilla), encoding="utf-8").read()
    for k, v in pines.items():
        t = t.replace(k, v)
    assert "@SHA_" not in t and "@ANTERIORES@" not in t
    ruta = os.path.join(destino, salida)
    open(ruta, "w", encoding="utf-8").write(t)
    os.chmod(ruta, 0o644)
for k, v in pines.items():
    print(k.strip("@"), v)
