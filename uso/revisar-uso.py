#!/usr/bin/python3
"""Reporte semanal de uso de la Touch Bar, en Markdown: qué botones se tocan más y cuáles nunca, en qué apps se pasa más
tiempo, qué botones fallan y por qué, cómo van las sesiones de Claude y propuestas numeradas, cada una con su dato.

  revisar-uso.py                          los últimos 7 días, a la salida estándar
  revisar-uso.py --dias 14                otra ventana (1 a 90 días)
  revisar-uso.py --salida reporte.md      a un archivo (modo 600)
  revisar-uso.py --guardar                además deja la foto semanal de cada semana terminada que todavía no la tenga
  revisar-uso.py --preset items.json      la lista de botones de otro preset (por omisión, el de la barra a color)
  revisar-uso.py --datos carpeta          otra carpeta de datos (por omisión, ~/touchbar/datos)

Solo lee la base (salvo --guardar, que agrega filas a foto_semanal). Solo conteos y nombres cortos: nunca contenido.
Se corre así:
  /usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python revisar-uso.py
"""
import argparse
import datetime
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))   # al final: nada de esta carpeta puede tapar a la biblioteca estándar
import uso_nucleo as N

DIAS_SIN_USO = 14        # un botón sin toques en tantos días se propone quitar (solo si la base tiene esa historia)
MIN_TOQUES_FALLO = 3     # menos toques que esto no bastan para decir que un botón falla
PCT_FALLO = 25           # fallos de un botón, en porciento de sus toques, para proponer arreglarlo
MIN_HORAS_APP = 2.0      # horas al frente en la ventana para proponer una barra propia
PCT_TIEMPO_APP = 15      # o este porciento del tiempo rastreado
MIN_HORAS_RASTREADAS = 2.0   # con menos tiempo rastreado que esto no se proponen barras por app
MIN_TOQUES_CONCENTRACION = 30

PERMISO_TEXTO = {   # lo mismo que dice acciones.sh en sus avisos
    "automatizacion": ("Automatización", "Configuración del Sistema → Privacidad y seguridad → Automatización"),
    "accesibilidad": ("Accesibilidad", "Configuración del Sistema → Privacidad y seguridad → Accesibilidad"),
    "archivos": ("Archivos y carpetas", "Configuración del Sistema → Privacidad y seguridad → Archivos y carpetas"),
    "grabacion-pantalla": ("Grabación de pantalla", "Configuración del Sistema → Privacidad y seguridad → Grabación de pantalla"),
    "notificaciones": ("Notificaciones", "Configuración del Sistema → Notificaciones"),
}


# ---------------------------------------------------------------------------------------------------- formato
def n_(x):
    return "{:,}".format(int(round(x)))


def dec(x, d=1):
    return ("%." + str(d) + "f") % x


def duracion(seg):
    return "%s h" % dec(seg / 3600.0) if seg >= 3600 else "%d min" % int(round(seg / 60.0))


def plural(n, uno, varios):
    return "%s %s" % (n_(n), uno if n == 1 else varios)


def pct(a, b):
    return "%d %%" % int(round(100.0 * a / b)) if b else "0 %"


def lista(nombres, tope=12):
    nombres = sorted(nombres)
    texto = ", ".join(nombres[:tope])
    return texto + (" y %d más" % (len(nombres) - tope) if len(nombres) > tope else "")


def tabla(encabezado, filas):
    return ["| " + " | ".join(encabezado) + " |", "|" + "---|" * len(encabezado)] + ["| " + " | ".join(str(c) for c in f) + " |" for f in filas]


# ---------------------------------------------------------------------------------------------------- lectura
def botones_del_preset(ruta):
    """Los nombres de acción que llama un preset de MTMR (el argumento que sigue a acciones.sh). None si no se puede leer."""
    import json
    try:
        with open(ruta, "rb") as f:
            datos = json.loads(f.read())
    except (OSError, ValueError):
        return None
    acciones = set()

    def recorrer(x):
        if isinstance(x, list):
            for i, v in enumerate(x[:-1]):
                if isinstance(v, str) and v.endswith("/acciones.sh") and isinstance(x[i + 1], str):
                    acciones.add(x[i + 1])
            for v in x:
                recorrer(v)
        elif isinstance(x, dict):
            for v in x.values():
                recorrer(v)

    recorrer(datos)
    acciones.discard("estado")   # las lecturas de las luces no son botones
    return acciones or None


def ultima_foto(con, fuente):
    f = con.execute("SELECT MAX(fecha) FROM foto_semanal WHERE fuente = ?", (fuente,)).fetchone()[0]
    return f


def top_foto(con, fuente, fecha, tipo, grupo, n):
    return con.execute("SELECT clave, valor, detalle FROM foto_semanal WHERE fuente = ? AND fecha = ? AND tipo = ? AND grupo = ? "
                       "ORDER BY valor DESC, clave LIMIT ?", (fuente, fecha, tipo, grupo, n)).fetchall()


def errores_recientes(datos, desde_texto):
    try:
        with open(os.path.join(datos, "errores.log"), encoding="utf-8", errors="replace") as f:
            return sum(1 for l in f if l[:10] >= desde_texto)
    except OSError:
        return 0


# ---------------------------------------------------------------------------------------------------- propuestas
def proponer(c):
    """Lista de (título, dato, qué hacer). Cada propuesta lleva el número que la justifica; sin dato no hay propuesta."""
    P = []
    if c["toques_total"] == 0:
        P.append(("Encender el contador de toques", "la base tiene 0 toques registrados",
                  "en la v3, `acciones.sh` llama `registrar.py toque` en cada botón; sin eso no se sabe cuáles sobran"))
    if c["apps_total"] == 0:
        P.append(("Encender el registro de apps al frente", "la base tiene 0 cambios de app registrados",
                  "en la v3, el guion del muñequito llama `registrar.py app` al cambiar de app (y cada ~60 s para medir bien el tiempo)"))
    if c["claudes_total"] == 0:
        P.append(("Programar la lectura de Claudes cada 10 min", "la base tiene 0 lecturas de sesiones",
                  "algo que llame `registrar.py claudes` cada 10 min (por definir en la v3, con tu OK)"))
    for permiso, (botones, n) in sorted(c["fallos_por_permiso"].items(), key=lambda kv: -kv[1][1]):
        if permiso in PERMISO_TEXTO and n >= 2:
            nombre, donde = PERMISO_TEXTO[permiso]
            P.append(("Dar a MTMR el permiso de %s" % nombre, "explica %s en %s (%s)" % (plural(n, "fallo", "fallos"), plural(len(botones), "botón", "botones"), lista(botones, 6)),
                      "actívalo en %s" % donde))
    for boton, (n, f) in sorted(c["botones"].items(), key=lambda kv: -kv[1][1]):
        sin_permiso = c["fallos_sin_permiso"].get(boton, 0)
        if n >= MIN_TOQUES_FALLO and sin_permiso * 100 >= PCT_FALLO * n:
            P.append(("Arreglar '%s'" % boton, "falló %d de %d veces (%s) sin un permiso que lo explique" % (sin_permiso, n, pct(sin_permiso, n)),
                      "reproducir el fallo con `TB_SIMULAR=1` y revisar su aviso en acciones.sh"))
    if c["universo"] is not None:
        if c["historia_dias"] >= DIAS_SIN_USO:
            sin_uso = sorted(c["universo"] - c["tocados_14"])
            if sin_uso:
                P.append(("Quitar o mover a otra barra %d botones sin uso" % len(sin_uso),
                          "0 toques en %d días, de %d botones en el preset: %s" % (DIAS_SIN_USO, len(c["universo"]), lista(sin_uso)),
                          "proponerlo en la revisión de la v3; los botones de emergencia (como `forzar`) se quedan aunque no se usen"))
    horas_rastreadas = c["total_seg"] / 3600.0
    if horas_rastreadas >= MIN_HORAS_RASTREADAS:
        for nombre, (seg, veces) in sorted(c["apps"].items(), key=lambda kv: -kv[1][0]):
            if nombre in ("empresa", "desconocida", "otra"):
                continue
            if seg / 3600.0 >= MIN_HORAS_APP or seg * 100 >= PCT_TIEMPO_APP * c["total_seg"]:
                P.append(("Barra propia para '%s'" % nombre, "%s al frente (%s del tiempo rastreado), %s al frente" % (
                    duracion(seg), pct(seg, c["total_seg"]), plural(veces, "vez", "veces")), "diseñarla en la v3 si todavía no la tiene"))
    if c["toques_ventana"] >= MIN_TOQUES_CONCENTRACION:
        orden = sorted(c["botones"].items(), key=lambda kv: -kv[1][0])[:3]
        suma = sum(n for _, (n, _f) in orden)
        if suma * 2 >= c["toques_ventana"]:
            P.append(("Dejar siempre a la vista los 3 botones más tocados", "%s hacen el %s de los %s toques" % (
                ", ".join(b for b, _ in orden), pct(suma, c["toques_ventana"]), n_(c["toques_ventana"])), "mantenerlos en la barra principal"))
    if c["apps_total"] == 0 and c["foto_apps"]:
        total = c["foto_apps_total"]
        top = c["foto_apps"][:3]
        P.append(("Barra propia para las apps con más usos de la foto inicial",
                  "%s suman %s de %s usos acumulados (%s)" % (", ".join(a for a, _ in top), n_(sum(v for _, v in top)), n_(total),
                                                             pct(sum(v for _, v in top), total)),
                  "empezar la v3 por esas apps; después se corrige con el tiempo real al frente"))
    return P


# ---------------------------------------------------------------------------------------------------- reporte
def generar(con, dias, ahora, universo, datos):
    hoy = datetime.date.fromtimestamp(ahora)
    ini_d = hoy - datetime.timedelta(days=dias - 1)
    ini, fin = N.epoch_dia(ini_d), ahora + 1
    L = ["# Revisión de la Touch Bar — %s a %s" % (ini_d, hoy), "",
         "Últimos %d días, desde `datos/uso.sqlite`. Solo conteos y nombres cortos; nada de contenido. Generado el %s." % (
             dias, time.strftime("%Y-%m-%d a las %H:%M", time.localtime(ahora))), ""]

    # --- lo que hay en la base
    q = lambda sql, *a: con.execute(sql, a).fetchone()[0]
    toques_total, apps_total, claudes_total = q("SELECT COUNT(*) FROM toques"), q("SELECT COUNT(*) FROM app_al_frente"), q("SELECT COUNT(*) FROM claudes")
    primero = con.execute("SELECT MIN(t) FROM (SELECT MIN(t) AS t FROM toques UNION ALL SELECT MIN(t) FROM app_al_frente UNION ALL SELECT MIN(t) FROM claudes)").fetchone()[0]
    historia_dias = int((ahora - primero) // 86400) if primero is not None else 0
    toques_ventana = q("SELECT COUNT(*) FROM toques WHERE t >= ? AND t < ?", ini, fin)
    dias_datos = N.dias_con_datos(con, ini, fin)
    errores = errores_recientes(datos, str(ini_d))
    L += ["## 1. Qué tan firme es esta revisión", ""]
    L += tabla(["Dato", "Valor"], [
        ("Toques en la ventana", n_(toques_ventana)),
        ("Cambios de app en la ventana", n_(q("SELECT COUNT(*) FROM app_al_frente WHERE t >= ? AND t < ?", ini, fin))),
        ("Lecturas de Claudes en la ventana", n_(q("SELECT COUNT(DISTINCT t) FROM claudes WHERE t >= ? AND t < ?", ini, fin))),
        ("Días con datos", "%d de %d" % (dias_datos, dias)),
        ("Historia en la base", ("desde %s (%d días)" % (time.strftime("%Y-%m-%d", time.localtime(primero)), historia_dias)) if primero is not None else "sin datos crudos todavía"),
        ("Errores del registro en la ventana (errores.log)", n_(errores)),
    ])
    L.append("")
    if errores:
        L += ["Hay %d errores del registro en la ventana: abre `datos/errores.log` (solo trae hora y tipo de error)." % errores, ""]
    if toques_total + apps_total + claudes_total == 0:
        L += ["La base todavía no tiene toques, cambios de app ni lecturas de Claudes: el contador entra en la v3. Mientras tanto la revisión usa la foto inicial (sección 7).", ""]

    # --- botones
    botones = {b: (n, f or 0) for b, n, f in con.execute("SELECT boton, COUNT(*), SUM(1 - ok) FROM toques WHERE t >= ? AND t < ? GROUP BY boton", (ini, fin))}
    tocados_14 = {b for (b,) in con.execute("SELECT DISTINCT boton FROM toques WHERE t >= ?", (ahora - DIAS_SIN_USO * 86400,))}
    L += ["## 2. Botones", ""]
    if botones:
        L += ["### Los más tocados", ""]
        orden = sorted(botones.items(), key=lambda kv: (-kv[1][0], kv[0]))
        L += tabla(["Botón", "Toques", "Fallos"], [(b, "%s (%s)" % (n_(n), pct(n, toques_ventana)), n_(f)) for b, (n, f) in orden[:10]])
        L.append("")
    else:
        L += ["Sin toques en la ventana.", ""]
    L += ["### Los que nunca se tocan", ""]
    if universo is None:
        L += ["No pude leer la lista de botones del preset (`--preset`), así que no sé cuáles nunca se tocaron.", ""]
    elif toques_total == 0:
        L += ["Todavía no hay toques registrados, así que aún no se sabe cuáles nunca se tocan (el preset trae %d botones)." % len(universo), ""]
    else:
        sin_ventana = sorted(universo - set(botones))
        L += ["En la ventana, %d de %d botones del preset no tuvieron un solo toque%s" % (
            len(sin_ventana), len(universo), (": " + lista(sin_ventana, 20) + ".") if sin_ventana else "."), ""]
        if historia_dias < DIAS_SIN_USO:
            L += ["La base tiene %d días de historia y se piden %d para proponer quitar un botón: por ahora no se propone quitar ninguno." % (
                historia_dias, DIAS_SIN_USO), ""]

    # --- apps
    L += ["## 3. Apps con más tiempo al frente", ""]
    apps = N.tiempo_por_app(con, ini, fin, ahora)
    total_seg = sum(s for s, _ in apps.values())
    if apps:
        L += ["Tiempo estimado: una racha dura hasta que otra app pasa al frente; sin avisos de 'sigo aquí' se cuentan a lo más %d min." % (
            N.TOPE_SIN_PULSO_S // 60), ""]
        orden = sorted(apps.items(), key=lambda kv: (-kv[1][0], kv[0]))
        L += tabla(["App", "Tiempo", "Veces al frente"], [(a, "%s (%s)" % (duracion(s), pct(s, total_seg)), n_(v)) for a, (s, v) in orden[:10]])
        L += ["", "Tiempo total rastreado: %s." % duracion(total_seg), ""]
    else:
        L += ["Sin cambios de app registrados en la ventana.", ""]

    # --- fallos
    L += ["## 4. Botones que fallan y por qué", ""]
    fallos_por_permiso, fallos_sin_permiso, filas_fallo = {}, {}, []
    por_boton = {}
    for b, perm, n in con.execute("SELECT boton, permiso, COUNT(*) FROM toques WHERE t >= ? AND t < ? AND ok = 0 GROUP BY boton, permiso", (ini, fin)):
        por_boton.setdefault(b, []).append((perm, n))
        if perm in PERMISO_TEXTO:
            bs, tot = fallos_por_permiso.get(perm, (set(), 0))
            fallos_por_permiso[perm] = (bs | {b}, tot + n)
        else:
            fallos_sin_permiso[b] = fallos_sin_permiso.get(b, 0) + n
    for b, motivos in por_boton.items():
        total_f = sum(n for _, n in motivos)
        motivo = "; ".join("%s (%d)" % (("falta el permiso de " + PERMISO_TEXTO[p][0]) if p in PERMISO_TEXTO else "sin permiso identificado", n)
                           for p, n in sorted(motivos, key=lambda x: -x[1]))
        filas_fallo.append((b, "%d de %d" % (total_f, botones[b][0]), motivo))
    if filas_fallo:
        L += tabla(["Botón", "Fallos de toques", "Por qué"], sorted(filas_fallo, key=lambda f: -int(f[1].split()[0]))) + [""]
    else:
        L += ["Ningún toque falló en la ventana." if toques_ventana else "Sin toques en la ventana: no hay fallos que explicar.", ""]

    # --- claudes
    L += ["## 5. Sesiones de Claude", ""]
    cl = N.resumen_claudes(con, ini, fin)
    if cl:
        L += ["- Lecturas: %s. Sesiones a la vez: promedio %s, máximo %d." % (n_(cl["muestras"]), dec(cl["promedio"]), cl["maximo"]),
              "- Promedio por estado: " + (", ".join("%s %s" % (e, dec(x)) for e, x in sorted(cl["por_estado"].items(), key=lambda kv: -kv[1])) or "sin sesiones") + ".",
              "- Promedio por ámbito: " + (", ".join("%s %s" % (a, dec(x)) for a, x in sorted(cl["por_ambito"].items(), key=lambda kv: -kv[1])) or "sin sesiones") + ".",
              "- En el %s de las lecturas había al menos una sesión que te necesitaba." % pct(cl["con_te_necesita"], 1), ""]
    else:
        L += ["Sin lecturas de Claudes en la ventana.", ""]

    # --- tendencia (resúmenes semanales que se quedan)
    L += ["## 6. Semanas anteriores (resúmenes guardados)", ""]
    semanas = {}
    for fecha, clave, valor in con.execute("SELECT fecha, clave, valor FROM foto_semanal WHERE fuente = 'semanal' AND tipo = 'resumen' "
                                           "AND clave IN ('toques', 'toques_fallo', 'horas_apps_rastreadas') ORDER BY fecha DESC"):
        semanas.setdefault(fecha, {})[clave] = valor
    if semanas:
        L += tabla(["Semana que termina el", "Toques (fallos)", "Horas de apps rastreadas"], [
            (f, "%s (%s)" % (n_(v.get("toques", 0)), n_(v.get("toques_fallo", 0))), dec(v.get("horas_apps_rastreadas", 0))) for f, v in list(semanas.items())[:8]]) + [""]
    else:
        L += ["Todavía no hay semanas resumidas: se guardan con `--guardar` (o solas, antes de borrar lo crudo de más de 90 días).", ""]

    # --- foto inicial y otras fotos cargadas
    L += ["## 7. Fotos cargadas (A, B, C...)", ""]
    fuentes = [f for (f,) in con.execute("SELECT DISTINCT fuente FROM foto_semanal WHERE fuente != 'semanal' ORDER BY fuente")]
    foto_apps, foto_apps_total = [], 0
    if not fuentes:
        L += ["No hay fotos cargadas (`registrar.py foto <archivo.json>`).", ""]
    for fuente in fuentes:
        fecha = ultima_foto(con, fuente)
        grupos = con.execute("SELECT tipo, grupo, COUNT(*) FROM foto_semanal WHERE fuente = ? AND fecha = ? GROUP BY tipo, grupo ORDER BY tipo, grupo",
                             (fuente, fecha)).fetchall()
        L += ["### Foto %s del %s (%s filas)" % (fuente, fecha, n_(sum(g[2] for g in grupos))), ""]
        por_tipo = {}
        for tipo, grupo, _n in grupos:
            por_tipo.setdefault(tipo, []).append(grupo)
        renglones = []
        for tipo, gs in por_tipo.items():
            if tipo == "resumen":
                continue
            mostrar = ["combinado"] if "combinado" in gs else (gs if len(gs) <= 6 else [])   # un 'combinado' resume a todos los grupos
            if not mostrar:
                renglones.append("- **%s**: %d grupos (no se listan aquí; están en la base)" % (tipo, len(gs)))
            for g in mostrar:
                top = top_foto(con, fuente, fecha, tipo, g, 8)
                renglones.append("- **%s%s**: %s" % (tipo, (" / " + g) if g else "", ", ".join("%s: %s" % (c, n_(v)) for c, v, _ in top)))
        L += renglones[:16] + (["- y %d series más" % (len(renglones) - 16)] if len(renglones) > 16 else []) + [""]
        res = con.execute("SELECT clave, valor FROM foto_semanal WHERE fuente = ? AND fecha = ? AND tipo = 'resumen' ORDER BY clave", (fuente, fecha)).fetchall()
        if res:
            L += ["Cifras sueltas: " + ", ".join("%s: %s" % (c, n_(v)) for c, v in res[:14]) + ".", ""]
        if fuente == "A":
            foto_apps = [(c, v) for c, v in con.execute("SELECT clave, valor FROM foto_semanal WHERE fuente = 'A' AND fecha = ? AND tipo = 'apps' ORDER BY valor DESC, clave", (fecha,)) if v > 0]
            foto_apps_total = sum(v for _, v in foto_apps)

    # --- propuestas
    contexto = dict(toques_total=toques_total, apps_total=apps_total, claudes_total=claudes_total, toques_ventana=toques_ventana, botones=botones,
                    universo=universo, historia_dias=historia_dias, tocados_14=tocados_14, fallos_por_permiso=fallos_por_permiso,
                    fallos_sin_permiso=fallos_sin_permiso, apps=apps, total_seg=total_seg, foto_apps=foto_apps, foto_apps_total=foto_apps_total)
    propuestas = proponer(contexto)
    L += ["## 8. Propuestas", ""]
    if propuestas:
        for i, (titulo, dato, hacer) in enumerate(propuestas, 1):
            L.append("%d. **%s.** Dato: %s. Qué hacer: %s." % (i, titulo, dato, hacer))
        L += ["", "Todo cambio a la barra espera tu OK; los grandes pasan antes por council. Se aplica con `actualizar` y se puede regresar."]
    else:
        L += ["Ninguna con los datos de esta ventana: nada supera los umbrales (fallos ≥ %d %% con %d toques o más, apps ≥ %s h o ≥ %d %% del tiempo, botones sin uso en %d días)." % (
            PCT_FALLO, MIN_TOQUES_FALLO, dec(MIN_HORAS_APP), PCT_TIEMPO_APP, DIAS_SIN_USO)]
    return "\n".join(L) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(prog="revisar-uso.py", description="Reporte semanal de uso de la Touch Bar (Markdown).")
    ap.add_argument("--dias", type=int, default=7, help="ventana en días (1 a 90)")
    ap.add_argument("--salida", help="archivo de salida (por omisión, la salida estándar)")
    ap.add_argument("--preset", help="preset de MTMR del que se toma la lista de botones")
    ap.add_argument("--guardar", action="store_true", help="deja la foto semanal de cada semana terminada que no la tenga")
    ap.add_argument("--datos", help="carpeta de datos")
    a = ap.parse_args(argv)
    if not 1 <= a.dias <= 90:
        ap.error("--dias va de 1 a 90")
    if a.datos:
        os.environ["TB_USO_DATOS"] = a.datos
    os.umask(0o077)
    try:
        con = N.abrir()
    except N.SinBase:
        sys.stderr.write("No hay base en %s. Enciéndela con: registrar.py iniciar\n" % N.ruta_base())
        return 1
    try:
        if not a.guardar:
            con.execute("PRAGMA query_only = ON")
        preset = a.preset or os.path.join(os.path.dirname(N.carpeta_codigo()), "mtmr", "color", "items-color.json")
        universo = botones_del_preset(preset)
        ahora = int(time.time())
        texto = generar(con, a.dias, ahora, universo, N.carpeta_datos())
        nuevas = N.guardar_fotos_semanales(con, ahora) if a.guardar else None
    finally:
        con.close()
    if nuevas is not None:
        texto += "\nFotos semanales nuevas guardadas: %d.\n" % nuevas
    if a.salida:
        fd = os.open(a.salida, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texto)
        print("reporte: %d líneas en %s%s" % (texto.count("\n"), a.salida, "" if nuevas is None else "; fotos semanales nuevas %d" % nuevas))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
