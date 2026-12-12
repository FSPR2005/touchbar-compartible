"""Mide cuánta CPU gasta cada lanzamiento de Python como lo hacen el muñequito y el guardián (sh -c + python3 -I -S): suma user+sys de los procesos hijos.
Solo lee: claude-barra.py resumen lee los estados de las sesiones de Claude; ram.py escribe su muestra en una carpeta temporal (RAM_ESTADO_DIR), no en la de verdad.
Uso: nice -n 15 /usr/bin/python3 -I -S medir_python.py"""
import os, resource, shutil, subprocess, sys, time
import tempfile
S = tempfile.mkdtemp(prefix="medir-python-")
CASA = os.path.expanduser("~")
PYC = CASA + "/Library/Caches/com.apple.python"
SHIM = "/usr/bin/python3"
DIRECTO = "/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3"
FLAGS = "-I -S -X pycache_prefix=" + PYC
SC = CASA + "/touchbar/scripts"
N = 12

def mide(nombre, cmd, env=None, antes=None):
    e = dict(os.environ)
    if env: e.update(env)
    cpu = wall = 0.0
    for _ in range(N):
        if antes: antes()
        r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
        t0 = time.time()
        subprocess.run(["/bin/sh", "-c", cmd], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wall += time.time() - t0
        r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu += (r1.ru_utime + r1.ru_stime) - (r0.ru_utime + r0.ru_stime)
    print("%-62s CPU %6.1f ms   reloj %6.1f ms   (promedio de %d)" % (nombre, cpu / N * 1000, wall / N * 1000, N))
    return cpu / N * 1000

mide("sh -c: nada (solo /bin/sh)", "true")
mide("python3 del sistema (shim) -c pass", "%s %s -c pass" % (SHIM, FLAGS))
mide("python3 directo (CommandLineTools) -c pass", "%s %s -c pass" % (DIRECTO, FLAGS))
mide("claude-barra.py resumen (como lo lanza el muñequito)", "%s %s %s/claude-barra.py resumen" % (SHIM, FLAGS, SC))
mide("claude-barra.py resumen con python directo", "%s %s %s/claude-barra.py resumen" % (DIRECTO, FLAGS, SC))
est = S + "/ram-estado"   # el estado del guardián se mueve a una carpeta temporal (RAM_ESTADO_DIR): no toca el de verdad
def vacio():
    shutil.rmtree(est, ignore_errors=True)
mide("ram.py con estado vacío (corre ps)", "%s %s %s/ram.py" % (SHIM, FLAGS, SC), env={"RAM_ESTADO_DIR": est}, antes=vacio)
os.makedirs(est, exist_ok=True)
subprocess.run(["/bin/sh", "-c", "%s %s %s/ram.py" % (SHIM, FLAGS, SC)], env=dict(os.environ, RAM_ESTADO_DIR=est), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
mide("ram.py repetido dentro de 30 s (sin ps)", "%s %s %s/ram.py" % (SHIM, FLAGS, SC), env={"RAM_ESTADO_DIR": est})
shutil.rmtree(est, ignore_errors=True)
shutil.rmtree(S, ignore_errors=True)   # no deja carpetas temporales
