#!/usr/bin/python3
"""Cortes bruscos (kill -9) de actualizar-a-v3.sh y de regresar-a-v2.sh con --aplicar, SOLO dentro de un HOME falso (una carpeta hf-… que tú le das): no toca nada real.

Uso: nice -n 15 /usr/bin/python3 -I -B ensayo_cortes_v3.py <HOME falso> <home_falso_v3.sh> [--rapido]   (--rapido: menos casos por familia, para probar el ensayo)
Seis familias de cortes, todas con la carpeta v3/ tal como está de verdad:
  1. de actualizar, entre líneas: se mata el script (y todo lo que lanzó) justo después de cada línea que imprime;
  2. de actualizar, por reloj: se mata a los 0, 10, 20… ms de empezar, para caer a la mitad de una copia, un chmod, un mv;
  3. de actualizar, a la mitad de un temporal: se vigila que aparezca el temporal del preset (o del manifiesto) y se mata en ese instante;
  4. armados a mano, como en la revisión 2: un preset cortado por otra causa, un temporal a medias del preset y del manifiesto, un corte entre quitar el candado y mover;
  5. de regresar, entre líneas: con la v3 puesta, se mata regresar-a-v2.sh después de cada línea y se vuelve a correr;
  6. dos cortes seguidos: uno al aplicar y otro al regresar.
Lo que se exige después de cada corte (y antes de regresar): a) el preset instalado es completo: el de la v2 o el de la v3, nunca otra cosa; b) el manifiesto trae sus 13
líneas de antes o las 19 nuevas, completas. Y después de regresar-a-v2.sh --aplicar: huellas, permisos, candados y carpetas idénticos a los de antes de aplicar nada y
`shasum -c instalado.sha256` en OK. En la familia 1, además, volver a correr actualizar-a-v3.sh después del corte nunca empeora nada (o termina bien, o se niega sin cambiar nada).
Termina con una línea 'RESUMEN cortes: N casos, M fallaron'.
"""
import os
import stat
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ensayo_comun_v3 import Ensayo, SHA_REV2, SHA_V3, LINEAS_V3, sha   # noqa: E402

falso, armar = sys.argv[1:3]
rapido = "--rapido" in sys.argv[3:]
E = Ensayo(falso, armar)
casos = 0
fallaron = 0
estados = {}      # cómo quedó lo instalado en el momento del corte: (preset, líneas del manifiesto, estado para regresar, temporales)


def anota_estado():
    """Cómo quedó lo instalado en el momento del corte (antes de regresar)."""
    h = sha(E.ITEMS)
    preset = "v2" if h == SHA_REV2 else "v3" if h == SHA_V3 else "OTRO"
    lineas = len([l for l in open(E.MANIF, encoding="utf-8").read().split("\n") if l])
    temporales = [n for n in os.listdir(os.path.dirname(E.ITEMS)) + os.listdir(os.path.dirname(E.MANIF)) if n.endswith((".v3-nuevo", ".v2-regreso"))]
    clave = (preset, lineas, "con estado" if os.path.exists(E.ESTADO) else "sin estado", "con temporal" if temporales else "sin temporal")
    estados[clave] = estados.get(clave, 0) + 1
    return clave


def caso(titulo, problemas, detalle=""):
    global casos, fallaron
    casos += 1
    if problemas:
        fallaron += 1
        print("FALLÓ  %s" % titulo)
        for p in problemas:
            print("         " + p)
    else:
        print("OK     %-62s %s" % (titulo, detalle))


def nuevo():
    E.armar_home()
    return E.foto()


def completa_la_v3():
    """¿Quedó la v3 puesta y completa? Preset v3, los seis archivos de v3/ con candado y shasum -c en OK con las 19 líneas."""
    if sha(E.ITEMS) != SHA_V3:
        return False
    for f in E.ARCHIVOS_V3:
        if not os.stat(f).st_flags & stat.UF_IMMUTABLE:
            return False
    ok, n_ok, _ = E.shasum_ok()
    return ok and n_ok == LINEAS_V3


# ------------------------------------------------------------------------------------------------------------------------------------------------ medir una aplicación completa
antes0 = nuevo()
duraciones = []
for _ in range(3):
    E.armar_home()
    t0 = time.monotonic()
    r0 = E.actualizar()
    duraciones.append((time.monotonic() - t0) * 1000)
    if r0["codigo"] != 0:
        sys.exit("la aplicación completa salió con %d:\n%s" % (r0["codigo"], r0["salida"][-600:]))
total = r0["lineas"]
dur = sorted(duraciones)[1]
print("actualizar-a-v3.sh --aplicar completo: %d líneas de salida y %.0f ms (%s)" % (total, dur, ", ".join("%.0f" % d for d in duraciones)))
E.armar_home()
E.actualizar()
r0 = E.regresar()
total_regresar = r0["lineas"]
print("regresar-a-v2.sh --aplicar completo: %d líneas de salida" % total_regresar)
print()

# ------------------------------------------------------------------------------------------------------------------------------------------------ 1. entre líneas
print("== 1. actualizar-a-v3.sh --aplicar, cortado después de cada línea de su salida (y vuelto a correr sin regresar)")
for k in range(1, total + 2):
    antes = nuevo()
    r = E.actualizar(matar_en=k)
    clave = anota_estado()
    problemas = []
    for revisa in (E.preset_integro, E.manifiesto_integro):
        p = revisa()
        if p:
            problemas.append(p)
    # volver a correr actualizar sin regresar: o termina bien, o se niega sin cambiar nada
    foto_corte = E.foto()
    r2 = E.actualizar()
    if r2["codigo"] == 0:
        if not completa_la_v3():
            problemas.append("al volver a correr actualizar salió con 0 pero la v3 no quedó puesta y completa")
        sigue = "volver a correr: terminó bien"
    else:
        if E.foto() != foto_corte:
            problemas.append("al volver a correr actualizar se negó (salida %d) pero cambió algo: %s" % (r2["codigo"], "; ".join(E.diferencias(foto_corte, E.foto()))))
        sigue = "volver a correr: se negó sin cambiar nada"
    problemas += E.regresar_y_comparar(antes, "", revisar_integridad=False)
    caso("corte tras la línea %d%s" % (k, "" if r["cortado"] else " (ya había terminado)"), problemas, "preset %s, manifiesto %d, %s, %s; %s" % (clave[0], clave[1], clave[2], clave[3], sigue))

# ------------------------------------------------------------------------------------------------------------------------------------------------ 2. por reloj
paso_ms = 10 if not rapido else 40
tope_ms = int(dur * 1.15)
print()
print("== 2. actualizar-a-v3.sh --aplicar, cortado a los 0, %d, %d… ms de empezar (hasta %d ms; una aplicación completa tarda unos %.0f ms)" % (paso_ms, 2 * paso_ms, tope_ms, dur))
for t in range(0, tope_ms + 1, paso_ms):
    antes = nuevo()
    r = E.actualizar(matar_ms=t)
    clave = anota_estado()
    problemas = E.regresar_y_comparar(antes, "")
    caso("corte a los %4d ms%s" % (t, "" if r["cortado"] else " (ya había terminado)"), problemas, "preset %s, manifiesto %d, %s, %s" % clave)

# ------------------------------------------------------------------------------------------------------------------------------------------------ 3. a la mitad de un temporal
intentos = 12 if rapido else 30
for nombre, ruta, entero in (("del preset", E.TMP_ITEMS, os.path.getsize(E.V + "/items-v3.json")), ("del manifiesto", E.TMP_MANIF, None)):
    print()
    print("== 3. actualizar-a-v3.sh --aplicar, cortado en cuanto aparece el temporal %s (%d intentos)" % (nombre, intentos))
    tamanos = []
    for i in range(intentos):
        antes = nuevo()
        r = E.actualizar(matar_cuando=ruta)
        clave = anota_estado()
        problemas = E.regresar_y_comparar(antes, "")
        tamanos.append(r["tam"])
        caso("intento %2d: temporal %s de %s bytes" % (i + 1, nombre, r["tam"]), problemas, "preset %s, manifiesto %d, %s, %s" % clave)
    cortos = [t for t in tamanos if t is not None and entero is not None and t < entero]
    if entero is not None:
        print("   temporales del preset a medias (menos de %d bytes): %d de %d intentos; tamaños vistos: %s" % (entero, len(cortos), intentos, sorted(set(tamanos), key=lambda x: (x is None, x))))
    else:
        print("   tamaños del temporal del manifiesto vistos: %s" % sorted(set(tamanos), key=lambda x: (x is None, x)))

# ------------------------------------------------------------------------------------------------------------------------------------------------ 4. armados a mano
print()
print("== 4. cortes armados a mano (lo que dejaría un corte en ese punto)")


def apagar_candados_v3():
    for f in E.ARCHIVOS_V3:
        subprocess.run(["/usr/bin/chflags", "nouchg", f], check=True)


MODOS_V3 = {}   # el permiso de cada archivo de v3/ en un HOME falso recién armado (el de verdad: home_falso_v3.sh los copia con cp -p)


def restaurar_modos_v3():
    for f in E.ARCHIVOS_V3:
        os.chmod(f, MODOS_V3[f])


def estado_hasta(ultima):
    """El estado para regresar cortado después de la última línea que sea igual a `ultima`."""
    lineas = open(E.ESTADO, encoding="utf-8").read().splitlines()
    i = max(k for k, l in enumerate(lineas) if l == ultima)
    open(E.ESTADO, "w", encoding="utf-8").write("\n".join(lineas[:i + 1]) + "\n")


def poner_manifiesto_de_antes(candado=True):
    lineas = open(E.ESTADO, encoding="utf-8").read().splitlines()
    copia = [l.split("=", 1)[1] for l in lineas if l.startswith("manifiesto_respaldo=")][0]
    subprocess.run(["/usr/bin/chflags", "nouchg", E.MANIF], check=True)
    os.chmod(E.MANIF, 0o644)
    open(E.MANIF, "wb").write(open(copia, "rb").read())
    os.chmod(E.MANIF, 0o444)
    if candado:
        subprocess.run(["/usr/bin/chflags", "uchg", E.MANIF], check=True)


# 4.1 el preset cortado por otra causa: truncado, sin candado, sin 'listo=items'
antes = nuevo()
MODOS_V3.update({f: stat.S_IMODE(os.stat(f).st_mode) for f in E.ARCHIVOS_V3})
E.actualizar()
datos = open(E.ITEMS, "rb").read()
subprocess.run(["/usr/bin/chflags", "nouchg", E.ITEMS], check=True)
os.chmod(E.ITEMS, 0o644)
open(E.ITEMS, "wb").write(datos[:4000])
estado_hasta("cambiando=items")
poner_manifiesto_de_antes()
apagar_candados_v3()
restaurar_modos_v3()
caso("preset cortado por otra causa (4000 de %d bytes, sin 'listo=items')" % len(datos), E.regresar_y_comparar(antes, "", revisar_integridad=False), "regresar lo vuelve a poner entero")

# 4.2 temporal del preset a medias, preset intacto (un corte dentro del cp)
antes = nuevo()
E.actualizar()
datos = open(E.V + "/items-v3.json", "rb").read()
subprocess.run(["/usr/bin/chflags", "nouchg", E.ITEMS], check=True)
os.chmod(E.ITEMS, 0o644)
open(E.ITEMS, "wb").write(open(E.RESPALDOS + "/" + [n for n in os.listdir(E.RESPALDOS) if n.startswith("items-antes-v3-")][0], "rb").read())
os.chmod(E.ITEMS, 0o444)
subprocess.run(["/usr/bin/chflags", "uchg", E.ITEMS], check=True)
estado_hasta("cambiando=items")
open(E.TMP_ITEMS, "wb").write(datos[:4000])
poner_manifiesto_de_antes()
apagar_candados_v3()
restaurar_modos_v3()
caso("temporal del preset a medias (4000 bytes) con el preset de la v2 intacto", E.regresar_y_comparar(antes, ""), "regresar borra el temporal")

# 4.3 temporal del manifiesto a medias: v3 puesta y con candados, manifiesto de antes intacto con su candado
antes = nuevo()
E.actualizar()
poner_manifiesto_de_antes()
open(E.TMP_MANIF, "w", encoding="utf-8").write("0" * 64 + "  " + E.ITEMS + "\n")
caso("temporal del manifiesto a medias (1 línea), v3 puesta y manifiesto de antes", E.regresar_y_comparar(antes, "", revisar_integridad=False), "regresar borra el temporal y rehace el manifiesto")

# 4.4 corte entre quitar el candado del manifiesto y moverle el temporal: manifiesto de antes sin candado y temporal completo
antes = nuevo()
E.actualizar()
manifiesto_nuevo = open(E.MANIF, "rb").read()
poner_manifiesto_de_antes(candado=False)
open(E.TMP_MANIF, "wb").write(manifiesto_nuevo)
os.chmod(E.TMP_MANIF, 0o444)
caso("manifiesto de antes sin candado y el temporal nuevo ya completo", E.regresar_y_comparar(antes, "", revisar_integridad=False), "regresar borra el temporal y deja el candado")

# ------------------------------------------------------------------------------------------------------------------------------------------------ 5. cortes de regresar
print()
print("== 5. regresar-a-v2.sh --aplicar con la v3 puesta, cortado después de cada línea de su salida (y vuelto a correr)")
for k in range(1, total_regresar + 2):
    antes = nuevo()
    E.actualizar()
    r = E.regresar(matar_en=k)
    clave = anota_estado()
    problemas = []
    for revisa in (E.preset_integro, E.manifiesto_integro):
        p = revisa()
        if p:
            problemas.append(p)
    r2 = E.regresar()
    despues = E.foto()
    ok_man, n_ok, _ = E.shasum_ok()
    sin_estado = "no hay nada que regresar" in r2["salida"]
    if despues != antes:
        problemas.append("al volver a correr regresar no quedó como antes: " + "; ".join(E.diferencias(antes, despues)))
    if not ok_man:
        problemas.append("shasum -c no da OK después de volver a correr regresar (%d en OK)" % n_ok)
    if r2["codigo"] != 0 and not sin_estado:
        problemas.append("al volver a correr regresar salió con %d: %s" % (r2["codigo"], " | ".join(r2["salida"].strip().splitlines()[-4:])))
    caso("regresar cortado tras la línea %d%s" % (k, "" if r["cortado"] else " (ya había terminado)"), problemas, "preset %s, manifiesto %d, %s, %s" % clave)

# ------------------------------------------------------------------------------------------------------------------------------------------------ 6. dos cortes seguidos
print()
print("== 6. dos cortes seguidos: uno al aplicar y otro al regresar")
combos = [(10, 8), (14, 12), (20, 3)] if not rapido else [(14, 12)]
for ka, kr in combos:
    antes = nuevo()
    E.actualizar(matar_en=ka)
    E.regresar(matar_en=kr)
    clave = anota_estado()
    problemas = []
    for revisa in (E.preset_integro, E.manifiesto_integro):
        p = revisa()
        if p:
            problemas.append(p)
    problemas += E.regresar_y_comparar(antes, "", revisar_integridad=False)
    caso("aplicar cortado tras la línea %d y regresar tras la línea %d" % (ka, kr), problemas, "preset %s, manifiesto %d, %s, %s" % clave)

# ------------------------------------------------------------------------------------------------------------------------------------------------ cierre
print()
print("== en qué estado quedó lo instalado en el momento de cada corte (antes de regresar)")
for (preset, lineas, estado, temporal), n in sorted(estados.items(), key=lambda kv: (-kv[1], kv[0])):
    print("   preset %-4s manifiesto %2d líneas, %-10s, %-12s: %3d cortes" % (preset, lineas, estado, temporal, n))
print("   preset OTRO (ni el de la v2 ni el de la v3): %d cortes" % sum(n for (p, *_), n in estados.items() if p == "OTRO"))
print()
print("RESUMEN cortes: %d casos, %d fallaron" % (casos, fallaron))
sys.exit(1 if fallaron else 0)
