"""Pruebas de registrar.py y revisar-uso.py. Cada prueba usa una carpeta de datos temporal propia (TB_USO_DATOS): nunca toca la base real.

  /usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python pruebas.py          todas las pruebas
  /usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python pruebas.py --medir   tiempo de `registrar.py toque`

Las carpetas temporales se crean donde diga la variable TMPDIR (por omisión, la temporal del sistema) y se borran al terminar.
"""
import atexit
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
REGISTRAR = os.path.join(AQUI, "registrar.py")
REVISAR = os.path.join(AQUI, "revisar-uso.py")
CACHE = os.path.expanduser("~/Library/Caches/com.apple.python")
PY = [sys.executable, "-I", "-S", "-X", "pycache_prefix=" + CACHE]
DATOS_REALES = os.path.realpath(os.path.expanduser("~/touchbar/datos"))
DIA = 86400
# Términos de empresa FICTICIOS para estas pruebas: la lista real vive en config-local.json, fuera del repo, y las pruebas nunca
# la leen (TB_USO_CONFIG apunta a este archivo temporal, también en los procesos que lanzan). El segundo lleva un espacio.
TERMINOS_PRUEBA = ["contoso", "acme corp", "acmecorp", "globex", "initech", "chrome-trabajo"]
_CONFIG_PRUEBA = tempfile.NamedTemporaryFile("w", suffix=".json", prefix="config-prueba-", delete=False, encoding="utf-8")
json.dump({"empresa": TERMINOS_PRUEBA}, _CONFIG_PRUEBA)
_CONFIG_PRUEBA.close()
os.environ["TB_USO_CONFIG"] = _CONFIG_PRUEBA.name
atexit.register(os.unlink, _CONFIG_PRUEBA.name)
sys.path.append(AQUI)
import uso_nucleo as N   # noqa: E402  (para probar funciones sueltas)


def mediodia(t):
    """El mediodía local del día de t (así dos instantes cercanos caen siempre en la misma semana)."""
    d = datetime.date.fromtimestamp(t)
    return int(time.mktime((d.year, d.month, d.day, 12, 0, 0, 0, 0, -1)))


def domingo_de(t):
    d = datetime.date.fromtimestamp(t)
    return (d - datetime.timedelta(days=d.weekday()) + datetime.timedelta(days=6)).isoformat()


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = tempfile.mkdtemp(prefix="tb-uso-")
        self.datos = os.path.join(self.raiz, "datos")
        self.estado = os.path.join(self.raiz, "estado")
        os.mkdir(self.estado, 0o700)
        self.assertNotEqual(os.path.realpath(self.datos), DATOS_REALES)
        self.base = os.path.join(self.datos, "uso.sqlite")
        self.log = os.path.join(self.datos, "errores.log")

    def tearDown(self):
        for ruta in (self.datos, self.base, self.log):
            if os.path.exists(ruta):
                os.chmod(ruta, 0o700 if os.path.isdir(ruta) else 0o600)
        if os.path.basename(self.raiz).startswith("tb-uso-"):
            shutil.rmtree(self.raiz, ignore_errors=True)

    # --- ayudas
    def correr(self, script, *args, **extra):
        entorno = dict(os.environ, TB_USO_DATOS=self.datos, TB_USO_ESTADO=self.estado, TB_USO_ESPERA_MS=extra.pop("espera", "300"))
        r = subprocess.run(PY + [script] + [str(a) for a in args], env=entorno, capture_output=True, text=True, timeout=120)
        return r

    def reg(self, *args, **extra):
        return self.correr(REGISTRAR, *args, **extra)

    def iniciar(self):
        r = self.reg("iniciar")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("base lista", r.stdout)

    def sql(self, consulta, *args):
        con = sqlite3.connect(self.base)
        try:
            return con.execute(consulta, args).fetchall()
        finally:
            con.close()

    def sembrar(self, consulta, filas):
        con = sqlite3.connect(self.base)
        try:
            con.executemany(consulta, filas)
            con.commit()
        finally:
            con.close()

    def volcado(self):
        con = sqlite3.connect(self.base)
        try:
            return "\n".join(con.iterdump())
        finally:
            con.close()

    def modo(self, ruta):
        return os.stat(ruta).st_mode & 0o777

    def lineas_log(self):
        with open(self.log, encoding="utf-8") as f:
            return f.read().splitlines()

    def silencioso(self, r):
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "")
        self.assertEqual(r.stderr, "")

    def foto_json(self, nombre, datos):
        ruta = os.path.join(self.raiz, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False)
        return ruta


class PruebasBase(Base):
    def test_iniciar_crea_con_permisos_y_esquema(self):
        self.iniciar()
        self.assertEqual(self.modo(self.datos), 0o700)
        self.assertEqual(self.modo(self.base), 0o600)
        self.assertEqual(self.modo(self.log), 0o600)
        self.assertTrue(os.path.exists(os.path.join(self.datos, "LEEME.md")))
        self.assertEqual(self.modo(os.path.join(self.datos, "LEEME.md")), 0o600)
        self.assertEqual(self.sql("PRAGMA integrity_check"), [("ok",)])
        tablas = {t for (t,) in self.sql("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertEqual(tablas, {"toques", "app_al_frente", "claudes", "foto_semanal"})
        self.assertEqual(self.sql("PRAGMA user_version"), [(1,)])
        # repetir no rompe ni borra
        self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))
        r = self.reg("iniciar")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(1,)])

    def test_iniciar_corrige_permisos_flojos(self):
        os.makedirs(self.datos, 0o755)
        os.chmod(self.datos, 0o755)
        self.iniciar()
        self.assertEqual(self.modo(self.datos), 0o700)

    def test_sin_base_no_crea_nada(self):
        # borrar datos/ apaga el registro: ninguna orden de ruta rápida la vuelve a crear
        for orden in (("toque", "cap-area", "Terminal", "ok"), ("app", "Terminal"), ("claudes",)):
            self.silencioso(self.reg(*orden))
        self.assertFalse(os.path.exists(self.datos))
        r = self.reg("estado")
        self.assertEqual(r.returncode, 0)
        self.assertIn("no hay base", r.stdout)
        self.assertFalse(os.path.exists(self.datos))

    def test_toque_ok_y_fallo(self):
        self.iniciar()
        self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))
        self.silencioso(self.reg("toque", "ir", "Google Chrome", "fallo", "Falta el permiso de Automatización para MTMR"))
        self.silencioso(self.reg("toque", "bloquear", "Notas", "fallo", "Accesibilidad"))
        self.silencioso(self.reg("toque", "cap-ultima", "Finder", "fallo", "Archivos y carpetas"))
        self.silencioso(self.reg("toque", "wifi", "Finder", "fallo"))
        self.silencioso(self.reg("toque", "volumen-mas", "Finder", "ok", "Automatización"))   # ok: el permiso no aplica
        self.silencioso(self.reg("toque", "pantalla", "Finder", "fallo", "boom en /Users/alguien/secreto.txt"))
        filas = self.sql("SELECT boton, app, ok, permiso FROM toques ORDER BY id")
        self.assertEqual(filas, [("cap-area", "Terminal", 1, None), ("ir", "Google Chrome", 0, "automatizacion"),
                                 ("bloquear", "Notas", 0, "accesibilidad"), ("cap-ultima", "Finder", 0, "archivos"),
                                 ("wifi", "Finder", 0, None), ("volumen-mas", "Finder", 1, None), ("pantalla", "Finder", 0, "otro")])
        t = self.sql("SELECT t FROM toques ORDER BY id LIMIT 1")[0][0]
        self.assertLess(abs(t - time.time()), 60)
        self.assertNotIn("secreto", self.volcado())   # el texto del error no se guarda

    def test_toque_toma_la_ultima_app_cuando_va_un_guion(self):
        self.iniciar()
        self.silencioso(self.reg("toque", "musica", "-", "ok"))
        self.silencioso(self.reg("app", "Spotify"))
        self.silencioso(self.reg("toque", "musica", "-", "ok"))
        self.assertEqual(self.sql("SELECT app FROM toques ORDER BY id"), [("desconocida",), ("Spotify",)])

    def test_toque_no_guarda_contenido(self):
        self.iniciar()
        casos = [("../../etc/passwd", "https://ejemplo.com/pagina?q=secreto"), ("cap area; rm -rf", "/Users/alguien/archivo-secreto.txt"),
                 ("x" * 200, "Terminal\nsecreto en otra linea"), ("a@b.com", "y" * 200), ("contoso-boton", "Contoso CRM")]
        for boton, app in casos:
            self.silencioso(self.reg("toque", boton, app, "ok"))
        filas = self.sql("SELECT boton, app FROM toques ORDER BY id")
        self.assertEqual(len(filas), 5)
        for boton, app in filas:
            self.assertLessEqual(len(boton), 40)
            self.assertLessEqual(len(app), 60)
            self.assertTrue(all(c.isalnum() or c in "._:+-" for c in boton), boton)
            self.assertNotIn("\n", app)
            self.assertNotIn("/", app)
        self.assertEqual(filas[0][1], "otra")       # una dirección no es el nombre de una app
        self.assertEqual(filas[1][1], "otra")       # ni una ruta
        self.assertEqual(filas[4], ("empresa", "empresa"))   # lo de la empresa va sin detalle
        volcado = self.volcado()
        for prohibido in ("ejemplo.com", "archivo-secreto", "rm -rf", "a@b.com", "Contoso"):
            self.assertNotIn(prohibido, volcado)

    def test_app_cambia_repite_y_avisa_que_sigue(self):
        self.iniciar()
        self.silencioso(self.reg("app", "Terminal"))
        self.silencioso(self.reg("app", "Terminal"))   # misma app, de inmediato: ni fila nueva ni escritura
        self.assertEqual(len(self.sql("SELECT * FROM app_al_frente")), 1)
        antes = self.sql("SELECT t, hasta FROM app_al_frente")[0]
        self.assertEqual(antes[0], antes[1])
        # pasa un rato: la misma app avisa que sigue y solo se mueve `hasta`
        self.sembrar("UPDATE app_al_frente SET t = t - 200, hasta = hasta - 100 WHERE id = 1", [()])
        self.silencioso(self.reg("app", "Terminal"))
        fila = self.sql("SELECT t, hasta FROM app_al_frente")
        self.assertEqual(len(fila), 1)
        self.assertGreaterEqual(fila[0][1] - fila[0][0], 190)
        # otra app: fila nueva
        self.silencioso(self.reg("app", "Google Chrome"))
        self.assertEqual([a for (a,) in self.sql("SELECT app FROM app_al_frente ORDER BY id")], ["Terminal", "Google Chrome"])
        # la misma app tras mucho silencio (la Mac durmió): otra racha
        self.sembrar("UPDATE app_al_frente SET hasta = hasta - 1000, t = t - 1000 WHERE id = 2", [()])
        self.silencioso(self.reg("app", "Google Chrome"))
        self.assertEqual(len(self.sql("SELECT * FROM app_al_frente")), 3)
        # sin nombre: no hace nada; sin argumento: error anotado, nunca en voz alta
        self.silencioso(self.reg("app", ""))
        self.assertEqual(len(self.sql("SELECT * FROM app_al_frente")), 3)
        self.silencioso(self.reg("app"))
        self.assertIn("app Uso", " ".join(self.lineas_log()))

    def test_claudes_con_archivos_falsos(self):
        self.iniciar()
        vivo = os.getpid()
        muerto = subprocess.Popen(["/usr/bin/true"])
        muerto.wait()

        def sesion(nombre, **campos):
            base = {"actualizado": int(time.time()), "ambito": "personal-separado", "carpeta": "SENTINELA-CARPETA-1", "desde": 1,
                    "estado": "trabajando", "pid": vivo, "pide": "SENTINELA-PIDE", "tty": "ttys987"}
            base.update(campos)
            with open(os.path.join(self.estado, nombre + ".json"), "w") as f:
                json.dump(base, f)

        nombres = [str(uuid.uuid4()) for _ in range(9)]
        sesion(nombres[0])                                                       # personal-separado, trabajando
        sesion(nombres[1], ambito="empresa", carpeta="SENTINELA-CARPETA-2")       # empresa, trabajando
        sesion(nombres[2], estado="te-necesita")                                 # personal-separado, te-necesita
        sesion(nombres[3], estado="listo", ambito="")                            # sin-ambito, listo
        sesion(nombres[4], pid=muerto.pid)                                       # proceso muerto: no cuenta
        sesion(nombres[5], estado="raro")                                        # estado desconocido: no cuenta
        sesion(nombres[6], ambito="Contoso-Cliente-X")                        # lo de la empresa va como 'empresa'
        with open(os.path.join(self.estado, nombres[7] + ".json"), "w") as f:    # JSON roto: se salta
            f.write("{no es json")
        sesion("no-es-un-uuid")                                                  # el nombre no es de una sesión: no cuenta
        self.silencioso(self.reg("claudes"))
        filas = self.sql("SELECT ambito, estado, n FROM claudes ORDER BY ambito, estado")
        self.assertEqual(filas, [("empresa", "trabajando", 2), ("personal-separado", "te-necesita", 1),
                                 ("personal-separado", "trabajando", 1), ("sin-ambito", "listo", 1)])
        self.assertEqual(len({t for (t,) in self.sql("SELECT t FROM claudes")}), 1)   # una sola lectura
        volcado = self.volcado()
        for prohibido in ("SENTINELA", "ttys987", "Contoso", "Cliente"):
            self.assertNotIn(prohibido, volcado)
        self.assertEqual([c[1] for c in self.sql("PRAGMA table_info(claudes)")], ["id", "t", "ambito", "estado", "n"])

    def test_claudes_sin_sesiones_deja_una_fila_en_cero(self):
        self.iniciar()
        self.silencioso(self.reg("claudes"))
        shutil.rmtree(self.estado)   # tampoco existe la carpeta de estado
        self.silencioso(self.reg("claudes"))
        self.assertEqual(self.sql("SELECT ambito, estado, n FROM claudes"), [("ninguno", "ninguno", 0)] * 2)

    def test_foto_dos_veces_no_duplica(self):
        self.iniciar()
        archivo = self.foto_json("A-datos.json", {
            "fecha": "2026-10-24",
            "apps": [{"app": "Google Chrome", "usos": 10, "categoria": "navegador"}, {"app": "Notas", "usos": None, "categoria": "otros"},
                     {"app": "Contoso CRM", "usos": 5, "categoria": "otros"}],
            "sitios": {"Perfil 1": [{"host": "mail.google.com", "visitas": 100, "categoria": "correo"},
                                    {"host": "https://x.com/abc/def?q=1", "visitas": 3, "categoria": "x"}],
                       "empresa": [{"host": "empresa", "visitas": 50, "categoria": "empresa"}],
                       "combinado": [{"host": "mail.google.com", "visitas": 120, "categoria": "correo"}]},
            "lanzadores": [{"emoji": "x", "nombre": "y", "destino": "z", "dato": "un texto"}],
            "no_encontrado": ["algo que no se halló"],
            "resumen": {"apps_escaneadas": 81, "ventana_sitios": ["2026-09-24", "2026-10-24"]}})
        r = self.reg("foto", archivo)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("foto A 2026-10-24: 6 filas cargadas", r.stdout)
        primera = self.sql("SELECT fecha, fuente, tipo, grupo, clave, valor, detalle FROM foto_semanal ORDER BY tipo, grupo, clave")
        self.assertEqual(primera, [
            ("2026-10-24", "A", "apps", "", "Google Chrome", 10.0, "navegador"), ("2026-10-24", "A", "apps", "", "empresa", 5.0, "empresa"),
            ("2026-10-24", "A", "resumen", "", "apps_escaneadas", 81.0, ""),
            ("2026-10-24", "A", "sitios", "Perfil 1", "mail.google.com", 100.0, "correo"),
            ("2026-10-24", "A", "sitios", "combinado", "mail.google.com", 120.0, "correo"),
            ("2026-10-24", "A", "sitios", "empresa", "empresa", 50.0, "empresa")])
        # la misma foto otra vez: mismas filas, sin duplicar
        r = self.reg("foto", archivo)
        self.assertIn("6 filas cargadas", r.stdout)
        self.assertEqual(self.sql("SELECT fecha, fuente, tipo, grupo, clave, valor, detalle FROM foto_semanal ORDER BY tipo, grupo, clave"), primera)
        # un archivo reescrito con otro valor reemplaza lo anterior
        with open(archivo, encoding="utf-8") as f:
            datos = json.load(f)
        datos["apps"][0]["usos"] = 11
        self.foto_json("A-datos.json", datos)
        self.reg("foto", archivo)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), [(6,)])
        self.assertEqual(self.sql("SELECT valor FROM foto_semanal WHERE clave = 'Google Chrome'"), [(11.0,)])
        # otra fuente se suma sin tocar a la primera
        b = self.foto_json("B-datos.json", {"fecha": "2026-10-24", "comandos_barra": {"/model": 10, "/cierre": 5}})
        self.reg("foto", b)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), [(8,)])
        self.reg("foto", b)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), [(8,)])
        volcado = self.volcado()
        for prohibido in ("https", "x.com", "un texto", "no se halló", "Contoso"):
            self.assertNotIn(prohibido, volcado)

    def test_foto_con_la_forma_probable_de_b_y_c(self):
        self.iniciar()
        b = self.foto_json("B-datos.json", {
            "fecha": "2026-10-24", "ventana_dias": 30,
            "mensajes_por_dia": {"2026-10-22": 120, "2026-10-23": 80}, "mensajes_por_hora": {"09": 40, "10": 60},
            "comandos_barra": {"/model": 10, "/kit-ejemplo:cierre": 5}, "bash_primera_palabra": [["git", 30], ["ls", 12]],
            "respuestas_cortas": {"va": 20, "ok": 10},
            "frases_cortas": [{"frase": "dale con eso por favor", "veces": 9}], "frases_mas_repetidas": {"hazlo directo": 3},
            "skills": {"via_comando": {"/kit-ejemplo:cierre": 5}, "via_herramienta": {"kit-ejemplo:cierre": 4}},
            "modelos": [{"modelo": "opus", "mensajes": 100, "sesiones": 3}],
            "botones_propuestos": [{"emoji": "x", "nombre": "va", "dato": "20 veces"}], "conclusiones": ["texto largo de una conclusión"]})
        r = self.reg("foto", b)
        self.assertEqual(r.returncode, 0, r.stderr)
        cl = {(t, g, c): v for t, g, c, v in self.sql("SELECT tipo, grupo, clave, valor FROM foto_semanal WHERE fuente = 'B'")}
        self.assertEqual(cl[("mensajes_por_dia", "", "2026-10-22")], 120.0)
        self.assertEqual(cl[("comandos_barra", "", "/kit-ejemplo:cierre")], 5.0)
        self.assertEqual(cl[("bash_primera_palabra", "", "git")], 30.0)
        self.assertFalse([k for k in cl if k[0] == "respuestas_cortas"])   # lo que escribes, aunque sea corto, no entra
        self.assertEqual(cl[("skills", "via_comando", "/kit-ejemplo:cierre")], 5.0)
        self.assertEqual(cl[("modelos", "mensajes", "opus")], 100.0)
        self.assertEqual(cl[("modelos", "sesiones", "opus")], 3.0)
        volcado = self.volcado()
        for prohibido in ("dale con eso", "hazlo directo", "conclusión", "frase"):
            self.assertNotIn(prohibido, volcado)
        c = self.foto_json("C-datos.json", {
            "fecha": "2026-10-24", "tiempo_por_app_min": {"Terminal": 1200, "Google Chrome": 900},
            "franjas": [{"franja": "manana", "app": "Terminal", "minutos": 300}], "capturas_por_dia": {"2026-10-20": 3},
            "zsh_primera_palabra": {"git": 400}, "carpetas_por_categoria": {"documentos": 12}, "archivos_recientes": {"informe.docx": 3},
            "horas_activas": [0, 0, 3, 5], "monitor_externo": True})
        r = self.reg("foto", c)
        self.assertEqual(r.returncode, 0, r.stderr)
        cc = {(t, g, c_): v for t, g, c_, v in self.sql("SELECT tipo, grupo, clave, valor FROM foto_semanal WHERE fuente = 'C'")}
        self.assertEqual(cc[("tiempo_por_app_min", "", "Terminal")], 1200.0)
        self.assertEqual(cc[("franjas", "manana", "Terminal")], 300.0)
        self.assertEqual(cc[("zsh_primera_palabra", "", "git")], 400.0)
        self.assertEqual(cc[("horas_activas", "", "3")], 5.0)
        self.assertFalse([k for k in cc if k[0] in ("carpetas_por_categoria", "archivos_recientes")])   # carpetas y archivos no entran
        self.assertNotIn("informe.docx", self.volcado())

    def test_foto_con_error_nunca_es_ruidosa(self):
        self.iniciar()
        r = self.reg("foto", os.path.join(self.raiz, "no-existe.json"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("no se pudo", r.stdout)
        roto = os.path.join(self.raiz, "X-datos.json")
        with open(roto, "w") as f:
            f.write("{esto no es json")
        r = self.reg("foto", roto)
        self.assertEqual(r.returncode, 0)
        self.assertIn("no se pudo", r.stdout)
        r = self.reg("foto")
        self.assertEqual(r.returncode, 0)
        texto = " ".join(self.lineas_log())
        self.assertIn("foto FileNotFoundError: ENOENT", texto)
        self.assertIn("foto JSONDecodeError", texto)
        self.assertIn("foto Uso", texto)
        self.assertNotIn(self.raiz, texto)   # el log no lleva rutas
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), [(0,)])

    def test_limpiar_borra_lo_viejo_y_deja_los_resumenes(self):
        self.iniciar()
        ahora = int(time.time())
        v120, v100, v91, v89, v1 = (mediodia(ahora - d * DIA) for d in (120, 100, 91, 89, 1))
        self.sembrar("INSERT INTO toques (t, boton, app, ok, permiso) VALUES (?, ?, 'Terminal', ?, NULL)",
                     [(v120, "cap-area", 1), (v100, "cap-area", 1), (v100 + 60, "ir", 0), (v91, "wifi", 1), (v89, "wifi", 1), (v1, "ir", 1)])
        self.sembrar("INSERT INTO app_al_frente (t, app, hasta) VALUES (?, ?, ?)", [(v120, "Terminal", v120 + 600), (v100, "Spotify", v100), (v89, "Notas", v89), (v1, "Terminal", v1)])
        self.sembrar("INSERT INTO claudes (t, ambito, estado, n) VALUES (?, 'personal-separado', 'trabajando', ?)", [(v120, 2), (v91, 1), (v89, 3), (v1, 1)])
        self.sembrar("INSERT INTO foto_semanal (fecha, fuente, tipo, grupo, clave, valor, detalle) VALUES ('2026-01-01', 'A', 'apps', '', 'Viejita', 7, '')", [()])
        with open(self.log, "w", encoding="utf-8") as f:   # un error de hace más de 90 días y otro de hoy
            f.write("2026-01-01T10:00:00 toque OperationalError: database is locked\n%s toque Uso\n" % time.strftime("%Y-%m-%dT%H:%M:%S"))
        r = self.reg("limpiar")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("borradas 8 filas (toques 4, app_al_frente 2, claudes 2)", r.stdout)   # 120, 100, 100+60, 91 / 120, 100 / 120, 91
        self.assertEqual([t for (t,) in self.sql("SELECT t FROM toques ORDER BY t")], [v89, v1])
        self.assertEqual([t for (t,) in self.sql("SELECT t FROM app_al_frente ORDER BY t")], [v89, v1])
        self.assertEqual([t for (t,) in self.sql("SELECT t FROM claudes ORDER BY t")], [v89, v1])
        self.assertEqual(self.sql("SELECT clave FROM foto_semanal WHERE fuente = 'A'"), [("Viejita",)])   # las fotos no se tocan
        # antes de borrar quedó la foto semanal de cada semana vieja
        semana = {c: v for (c, v) in self.sql("SELECT clave, valor FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? AND tipo = 'resumen'", domingo_de(v100))}
        self.assertEqual(semana["toques"], 2.0)
        self.assertEqual(semana["toques_fallo"], 1.0)
        botones = dict(self.sql("SELECT clave, valor FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? AND tipo = 'boton'", domingo_de(v100)))
        self.assertEqual(botones, {"cap-area": 1.0, "ir": 1.0})
        self.assertTrue(self.sql("SELECT 1 FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? AND tipo = 'app_min'", domingo_de(v120)))
        self.assertEqual(self.sql("SELECT valor FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? AND tipo = 'claudes' AND clave = 'maximo_a_la_vez'", domingo_de(v120)), [(2.0,)])
        self.assertEqual(self.lineas_log()[0][:10], time.strftime("%Y-%m-%d"))   # el error viejo se fue del log
        self.assertEqual(len(self.lineas_log()), 1)
        # repetirla no borra ni agrega nada
        fotos = self.sql("SELECT COUNT(*) FROM foto_semanal")
        r = self.reg("limpiar")
        self.assertIn("borradas 0 filas", r.stdout)
        self.assertIn("fotos semanales nuevas 0", r.stdout)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), fotos)
        self.assertEqual(self.sql("PRAGMA integrity_check"), [("ok",)])

    def test_claudes_lanza_limpiar_una_vez_por_semana(self):
        self.iniciar()
        marca = os.path.join(self.datos, ".ultima-limpieza")
        viejo = int(time.time()) - 200 * DIA
        self.sembrar("INSERT INTO toques (t, boton, app, ok) VALUES (?, 'a', 'b', 1)", [(viejo,)])
        self.silencioso(self.reg("claudes"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])   # la primera vez limpia
        self.assertTrue(os.path.exists(marca))
        self.assertEqual(self.modo(marca), 0o600)
        self.sembrar("INSERT INTO toques (t, boton, app, ok) VALUES (?, 'a', 'b', 1)", [(viejo,)])
        self.silencioso(self.reg("claudes"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(1,)])   # la marca es de hoy: no vuelve a limpiar
        hace_8 = time.time() - 8 * DIA
        os.utime(marca, (hace_8, hace_8))
        self.silencioso(self.reg("claudes"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])   # pasó una semana: limpia otra vez

    def test_base_bloqueada(self):
        self.iniciar()
        otro = sqlite3.connect(self.base, isolation_level=None)
        otro.execute("BEGIN EXCLUSIVE")
        try:
            for orden in (("toque", "cap-area", "Terminal", "ok"), ("app", "Terminal"), ("claudes",)):
                self.silencioso(self.reg(*orden))
            r = self.reg("estado")
            self.assertEqual(r.returncode, 0)
            self.assertIn("no se pudo", r.stdout)
            bloqueos = [l for l in self.lineas_log() if l.endswith("OperationalError: database is locked")]
            self.assertEqual({l.split()[1] for l in bloqueos}, {"toque", "app", "claudes", "estado"})
        finally:
            otro.execute("ROLLBACK")
            otro.close()
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])   # lo que no se pudo escribir se perdió, sin ruido
        self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))     # y en cuanto se libera, todo sigue
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(1,)])

    def test_carpeta_y_base_sin_permiso(self):
        self.iniciar()
        # 1) la carpeta ni se puede leer: ni se registra ni se puede anotar el error; sale 0 y en silencio
        os.chmod(self.datos, 0o000)
        try:
            for orden in (("toque", "cap-area", "Terminal", "ok"), ("app", "Terminal"), ("claudes",)):
                self.silencioso(self.reg(*orden))
            self.assertEqual(self.reg("foto", "x.json").returncode, 0)
        finally:
            os.chmod(self.datos, 0o700)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])
        # 2) la carpeta se puede leer pero no escribir: SQLite no puede crear su archivo temporal; el error sí se anota
        os.chmod(self.datos, 0o500)
        try:
            self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))
        finally:
            os.chmod(self.datos, 0o700)
        self.assertIn("toque OperationalError", " ".join(self.lineas_log()))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])
        # 3) la base es de solo lectura
        os.chmod(self.base, 0o400)
        try:
            self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))
        finally:
            os.chmod(self.base, 0o600)
        self.assertIn("attempt to write a readonly database", " ".join(self.lineas_log()))
        # 4) un enlace en lugar de la base: no se sigue
        os.remove(self.base)
        os.symlink(os.path.join(self.raiz, "otro.sqlite"), self.base)
        self.silencioso(self.reg("toque", "cap-area", "Terminal", "ok"))
        self.assertFalse(os.path.exists(os.path.join(self.raiz, "otro.sqlite")))

    def test_argumentos_mal_puestos_no_hacen_ruido_ni_guardan_el_texto(self):
        self.iniciar()
        for args in (("toque",), ("toque", "x", "y", "quizas"), ("toque", "x"), ("claro-que-no",), ("SECRETO una orden con contenido",), ()):
            self.silencioso(self.reg(*args))
        texto = "\n".join(self.lineas_log())
        self.assertIn("toque Uso", texto)
        self.assertIn("desconocida Uso", texto)
        self.assertNotIn("SECRETO", texto)
        self.assertNotIn("claro-que-no", texto)
        for linea in self.lineas_log():
            self.assertRegex(linea, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2} [a-z]+ [A-Za-z]+")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])

    def test_muchos_procesos_a_la_vez_no_pierden_filas_ni_dañan_la_base(self):
        self.iniciar()
        entorno = dict(os.environ, TB_USO_DATOS=self.datos, TB_USO_ESTADO=self.estado, TB_USO_ESPERA_MS="20000")
        procesos = []
        for i in range(24):
            procesos.append(subprocess.Popen(PY + [REGISTRAR, "toque", "boton-%d" % (i % 4), "Terminal", "ok" if i % 3 else "fallo", "Accesibilidad"],
                                             env=entorno, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
            if i % 4 == 0:
                procesos.append(subprocess.Popen(PY + [REGISTRAR, "app", "Terminal"], env=entorno, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
            if i % 6 == 0:
                procesos.append(subprocess.Popen(PY + [REGISTRAR, "claudes"], env=entorno, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        for p in procesos:
            salida, error = p.communicate(timeout=120)
            self.assertEqual((p.returncode, salida, error), (0, b"", b""))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(24,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM app_al_frente"), [(1,)])   # seis avisos a la vez de la misma app: una sola racha
        self.assertEqual(self.sql("SELECT COUNT(*) FROM claudes"), [(4,)])   # cuatro lecturas, cada una con su fila 'ninguno'
        self.assertEqual(self.sql("PRAGMA integrity_check"), [("ok",)])
        self.assertEqual(os.path.getsize(self.log), 0)   # nadie se topó con una base bloqueada

    def test_acentos_se_guardan_siempre_igual(self):
        self.iniciar()
        nfd = "Grabacio\u0301n de pantalla"
        nfc = "Grabaci\u00f3n de pantalla"
        self.assertNotEqual(nfd, nfc)
        self.silencioso(self.reg("app", nfd))
        self.silencioso(self.reg("app", nfc))   # es la misma app: no abre otra racha
        self.silencioso(self.reg("toque", "cap-area", nfd, "ok"))
        self.assertEqual(self.sql("SELECT app FROM app_al_frente"), [(nfc,)])
        self.assertEqual(self.sql("SELECT app FROM toques"), [(nfc,)])

    def test_si_el_nucleo_no_carga_tampoco_hay_ruido(self):
        self.iniciar()
        solo = os.path.join(self.raiz, "solo-el-guion")   # copia de registrar.py sin uso_nucleo.py al lado
        os.mkdir(solo)
        shutil.copy(REGISTRAR, os.path.join(solo, "registrar.py"))
        self.silencioso(self.correr(os.path.join(solo, "registrar.py"), "toque", "cap-area", "Terminal", "ok"))
        self.assertIn("importar ModuleNotFoundError", " ".join(self.lineas_log()))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM toques"), [(0,)])
        with open(os.path.join(solo, "uso_nucleo.py"), "w") as f:   # y con un núcleo que tiene un error de sintaxis
            f.write("esto no es python (\n")
        self.silencioso(self.correr(os.path.join(solo, "registrar.py"), "toque", "cap-area", "Terminal", "ok"))
        self.assertIn("importar SyntaxError", " ".join(self.lineas_log()))

    def test_estado_dice_integridad_y_conteos(self):
        self.iniciar()
        self.reg("toque", "a", "b", "ok")
        r = self.reg("estado")
        self.assertIn("integridad=ok", r.stdout)
        self.assertIn("toques=1", r.stdout)
        self.assertIn("carpeta 700", r.stdout)
        self.assertIn("base 600", r.stdout)


class PruebasFunciones(unittest.TestCase):
    def test_tiempo_por_app(self):
        raiz = tempfile.mkdtemp(prefix="tb-uso-")
        try:
            con = sqlite3.connect(os.path.join(raiz, "x.sqlite"))
            con.executescript(N.ESQUEMA)
            base = 1_000_000
            con.executemany("INSERT INTO app_al_frente (t, app, hasta) VALUES (?, ?, ?)", [
                (base, "A", base + 600),            # con avisos hasta +600; la siguiente racha empieza mucho después (la Mac durmió)
                (base + 36000, "B", base + 36000),   # sin avisos, la siguiente empieza a los 100 s
                (base + 36100, "A", base + 36100),   # sin avisos y es la última: se corta a 30 min
            ])
            res = N.tiempo_por_app(con, base, base + 10 * 86400, base + 10 * 86400)
            self.assertEqual(res["A"], (600 + N.PULSO_ESPERADO_S + N.TOPE_SIN_PULSO_S, 2))
            self.assertEqual(res["B"], (100, 1))
            # el tiempo nunca pasa del siguiente cambio
            con.execute("UPDATE app_al_frente SET hasta = t + 5000 WHERE id = 1")
            con.execute("DELETE FROM app_al_frente WHERE id IN (2, 3)")
            con.execute("INSERT INTO app_al_frente (t, app, hasta) VALUES (?, 'C', ?)", (base + 100, base + 100))
            res = N.tiempo_por_app(con, base, base + 10 * 86400, base + 10 * 86400)
            self.assertEqual(res["A"], (100, 1))
            con.close()
        finally:
            shutil.rmtree(raiz, ignore_errors=True)

    def test_reglas_de_extraccion(self):
        filas, omitidos = N.extraer_filas({
            "fecha": "2026-10-24",
            "dias": {"2026-10-20": 3, "2026-10-21": 5}, "hora": [1, 2], "banderas": {"activo": True},
            "comandos": {"/cierre": 4, "/Users/alguien/carpeta/archivo": 9, "https://sitio.com/pagina": 8, "persona@correo.com": 2,
                         "esto es una frase demasiado larga para ser un nombre": 3, "~/Documentos": 1},
            "grupos": {"Contoso Cliente": {"mail.google.com": 10, "otro.com": 5}},
            "pares": [["uno", 1], ["dos", 2]], "mixto": {"a": 1, "dentro": {"b": 2}}, "nan": {"x": float("nan")},
            "texto": "algo", "frases": {"hola que tal": 2}, "archivos": 164, "Notas": {"manana": 30},
            "top": {"informe.docx": 3, "Notas": 7, "foto.PNG": 1}})
        d = {(t, g, c): v for t, g, c, v, _ in filas}
        self.assertEqual(d[("dias", "", "2026-10-20")], 3.0)
        self.assertEqual(d[("hora", "", "1")], 2.0)
        self.assertEqual(d[("comandos", "", "/cierre")], 4.0)
        self.assertEqual(d[("grupos", "empresa", "empresa")], 15.0)   # todo lo de un grupo de la empresa se junta, sin detalle
        self.assertEqual(d[("pares", "", "dos")], 2.0)
        self.assertEqual(d[("mixto", "", "a")], 1.0)
        self.assertEqual(d[("mixto", "dentro", "b")], 2.0)
        self.assertEqual(d[("resumen", "", "archivos")], 164.0)     # una cifra suelta con nombre de campo sí entra
        self.assertEqual(d[("Notas", "", "manana")], 30.0)          # y una app llamada Notas no se confunde con texto libre
        self.assertEqual(d[("top", "", "Notas")], 7.0)
        self.assertFalse([k for k in d if k[0] == "top" and k[2] != "Notas"])   # los nombres de archivo no entran
        self.assertEqual(d[("banderas", "", "activo")], 1.0)        # un sí o no suelto entra como 1 o 0
        self.assertFalse([k for k in d if k[0] in ("nan", "texto", "frases")])
        self.assertEqual(len([k for k in d if k[0] == "comandos"]), 1)   # rutas, direcciones, correos y frases no entran
        self.assertGreaterEqual(omitidos, 8)

    def test_nombres(self):
        self.assertEqual(N.nombre_app("  Visual   Studio\tCode "), "Visual Studio Code")
        self.assertEqual(N.nombre_app("Grabación de pantalla"), "Grabación de pantalla")
        self.assertEqual(N.nombre_app("Globex Admin"), "empresa")
        self.assertEqual(N.nombre_app("http://x"), "otra")
        self.assertEqual(N.nombre_app(""), "")
        self.assertEqual(N.etiqueta_boton("musica-vol-mas"), "musica-vol-mas")
        self.assertEqual(N.etiqueta_boton("ir-lugar 2"), "ir-lugar_2")
        self.assertEqual(N.etiqueta_boton(""), "otro")
        self.assertEqual(N.permiso_normal("Operation not permitted en archivos"), "archivos")
        self.assertIsNone(N.permiso_normal("   "))


class PruebasReporte(Base):
    def preset(self):
        ruta = self.foto_json("preset.json", [
            {"type": "x", "actions": [{"action": "shellScript", "shellArguments": ["/ruta/acciones.sh", "cap-area"]}]},
            {"type": "y", "actions": [{"shellArguments": ["/ruta/acciones.sh", "ir"]}], "source": {"inline": "texto"}},
            {"type": "z", "actions": [{"shellArguments": ["/ruta/acciones.sh", "volumen-mas"]}, {"shellArguments": ["/ruta/acciones.sh", "brillo-mas"]}]},
            {"type": "w", "actions": [{"shellArguments": ["/ruta/acciones.sh", "nunca-1"]}, {"shellArguments": ["/ruta/acciones.sh", "nunca-2"]}]},
            {"type": "luz", "source": {"inline": "x"}, "shellArguments": ["/ruta/acciones.sh", "estado", "wifi"]}])
        return ruta

    def reporte(self, *args):
        r = self.correr(REVISAR, "--preset", self.preset(), *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_base_vacia(self):
        self.iniciar()
        texto = self.reporte()
        for titulo in ("## 1. Qué tan firme", "## 2. Botones", "## 3. Apps", "## 4. Botones que fallan", "## 5. Sesiones de Claude",
                       "## 6. Semanas anteriores", "## 7. Fotos cargadas", "## 8. Propuestas"):
            self.assertIn(titulo, texto)
        self.assertIn("1. **Encender el contador de toques.**", texto)
        self.assertIn("2. **Encender el registro de apps al frente.**", texto)
        self.assertIn("3. **Programar la lectura de Claudes cada 10 min.**", texto)
        self.assertIn("Todavía no hay toques registrados, así que aún no se sabe cuáles nunca se tocan (el preset trae 6 botones)", texto)   # la luz 'estado' no cuenta
        self.assertIn("Sin toques en la ventana.", texto)
        self.assertNotIn("Quitar o mover", texto)

    def test_con_poca_historia_no_propone_quitar_botones(self):
        self.iniciar()
        ahora = int(time.time())
        self.sembrar("INSERT INTO toques (t, boton, app, ok, permiso) VALUES (?, 'cap-area', 'Terminal', 1, NULL)", [(mediodia(ahora - 2 * DIA),), (ahora - 60,)])
        texto = self.reporte()
        self.assertRegex(texto, r"La base tiene [12] días de historia y se piden 14")
        self.assertIn("5 de 6 botones del preset no tuvieron un solo toque", texto)
        self.assertNotIn("Quitar o mover", texto)

    def test_sin_base_avisa(self):
        r = self.correr(REVISAR)
        self.assertEqual(r.returncode, 1)
        self.assertIn("registrar.py iniciar", r.stderr)
        self.assertFalse(os.path.exists(self.datos))

    def test_con_datos(self):
        self.iniciar()
        ahora = int(time.time())
        dia3, dia2 = mediodia(ahora - 3 * DIA), mediodia(ahora - 2 * DIA)
        toques = [(dia3 + i, "cap-area", "Terminal", 1, None) for i in range(20)]
        toques += [(dia3 + 100 + i, "ir", "Terminal", 0 if i < 3 else 1, "automatizacion" if i < 3 else None) for i in range(5)]
        toques += [(dia2 + i, "volumen-mas", "Spotify", 1, None) for i in range(4)]
        toques += [(dia2 + 50 + i, "brillo-mas", "Terminal", 0 if i < 2 else 1, None) for i in range(4)]
        toques += [(ahora - 20 * DIA, "cap-area", "Terminal", 1, None)]   # historia de más de 14 días
        self.sembrar("INSERT INTO toques (t, boton, app, ok, permiso) VALUES (?, ?, ?, ?, ?)", toques)
        self.sembrar("INSERT INTO app_al_frente (t, app, hasta) VALUES (?, ?, ?)", [
            (dia3, "Terminal", dia3 + 3 * 3600), (dia3 + 3 * 3600 + 120, "Google Chrome", dia3 + 3 * 3600 + 120 + 3600), (dia3 + 5 * 3600, "Spotify", dia3 + 5 * 3600)])
        self.sembrar("INSERT INTO claudes (t, ambito, estado, n) VALUES (?, ?, ?, ?)", [
            (dia3, "personal-separado", "trabajando", 2), (dia3, "empresa", "te-necesita", 1), (dia3 + 600, "personal-separado", "listo", 1)])
        a = self.foto_json("A-datos.json", {"fecha": "2026-10-24", "apps": [{"app": "Google Chrome", "usos": 4000, "categoria": "navegador"},
                                                                          {"app": "Terminal", "usos": 900, "categoria": "código"}]})
        self.assertIn("2 filas", self.reg("foto", a).stdout)
        texto = self.reporte()
        self.assertIn("| cap-area | 20 (", texto)
        self.assertIn("falta el permiso de Automatización (3)", texto)
        self.assertIn("| brillo-mas | 2 de 4 | sin permiso identificado (2) |", texto)
        self.assertIn("| Terminal | 3.0 h", texto)   # 3 h de avisos + 60 s de margen, redondeado a una décima
        self.assertIn("promedio", texto)
        self.assertIn("Foto A del 2026-10-24", texto)
        self.assertIn("Google Chrome: 4,000", texto)
        # propuestas numeradas, cada una con su dato
        self.assertRegex(texto, r"\n1\. \*\*[^\n]+Dato: [^\n]+Qué hacer: ")
        self.assertIn("Dar a MTMR el permiso de Automatización", texto)
        self.assertIn("Arreglar 'brillo-mas'", texto)
        self.assertIn("Quitar o mover a otra barra 2 botones sin uso", texto)
        self.assertIn("nunca-1, nunca-2", texto)
        self.assertIn("Barra propia para 'Terminal'", texto)
        self.assertIn("Dejar siempre a la vista los 3 botones más tocados", texto)
        self.assertNotIn("Encender el contador de toques", texto)
        # un reporte no escribe nada en la base
        antes = self.sql("SELECT COUNT(*) FROM foto_semanal")
        self.reporte()
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), antes)

    def test_salida_a_archivo_y_guardar_la_foto_semanal(self):
        self.iniciar()
        ahora = int(time.time())
        v20, v13 = mediodia(ahora - 20 * DIA), mediodia(ahora - 13 * DIA)
        self.sembrar("INSERT INTO toques (t, boton, app, ok, permiso) VALUES (?, ?, 'Terminal', 1, NULL)", [(v20, "cap-area"), (v20 + 5, "ir"), (v13, "ir")])
        destino = os.path.join(self.datos, "reporte.md")
        texto = self.correr(REVISAR, "--preset", self.preset(), "--guardar", "--salida", destino)
        self.assertEqual(texto.returncode, 0, texto.stderr)
        self.assertIn("fotos semanales nuevas", texto.stdout)
        self.assertEqual(self.modo(destino), 0o600)
        with open(destino, encoding="utf-8") as f:
            self.assertIn("Fotos semanales nuevas guardadas:", f.read())
        n1 = self.sql("SELECT COUNT(DISTINCT fecha) FROM foto_semanal WHERE fuente = 'semanal'")[0][0]
        self.assertGreaterEqual(n1, 2)
        self.assertEqual(self.sql("SELECT valor FROM foto_semanal WHERE fuente = 'semanal' AND fecha = ? AND tipo = 'resumen' AND clave = 'toques'", domingo_de(v20)), [(2.0,)])
        filas = self.sql("SELECT COUNT(*) FROM foto_semanal")
        self.correr(REVISAR, "--preset", self.preset(), "--guardar", "--salida", destino)   # repetirlo no duplica
        self.assertEqual(self.sql("SELECT COUNT(*) FROM foto_semanal"), filas)
        # la semana siguiente sale en el reporte como 'semana anterior'
        self.assertIn("Semana que termina el", self.reporte())

    def test_dias_fuera_de_rango(self):
        self.iniciar()
        r = self.correr(REVISAR, "--dias", "0")
        self.assertEqual(r.returncode, 2)


def medir(n=40):
    """Tiempo de pared de `registrar.py toque` con el intérprete obligatorio, en una base temporal. Solo imprime totales."""
    raiz = tempfile.mkdtemp(prefix="tb-uso-")
    datos = os.path.join(raiz, "datos")
    entorno = dict(os.environ, TB_USO_DATOS=datos)
    obligatorio = ["/usr/bin/python3", "-I", "-S", "-X", "pycache_prefix=" + CACHE]
    directo = ["/Library/Developer/CommandLineTools/usr/bin/python3", "-I", "-S", "-X", "pycache_prefix=" + CACHE]
    try:
        subprocess.run(PY + [REGISTRAR, "iniciar"], env=entorno, capture_output=True, check=True)

        def mide(nombre, cmd):
            ts = []
            for i in range(n + 3):
                a = time.perf_counter()
                subprocess.run(cmd, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if i >= 3:
                    ts.append((time.perf_counter() - a) * 1000)
            ts.sort()
            print("%-52s mediana %5.1f ms  mejor %5.1f  p90 %5.1f" % (nombre, ts[len(ts) // 2], ts[0], ts[int(len(ts) * 0.9)]))

        mide("intérprete obligatorio, python -c pass (piso)", obligatorio + ["-c", "pass"])
        mide("intérprete obligatorio, registrar.py toque", obligatorio + [REGISTRAR, "toque", "cap-area", "Terminal", "ok"])
        mide("intérprete obligatorio, registrar.py app (igual)", obligatorio + [REGISTRAR, "app", "Terminal"])
        if os.path.exists(directo[0]):
            mide("python de Command Line Tools directo, python -c pass", directo + ["-c", "pass"])
            mide("python de Command Line Tools directo, registrar.py toque", directo + [REGISTRAR, "toque", "cap-area", "Terminal", "ok"])
        print("carga de la Mac (1, 5 y 15 min): %.1f %.1f %.1f" % os.getloadavg())
    finally:
        if os.path.basename(raiz).startswith("tb-uso-"):
            shutil.rmtree(raiz, ignore_errors=True)


if __name__ == "__main__":
    if "--medir" in sys.argv:
        medir()
    else:
        unittest.main(verbosity=1)
