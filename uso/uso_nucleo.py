"""Núcleo del registro local de uso de la Touch Bar (solo biblioteca estándar).

Lo usan registrar.py (órdenes cortas que llaman la barra y los guiones) y revisar-uso.py (reporte semanal).
Vive aparte de registrar.py para que Python lo guarde ya compilado: registrar.py corre en cada toque y tiene que ser rápido.

Qué guarda: solo conteos y nombres cortos de botones, apps y sitios, en datos/uso.sqlite. Nunca contenido: ni lo que se
escribe, ni URL completas, ni títulos, ni búsquedas, ni archivos, ni carpetas, ni mensajes. Lo de la empresa se guarda como
'empresa', sin detalle. Detalle y cómo borrarlo todo: datos/LEEME.md.

Si no existe la base, `toque`, `app` y `claudes` no hacen nada: borrar datos/ apaga el registro, y `iniciar` lo vuelve a encender.
"""
import os
import sys
import time

try:
    import _sqlite3 as sqlite3   # la misma interfaz que `sqlite3`, pero arranca ~9 ms más rápido (medido en esta Mac)
except ImportError:              # otra versión de Python
    import sqlite3

VERSION_ESQUEMA = 1
DIAS_RETENCION = 90              # lo crudo (toques, app_al_frente, claudes) se borra al pasar de aquí
ESPERA_S = 2.0                   # cuánto espera una escritura si la base está ocupada
PULSO_MIN_S = 20                 # `app` repetida: no reescribe `hasta` más seguido que esto
PULSO_MAX_S = 300                # `app` repetida tras más silencio que esto = otra racha (la Mac durmió o se bloqueó)
LIMPIEZA_CADA_S = 7 * 86400      # `claudes` lanza `limpiar` solo, como mucho una vez por semana
ESTADOS = ("trabajando", "te-necesita", "error", "listo")   # los de /tmp/claude-estado-<uid>/ (hooks/estado-claude.sh)
# Lo de la empresa nunca entra con detalle: cualquier nombre que la mencione se guarda como "empresa".
# Los nombres no van en el código: se leen de config-local.json, en la raíz de la instalación (no se versiona; el ejemplo es
# config-local.ejemplo.json), con la forma {"empresa": ["nombre", "otro nombre"]} (se comparan en minúsculas, como subcadena).
# Sin ese archivo, o si no se puede leer, la lista queda vacía y solo cuenta como de la empresa el ámbito "empresa".
# TB_USO_CONFIG existe para las pruebas, igual que TB_USO_DATOS: así nunca leen la configuración real.
def _leer_empresa():
    ruta = os.environ.get("TB_USO_CONFIG") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config-local.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            import json
            datos = json.load(f)
    except (OSError, ValueError):
        return ()
    lista = datos.get("empresa") if isinstance(datos, dict) else None
    if not isinstance(lista, list):
        return ()
    return tuple(t.strip().lower() for t in lista if isinstance(t, str) and t.strip())


EMPRESA = _leer_empresa()
MAX_FOTO_BYTES = 5_000_000
MAX_FILAS_FOTO = 5000
MAX_LOG_BYTES = 200_000
MENSAJES_SQLITE = (   # los únicos textos de error de SQLite que se anotan tal cual (ninguno lleva contenido)
    "database is locked", "unable to open database file", "attempt to write a readonly database",
    "disk I/O error", "database disk image is malformed", "database or disk is full",
    "no such table", "file is not a database",
)
COMANDOS = ("toque", "app", "claudes", "foto", "limpiar", "iniciar", "estado")
COMANDOS_CON_SALIDA = ("foto", "limpiar", "iniciar", "estado")   # el resto corre en segundo plano y nunca imprime

ESQUEMA = """
CREATE TABLE IF NOT EXISTS toques (
    id      INTEGER PRIMARY KEY,
    t       INTEGER NOT NULL,                        -- segundos desde 1970 (UTC)
    boton   TEXT    NOT NULL,                        -- nombre de la acción de acciones.sh, por ejemplo cap-area
    app     TEXT    NOT NULL,                        -- app al frente en ese momento
    ok      INTEGER NOT NULL CHECK (ok IN (0, 1)),   -- 1 funcionó, 0 falló
    permiso TEXT                                     -- si falló: automatizacion, accesibilidad, archivos, ..., otro; si no, NULL
);
CREATE INDEX IF NOT EXISTS toques_t ON toques (t);

CREATE TABLE IF NOT EXISTS app_al_frente (
    id    INTEGER PRIMARY KEY,
    t     INTEGER NOT NULL,                          -- cuándo pasó al frente
    app   TEXT    NOT NULL,
    hasta INTEGER NOT NULL                           -- última vez que se vio al frente (igual a t si nadie lo repitió)
);
CREATE INDEX IF NOT EXISTS app_al_frente_t ON app_al_frente (t);

CREATE TABLE IF NOT EXISTS claudes (
    id     INTEGER PRIMARY KEY,
    t      INTEGER NOT NULL,                         -- las filas de una misma lectura comparten t
    ambito TEXT    NOT NULL,                         -- empresa, personal, personal-separado, sin-ambito, ninguno
    estado TEXT    NOT NULL,                         -- trabajando, te-necesita, error, listo, ninguno
    n      INTEGER NOT NULL CHECK (n >= 0)           -- cuántas sesiones vivas hay con ese ámbito y ese estado
);
CREATE INDEX IF NOT EXISTS claudes_t ON claudes (t);

CREATE TABLE IF NOT EXISTS foto_semanal (
    id      INTEGER PRIMARY KEY,
    fecha   TEXT NOT NULL,                           -- AAAA-MM-DD de la foto
    fuente  TEXT NOT NULL,                           -- A, B, C (análisis cargados con `foto`) o semanal (resumen de la semana)
    tipo    TEXT NOT NULL,                           -- apps, sitios, resumen, boton, app_min, ...
    grupo   TEXT NOT NULL DEFAULT '',                -- por ejemplo el perfil de Chrome
    clave   TEXT NOT NULL,                           -- app, sitio, comando, botón, hora...
    valor   REAL NOT NULL,
    detalle TEXT NOT NULL DEFAULT '',                -- categoría corta, si la hay
    UNIQUE (fecha, fuente, tipo, grupo, clave)
);
"""


class SinBase(Exception):
    """No hay base: el registro está apagado (se enciende con `registrar.py iniciar`)."""


class Uso(Exception):
    """Los argumentos no corresponden a ninguna orden."""


class _Tx:
    """BEGIN IMMEDIATE ... COMMIT (o ROLLBACK si algo falla)."""

    def __init__(self, con):
        self.con = con

    def __enter__(self):
        self.con.execute("BEGIN IMMEDIATE")
        return self.con

    def __exit__(self, tipo, valor, rastro):
        if tipo is None:
            self.con.execute("COMMIT")
        else:
            try:
                self.con.execute("ROLLBACK")
            except Exception:
                pass
        return False


# ---------------------------------------------------------------------------------------------------- rutas y base
def carpeta_datos():
    # TB_USO_DATOS existe para las pruebas: así nunca tocan la base real
    return os.environ.get("TB_USO_DATOS") or os.path.join(os.path.expanduser("~"), "touchbar", "datos")


def ruta_base():
    return os.path.join(carpeta_datos(), "uso.sqlite")


def carpeta_codigo():
    return os.path.dirname(os.path.abspath(__file__))


def _espera():
    try:
        return max(0.0, float(os.environ.get("TB_USO_ESPERA_MS", "")) / 1000.0)   # TB_USO_ESPERA_MS: solo para pruebas
    except ValueError:
        return ESPERA_S


def abrir():
    """Conexión a la base que ya existe. Sin base no se crea nada: SinBase."""
    ruta = ruta_base()
    try:
        modo = os.lstat(ruta).st_mode
    except FileNotFoundError:
        raise SinBase()
    if modo & 0o170000 != 0o100000:   # no es un archivo normal (por ejemplo, un enlace): no se toca
        raise SinBase()
    return sqlite3.connect(ruta, timeout=_espera(), isolation_level=None)


# ---------------------------------------------------------------------------------------------------- errores
def _tipo_error(e):
    """Solo el tipo de error, y de su texto solo lo que no puede llevar contenido."""
    nombre = type(e).__name__
    if isinstance(e, sqlite3.Error):
        for m in MENSAJES_SQLITE:
            if str(e).startswith(m):
                return nombre + ": " + m
    elif isinstance(e, OSError) and e.errno:
        import errno
        return nombre + ": " + errno.errorcode.get(e.errno, str(e.errno))
    return nombre


def anotar_error(donde, e):
    """Una línea en datos/errores.log: hora, orden y tipo de error. Si la carpeta no existe o no se puede escribir, calla."""
    try:
        datos = carpeta_datos()
        if not os.path.isdir(datos):
            return
        linea = "%s %s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), donde, _tipo_error(e))
        fd = os.open(os.path.join(datos, "errores.log"), os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            if os.fstat(fd).st_size < MAX_LOG_BYTES:
                os.write(fd, linea.encode("utf-8"))
        finally:
            os.close(fd)
    except BaseException:
        pass


# ---------------------------------------------------------------------------------------------------- limpieza de nombres
def _nfc(s):
    if s.isascii():
        return s
    import unicodedata
    return unicodedata.normalize("NFC", s)


def menciona_empresa(s):
    b = s.lower()
    for termino in EMPRESA:
        if termino in b:
            return True
    return False


def etiqueta_boton(s):
    """El nombre de una acción de acciones.sh: letras, números y . _ : + -; lo demás se vuelve _."""
    s = _nfc(s.strip())
    if menciona_empresa(s):
        return "empresa"
    limpio = "".join(c if (c.isascii() and (c.isalnum() or c in "._:+-")) else "_" for c in s)[:40]
    return limpio or "otro"


def nombre_app(s):
    """El nombre de una app, en una sola línea. Lo que parezca ruta, dirección o correo no es nombre de app: 'otra'."""
    s = " ".join(_nfc(s).split())
    if not s:
        return ""
    if menciona_empresa(s):
        return "empresa"
    if any(c in s for c in "/\\:@"):
        return "otra"
    limpio = "".join(c if (c.isalnum() or c in " ._-+&'()#") else "_" for c in s)[:60].strip()
    return limpio or "otra"


PERMISOS = (("automat", "automatizacion"), ("accesib", "accesibilidad"), ("archivo", "archivos"),
            ("grabaci", "grabacion-pantalla"), ("notific", "notificaciones"))


def permiso_normal(s):
    """Qué permiso faltó, en una palabra de una lista corta; cualquier otro texto se vuelve 'otro' y no se guarda."""
    t = s.lower()
    for clave, nombre in PERMISOS:
        if clave in t:
            return nombre
    return "otro" if t.strip() else None


def _ambito(v):
    if not isinstance(v, str) or not v.strip():
        return "sin-ambito"
    if menciona_empresa(v):
        return "empresa"
    v = v.strip().lower()
    if len(v) <= 24 and all(c.isascii() and (c.isalnum() or c == "-") for c in v):
        return v
    return "otro"


# ---------------------------------------------------------------------------------------------------- las tres órdenes rápidas
def toque(a):
    """toque <boton> <app|-> ok|fallo [permiso]. Con '-' en la app se usa la última que registró `app`."""
    resultado = a[2].lower() if len(a) > 2 else ""
    if resultado not in ("ok", "fallo"):
        raise Uso("toque")
    boton = etiqueta_boton(a[0])
    app = "-" if a[1].strip() in ("", "-") else nombre_app(a[1])
    ok = resultado == "ok"
    permiso = None if (ok or len(a) < 4) else permiso_normal(a[3])
    con = abrir()
    try:
        if app == "-":
            ultima = con.execute("SELECT app FROM app_al_frente ORDER BY id DESC LIMIT 1").fetchall()
            app = ultima[0][0] if ultima else "desconocida"
        con.execute("INSERT INTO toques (t, boton, app, ok, permiso) VALUES (?, ?, ?, ?, ?)",
                    (int(time.time()), boton, app, 1 if ok else 0, permiso))
    finally:
        con.close()


def _ultima_racha(con):
    filas = con.execute("SELECT id, app, hasta FROM app_al_frente ORDER BY id DESC LIMIT 1").fetchall()
    return filas[0] if filas else None


def app(a):
    """app <nombre>. Fila nueva solo cuando cambia la app; si es la misma, a lo más actualiza `hasta` (el 'sigo aquí')."""
    if not a:
        raise Uso("app")
    nombre = nombre_app(a[0])
    if nombre == "" or nombre == "-":
        return
    ahora = int(time.time())
    con = abrir()
    try:
        u = _ultima_racha(con)
        if u and u[1] == nombre and ahora - u[2] <= PULSO_MAX_S:
            if ahora - u[2] >= PULSO_MIN_S:
                con.execute("UPDATE app_al_frente SET hasta = ? WHERE id = ? AND hasta < ?", (ahora, u[0], ahora))
            return
        with _Tx(con):
            u = _ultima_racha(con)   # otro proceso pudo escribir mientras tanto
            if u and u[1] == nombre and ahora - u[2] <= PULSO_MAX_S:
                con.execute("UPDATE app_al_frente SET hasta = ? WHERE id = ? AND hasta < ?", (ahora, u[0], ahora))
            else:
                con.execute("INSERT INTO app_al_frente (t, app, hasta) VALUES (?, ?, ?)", (ahora, nombre, ahora))
    finally:
        con.close()


def _uuid_json(n):
    """El nombre de archivo de una sesión: <uuid en minúsculas>.json (lo único que cuenta, como en claude-barra.py)."""
    if len(n) != 41 or not n.endswith(".json"):
        return False
    for i, c in enumerate(n[:-5]):
        if i in (8, 13, 18, 23):
            if c != "-":
                return False
        elif c not in "0123456789abcdef":
            return False
    return True


def _pid_vivo(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True   # existe, solo que no es de este usuario
    return True


def contar_sesiones(carpeta_estado):
    """{(ámbito, estado): n} de las sesiones de Claude vivas. Solo se cuentan: de cada archivo no se guarda nada más
    (ni carpeta, ni tty, ni pide, ni pid)."""
    import json
    cuenta = {}
    try:
        nombres = sorted(os.listdir(carpeta_estado))
    except FileNotFoundError:
        return cuenta
    for n in nombres:
        if not _uuid_json(n):
            continue
        try:
            with open(os.path.join(carpeta_estado, n), "rb") as f:
                d = json.loads(f.read(65536))
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get("estado") not in ESTADOS:
            continue
        pid = d.get("pid")
        if type(pid) is not int or not 0 < pid < 2 ** 31 or not _pid_vivo(pid):
            continue
        clave = (_ambito(d.get("ambito")), d["estado"])
        cuenta[clave] = cuenta.get(clave, 0) + 1
    return cuenta


def _marca_limpieza():
    return os.path.join(carpeta_datos(), ".ultima-limpieza")


def _toca_limpiar():
    try:
        return time.time() - os.stat(_marca_limpieza()).st_mtime > LIMPIEZA_CADA_S
    except FileNotFoundError:
        return True


def _anotar_limpieza():
    fd = os.open(_marca_limpieza(), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    os.utime(_marca_limpieza(), None)


def claudes():
    """claudes: una lectura de /tmp/claude-estado-<uid>/ → cuántas sesiones hay por ámbito y estado."""
    carpeta = os.environ.get("TB_USO_ESTADO") or "/tmp/claude-estado-%d" % os.getuid()   # TB_USO_ESTADO: solo pruebas
    cuenta = contar_sesiones(carpeta)
    ahora = int(time.time())
    filas = [(ahora, amb, est, n) for (amb, est), n in sorted(cuenta.items())] or [(ahora, "ninguno", "ninguno", 0)]
    con = abrir()
    try:
        with _Tx(con):
            con.executemany("INSERT INTO claudes (t, ambito, estado, n) VALUES (?, ?, ?, ?)", filas)
        if _toca_limpiar():   # la retención de 90 días corre sola con este paso periódico
            limpiar_datos(con, ahora)
            _anotar_limpieza()
    finally:
        con.close()


# ---------------------------------------------------------------------------------------------------- foto: A, B y C
# Una foto es un JSON con conteos (los análisis A, B y C del 2026-10-24 u otros). No se conoce su forma de antemano, así que se
# recorre cualquier JSON y solo se guardan números con un nombre corto. Texto libre, direcciones, rutas, correos y nombres de
# archivo no se guardan. Los nombres de campo que anuncian texto libre se miran en las secciones (llaves cuyo valor es un
# diccionario o una lista); en una cifra suelta no, porque ahí el nombre es el de una app, un comando o un campo del análisis.
TEXTO_LIBRE = ("frase", "respuestas_cortas", "respuesta_corta", "titulo", "título", "url", "ruta", "archivo", "carpeta", "busqueda",
               "búsqueda", "consulta", "mensaje_", "contenido", "correo", "email", "pregunta", "ejemplo", "conclusi", "propuest",
               "lanzador", "boton", "botón", "comentario", "no_encontrado", "definicion")
EXTENSIONES_ARCHIVO = (".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".pdf", ".txt", ".rtf", ".csv", ".json", ".png", ".jpg",
                       ".jpeg", ".gif", ".heic", ".mov", ".mp4", ".mp3", ".zip", ".dmg", ".pkg", ".pages", ".numbers", ".swift",
                       ".log", ".sqlite", ".yml", ".yaml", ".xml", ".html", ".htm")
CAMPOS_NOMBRE = ("app", "host", "sitio", "comando", "skill", "palabra", "modelo", "nombre", "clave", "name", "dia", "día",
                 "fecha", "hora", "franja", "tipo", "categoria", "categoría")
DIMENSIONES = ("franja", "periodo", "hora", "dia", "día", "semana", "mes", "perfil")


def _es_numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def _es_texto_libre(nombre):
    b = nombre.lower()
    return any(t in b for t in TEXTO_LIBRE)


def _nombre_corto(s):
    """True si parece el nombre de una app, un sitio, un comando, una hora o una fecha; no un texto, una ruta, un correo o un archivo."""
    if not s or len(s) > 60 or any(ord(c) < 32 for c in s):
        return False
    if "://" in s or "@" in s or "\\" in s or s.count("/") >= 2 or s.startswith(("~", "./", "../")):
        return False
    if s.lower().endswith(EXTENSIONES_ARCHIVO):
        return False
    return len(s.split()) <= 6


def extraer_filas(datos):
    """Recorre un JSON y devuelve ([(tipo, grupo, clave, valor, detalle)], omitidos). `omitidos` cuenta lo que no se guardó
    (texto, listas de texto, nombres que parecen contenido). La ruta de llaves da el tipo (primer nivel) y el grupo (el resto)."""
    filas = {}
    omitidos = [0]

    def poner(ruta, clave, valor, detalle=""):
        if len(filas) >= MAX_FILAS_FOTO:
            omitidos[0] += 1
            return
        tipo = " ".join(str(ruta[0]).split())[:40] if ruta else "resumen"
        grupo = " ".join("/".join(str(r) for r in ruta[1:]).split())[:60]
        clave = " ".join(str(clave).split())
        detalle = " ".join(str(detalle).split())[:40]
        if menciona_empresa(tipo) or menciona_empresa(grupo) or menciona_empresa(clave) or menciona_empresa(detalle):
            # lo de la empresa se cuenta junto y sin detalle
            if menciona_empresa(tipo):
                tipo = "empresa"
            if menciona_empresa(grupo):
                grupo = "empresa"
            clave, detalle = "empresa", "empresa"
        if not _nombre_corto(clave):
            omitidos[0] += 1
            return
        llave = (tipo, grupo, clave[:60])
        previo = filas.get(llave)
        if previo:
            previo[0] += float(valor)
        else:
            filas[llave] = [float(valor), detalle]

    def de_dict(el, ruta):
        campos_texto = [k for k, v in el.items() if isinstance(v, str) and not _es_texto_libre(k)]
        nombre = next((k for k in CAMPOS_NOMBRE if k in campos_texto), campos_texto[0] if campos_texto else None)
        numericos = [k for k, v in el.items() if _es_numero(v)]
        if nombre is None or not numericos:
            omitidos[0] += 1
            return
        detalle = ""
        for k in ("categoria", "categoría"):
            if isinstance(el.get(k), str) and k != nombre:
                detalle = el[k]
        # una dimensión del elemento (franja, día, hora...) que no es el nombre pasa al grupo: por ejemplo (franja, app) → minutos
        ruta = list(ruta) + [el[k] for k in DIMENSIONES if k in campos_texto and k != nombre][:1]
        if len(numericos) > 1:   # varias cifras en el mismo elemento: cada una va en su propio grupo
            for k in numericos:
                poner(ruta + [k], el[nombre], el[k], detalle)
        else:
            poner(ruta, el[nombre], el[numericos[0]], detalle)

    def recorrer(nodo, ruta):
        if isinstance(nodo, dict):
            for k, v in nodo.items():
                k = str(k)
                if k == "fecha":
                    continue
                if isinstance(v, bool):   # un sí o no suelto (por ejemplo 'teclado externo') entra como 1 o 0
                    poner(ruta, k, 1 if v else 0)
                elif _es_numero(v):
                    poner(ruta, k, v)
                elif isinstance(v, (dict, list)) and not _es_texto_libre(k):
                    recorrer(v, list(ruta) + [k])
                else:   # texto, o una sección que anuncia texto libre
                    omitidos[0] += 1
        elif isinstance(nodo, list):
            for i, el in enumerate(nodo):
                if isinstance(el, dict):
                    de_dict(el, ruta)
                elif isinstance(el, (list, tuple)) and len(el) == 2 and isinstance(el[0], str) and _es_numero(el[1]):
                    poner(ruta, el[0], el[1])
                elif _es_numero(el):
                    poner(ruta, str(i), el)
                else:
                    omitidos[0] += 1

    recorrer(datos, [])
    return [(t, g, c, v[0], v[1]) for (t, g, c), v in filas.items()], omitidos[0]


def _fuente_de(archivo):
    nombre = os.path.splitext(os.path.basename(archivo))[0]
    for sufijo in ("-datos", "_datos"):
        if nombre.endswith(sufijo) and len(nombre) > len(sufijo):
            nombre = nombre[:-len(sufijo)]
    limpio = "".join(c if (c.isalnum() or c in "-_") else "_" for c in nombre)[:24]
    return limpio or "foto"


def _fecha_de_foto(datos, archivo):
    f = datos.get("fecha") if isinstance(datos, dict) else None
    if isinstance(f, str):
        try:
            time.strptime(f, "%Y-%m-%d")
            return f
        except ValueError:
            pass
    return time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(archivo)))


def foto(a):
    """foto <archivo.json>: carga los conteos del archivo. Idempotente: reemplaza lo de esa fuente y esa fecha."""
    if not a:
        raise Uso("foto")
    import json
    archivo = a[0]
    if os.path.getsize(archivo) > MAX_FOTO_BYTES:
        raise ValueError("archivo demasiado grande")
    datos = None
    for intento in (1, 2):   # el análisis puede estar reescribiendo el archivo justo ahora
        try:
            with open(archivo, "rb") as f:
                datos = json.loads(f.read())
            break
        except ValueError:
            if intento == 2:
                raise
            time.sleep(1.0)
    filas, omitidos = extraer_filas(datos)
    fuente = _fuente_de(archivo)
    fecha = _fecha_de_foto(datos, archivo)
    con = abrir()
    try:
        with _Tx(con):
            con.execute("DELETE FROM foto_semanal WHERE fuente = ? AND fecha = ?", (fuente, fecha))
            con.executemany("INSERT INTO foto_semanal (fecha, fuente, tipo, grupo, clave, valor, detalle) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            [(fecha, fuente, t, g, c, v, d) for (t, g, c, v, d) in filas])
    finally:
        con.close()
    return fuente, fecha, len(filas), omitidos


# ---------------------------------------------------------------------------------------------------- resumen semanal
def _lunes(t):
    import datetime
    lt = time.localtime(t)
    d = datetime.date(lt.tm_year, lt.tm_mon, lt.tm_mday)
    return d - datetime.timedelta(days=d.weekday())


def epoch_dia(d):
    """Segundos desde 1970 de la medianoche local de una fecha (datetime.date)."""
    return int(time.mktime((d.year, d.month, d.day, 0, 0, 0, 0, 0, -1)))


TOPE_SIN_PULSO_S = 1800   # una racha sin 'sigo aquí' cuenta a lo más 30 min (no se sabe si la Mac durmió)
PULSO_ESPERADO_S = 60     # una racha con 'sigo aquí' cuenta hasta su último aviso más este margen


def tiempo_por_app(con, ini, fin, ahora):
    """{app: (segundos, veces al frente)} entre ini y fin. Una racha dura hasta la siguiente; si nadie avisó que seguía,
    se corta a TOPE_SIN_PULSO_S; si hubo avisos, a su último aviso más PULSO_ESPERADO_S."""
    filas = con.execute("SELECT t, hasta, app FROM app_al_frente WHERE t >= ? AND t < ? ORDER BY t, id", (ini, fin)).fetchall()
    res = {}
    for i, (t, hasta, nombre) in enumerate(filas):
        limite = filas[i + 1][0] if i + 1 < len(filas) else min(fin, ahora)
        if hasta > t:
            dur = min(hasta - t + PULSO_ESPERADO_S, limite - t)
        else:
            dur = min(limite - t, TOPE_SIN_PULSO_S)
        seg, veces = res.get(nombre, (0, 0))
        res[nombre] = (seg + max(dur, 0), veces + 1)
    return res


def resumen_claudes(con, ini, fin):
    """Por lecturas: {muestras, promedio, maximo, por_estado: {e: promedio}, por_ambito: {a: promedio}, con_te_necesita: fracción}."""
    lecturas = {}
    for t, amb, est, n in con.execute("SELECT t, ambito, estado, n FROM claudes WHERE t >= ? AND t < ?", (ini, fin)):
        lecturas.setdefault(t, []).append((amb, est, n))
    s = len(lecturas)
    if s == 0:
        return None
    totales = [sum(n for _, _, n in v) for v in lecturas.values()]
    por_estado, por_ambito, con_te_necesita = {}, {}, 0
    for v in lecturas.values():
        for amb, est, n in v:
            if est != "ninguno":
                por_estado[est] = por_estado.get(est, 0) + n
                por_ambito[amb] = por_ambito.get(amb, 0) + n
        if any(est == "te-necesita" and n > 0 for _, est, n in v):
            con_te_necesita += 1
    return {"muestras": s, "promedio": sum(totales) / s, "maximo": max(totales),
            "por_estado": {k: x / s for k, x in por_estado.items()}, "por_ambito": {k: x / s for k, x in por_ambito.items()},
            "con_te_necesita": con_te_necesita / s}


def dias_con_datos(con, ini, fin):
    dias = set()
    for tabla in ("toques", "app_al_frente", "claudes"):
        for (d,) in con.execute("SELECT DISTINCT date(t, 'unixepoch', 'localtime') FROM %s WHERE t >= ? AND t < ?" % tabla, (ini, fin)):
            dias.add(d)
    return len(dias)


def resumir_semana(con, ini, fin, ahora):
    """Las filas de foto_semanal de una semana: [(tipo, grupo, clave, valor, detalle)]; [] si no hubo nada."""
    dias = dias_con_datos(con, ini, fin)
    if dias == 0:
        return []
    filas = [("resumen", "", "dias_con_datos", float(dias), "")]
    n, fallos = con.execute("SELECT COUNT(*), COALESCE(SUM(1 - ok), 0) FROM toques WHERE t >= ? AND t < ?", (ini, fin)).fetchone()
    filas += [("resumen", "", "toques", float(n), ""), ("resumen", "", "toques_fallo", float(fallos), "")]
    for boton, total, f in con.execute("SELECT boton, COUNT(*), SUM(1 - ok) FROM toques WHERE t >= ? AND t < ? GROUP BY boton", (ini, fin)):
        filas.append(("boton", "", boton, float(total), ""))
        if f:
            filas.append(("boton_fallo", "", boton, float(f), ""))
    apps = tiempo_por_app(con, ini, fin, ahora)
    filas.append(("resumen", "", "horas_apps_rastreadas", round(sum(s for s, _ in apps.values()) / 3600.0, 2), ""))
    for nombre, (seg, veces) in apps.items():
        filas.append(("app_min", "", nombre, round(seg / 60.0, 1), ""))
        filas.append(("app_cambios", "", nombre, float(veces), ""))
    c = resumen_claudes(con, ini, fin)
    if c:
        filas += [("claudes", "", "lecturas", float(c["muestras"]), ""), ("claudes", "", "promedio_a_la_vez", round(c["promedio"], 2), ""),
                  ("claudes", "", "maximo_a_la_vez", float(c["maximo"]), "")]
        filas += [("claudes_estado", "", e, round(x, 2), "") for e, x in c["por_estado"].items()]
        filas += [("claudes_ambito", "", a, round(x, 2), "") for a, x in c["por_ambito"].items()]
    return filas


def guardar_fotos_semanales(con, ahora, antes_de=None):
    """Crea la foto semanal de cada semana (lunes a domingo) ya terminada que tenga datos crudos y todavía no tenga foto.
    Con antes_de, solo las semanas que empiezan antes de ese instante. Devuelve cuántas fotos nuevas hizo."""
    import datetime
    primero = con.execute("SELECT MIN(t) FROM (SELECT MIN(t) AS t FROM toques UNION ALL SELECT MIN(t) FROM app_al_frente "
                          "UNION ALL SELECT MIN(t) FROM claudes)").fetchone()[0]
    if primero is None:
        return 0
    lunes, esta_semana, nuevas = _lunes(primero), _lunes(ahora), 0
    while lunes < esta_semana:
        ini, fin = epoch_dia(lunes), epoch_dia(lunes + datetime.timedelta(days=7))
        if antes_de is not None and ini >= antes_de:
            break
        domingo = (lunes + datetime.timedelta(days=6)).isoformat()
        if not con.execute("SELECT 1 FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? LIMIT 1", (domingo,)).fetchall():
            filas = resumir_semana(con, ini, fin, ahora)
            if filas:
                with _Tx(con):
                    con.executemany("INSERT OR REPLACE INTO foto_semanal (fecha, fuente, tipo, grupo, clave, valor, detalle) "
                                    "VALUES (?, 'semanal', ?, ?, ?, ?, ?)", [(domingo,) + f for f in filas])
                nuevas += 1
        lunes += datetime.timedelta(days=7)
    return nuevas


# ---------------------------------------------------------------------------------------------------- limpiar
def _recortar_log(corte):
    """Quita de errores.log lo de más de 90 días y deja a lo más las últimas 500 líneas. Devuelve cuántas quitó."""
    ruta = os.path.join(carpeta_datos(), "errores.log")
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            lineas = f.read().splitlines()
    except OSError:
        return 0
    limite = time.strftime("%Y-%m-%d", time.localtime(corte))
    nuevas = [l for l in lineas if l[:10] >= limite][-500:]
    if len(nuevas) == len(lineas):
        return 0
    tmp = ruta + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("".join(l + "\n" for l in nuevas))
    os.replace(tmp, ruta)
    return len(lineas) - len(nuevas)


def limpiar_datos(con, ahora=None):
    """Borra lo crudo de más de DIAS_RETENCION días. Antes deja la foto semanal de las semanas que se van a borrar, y
    foto_semanal nunca se toca. Devuelve (fotos nuevas, {tabla: filas borradas}, líneas quitadas del log)."""
    ahora = ahora or int(time.time())
    corte = ahora - DIAS_RETENCION * 86400
    fotos = guardar_fotos_semanales(con, ahora, antes_de=corte)
    borradas = {}
    with _Tx(con):
        for tabla in ("toques", "app_al_frente", "claudes"):
            borradas[tabla] = con.execute("DELETE FROM %s WHERE t < ?" % tabla, (corte,)).rowcount
    if sum(borradas.values()):
        try:
            con.execute("VACUUM")
        except Exception:   # base ocupada: se compacta la próxima vez
            pass
    return fotos, borradas, _recortar_log(corte)


def limpiar():
    con = abrir()
    try:
        fotos, borradas, lineas = limpiar_datos(con)
        _anotar_limpieza()
    finally:
        con.close()
    return fotos, borradas, lineas


# ---------------------------------------------------------------------------------------------------- iniciar y estado
def _copiar_leeme(datos):
    destino = os.path.join(datos, "LEEME.md")
    plantilla = os.path.join(carpeta_codigo(), "plantilla-LEEME.md")
    if os.path.exists(destino) or not os.path.exists(plantilla):
        return
    with open(plantilla, "rb") as f:
        contenido = f.read()
    fd = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(contenido)


def iniciar():
    """Crea datos/ (700), uso.sqlite (600), errores.log (600) y el LEEME si faltan; deja el esquema listo. Idempotente."""
    datos = carpeta_datos()
    if os.path.islink(datos):   # chmod seguiría el enlace y cambiaría los permisos de otra carpeta
        raise OSError("datos/ es un enlace")
    os.makedirs(datos, mode=0o700, exist_ok=True)
    os.chmod(datos, 0o700)
    ruta = ruta_base()
    os.close(os.open(ruta, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600))
    os.chmod(ruta, 0o600)
    os.close(os.open(os.path.join(datos, "errores.log"), os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600))
    os.chmod(os.path.join(datos, "errores.log"), 0o600)
    con = sqlite3.connect(ruta, timeout=_espera(), isolation_level=None)
    try:
        con.executescript(ESQUEMA)
        if con.execute("PRAGMA user_version").fetchone()[0] == 0:
            con.execute("PRAGMA user_version = %d" % VERSION_ESQUEMA)
    finally:
        con.close()
    _copiar_leeme(datos)


def _modo(ruta):
    try:
        return "%o" % (os.stat(ruta).st_mode & 0o777)
    except OSError:
        return "?"


def estado():
    """Una vista corta: integridad, filas por tabla, permisos y errores. Solo lee."""
    con = abrir()
    try:
        integridad = con.execute("PRAGMA integrity_check").fetchone()[0]
        version = con.execute("PRAGMA user_version").fetchone()[0]
        cuentas = [(t, con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0])
                   for t in ("toques", "app_al_frente", "claudes", "foto_semanal")]
    finally:
        con.close()
    datos = carpeta_datos()
    try:
        with open(os.path.join(datos, "errores.log"), "rb") as f:
            errores = len(f.read().splitlines())
    except OSError:
        errores = 0
    return {"integridad": integridad, "version": version, "cuentas": cuentas,
            "kb": (os.path.getsize(ruta_base()) + 1023) // 1024, "modo_carpeta": _modo(datos),
            "modo_base": _modo(ruta_base()), "errores": errores}


# ---------------------------------------------------------------------------------------------------- orden principal
def principal(argv):
    """Corre una orden y sale SIEMPRE con 0: un fallo del registro nunca debe estorbar a la barra. Los errores van a
    datos/errores.log (hora y tipo). Las órdenes de ruta rápida no imprimen nada."""
    os.umask(0o077)
    orden = argv[0] if argv else ""
    nombre = orden if orden in COMANDOS else "desconocida"
    resultado = None
    try:
        if orden == "toque":
            toque(argv[1:])
        elif orden == "app":
            app(argv[1:])
        elif orden == "claudes":
            claudes()
        elif orden == "foto":
            fuente, fecha, n, omitidos = foto(argv[1:])
            resultado = "foto %s %s: %d filas cargadas, %d omitidas (texto o nombres que parecen contenido)" % (fuente, fecha, n, omitidos)
        elif orden == "limpiar":
            fotos, borradas, lineas = limpiar()
            resultado = "limpiar: borradas %d filas (toques %d, app_al_frente %d, claudes %d); fotos semanales nuevas %d; líneas de errores.log quitadas %d" % (
                sum(borradas.values()), borradas["toques"], borradas["app_al_frente"], borradas["claudes"], fotos, lineas)
        elif orden == "iniciar":
            iniciar()
            resultado = "iniciar: base lista en %s (carpeta %s, archivo %s)" % (ruta_base(), _modo(carpeta_datos()), _modo(ruta_base()))
        elif orden == "estado":
            e = estado()
            resultado = ("uso.sqlite: integridad=%s, esquema v%s, %d KB, carpeta %s, base %s, errores.log %d líneas\n" % (
                e["integridad"], e["version"], e["kb"], e["modo_carpeta"], e["modo_base"], e["errores"])
                + "filas: " + ", ".join("%s=%d" % c for c in e["cuentas"]))
        else:
            raise Uso(nombre)
    except SinBase:
        if orden in COMANDOS_CON_SALIDA:
            resultado = "%s: no hay base; enciéndela con `registrar.py iniciar`" % orden
    except BaseException as e:   # incluye argumentos mal puestos, carpeta sin permiso y base bloqueada
        anotar_error(nombre, e)
        if orden in COMANDOS_CON_SALIDA:
            resultado = "%s: no se pudo (%s); ver datos/errores.log" % (orden, _tipo_error(e))
    if resultado:
        try:
            sys.stdout.write(resultado + "\n")
            sys.stdout.flush()
        except BaseException:
            pass
    os._exit(0)   # sin cerrar el intérprete con calma: ahorra unos milisegundos en cada toque
