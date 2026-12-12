#!/usr/bin/python3
"""Cortes bruscos de actualizar-a-v2.sh --aplicar, SOLO dentro de un HOME falso: lo mata con kill -9 después de cada línea que imprime (y a mitad de
la copia del preset, armada a mano) y comprueba que regresar-a-v1.sh --aplicar deja todo como estaba antes: huellas, permisos y candados idénticos
y shasum -c en OK. Es el mismo ensayo que se le hizo a aplicar-color.sh en la v1 (encontró un defecto: una copia cortada a medias).

Uso: /usr/bin/python3 -I -S ensayo_cortes_v2.py <carpeta de la v2> <carpeta del HOME falso> <home_falso_v2.sh>
No toca nada real: HOME apunta al falso en cada proceso y los scripts detectan que es falso.
"""
import os
import signal
import stat
import subprocess
import sys

v2, falso, armar = sys.argv[1:4]
FT = falso + "/touchbar"
V = FT + "/mtmr/color/v2"
ITEMS = falso + "/Library/Application Support/MTMR/items.json"
CLAVES = [ITEMS, FT + "/instalador/instalado.sha256", FT + "/scripts/ram.py", FT + "/scripts/claude-barra.py", FT + "/mtmr/color/acciones.sh",
          FT + "/mtmr/color/forzar.sh", FT + "/mtmr/color/brillo.py", V + "/acciones.sh", V + "/sesion-claude.py"]
ENTORNO = dict(os.environ, HOME=falso)


def foto():
    import hashlib
    filas = []
    for ruta in CLAVES:
        st = os.stat(ruta)
        filas.append((ruta[len(falso):], stat.filemode(st.st_mode), bool(st.st_flags & stat.UF_IMMUTABLE), hashlib.sha256(open(ruta, "rb").read()).hexdigest()[:12]))
    return filas


def armar_home():
    r = subprocess.run(["/bin/sh", armar, v2, falso], capture_output=True, text=True)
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
    r = subprocess.run(["/bin/sh", V + "/regresar-a-v1.sh", "--aplicar"], env=ENTORNO, capture_output=True, text=True)
    despues = foto()
    ok_manifiesto = subprocess.run(["/bin/sh", "-c", 'cd / && /usr/bin/shasum -a 256 -c "$0"', FT + "/instalador/instalado.sha256"], capture_output=True, text=True).returncode == 0
    igual = despues == antes
    # si no había nada que regresar (el corte fue antes de guardar el estado), el script lo dice y no se toca nada: también vale
    sin_estado = "no hay nada que regresar" in r.stdout
    if (igual and ok_manifiesto) and (r.returncode == 0 or sin_estado):
        return True, ""
    detalle = [etiqueta, "regresar salió con %d" % r.returncode, "igual=%s manifiesto_ok=%s" % (igual, ok_manifiesto)]
    if not igual:
        detalle += ["  diferencia: %s -> %s" % (a, d) for a, d in zip(antes, despues) if a != d]
    detalle += r.stdout.strip().splitlines()[-6:]
    return False, "\n".join(detalle)


malos = 0
armar_home()
antes = foto()
total, _, _ = correr([V + "/actualizar-a-v2.sh", "--aplicar"])
print("actualizar-a-v2.sh --aplicar imprime %d líneas; se corta después de cada una" % total)
for k in range(1, total + 2):
    armar_home()
    antes = foto()
    lineas, cortado, rc = correr([V + "/actualizar-a-v2.sh", "--aplicar"], matar_en=k)
    ok, detalle = verificar(antes, "corte tras la línea %d%s" % (k, "" if cortado else " (ya había terminado)"))
    if not ok:
        malos += 1
        print("FALLÓ:", detalle)
print("cortes entre líneas: %d casos, %d fallaron" % (total + 1, malos))

# el caso que encontró el defecto de la v1: el corte llega a mitad de la copia del preset (archivo truncado, sin candado, sin 'listo=items')
armar_home()
antes = foto()
correr([V + "/actualizar-a-v2.sh", "--aplicar"])
subprocess.run(["/usr/bin/chflags", "nouchg", ITEMS], check=True)
os.chmod(ITEMS, 0o644)
datos = open(ITEMS, "rb").read()
open(ITEMS, "wb").write(datos[:4000])
estado = V + "/respaldos/ULTIMO-APLICADO.txt"
lineas = open(estado, encoding="utf-8").read().splitlines()
corte = lineas.index("cambiando=items") + 1
open(estado, "w", encoding="utf-8").write("\n".join(lineas[:corte]) + "\n")
for f in (V + "/acciones.sh", V + "/sesion-claude.py"):
    subprocess.run(["/usr/bin/chflags", "nouchg", f], check=True)
    os.chmod(f, 0o644)
subprocess.run(["/usr/bin/chflags", "nouchg", FT + "/instalador/instalado.sha256"], check=True)
os.chmod(FT + "/instalador/instalado.sha256", 0o644)
resp = [l.split("=", 1)[1] for l in lineas if l.startswith("manifiesto_respaldo=")][0]
open(FT + "/instalador/instalado.sha256", "wb").write(open(resp, "rb").read())
os.chmod(FT + "/instalador/instalado.sha256", 0o444)
subprocess.run(["/usr/bin/chflags", "uchg", FT + "/instalador/instalado.sha256"], check=True)
ok, detalle = verificar(antes, "corte a mitad de la copia del preset (4000 de %d bytes)" % len(datos))
print("corte a mitad de la copia del preset:", "regresó todo como estaba" if ok else "FALLÓ\n" + detalle)
malos += 0 if ok else 1
sys.exit(1 if malos else 0)
