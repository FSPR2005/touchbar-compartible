#!/usr/bin/python3
"""Casos de negativa y de borde de actualizar-a-v3.sh y regresar-a-v2.sh, SOLO dentro de un HOME falso (una carpeta hf-… que tú le das): no toca nada real.

Uso: nice -n 15 /usr/bin/python3 -I -B ensayo_casos_v3.py <HOME falso> <home_falso_v3.sh>
Cada caso arma un HOME falso nuevo, le pone un defecto, corre el script (sin --aplicar y con --aplicar cuando tiene que negarse) y comprueba lo que tiene que pasar: el
código de salida, un texto de la salida y, cuando el script se niega, que no cambió NADA (la foto de antes es idéntica y no existe v3/respaldos/). Familias:
  A. huella equivocada en un archivo de v3/         D. preset instalado distinto de la v2 revisión 2        G. argumentos que no son
  B. MTMR 'corriendo' (simulado)                    E. un archivo que el preset llama no está                H. regresar-a-v2.sh con el estado o las copias mal
  C. vigía cargado, con y sin PAUSA                 F. una aplicación anterior sin regresar, o la v3 a medias   I. temporales que dejó un corte
Termina con una línea 'RESUMEN casos: N casos, M fallaron'.
"""
import os
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ensayo_comun_v3 import Ensayo, SHA_REV2, SHA_V1, SHA_REV11, SHA_V3, LINEAS_V2, LINEAS_V3, sha   # noqa: E402

falso, armar = sys.argv[1:3]
E = Ensayo(falso, armar)
REAL = os.path.expanduser("~")
RT = REAL + "/touchbar"
casos = 0
fallaron = 0


def limpio(texto):
    return texto.replace(falso, "…")


def lineas_clave(salida, n=3):
    """Las líneas de la salida que dicen qué pasó (BLOQUEO, aviso, Uso, No hay nada…), recortadas y con la ruta del HOME falso reducida a '…'."""
    out = []
    for l in limpio(salida).splitlines():
        t = l.strip()
        if t.startswith(("BLOQUEO", "aviso", "FALLÓ", "Uso:", "No hay nada", "La v3 está", "BLOQUEADO", "Listo")):
            out.append(t if len(t) <= 190 else t[:187] + "…")
    return out[:n]


def caso(titulo, problemas, salida=None, extra=None):
    global casos, fallaron
    casos += 1
    if problemas:
        fallaron += 1
        print("FALLÓ  %s" % titulo)
        for p in problemas:
            print("         " + p)
        if salida:
            for l in limpio(salida).strip().splitlines()[-8:]:
                print("         | " + l)
    else:
        print("OK     %s" % titulo)
        for l in (extra if extra is not None else (lineas_clave(salida) if salida else [])):
            print("         " + l)


def desbloquear(ruta):
    subprocess.run(["/usr/bin/chflags", "nouchg", ruta], check=True)
    os.chmod(ruta, 0o644)


def modificar(ruta, agrega=b" "):
    """Cambia un archivo (aunque tenga candado) y le deja el permiso y el candado que tenía."""
    st = os.lstat(ruta)
    con_candado = bool(st.st_flags & stat.UF_IMMUTABLE)
    modo = stat.S_IMODE(st.st_mode)
    desbloquear(ruta)
    with open(ruta, "ab") as f:
        f.write(agrega)
    os.chmod(ruta, modo)
    if con_candado:
        subprocess.run(["/usr/bin/chflags", "uchg", ruta], check=True)


def poner_preset(datos):
    """El preset instalado pasa a ser `datos`, con su solo lectura y su candado."""
    desbloquear(E.ITEMS)
    with open(E.ITEMS, "wb") as f:
        f.write(datos)
    os.chmod(E.ITEMS, 0o444)
    subprocess.run(["/usr/bin/chflags", "uchg", E.ITEMS], check=True)


def completa_la_v3():
    if sha(E.ITEMS) != SHA_V3:
        return "el preset instalado no es el de la v3"
    for f in E.ARCHIVOS_V3:
        if not os.stat(f).st_flags & stat.UF_IMMUTABLE:
            return "%s no tiene candado" % os.path.basename(f)
    ok, n_ok, _ = E.shasum_ok()
    if not (ok and n_ok == LINEAS_V3):
        return "shasum -c no da OK en las %d líneas (%d en OK)" % (LINEAS_V3, n_ok)
    return None


def se_niega(titulo, prepara, esperado, script="actualizar", entorno=None, simular_tambien=True, despues_de_aplicar=False):
    """El script se niega con ese texto, sale con 1 y no cambia nada. Se prueba sin --aplicar (donde enseña el bloqueo) y con --aplicar."""
    E.armar_home()
    if despues_de_aplicar:
        r0 = E.actualizar()
        if r0["codigo"] != 0:
            caso(titulo, ["no pude aplicar la v3 para preparar el caso: " + " | ".join(r0["salida"].splitlines()[-3:])])
            return
    prepara()
    antes = E.foto()
    existia = os.path.exists(E.RESPALDOS)
    estado_antes = open(E.ESTADO, "rb").read() if os.path.exists(E.ESTADO) else None
    run = E.actualizar if script == "actualizar" else E.regresar
    problemas, salida = [], ""
    modos = [(False, "sin --aplicar"), (True, "con --aplicar")] if simular_tambien else [(True, "con --aplicar")]
    for aplicar, nombre in modos:
        r = run(aplicar=aplicar, entorno=entorno)
        salida = r["salida"]
        if r["codigo"] != 1:
            problemas.append("%s: salió con %s y debía salir con 1" % (nombre, r["codigo"]))
        if esperado not in limpio(r["salida"]):
            problemas.append("%s: la salida no dice '%s'" % (nombre, esperado))
        if E.foto() != antes:
            problemas.append("%s: cambió algo: %s" % (nombre, "; ".join(E.diferencias(antes, E.foto()))))
        if not existia and os.path.exists(E.RESPALDOS):
            problemas.append("%s: apareció v3/respaldos/ y el script debía negarse antes de guardar nada" % nombre)
        if despues_de_aplicar:
            estado_ahora = open(E.ESTADO, "rb").read() if os.path.exists(E.ESTADO) else None
            if estado_ahora != estado_antes:
                problemas.append("%s: el estado para regresar cambió" % nombre)
    caso(titulo, problemas, salida)


# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- A
print("== A. huella equivocada: el script se niega y no cambia nada")
se_niega("items-v3.json con un espacio de más", lambda: modificar(E.V + "/items-v3.json"), "items-v3.json no es el archivo que se revisó")
se_niega("acciones.sh con un espacio de más", lambda: modificar(E.V + "/acciones.sh"), "acciones.sh no es el archivo que se revisó")
se_niega("claude-barra.py con un espacio de más", lambda: modificar(E.V + "/claude-barra.py"), "claude-barra.py no es el archivo que se revisó")
se_niega("sesion-claude.py con un espacio de más", lambda: modificar(E.V + "/sesion-claude.py"), "sesion-claude.py no es el archivo que se revisó")
se_niega("ram.py (v3) con un espacio de más", lambda: modificar(E.V + "/ram.py"), "ram.py no es el archivo que se revisó")
se_niega("pegar.applescript con un espacio de más", lambda: modificar(E.V + "/pegar.applescript"), "pegar.applescript no es el archivo que se revisó")
se_niega("prompts/goal.md con un espacio de más", lambda: modificar(E.V + "/prompts/goal.md"), "goal.md no es el archivo que se revisó")
se_niega("items-v3.json no está", lambda: os.remove(E.V + "/items-v3.json"), "no existe")
se_niega("acciones.sh no está", lambda: os.remove(E.V + "/acciones.sh"), "no existe")
se_niega("ram.py (v3) no está", lambda: os.remove(E.V + "/ram.py"), "no existe")
se_niega("pegar.applescript no está", lambda: os.remove(E.V + "/pegar.applescript"), "no existe")
se_niega("prompts/goal.md no está", lambda: os.remove(E.V + "/prompts/goal.md"), "no existe")

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- B
print()
print("== B. MTMR 'corriendo' (simulado con V3_ENSAYO_MTMR=corriendo)")
se_niega("actualizar con MTMR corriendo", lambda: None, "MTMR está corriendo", entorno={"V3_ENSAYO_MTMR": "corriendo"})
se_niega("regresar con MTMR corriendo (con la v3 puesta)", lambda: None, "MTMR está corriendo", script="regresar", entorno={"V3_ENSAYO_MTMR": "corriendo"}, despues_de_aplicar=True)

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- C
print()
print("== C. vigía cargado (simulado con V3_ENSAYO_VIGIA=cargado): avisa si no hay PAUSA y sigue; con PAUSA no dice nada")
for titulo, con_pausa in (("vigía cargado y sin PAUSA", False), ("vigía cargado y con PAUSA", True)):
    E.armar_home()
    if con_pausa:
        open(E.PAUSA, "w").close()
    r = E.actualizar(entorno={"V3_ENSAYO_VIGIA": "cargado"})
    avisa = "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA" in r["salida"]
    problemas = []
    if r["codigo"] != 0:
        problemas.append("salió con %d y la v3 debía aplicarse (el vigía solo se avisa)" % r["codigo"])
    if avisa == con_pausa:
        problemas.append("%s el aviso del vigía" % ("salió" if con_pausa else "no salió"))
    p = completa_la_v3()
    if p:
        problemas.append(p)
    caso(titulo, problemas, r["salida"], extra=[l for l in lineas_clave(r["salida"], 9) if "vigía" in l] or ["(sin aviso del vigía; la v3 quedó puesta y completa)"])
E.armar_home()
E.actualizar()
r = E.regresar(entorno={"V3_ENSAYO_VIGIA": "cargado"})
problemas = [] if (r["codigo"] == 0 and "el vigía de MTMR (local.vigia-mtmr) está cargado y sin PAUSA" in r["salida"]) else ["regresar con el vigía cargado y sin PAUSA no avisó o no terminó (salida %d)" % r["codigo"]]
caso("regresar con el vigía cargado y sin PAUSA", problemas, r["salida"], extra=[l for l in lineas_clave(r["salida"], 9) if "vigía" in l])

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- D
print()
print("== D. preset instalado distinto de la v2 revisión 2: el script se niega y no lo pisa")
v1, rev11 = RT + "/mtmr/color/items-color.json", RT + "/mtmr/color/v2/items-v2.json"
v2_datos = open(RT + "/mtmr/color/v2/revisiones/rev-2/items-v2.json", "rb").read()
for ruta, esperada, nombre in ((v1, SHA_V1, "v1"), (rev11, SHA_REV11, "revisión 1.1")):
    if sha(ruta) != esperada:
        print("FALLÓ  la copia de la %s que se iba a usar no tiene la huella esperada" % nombre)
        casos += 1
        fallaron += 1
se_niega("preset instalado: el de la v1", lambda: poner_preset(open(v1, "rb").read()), "el preset instalado es el de la v1")
se_niega("preset instalado: el de la revisión 1.1 de la v2", lambda: poner_preset(open(rev11, "rb").read()), "el preset instalado es el de la v2 revisión 1.1")
se_niega("preset instalado: el de la revisión 2 con un espacio de más", lambda: poner_preset(v2_datos + b" "), "no es el de la v2 revisión 2 ni uno que yo conozca")
se_niega("preset instalado: vacío", lambda: poner_preset(b""), "no es el de la v2 revisión 2 ni uno que yo conozca")
se_niega("preset instalado: cortado a 4000 bytes (sin estado para regresar)", lambda: poner_preset(v2_datos[:4000]), "no es el de la v2 revisión 2 ni uno que yo conozca")


def preset_ausente():
    desbloquear(E.ITEMS)
    os.remove(E.ITEMS)


def preset_enlace():
    desbloquear(E.ITEMS)
    os.remove(E.ITEMS)
    os.symlink(E.V + "/items-v3.json", E.ITEMS)


se_niega("no hay preset instalado", preset_ausente, "no hay preset instalado")
se_niega("el preset instalado es un enlace simbólico", preset_enlace, "enlace simbólico")


def manifiesto_ausente():
    desbloquear(E.MANIF)
    os.remove(E.MANIF)


se_niega("no hay manifiesto instalado.sha256", manifiesto_ausente, "no está")

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- E
print()
print("== E. un archivo que el preset llama no está")
se_niega("falta scripts/ram.py", lambda: (desbloquear(E.FT + "/scripts/ram.py"), os.remove(E.FT + "/scripts/ram.py")), "falta")
se_niega("falta mtmr/color/forzar.sh", lambda: (desbloquear(E.FT + "/mtmr/color/forzar.sh"), os.remove(E.FT + "/mtmr/color/forzar.sh")), "falta")
for nombre in ("uso_nucleo.py", "registrar.py"):
    E.armar_home()
    os.remove(E.FT + "/uso/" + nombre)
    r = E.actualizar()
    problemas = []
    if r["codigo"] != 0:
        problemas.append("salió con %d: %s es opcional y la v3 debía aplicarse" % (r["codigo"], nombre))
    if "aviso: falta" not in r["salida"] or nombre not in r["salida"]:
        problemas.append("no avisó que falta %s" % nombre)
    p = completa_la_v3()
    if p:
        problemas.append(p)
    caso("falta uso/%s (opcional): avisa y sigue" % nombre, problemas, r["salida"], extra=[l for l in lineas_clave(r["salida"], 9) if nombre in l])

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- F
print()
print("== F. una aplicación anterior sin regresar, o la v3 a medias")


def estado_cualquiera():
    os.makedirs(E.RESPALDOS)
    open(E.ESTADO, "w").write("fecha=20261027-000000\n")


se_niega("hay un estado para regresar sin regresar (preset todavía el de la v2)", estado_cualquiera, "hay una aplicación anterior que no se regresó")


def candado_menos():
    subprocess.run(["/usr/bin/chflags", "nouchg", E.V + "/claude-barra.py"], check=True)


E.armar_home()
E.actualizar()
candado_menos()
antes = E.foto()
r = E.actualizar()
problemas = []
if r["codigo"] != 1 or "La v3 está puesta pero incompleta" not in r["salida"] or "claude-barra.py no tiene candado" not in r["salida"]:
    problemas.append("no dijo que la v3 quedó a medias (salida %d)" % r["codigo"])
if E.foto() != antes:
    problemas.append("al decirlo cambió algo")
r2 = E.regresar()
despues_regresar = E.foto()
r3 = E.actualizar()
if r2["codigo"] != 0 or r3["codigo"] != 0 or completa_la_v3():
    problemas.append("regresar y volver a aplicar no dejaron la v3 completa (salidas %d y %d: %s)" % (r2["codigo"], r3["codigo"], completa_la_v3()))
caso("v3 puesta con un candado de menos: se niega, y regresar más aplicar la dejan completa", problemas, r["salida"])

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- G
print()
print("== G. argumentos que no son")
for script, args in (("actualizar", ["--otra-cosa"]), ("actualizar", ["--aplicar", "sobra"]), ("regresar", ["--otra-cosa"]), ("regresar", ["--aplicar", "sobra"])):
    E.armar_home()
    antes = E.foto()
    r = E.correr(E.ACTUALIZAR if script == "actualizar" else E.REGRESAR, args)
    problemas = []
    if r["codigo"] != 2 or "Uso:" not in r["salida"]:
        problemas.append("salió con %d y debía salir con 2 y decir 'Uso:'" % r["codigo"])
    if E.foto() != antes:
        problemas.append("cambió algo")
    caso("%s-a-v%s.sh %s" % ("actualizar" if script == "actualizar" else "regresar", "3" if script == "actualizar" else "2", " ".join(args)), problemas, r["salida"])

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- H
print()
print("== H. regresar-a-v2.sh con el estado o las copias mal")
se_niega("regresar sin haber aplicado nada", lambda: None, "no hay nada que regresar", script="regresar")


def copia_alterada():
    nombre = [n for n in os.listdir(E.RESPALDOS) if n.startswith("items-antes-v3-")][0]
    modificar(E.RESPALDOS + "/" + nombre)


def copia_ausente():
    nombre = [n for n in os.listdir(E.RESPALDOS) if n.startswith("items-antes-v3-")][0]
    desbloquear(E.RESPALDOS + "/" + nombre)
    os.remove(E.RESPALDOS + "/" + nombre)


se_niega("la copia del preset de antes está alterada", copia_alterada, "no es el preset de la v2 revisión 2", script="regresar", despues_de_aplicar=True)
se_niega("la copia del preset de antes no está", copia_ausente, "falta la copia del preset de la v2", script="regresar", despues_de_aplicar=True)
se_niega("el preset instalado no es el de la v3 ni el de antes (y no se cortó a medias)", lambda: poner_preset(v2_datos + b" "), "no lo piso", script="regresar", despues_de_aplicar=True)


def estado_fuera():
    texto = open(E.ESTADO, encoding="utf-8").read().splitlines()
    ajeno = falso + "/tmp/otro-preset.json"
    open(ajeno, "wb").write(v2_datos)
    texto = ["items_respaldo=" + ajeno if l.startswith("items_respaldo=") else l for l in texto]
    open(E.ESTADO, "w", encoding="utf-8").write("\n".join(texto) + "\n")


se_niega("el estado apunta a una copia fuera de v3/respaldos", estado_fuera, "fuera de", script="regresar", despues_de_aplicar=True)

# estado incompleto con el preset de la v2: no hay nada que deshacer
E.armar_home()
os.makedirs(E.RESPALDOS)
open(E.ESTADO, "w").write("fecha=20261027-000000\n")
antes = E.foto()
r = E.regresar()
problemas = []
if r["codigo"] != 0 or "no hay nada que deshacer" not in r["salida"]:
    problemas.append("con el estado incompleto y la v2 puesta debía decir 'no hay nada que deshacer' y salir con 0 (salió con %d)" % r["codigo"])
if E.foto() != antes:
    problemas.append("cambió algo")
if os.path.exists(E.ESTADO) or not [n for n in os.listdir(E.RESPALDOS) if "-incompleto-" in n]:
    problemas.append("el estado incompleto no quedó archivado")
caso("estado incompleto con la v2 puesta: archiva el estado y no cambia nada", problemas, r["salida"])

# el estado menciona un archivo que no es de v3/: no lo toca
E.armar_home()
E.actualizar()
ajeno = falso + "/tmp/ajeno.txt"
open(ajeno, "w").write("x")
os.chmod(ajeno, 0o600)
with open(E.ESTADO, "a", encoding="utf-8") as f:
    f.write("bloqueado=644 %s\n" % ajeno)
r = E.regresar()
problemas = []
if r["codigo"] != 0 or "que no es uno de los archivos de v3/: no lo toco" not in r["salida"]:
    problemas.append("no avisó que el archivo ajeno no se toca, o no terminó (salió con %d)" % r["codigo"])
if stat.S_IMODE(os.stat(ajeno).st_mode) != 0o600:
    problemas.append("el archivo ajeno cambió de permiso")
caso("el estado menciona un archivo ajeno a v3/: avisa y no lo toca", problemas, r["salida"])

# otro cambió un archivo del manifiesto entre aplicar y regresar: regresar lo dice y deja la huella actual
E.armar_home()
E.actualizar()
modificar(E.FT + "/scripts/ram.py")
r = E.regresar()
ok_man, n_ok, _ = E.shasum_ok()
problemas = []
if r["codigo"] != 0 or "ram.py no coincide con lo que registró el manifiesto de antes" not in r["salida"]:
    problemas.append("no avisó del cambio en ram.py o no terminó (salió con %d)" % r["codigo"])
if not ok_man:
    problemas.append("shasum -c no da OK después (%d en OK)" % n_ok)
caso("alguien cambió ram.py mientras tanto: regresar avisa y deja su huella actual", problemas, r["salida"])

# ----------------------------------------------------------------------------------------------------------------------------------------------------------------- I
print()
print("== I. temporales que dejó un corte (de solo lectura): actualizar los reemplaza y regresar los borra")
E.armar_home()
open(E.TMP_ITEMS, "wb").write(b"x" * 100)
os.chmod(E.TMP_ITEMS, 0o444)
open(E.TMP_MANIF, "wb").write(b"x" * 100)
os.chmod(E.TMP_MANIF, 0o444)
r = E.actualizar()
problemas = []
if r["codigo"] != 0:
    problemas.append("con temporales viejos de solo lectura salió con %d: %s" % (r["codigo"], " | ".join(r["salida"].splitlines()[-3:])))
p = completa_la_v3()
if p:
    problemas.append(p)
if [n for n in os.listdir(os.path.dirname(E.ITEMS)) + os.listdir(os.path.dirname(E.MANIF)) if n.endswith(".v3-nuevo")]:
    problemas.append("quedó un temporal después de aplicar")
caso("temporales viejos de solo lectura junto al preset y al manifiesto: se aplica y no queda ninguno", problemas, r["salida"], extra=["(la v3 quedó puesta y completa, sin temporales)"])
E.armar_home()
E.actualizar()
for t in (E.ITEMS + ".v2-regreso", E.MANIF + ".v2-regreso"):
    open(t, "wb").write(b"x" * 100)
    os.chmod(t, 0o444)
r = E.regresar()
problemas = []
if r["codigo"] != 0:
    problemas.append("regresar con temporales viejos salió con %d" % r["codigo"])
if [n for n in os.listdir(os.path.dirname(E.ITEMS)) + os.listdir(os.path.dirname(E.MANIF)) if n.endswith(".v2-regreso")]:
    problemas.append("quedó un temporal después de regresar")
ok_man, n_ok, _ = E.shasum_ok()
if not ok_man or n_ok != LINEAS_V2:
    problemas.append("shasum -c no da OK en las %d líneas (%d en OK)" % (LINEAS_V2, n_ok))
caso("temporales de regresar de solo lectura: los borra y deja la v2", problemas, r["salida"], extra=[l.strip() for l in limpio(r["salida"]).splitlines() if "rm -f" in l][:3])

print()
print("RESUMEN casos: %d casos, %d fallaron" % (casos, fallaron))
sys.exit(1 if fallaron else 0)
