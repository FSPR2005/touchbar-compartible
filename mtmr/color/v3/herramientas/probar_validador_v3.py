#!/usr/bin/python3
"""Prueba el validador y el generador. No toca nada de verdad: todo ocurre en carpetas temporales.

Uso: /usr/bin/python3 -B -I probar_validador_v3.py
  1. MUTACIONES: copia la carpeta v3, le mete un defecto a propósito (un término de la empresa, un ancho que no suma, un guion que devuelve "",
     un 'do shell script' sin su cuenta, un guion que no compila, una ranura que hace otra cosa en acciones.sh que en la tabla, un fondo con poco
     contraste...) y comprueba que validar_v3.py lo detecta (sale con código 1 y con el error esperado).
  2. VARIANTES: arma con armar_v3.py cada una de las decisiones del dueño cambiada (refresco de 2 s, sin P-1, 'va', Gmail, registrar.py claudes, doble toque, un perfil de
     Chrome, los nombres de las sesiones con su carpeta) y una con todo lo posible a la vez; valida cada una y corre sus guiones en proceso (probar_guiones_v3.py): cambiar un
     parámetro no debe obligar a reescribir nada. /clear y Cierre también en el panel Claudes ya no caben junto al botón 🎯 Goal: se comprueba que armar_v3.py lo rechaza.
"""
import atexit
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(AQUI)
PY = ["/usr/bin/python3", "-B", "-I"]
fallos = 0
# Términos de empresa FICTICIOS para estas pruebas: la lista real vive en config-local.json, fuera del repo, y las pruebas nunca
# la leen (TB_USO_CONFIG apunta a este archivo temporal, también en los procesos que lanzan). El segundo lleva un espacio.
TERMINOS_PRUEBA = ["contoso", "acme corp", "acmecorp", "globex", "initech", "chrome-trabajo"]
_CONFIG_PRUEBA = tempfile.NamedTemporaryFile("w", suffix=".json", prefix="config-prueba-", delete=False, encoding="utf-8")
json.dump({"empresa": TERMINOS_PRUEBA}, _CONFIG_PRUEBA)
_CONFIG_PRUEBA.close()
os.environ["TB_USO_CONFIG"] = _CONFIG_PRUEBA.name
atexit.register(os.unlink, _CONFIG_PRUEBA.name)


def compilar_medidor(tmp):
    destino = os.path.join(tmp, "medir-glifos")
    r = subprocess.run(["/usr/bin/nice", "-n", "15", "/usr/bin/swiftc", "-O", os.path.join(AQUI, "medir-glifos.swift"), "-o", destino], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("no pude compilar medir-glifos.swift: " + r.stderr[:200])
    return destino


def copia(tmp, nombre):
    d = os.path.join(tmp, "mut-" + nombre)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d + "/guiones")
    for f in ("items-v3.json", "modelo-v3.json", "universo-v3.json", "acciones.sh", "sesion-claude.py", "claude-barra.py", "pegar.applescript"):
        shutil.copy(os.path.join(V3, f), d)
    for f in os.listdir(V3 + "/guiones"):
        shutil.copy(os.path.join(V3, "guiones", f), d + "/guiones")
    os.makedirs(d + "/prompts")
    shutil.copy(os.path.join(V3, "prompts", "goal.md"), d + "/prompts")
    return d


def valida(d, medidor, extra=(), con_pruebas_barra=False):
    r = subprocess.run(PY + [os.path.join(AQUI, "validar_v3.py"), "--carpeta", d, "--medidor", medidor] + ([] if con_pruebas_barra else ["--sin-pruebas-barra"]) + list(extra),
                       capture_output=True, text=True)
    lineas = r.stdout.split("\n")
    return r.returncode, [l for l in lineas if l.startswith("ERROR")], [l for l in lineas if l.startswith("AVISO")]


def nucleo_filtro(texto):
    spec = importlib.util.spec_from_file_location("uso_nucleo", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(V3))), "uso", "uso_nucleo.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.menciona_empresa(texto)


def edita_json(ruta, f):
    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    f(datos)
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, indent=2)


def edita_texto(ruta, f):
    with open(ruta, encoding="utf-8") as fh:
        t = fh.read()
    nuevo = f(t)
    assert nuevo != t, "la mutación no cambió nada en " + ruta
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(nuevo)


def con_huella_nueva(d):
    """Después de cambiar claude-barra.py a propósito, deja en el modelo la huella del archivo cambiado: así solo las pruebas de su comportamiento pueden detectarlo."""
    huella = hashlib.sha256(open(d + "/claude-barra.py", "rb").read()).hexdigest()
    edita_json(d + "/modelo-v3.json", lambda m: m["claude_barra"].update(huella_copia=huella))


def termino_de_la_empresa():
    spec = importlib.util.spec_from_file_location("uso_nucleo", os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(V3))), "uso", "uso_nucleo.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.EMPRESA[0]   # se arma al correr: ningún archivo de aquí lo trae escrito


def en_items(d, ruta, f):   # cambia el guion (inline) del elemento de esa ruta del preset
    def g(datos):
        x = datos
        for i, p in enumerate(ruta.split(".")):
            x = x[int(p)] if i == 0 else x["items"][int(p)]
        x["source"]["inline"] = f(x["source"]["inline"])
    edita_json(d + "/items-v3.json", g)


def mutaciones(tmp, medidor):
    global fallos
    print("== 1. mutaciones: cada defecto puesto a propósito tiene que dar error en el validador\n")
    casos = []

    def caso(nombre, esperado, preparar, extra=()):
        d = copia(tmp, str(len(casos)))
        preparar(d)
        casos.append((nombre, esperado, d, extra))   # solo los dos que cambian el comportamiento de claude-barra.py corren sus pruebas

    caso("un término de la empresa en acciones.sh", "menciona un término de la empresa", lambda d: edita_texto(d + "/acciones.sh", lambda t: t + "# " + termino_de_la_empresa() + "\n"))
    caso("una salida de prueba guardada en registro/ que menciona la empresa", "registro/prueba.txt", lambda d: (os.makedirs(d + "/registro"), open(d + "/registro/prueba.txt", "w").write("sesión de " + termino_de_la_empresa() + "\n")))
    caso("un lugar del panel Claudes que llama al claude-barra.py original", "llama al claude-barra.py original",
         lambda d: (en_items(d, "2.2", lambda t: t.replace("/mtmr/color/v3/claude-barra.py", "/scripts/claude-barra.py")),
                    edita_texto(d + "/guiones/claudes-lugar-1.applescript", lambda t: t.replace("/mtmr/color/v3/claude-barra.py", "/scripts/claude-barra.py"))))

    def no_oculta(d):   # la copia deja de ocultar la carpeta de la empresa (y el modelo queda con su huella: solo el comportamiento lo delata)
        edita_texto(d + "/claude-barra.py", lambda t: t.replace('elif filtro.menciona_empresa(sesion["carpeta"]) or filtro._ambito(sesion["ambito"]) == "empresa":', "elif False:"))
        con_huella_nueva(d)
    caso("claude-barra.py que deja de ocultar la carpeta de la empresa", "probar_claude_barra_v3.py no pasó", no_oculta)

    def sin_cerrar(d):   # sin el filtro, muestra las carpetas
        edita_texto(d + "/claude-barra.py", lambda t: t.replace('        rotulo = "sesión"\n', "        return None\n"))
        con_huella_nueva(d)
    caso("claude-barra.py que sin el filtro muestra las carpetas", "probar_claude_barra_v3.py no pasó", sin_cerrar)
    caso("el ancho de /effort sube 4 pt en el preset (Claudes suma 1089)", "1089 pt de 1085", lambda d: edita_json(d + "/items-v3.json", lambda x: x[2]["items"][6].update(width=80)))
    caso("la ranura 1 puede devolver \"\"", "devuelve \"\"", lambda d: (en_items(d, "5", lambda t: t.replace("return t", 'if t is "x" then return ""\nreturn t')),
                                                                       edita_texto(d + "/guiones/principal-ranura-1.applescript", lambda t: t.replace("return t", 'if t is "x" then return ""\nreturn t'))))
    caso("el muñequito lanzaría Python cada 1 s (espera 2)", "menos de 3 s", lambda d: (en_items(d, "1", lambda t: t.replace("set espera to 20", "set espera to 2")),
                                                                                      edita_texto(d + "/guiones/principal-muequito.applescript", lambda t: t.replace("set espera to 20", "set espera to 2"))))
    caso("un 'do shell script' sin cuenta en la ranura 2", "debe ir detrás de una cuenta", lambda d: (en_items(d, "6", lambda t: 'do shell script "true"\n' + t),
                                                                                                   edita_texto(d + "/guiones/principal-ranura-2.applescript", lambda t: 'do shell script "true"\n' + t)))
    caso("un guion que no compila", "no compila", lambda d: (en_items(d, "5", lambda t: t + "\nthis is not applescript ((\n"),
                                                              edita_texto(d + "/guiones/principal-ranura-1.applescript", lambda t: t + "\nthis is not applescript ((\n")))
    caso("el perfil de Chrome de acciones.sh no es el del modelo", "perfil_chrome de acciones.sh", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace("perfil_chrome=''", "perfil_chrome='Profile 3'")))
    caso("acciones.sh sin la acción claude-opus", "no tiene la acción 'claude-opus'", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace("    claude-opus)       claude_teclear", "    claude-opuz)       claude_teclear")))
    caso("la ranura 2 con Chrome hace otra cosa en acciones.sh que en la tabla", "no coinciden", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace("2:chrome) _res=sitio-instagram", "2:chrome) _res=ir-chrome")))
    caso("un panel con la separación de 10 pt en lugar de 8 (--sep-panel 10)", "se pasa", lambda d: None, ("--sep-panel", "10"))

    def sin_holgura(d):
        edita_json(d + "/items-v3.json", lambda x: x[2]["items"][6].update(width=52))
        edita_json(d + "/modelo-v3.json", lambda m: [e.update(ancho=52) for b in m["barras"] for e in b["botones"] if e["clave"] == "claudes/effort"])
    caso("/effort en 52 pt (holgura 9.8)", "holgura 9.8", sin_holgura)

    def poco_contraste(d):
        edita_json(d + "/items-v3.json", lambda x: x[5].update(background="#CCCC00"))
    caso("fondo amarillo claro en la ranura 1 (contraste del texto blanco)", "contraste", poco_contraste)
    caso("una imagen que no es de 48 x 48", "el PNG debe ser RGBA de 48x48", lambda d: edita_json(d + "/items-v3.json", lambda x: x[7].update(image={"base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="})))
    caso("el universo-v3.json pierde un nombre", "universo", lambda d: edita_json(d + "/universo-v3.json", lambda x: x.pop(0)))
    caso("el prompt del botón Goal mide 8,193 bytes (pasa de 8 KB)", "pasa de 8 KB", lambda d: open(d + "/prompts/goal.md", "wb").write(b"a" * 8193))
    caso("el prompt del botón Goal no existe", "falta prompts/goal.md", lambda d: os.remove(d + "/prompts/goal.md"))
    caso("el prompt del botón Goal está vacío", "prompts/goal.md está vacío", lambda d: open(d + "/prompts/goal.md", "wb").write(b" \n"))
    caso("el prompt del botón Goal menciona la empresa", "prompts/goal.md, línea 1, menciona un término de la empresa", lambda d: open(d + "/prompts/goal.md", "w", encoding="utf-8").write("sesión de " + termino_de_la_empresa() + "\n"))
    caso("acciones.sh sin la acción claude-goal", "no tiene la acción 'claude-goal'", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace("    claude-goal)       leer_goal", "    claude-goaz)       leer_goal")))
    caso("claude-goal teclea el texto en lugar de pegarlo", "teclea el texto en lugar de pegarlo", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace('leer_goal && claude_pegar "$goal_texto"', 'leer_goal && claude_teclear "$goal_texto" no')))
    caso("pegar.applescript teclea el texto (keystroke texto)", "manda teclas que no son solo", lambda d: edita_texto(d + "/pegar.applescript", lambda t: t.replace('keystroke "v" using command down', "keystroke texto")))
    caso("pegar.applescript que no compila", "pegar.applescript no compila", lambda d: edita_texto(d + "/pegar.applescript", lambda t: t + "\nthis is not applescript ((\n"))
    caso("pegar.applescript que ya no se niega a tocar el portapapeles general", "ya no se niega a tocar el portapapeles general", lambda d: edita_texto(d + "/pegar.applescript", lambda t: t.replace('if simulado and nombre is "" then', 'if simulado and nombre is "-" then')))
    caso("pegar.applescript sin el tope de 5 s por llamada a otra app", "dentro de 'with timeout'", lambda d: edita_texto(d + "/pegar.applescript", lambda t: t.replace("with timeout of 5 seconds", "if true then").replace("end timeout", "end if")))
    caso("claude_pegar sin el candado de un solo pegado a la vez", "no toma el candado goal.candado", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace("tomar_candado_goal || return 1", ":")))
    caso("la lectura del guardián de memoria llama a la copia de la v3 de ram.py (cuesta de 11 a 20 ms más por llamada)", "llama a la copia de la v3 de ram.py", lambda d: (en_items(d, "3", lambda t: t.replace("/touchbar/scripts/ram.py", "/touchbar/mtmr/color/v3/ram.py")),
                                                                                                  edita_texto(d + "/guiones/principal-guardian.applescript", lambda t: t.replace("/touchbar/scripts/ram.py", "/touchbar/mtmr/color/v3/ram.py"))))
    caso("'liberar' llama al ram.py original de scripts/", "acciones.sh llama al ram.py original", lambda d: edita_texto(d + "/acciones.sh", lambda t: t.replace('correr $py "$aqui/ram.py" liberar', 'correr $py "/Users/x/touchbar/scripts/ram.py" liberar')))
    caso("otro guion (la ranura 1) llama a ram.py", "solo el guardián y 'liberar' lo llaman", lambda d: (en_items(d, "5", lambda t: t + "\n-- ram.py\n"), edita_texto(d + "/guiones/principal-ranura-1.applescript", lambda t: t + "\n-- ram.py\n")))
    caso("modelo-v3.json sin el bloque 'ram'", "modelo-v3.json no dice que el guardián usa scripts/ram.py", lambda d: edita_json(d + "/modelo-v3.json", lambda m: m.pop("ram")))
    caso("pegar.applescript sin revisar la sesión antes del Return", "no vuelve a revisar la sesión de Claude", lambda d: edita_texto(d + "/pegar.applescript", lambda t: t.replace('set motivo to my revisarSesion(comandoEstado, "")', 'set motivo to "ok"')))
    for nombre, esperado, d, extra in casos:
        rc, errores, _ = valida(d, medidor, extra, con_pruebas_barra="probar_claude_barra_v3.py" in esperado)
        encontrado = any(esperado in e for e in errores)
        ok = rc == 1 and encontrado
        fallos += 0 if ok else 1
        print("%-5s %s" % ("OK" if ok else "ERROR", nombre))
        print("      %s" % (re.sub(r"\s+", " ", next((e for e in errores if esperado in e), errores[0] if errores else "(el validador no dio ningún error)"))[:190]))
        if nucleo_filtro(" ".join(errores)):
            print("      (OJO: esta salida menciona un término de la empresa)")
    print()


def variantes(tmp, medidor):
    global fallos
    print("== 2. variantes: cada decisión del dueño cambiada se arma, se valida y se corre sin reescribir nada\n")
    lista = [("las recomendaciones del §9", []), ("ranuras cada 2 s (candado de 2.5 s)", ["--refresco", "2"]), ("sin P-1", ["--sin-p1"]),
             ("'va' en el panel Claudes (doble toque)", ["--va", "claudes"]),
             ("Chrome, ranura 2: Gmail", ["--chrome-ranura2", "Gmail", "--perfil-chrome", "Default"]), ("registrar.py claudes cada 10 min", ["--registrar-claudes"]),
             ("doble toque para /clear y Cierre", ["--doble-toque"]), ("un perfil de Chrome fijado (uno de ejemplo)", ["--perfil-chrome", "Default"]),
             ("nombres de las sesiones: la carpeta, como hoy", ["--nombres-sesiones", "carpeta"]),
             ("todo lo posible a la vez", ["--refresco", "2", "--sin-p1", "--va", "claudes", "--chrome-ranura2", "Gmail", "--perfil-chrome", "Default", "--registrar-claudes", "--doble-toque"])]
    print("%-48s %-8s %-30s %s" % ("variante", "armar", "validar_v3.py", "guiones en proceso"))
    for nombre, opciones in lista:
        d = os.path.join(tmp, "var-" + re.sub(r"\W+", "-", nombre)[:30])
        os.makedirs(d, exist_ok=True)
        for f in ("sesion-claude.py", "pegar.applescript"):
            shutil.copy(os.path.join(V3, f), d)
        os.makedirs(d + "/prompts", exist_ok=True)
        shutil.copy(os.path.join(V3, "prompts", "goal.md"), d + "/prompts")
        a = subprocess.run(PY + [os.path.join(AQUI, "armar_v3.py"), "--salida", d] + opciones, capture_output=True, text=True)
        sumas = len(re.findall(r"suma 1085 pt de 1085", a.stdout))
        rc, errores, avisos = valida(d, medidor, con_pruebas_barra=nombre.startswith("las recomendaciones"))   # la copia es la misma en todas: sus pruebas, una vez
        g = subprocess.run(PY + [os.path.join(AQUI, "probar_guiones_v3.py"), "--carpeta", d, "--sin-tiempos"], capture_output=True, text=True)
        resumen = re.search(r"(\d+) comprobaciones, (\d+) con error", g.stdout)
        ok = a.returncode == 0 and sumas == 6 and rc == 0 and g.returncode == 0
        fallos += 0 if ok else 1
        print("%-48s %-8s %-30s %s%s" % (nombre, "6 de 6" if sumas == 6 else "FALLÓ", "%d error(es), %d aviso(s)" % (len(errores), len(avisos)),
                                         "%s comprobaciones, %s con error" % resumen.groups() if resumen else "no corrió", "" if ok else "   <-- ERROR"))
        for e in errores[:3]:
            print("      " + e[:170])
        if a.returncode != 0:
            print("      " + a.stderr.strip()[:170])
    # /clear y Cierre también en el panel Claudes: con el botón 🎯 Goal los 4 lugares quedarían de 129 pt y no hay holgura; el generador lo rechaza con su motivo
    d = os.path.join(tmp, "var-rechazada")
    a = subprocess.run(PY + [os.path.join(AQUI, "armar_v3.py"), "--salida", d, "--clear-cierre-en-claudes"], capture_output=True, text=True)
    ok = a.returncode == 2 and "ya no caben" in a.stderr and not os.path.exists(d)
    fallos += 0 if ok else 1
    print("%-48s %-8s %s%s" % ("/clear y Cierre también en el panel Claudes", "rechazada" if ok else "FALLÓ", re.sub(r"\s+", " ", a.stderr.strip())[:150], "" if ok else "   <-- ERROR"))
    print()


def main():
    with tempfile.TemporaryDirectory(prefix="probar-validador-v3-") as tmp:
        medidor = compilar_medidor(tmp)
        mutaciones(tmp, medidor)
        variantes(tmp, medidor)
    print("RESULTADO: %s" % ("todo salió como se esperaba" if not fallos else "%d prueba(s) con error" % fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
