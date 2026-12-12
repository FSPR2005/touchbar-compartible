#!/usr/bin/python3
"""CPU de MTMR y de los procesos que MTMR espera (sus Python y sus sh), en ventanas: el método de DISENO-V3.md §6.1. Solo lee: no toca MTMR.
Uso: /usr/bin/python3 -I -S muestrear_v3.py [ventanas=4] [segundos=30]     (en % de un núcleo; compara con la v2: 1.61 % + 2.12 % = 3.72 %, pantalla bloqueada)
Lee proc_pid_rusage de MTMR (rusage_info_v2): ri_user_time + ri_system_time y, de los hijos que MTMR ya recogió, ri_child_user_time + ri_child_system_time.
Lo que corre en segundo plano (registro de apps y toques) no sale en los hijos: §6.5 punto 3 lo cuenta con la base (filas de la hora × 65 y × 50 ms):
  /usr/bin/sqlite3 -readonly ~/touchbar/datos/uso.sqlite "select (select count(*) from app_al_frente where t > strftime('%s','now','-1 hour')) * 65, (select count(*) from toques where t > strftime('%s','now','-1 hour')) * 50"
Si queda más de 0.3 puntos arriba de lo estimado (DISENO-V3.md §6.4): ranuras a 2 s (--refresco 2 en armar_v3.py) o regresar."""
import ctypes
import subprocess
import sys
import time

CAMPOS = "user system pkg_idle interrupt pageins wired resident footprint start exit cuser csystem cpkg_idle cint cpageins celapsed dread dwritten".split()
Rusage = type("Rusage", (ctypes.Structure,), {"_fields_": [("uuid", ctypes.c_uint8 * 16)] + [(c, ctypes.c_uint64) for c in CAMPOS]})   # struct rusage_info_v2
libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
tb = (ctypes.c_uint32 * 2)()
libc.mach_timebase_info(ctypes.byref(tb))
S_POR_TIC = tb[0] / tb[1] / 1e9   # en este Intel 1 tic = 1 ns; en Apple silicon la razón no es 1


def lee(pid):
    r = Rusage()
    if libc.proc_pid_rusage(pid, 2, ctypes.byref(r)) != 0:
        sys.exit("no pude leer el uso de MTMR (pid %d)" % pid)
    return (r.user + r.system) * S_POR_TIC, (r.cuser + r.csystem) * S_POR_TIC


def main(a):
    n, seg = (int(a[0]) if a else 4), (float(a[1]) if len(a) > 1 else 30.0)
    p = subprocess.run(["/usr/bin/pgrep", "-x", "MTMR"], capture_output=True, text=True)
    pid = int(p.stdout.split()[0]) if p.returncode == 0 else sys.exit("MTMR no corre")
    filas = []
    for i in range(n):
        (m0, h0), t0 = lee(pid), time.monotonic()
        time.sleep(seg)
        (m1, h1), t1 = lee(pid), time.monotonic()
        filas.append((100 * (m1 - m0) / (t1 - t0), 100 * (h1 - h0) / (t1 - t0)))
        print("ventana %d de %d (%g s): MTMR %.2f %%  hijos %.2f %%  suma %.2f %%" % (i + 1, n, seg, *filas[-1], sum(filas[-1])))
    pm, ph = (sum(f[k] for f in filas) / n for k in (0, 1))
    print("promedio: MTMR %.2f %%  hijos %.2f %%  suma %.2f %%" % (pm, ph, pm + ph))


if __name__ == "__main__":
    main(sys.argv[1:])
