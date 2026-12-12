#!/usr/bin/python3
"""Prueba la copia de la v3 de claude-barra.py (el panel Claudes no muestra la carpeta de una sesión de la empresa) con estados FALSOS.

Uso: /usr/bin/python3 -B -I probar_claude_barra_v3.py [--carpeta <v3>]
Todo ocurre en una carpeta temporal: CLAUDE_ESTADO_DIR siempre apunta a estados falsos de ahí (nunca a /tmp/claude-estado-<uid>) y no se escribe nada más.
Los nombres de carpeta 'de la empresa' se arman al correr con los términos del filtro de uso/uso_nucleo.py (importado: su lista no se copia aquí), así que
ningún archivo de esta carpeta los trae escritos; y esta salida nunca imprime algo que mencione un término de la empresa.
Comprueba:
  1. sin sesiones de la empresa, la copia y el original dan lo mismo (todos los lugares, resumen y --json): 'las demás carpetas se ven igual';
  2. con sesiones de la empresa (por carpeta con cada uno de los términos del filtro, en cualquier mayúscula, con el término más allá de las 12 letras
     que se muestran, por ámbito 'empresa', con una tty rara), esos lugares salen como '<ícono> trabajo·<terminal>' y los demás como siempre;
  3. que el original sí mostraba esos términos (la prueba mide algo), y que ninguna salida de la copia (slot, resumen, --json, avisos) menciona uno;
  4. sin el filtro (uso_nucleo.py no se puede cargar) ninguna carpeta se muestra: todas salen como '<ícono> sesión·<terminal>';
  5. cuánto cuesta el cambio por llamada.
"""
import atexit
import importlib.util
import json
import os
import resource
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(AQUI)
TB = os.path.dirname(os.path.dirname(os.path.dirname(V3)))
ORIGINAL = os.path.join(TB, "scripts", "claude-barra.py")
USO = os.path.join(TB, "uso")
PY = ["/usr/bin/python3", "-I", "-S", "-X", "pycache_prefix=" + os.path.expanduser("~/Library/Caches/com.apple.python")]
ICONOS = {"trabajando": "✻", "te-necesita": "✋", "error": "⚠️", "listo": "💤"}
resultados = []
# Términos de empresa FICTICIOS para estas pruebas: la lista real vive en config-local.json, fuera del repo, y las pruebas nunca
# la leen (TB_USO_CONFIG apunta a este archivo temporal, también en los procesos que lanzan). El segundo lleva un espacio.
TERMINOS_PRUEBA = ["contoso", "acme corp", "acmecorp", "globex", "initech", "chrome-trabajo"]
_CONFIG_PRUEBA = tempfile.NamedTemporaryFile("w", suffix=".json", prefix="config-prueba-", delete=False, encoding="utf-8")
json.dump({"empresa": TERMINOS_PRUEBA}, _CONFIG_PRUEBA)
_CONFIG_PRUEBA.close()
os.environ["TB_USO_CONFIG"] = _CONFIG_PRUEBA.name
atexit.register(os.unlink, _CONFIG_PRUEBA.name)

spec = importlib.util.spec_from_file_location("uso_nucleo", os.path.join(USO, "uso_nucleo.py"))
nucleo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nucleo)


def seguro(texto):
    return "<salida que menciona un término de la empresa: no se imprime>" if nucleo.menciona_empresa(texto) else texto


def chequea(nombre, condicion, detalle=""):
    resultados.append((condicion, nombre, seguro(detalle)))


def estados(carpeta, sesiones):
    """Escribe estados falsos: [(tty, estado, ambito, carpeta de la sesión)]. El pid es el de este programa (vivo mientras corre)."""
    assert not carpeta.startswith("/tmp/claude-estado"), "las pruebas nunca escriben en los estados reales"
    os.makedirs(carpeta, exist_ok=True)
    for i, (tty, estado, ambito, nombre) in enumerate(sesiones, 1):
        datos = {"estado": estado, "pid": os.getpid(), "tty": tty, "ambito": ambito, "carpeta": nombre, "desde": 1000 + i}
        with open(os.path.join(carpeta, "%08x-0000-4000-8000-%012x.json" % (i, i)), "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
    return carpeta


def corre(script, argumentos, carpeta_estados, con_filtro=True, uso=None, extra=None):
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_ESTADO_DIR": carpeta_estados, "TB_USO_CONFIG": os.environ["TB_USO_CONFIG"]}
    env.update(extra or {})
    if uso:
        env["CLAUDE_BARRA_USO"] = uso   # solo la prueba sin filtro lo usa (una carpeta sin uso_nucleo.py); las demás corren con la ruta que trae la copia
    r = subprocess.run(PY + [script] + argumentos, capture_output=True, env=env)
    return r.stdout.decode("utf-8"), r.stderr.decode("utf-8"), r.returncode


def sin_icono(salida_json):
    d = json.loads(salida_json)
    d.pop("BTTIconData", None)   # el ícono de 'trabajando' alterna con el segundo en que se corre
    return d


def main(argv):
    carpeta_v3 = argv[1] if argv[:1] == ["--carpeta"] else V3
    copia = os.path.join(carpeta_v3, "claude-barra.py")
    terminos = list(nucleo.EMPRESA)
    with tempfile.TemporaryDirectory(prefix="claude-barra-v3-") as tmp:
        # ------------------------------------------------ 1. sin la empresa: igual que el original
        limpias = [("ttys003", "listo", "personal", "notas-sueltas"), ("ttys004", "trabajando", "personal", "proyecto-uno"),
                   ("ttys005", "te-necesita", "personal-separado", "tienda"), ("ttys006", "error", "personal", "tienda"),
                   ("ttys002", "listo", "", "ñandú-ñoño-nombre-largo"), ("ttys008", "trabajando", "sin-ambito", "orquesta"), ("ttys009", "listo", "personal", "innova")]
        d = estados(os.path.join(tmp, "limpias"), limpias)
        iguales, total = 0, 0
        for n in range(1, len(limpias) + 2):
            a, b = corre(ORIGINAL, ["slot", str(n)], d, False), corre(copia, ["slot", str(n)], d)
            total += 1
            iguales += (a[0], a[2]) == (b[0], b[2])
            if n <= len(limpias) and (a[0], a[2]) != (b[0], b[2]):
                chequea("sin la empresa, el lugar %d sale igual que en el original" % n, False, "original %r, copia %r" % (a[0], b[0]))
        chequea("sin sesiones de la empresa, los %d lugares (%d con sesión y uno vacío) salen idénticos al original; 'orquesta' e 'innova', parecidas a términos del filtro pero distintas, no se ocultan"
                % (total, len(limpias)), iguales == total, "%d de %d iguales" % (iguales, total))
        a, b = corre(ORIGINAL, ["resumen"], d, False), corre(copia, ["resumen"], d)
        chequea("sin la empresa, 'resumen' sale idéntico al original", (a[0], a[2]) == (b[0], b[2]), "original %r, copia %r" % (a[0], b[0]))
        todos_json = all(sin_icono(corre(ORIGINAL, ["slot", str(n), "--json"], d, False)[0]) == sin_icono(corre(copia, ["slot", str(n), "--json"], d)[0]) for n in range(1, len(limpias) + 1))
        chequea("sin la empresa, 'slot N --json' sale idéntico al original (sin los bytes del ícono, que cambian con el segundo)", todos_json)
        mostrados = [corre(copia, ["slot", str(n)], d)[0].strip() for n in range(1, len(limpias) + 1)]

        # ------------------------------------------------ 2. con la empresa
        mezcla = [("ttys003", "trabajando", "empresa", "%s-contexto" % terminos[0]),                 # carpeta con el término y ámbito de la empresa
                  ("ttys004", "listo", "personal", "notas-sueltas"),                                # carpeta normal
                  ("ttys005", "te-necesita", "empresa", "carpeta-neutra"),                           # solo el ámbito
                  ("ttys006", "error", "personal-separado", "x-%s" % terminos[2]),                  # solo la carpeta, en modo separado
                  ("ttys007", "listo", "personal", "repetida"), ("ttys008", "listo", "personal", "repetida"),
                  ("ttys009", "listo", "personal", "proyecto-largo-de-nombre-%s" % terminos[4]),    # el término queda más allá de las 12 letras
                  ("ttys010", "trabajando", "personal", "mi %s docs" % terminos[1]),                # el segundo término del filtro, que lleva un espacio
                  ("ttys011", "listo", "personal", terminos[3].upper()),                            # mayúsculas
                  ("ttys012", "listo", "personal", "%s-notas" % terminos[5]),
                  ("ttys013", "listo", "EMPRESA", "carpeta-neutra"),                                # ámbito en mayúsculas
                  ("ttys014", "listo", "personal-%s" % terminos[0], "carpeta-neutra"),              # el término en el ámbito
                  ("pts9", "listo", "empresa", "otra-carpeta")]                                     # una tty que no es ttysN
        esperado_oculto = {"ttys003", "ttys005", "ttys006", "ttys009", "ttys010", "ttys011", "ttys012", "ttys013", "ttys014", "pts9"}
        d = estados(os.path.join(tmp, "mezcla"), mezcla)
        orden = sorted(mezcla, key=lambda s: (int(s[0][4:]) if s[0].startswith("ttys") else sys.maxsize, s[0]))
        salidas, hay_termino, originales_con_termino, cambiados = [], False, 0, 0
        for n, (tty, estado, ambito, nombre) in enumerate(orden, 1):
            salida, error, rc = corre(copia, ["slot", str(n)], d)
            original = corre(ORIGINAL, ["slot", str(n)], d, False)[0]
            numero = tty[4:] if tty.startswith("ttys") else "?"
            if tty in esperado_oculto:
                esperado = "%s trabajo·%s" % (ICONOS[estado], str(int(numero)) if numero != "?" else "?")
            else:
                esperado = original.strip()
            originales_con_termino += nucleo.menciona_empresa(original)
            cambiados += tty in esperado_oculto and original.strip() != esperado
            hay_termino |= nucleo.menciona_empresa(salida) or nucleo.menciona_empresa(error)
            salidas.append((n, tty, salida.strip(), esperado, rc))
        malos = [(n, tty) for n, tty, s, e, rc in salidas if s != e or rc != 0]
        chequea("con la empresa mezclada, cada lugar sale como debe: '<ícono> trabajo·<terminal>' si la carpeta o el ámbito son de la empresa, y como siempre si no (%d lugares)" % len(salidas),
                not malos, "lugares con otra salida: %s" % malos)
        for n, tty, s, e, rc in salidas:
            print("  lugar %2d (%-7s) %s" % (n, tty, seguro(s)))
        ocultos = sum(1 for _, tty, s, e, rc in salidas if "trabajo·" in s)
        chequea("%d de %d lugares salieron como 'trabajo·<terminal>' (los %d de la empresa) y ninguno repite el número de otro" % (ocultos, len(salidas), len(esperado_oculto)),
                ocultos == len(esperado_oculto) and len({s for _, _, s, _, _ in salidas if "trabajo·" in s}) == ocultos)
        chequea("las dos sesiones con la misma carpeta normal siguen mostrando el número de su terminal ('repetida·7' y 'repetida·8')",
                {s.split(" ", 1)[1] for _, tty, s, _, _ in salidas if tty in ("ttys007", "ttys008")} == {"repetida·7", "repetida·8"})
        chequea("cada uno de los %d términos del filtro está en la carpeta de alguna sesión de la prueba, y esas sesiones salen ocultas" % len(terminos),
                all(any(termino in s[3].lower() for s in mezcla) for termino in terminos) and not malos)
        chequea("el original mostraba la carpeta de esos %d lugares: en %d con un término de la empresa completo y en los demás recortada a 12 letras o neutra (la prueba mide algo)"
                % (len(esperado_oculto), originales_con_termino), cambiados == len(esperado_oculto) and originales_con_termino >= 1, "cambiados %d, con término %d" % (cambiados, originales_con_termino))
        # ------------------------------------------------ 3. nada de la empresa en ninguna salida de la copia
        extras = [corre(copia, ["resumen"], d), corre(copia, ["resumen", "--json"], d)] + [corre(copia, ["slot", str(n), "--json"], d) for n in range(1, len(mezcla) + 2)]
        for salida, error, rc in extras:
            hay_termino |= nucleo.menciona_empresa(salida) or nucleo.menciona_empresa(error)
        chequea("ninguna salida de la copia (slot, resumen, --json, avisos de error) menciona un término de la empresa (%d corridas)" % (len(salidas) + len(extras)), not hay_termino)
        chequea("'resumen' de la copia sale idéntico al del original (solo cuenta estados)", corre(ORIGINAL, ["resumen"], d, False)[0] == corre(copia, ["resumen"], d)[0])
        # ------------------------------------------------ 4. sin el filtro: no se muestra ninguna carpeta
        vacia = os.path.join(tmp, "sin-uso")
        os.makedirs(vacia)
        cerradas = []
        for n in range(1, len(mezcla) + 1):
            salida, error, rc = corre(copia, ["slot", str(n)], d, True, vacia)
            cerradas.append((salida.strip(), error.strip(), rc))
        nombres = [s[3] for s in mezcla]
        sin_nombres = all(not any(parte in s for parte in nombres if len(parte) > 3) and "sesión·" in s and rc == 0 for s, e, rc in cerradas)
        chequea("sin uso_nucleo.py (no carga) ninguna carpeta se muestra: los %d lugares salen '<ícono> sesión·<terminal>', con código 0" % len(cerradas), sin_nombres, str(cerradas[:2]))
        chequea("sin el filtro, el aviso va a stderr, no dice el motivo con texto de la sesión y no menciona la empresa",
                all(e.startswith("claude-barra: no pude cargar el filtro de la empresa") and not nucleo.menciona_empresa(e) for _, e, _ in cerradas))
        # ------------------------------------------------ 5. bordes
        chequea("un lugar sin sesión no escribe nada (con y sin filtro)", corre(copia, ["slot", "40"], d)[0] == "" and corre(copia, ["slot", "40"], d, True, vacia)[0] == "")
        sinada = os.path.join(tmp, "ninguna")
        os.makedirs(sinada)
        chequea("sin sesiones, ni 'slot 1' ni 'resumen' escriben nada", corre(copia, ["slot", "1"], sinada)[0] == "" and corre(copia, ["resumen"], sinada)[0] == "")
        ir_original = corre(ORIGINAL, ["ir", "2"], d, False, extra={"IR_SIMULAR": "1"})
        ir_copia = corre(copia, ["ir", "2"], d, True, extra={"IR_SIMULAR": "1"})
        chequea("'ir N' sigue igual que en el original (con IR_SIMULAR solo dice a qué pestaña iría: no manda nada a Terminal)", ir_original == ir_copia and ir_copia[0].startswith("simulado:"), ir_copia[0])
        # ------------------------------------------------ costo
        gasto = {ORIGINAL: 0.0, copia: 0.0}
        n, rondas = 20, 5
        for _ in range(rondas):   # en rondas alternadas, para que la carga de la Mac no favorezca a uno
            for script in (ORIGINAL, copia):
                r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
                for _ in range(n):
                    corre(script, ["slot", "1"], d, script == copia)
                r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
                gasto[script] += (r1.ru_utime + r1.ru_stime) - (r0.ru_utime + r0.ru_stime)
        original_ms, copia_ms = gasto[ORIGINAL] / (n * rondas) * 1000, gasto[copia] / (n * rondas) * 1000
        print("\ncosto de una llamada 'slot 1' (%d llamadas de cada una, en rondas alternadas, CPU de usuario + sistema): original %.1f ms, copia %.1f ms (+%.1f ms, +%.0f %%); "
              "con 4 lugares cada 3 s, +%.1f ms/s mientras el panel está abierto" % (n * rondas, original_ms, copia_ms, copia_ms - original_ms, 100 * (copia_ms / original_ms - 1), 4 * (copia_ms - original_ms) / 3))
    malos = 0
    print()
    for ok, nombre, detalle in resultados:
        print("%-5s %s" % ("OK" if ok else "ERROR", nombre))
        if not ok:
            print("        %s" % detalle)
            malos += 1
    print("\n%d comprobaciones, %d con error" % (len(resultados), malos))
    return 1 if malos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
