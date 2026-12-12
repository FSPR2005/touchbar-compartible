#!/usr/bin/python3
"""Cortes bruscos (kill -9) de revisiones/rev-2/actualizar-a-v2.sh --aplicar, SOLO dentro de un HOME falso (una carpeta hf-… que tú le das).

Dos caminos, los dos con la carpeta v2 tal como está de verdad (la raíz con la revisión 1.1 y revisiones/rev-2/ con la revisión 2):
  directo    v1 -> 2.   Se mata actualizar-a-v2.sh después de cada línea que imprime y a mitad de la copia del preset.
  desde-1.1  v1 -> 1.1 (script de la raíz, completo) -> 2.   Se mata la actualización de la 1.1 a la 2 después de cada línea y a mitad de la copia.
Después de cada corte corre revisiones/rev-2/regresar-a-v1.sh --aplicar y compara contra el estado de la v1 (el de antes de aplicar nada): huellas,
permisos y candados idénticos y shasum -c del instalado.sha256 en OK.

Uso: /usr/bin/python3 -I -S ensayo_cortes_rev2.py <directo|desde-1.1> <HOME falso> <home_falso_rev2.sh>
"""
import hashlib
import os
import signal
import stat
import subprocess
import sys

modo, falso, armar = sys.argv[1:4]
FT = falso + "/touchbar"
V = FT + "/mtmr/color/v2"
R2 = V + "/revisiones/rev-2"
ITEMS = falso + "/Library/Application Support/MTMR/items.json"
MANIF = FT + "/instalador/instalado.sha256"
CLAVES = [ITEMS, MANIF, FT + "/scripts/ram.py", FT + "/scripts/claude-barra.py", FT + "/mtmr/color/acciones.sh",
          FT + "/mtmr/color/forzar.sh", FT + "/mtmr/color/brillo.py", V + "/acciones.sh", V + "/sesion-claude.py"]
ENTORNO = dict(os.environ, HOME=falso)


def foto():
    filas = []
    for ruta in CLAVES:
        st = os.stat(ruta)
        filas.append((ruta[len(falso):], stat.filemode(st.st_mode), bool(st.st_flags & stat.UF_IMMUTABLE),
                      hashlib.sha256(open(ruta, "rb").read()).hexdigest()[:12]))
    return filas


def armar_home():
    r = subprocess.run(["/bin/sh", armar, falso], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("no pude armar el HOME falso: " + r.stdout + r.stderr)


def correr(args, matar_en=None):
    """Corre un script con HOME falso; si matar_en es un número, lo mata (kill -9) justo después de leer esa línea de su salida."""
    p = subprocess.Popen(["/bin/sh"] + args, env=ENTORNO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    lineas = 0
    cortado = False
    for _ in p.stdout:
        lineas += 1
        if matar_en is not None and lineas >= matar_en:
            os.killpg(p.pid, signal.SIGKILL)
            cortado = True
            break
    p.wait()
    return lineas, cortado, p.returncode


def verificar(antes, etiqueta):
    r = subprocess.run(["/bin/sh", R2 + "/regresar-a-v1.sh", "--aplicar"], env=ENTORNO, capture_output=True, text=True)
    despues = foto()
    ok_manifiesto = subprocess.run(["/bin/sh", "-c", 'cd / && /usr/bin/shasum -a 256 -c "$0"', MANIF], capture_output=True, text=True).returncode == 0
    igual = despues == antes
    sin_estado = "no hay nada que regresar" in r.stdout
    if (igual and ok_manifiesto) and (r.returncode == 0 or sin_estado):
        return True, ""
    detalle = [etiqueta, "regresar salió con %d" % r.returncode, "igual=%s manifiesto_ok=%s" % (igual, ok_manifiesto)]
    if not igual:
        detalle += ["  diferencia: %s -> %s" % (a, d) for a, d in zip(antes, despues) if a != d]
    detalle += r.stdout.strip().splitlines()[-6:]
    return False, "\n".join(detalle)


def preparar():
    """Arma el HOME falso y, en el camino desde-1.1, aplica antes la 1.1 completa. Devuelve la foto de la v1 (el estado de antes de aplicar nada)."""
    armar_home()
    antes = foto()
    if modo == "desde-1.1":
        _, _, rc = correr([V + "/actualizar-a-v2.sh", "--aplicar"])
        if rc != 0:
            sys.exit("la 1.1 no se aplicó (salida %d)" % rc)
    return antes


def objetivo():
    return R2 + "/actualizar-a-v2.sh"


antes0 = preparar()
total, _, rc0 = correr([objetivo(), "--aplicar"])
if rc0 != 0:
    sys.exit("la aplicación completa de la revisión 2 salió con %d (modo %s)" % (rc0, modo))
print("[%s] actualizar-a-v2.sh --aplicar (revisión 2) imprime %d líneas; se corta después de cada una" % (modo, total))

malos = 0
for k in range(1, total + 2):
    antes = preparar()
    lineas, cortado, rc = correr([objetivo(), "--aplicar"], matar_en=k)
    ok, detalle = verificar(antes, "[%s] corte tras la línea %d%s" % (modo, k, "" if cortado else " (ya había terminado)"))
    if not ok:
        malos += 1
        print("FALLÓ:", detalle)
print("[%s] cortes entre líneas: %d casos, %d fallaron" % (modo, total + 1, malos))

# el corte a mitad de la copia del preset: archivo truncado, sin candado, sin 'listo=items' DE ESA aplicación
antes = preparar()
instantanea_manifiesto = None
if modo == "desde-1.1":
    instantanea_manifiesto = open(MANIF, "rb").read()      # el manifiesto que dejó la 1.1: el que seguiría puesto si el corte llega al copiar el preset
correr([objetivo(), "--aplicar"])
subprocess.run(["/usr/bin/chflags", "nouchg", ITEMS], check=True)
os.chmod(ITEMS, 0o644)
datos = open(ITEMS, "rb").read()
open(ITEMS, "wb").write(datos[:4000])
estado = V + "/respaldos/ULTIMO-APLICADO.txt"
lineas = open(estado, encoding="utf-8").read().splitlines()
ultimo = max(i for i, l in enumerate(lineas) if l == "cambiando=items")
open(estado, "w", encoding="utf-8").write("\n".join(lineas[:ultimo + 1]) + "\n")
subprocess.run(["/usr/bin/chflags", "nouchg", MANIF], check=True)
os.chmod(MANIF, 0o644)
if modo == "directo":
    # en el camino directo el corte llega antes de los candados y del manifiesto nuevo: todo eso vuelve a como estaba
    for f in (V + "/acciones.sh", V + "/sesion-claude.py"):
        subprocess.run(["/usr/bin/chflags", "nouchg", f], check=True)
        os.chmod(f, 0o644)
    resp = [l.split("=", 1)[1] for l in lineas if l.startswith("manifiesto_respaldo=")][0]
    open(MANIF, "wb").write(open(resp, "rb").read())
else:
    open(MANIF, "wb").write(instantanea_manifiesto)
os.chmod(MANIF, 0o444)
subprocess.run(["/usr/bin/chflags", "uchg", MANIF], check=True)
ok, detalle = verificar(antes, "[%s] corte a mitad de la copia del preset (4000 de %d bytes)" % (modo, len(datos)))
print("[%s] corte a mitad de la copia del preset:" % modo, "regresó todo como estaba" if ok else "FALLÓ\n" + detalle)
malos += 0 if ok else 1
sys.exit(1 if malos else 0)
