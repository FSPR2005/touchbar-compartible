"""Lo común de ensayo_cortes_v3.py y ensayo_casos_v3.py: el HOME falso (lo arma home_falso_v3.sh), la foto de lo que importa, correr un script con ese HOME y
las comprobaciones de después. Nada de esto toca lo real: todas las rutas salen de la carpeta del HOME falso (hf-… o home-falso…)."""
import hashlib
import os
import re
import signal
import stat
import subprocess
import time

SHA_REV2 = "2a6277585b9759d994f1749015e01d2781a044d6ae1c946431d6f1bf37314a9b"   # el preset de la v2 revisión 2 (el instalado hoy)
SHA_V3 = "2b8f3b7520ade852bab8ff18c14eff341e63273be14e212100335d8623ca9309"     # items-v3.json (2026-11-10, con el botón 🎯 Goal)
# los seis archivos de v3/ a los que actualizar-a-v3.sh pone candado y huella (relativos a v3/)
ARCHIVOS_V3 = ("acciones.sh", "claude-barra.py", "sesion-claude.py", "ram.py", "pegar.applescript", "prompts/goal.md")
LINEAS_V2 = 13                      # líneas del manifiesto con la v2 revisión 2
LINEAS_V3 = LINEAS_V2 + len(ARCHIVOS_V3)   # y con la v3 puesta: 19
SHA_V1 = "20de87e14a3d1fe16ad45a24bcd46cabbf2dedc4e314587489b6ae52863f2f17"
SHA_REV11 = "3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658"


def sha(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Ensayo:
    def __init__(self, falso, armar):
        self.falso = falso
        self.armar = armar
        self.FT = falso + "/touchbar"
        self.V = self.FT + "/mtmr/color/v3"
        self.ITEMS = falso + "/Library/Application Support/MTMR/items.json"
        self.MANIF = self.FT + "/instalador/instalado.sha256"
        self.PAUSA = self.FT + "/instalador/siempre/PAUSA"
        self.RESPALDOS = self.V + "/respaldos"
        self.ESTADO = self.RESPALDOS + "/ULTIMO-APLICADO.txt"
        self.ACTUALIZAR = self.V + "/actualizar-a-v3.sh"
        self.REGRESAR = self.V + "/regresar-a-v2.sh"
        self.TMP_ITEMS = self.ITEMS + ".v3-nuevo"
        self.TMP_MANIF = self.MANIF + ".v3-nuevo"
        self.ARCHIVOS_V3 = [self.V + "/" + f for f in ARCHIVOS_V3]
        self.CLAVES = [self.ITEMS, self.MANIF, self.FT + "/scripts/ram.py", self.FT + "/scripts/claude-barra.py", self.FT + "/mtmr/color/acciones.sh",
                       self.FT + "/mtmr/color/forzar.sh", self.FT + "/mtmr/color/brillo.py", self.FT + "/mtmr/color/v2/acciones.sh",
                       self.FT + "/mtmr/color/v2/sesion-claude.py", self.V + "/items-v3.json"] + self.ARCHIVOS_V3
        self.CARPETAS = [falso + "/Library/Application Support/MTMR", self.FT + "/instalador"]
        self.entorno = dict(os.environ, HOME=falso, TMPDIR=falso + "/tmp")

    # ---- el HOME falso
    def armar_home(self):
        r = subprocess.run(["/bin/sh", self.armar, self.falso], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit("no pude armar el HOME falso: " + r.stdout + r.stderr)

    def foto(self):
        """Permisos, candado y huella de los 16 archivos que importan, y lo que hay en las carpetas donde se dejan los temporales."""
        filas = []
        for ruta in self.CLAVES:
            rel = ruta[len(self.falso):]
            try:
                st = os.lstat(ruta)
            except FileNotFoundError:
                filas.append((rel, "AUSENTE", False, "-"))
                continue
            filas.append((rel, stat.filemode(st.st_mode), bool(st.st_flags & stat.UF_IMMUTABLE), sha(ruta)[:12] if stat.S_ISREG(st.st_mode) else "-"))
        for c in self.CARPETAS:
            filas.append((c[len(self.falso):] + "/", tuple(sorted(os.listdir(c)))))
        return filas

    def diferencias(self, antes, despues):
        return ["%s -> %s" % (a, d) for a, d in zip(antes, despues) if a != d]

    # ---- correr un script con ese HOME
    def correr(self, script, args=(), entorno=None, matar_en=None, matar_ms=None, matar_cuando=None, limite=30.0):
        """Corre un script con el HOME falso. Con matar_en=N lo mata (kill -9, a todo su grupo) justo después de leer la línea N de su salida; con matar_ms=T, a los T ms
        de empezar; con matar_cuando=<ruta>, en cuanto exista esa ruta. Devuelve un diccionario: salida, código, líneas, si se cortó y el tamaño de lo vigilado."""
        env = dict(self.entorno, **(entorno or {}))
        p = subprocess.Popen(["/bin/sh", script] + list(args), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        lineas, cortado, tam, salida = 0, False, None, []

        def matar():
            # En macOS, killpg a un grupo cuyo único proceso ya terminó o está terminando da EPERM (PermissionError), no ESRCH (comprobado el 2026-11-10:
            # un zombi sin recoger da EPERM; y un `sh -c 'echo a; echo b'` matado justo después de leer su última línea dio EPERM en 1492 de 1500 intentos,
            # con poll() todavía en None en algunos y el código 0 un instante después). Fue lo que tumbó el ensayo del 2026-10-27 (corte a los 1360 ms, con
            # el script ya terminado a los ~1200) y el primero del 2026-11-10 (regresar cortado tras su línea 39, cuando ya salía). Por eso: si ya terminó,
            # no se corta; si killpg da EPERM, se espera hasta 2 s a que termine solo ('ya había terminado'); si no termina, se mata por pid.
            nonlocal cortado
            if p.poll() is not None:
                return
            try:
                os.killpg(p.pid, signal.SIGKILL)
                cortado = True
            except ProcessLookupError:
                pass
            except PermissionError:
                try:
                    p.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    os.kill(p.pid, signal.SIGKILL)   # sigue vivo de verdad: se mata el script por pid (si esto también falla, el error se ve)
                    cortado = True
        if matar_en is not None:
            for linea in p.stdout:
                salida.append(linea)
                lineas += 1
                if lineas >= matar_en:
                    matar()
                    break
        elif matar_ms is not None:
            time.sleep(matar_ms / 1000.0)
            matar()
        elif matar_cuando is not None:
            t0 = time.monotonic()
            while p.poll() is None and time.monotonic() - t0 < limite:
                if os.path.exists(matar_cuando):
                    matar()
                    try:
                        tam = os.stat(matar_cuando).st_size
                    except OSError:
                        tam = None
                    break
        resto = p.communicate()[0]
        p.wait()
        salida.append(resto)
        texto = "".join(salida)
        return {"salida": texto, "codigo": p.returncode, "lineas": lineas if matar_en is not None else texto.count("\n"), "cortado": cortado, "tam": tam}

    def actualizar(self, aplicar=True, **kw):
        return self.correr(self.ACTUALIZAR, ["--aplicar"] if aplicar else [], **kw)

    def regresar(self, aplicar=True, **kw):
        return self.correr(self.REGRESAR, ["--aplicar"] if aplicar else [], **kw)

    # ---- comprobaciones
    def shasum_ok(self):
        r = subprocess.run(["/bin/sh", "-c", 'cd / && /usr/bin/shasum -a 256 -c "$0"', self.MANIF], capture_output=True, text=True)
        return r.returncode == 0, r.stdout.count(": OK"), r.stdout.count("FAILED") + r.stdout.count("No such file")

    def preset_integro(self):
        """El preset instalado es completo: el de la v2 revisión 2 o el de la v3, nunca otra cosa (nunca cortado). Devuelve un texto de problema, o None."""
        try:
            h = sha(self.ITEMS)
        except OSError as e:
            return "el preset instalado no se puede leer: %s" % e
        if h not in (SHA_REV2, SHA_V3):
            return "el preset instalado quedó distinto de la v2 y de la v3: huella %s, %d bytes" % (h[:12], os.path.getsize(self.ITEMS))
        return None

    def manifiesto_integro(self):
        """El manifiesto está completo: sus 13 líneas de antes o las 19 nuevas, cada una con huella y ruta."""
        try:
            lineas = open(self.MANIF, encoding="utf-8").read().split("\n")
        except OSError as e:
            return "el manifiesto no se puede leer: %s" % e
        if lineas and lineas[-1] == "":
            lineas = lineas[:-1]
        if len(lineas) not in (LINEAS_V2, LINEAS_V3) or not all(re.fullmatch(r"[0-9a-f]{64}  /.+", l) for l in lineas):
            return "el manifiesto quedó cortado o raro: %d líneas" % len(lineas)
        return None

    def regresar_y_comparar(self, antes, etiqueta, revisar_integridad=True):
        """Lo que se exige después de cualquier corte: 1) el preset y el manifiesto están completos (si revisar_integridad); 2) regresar-a-v2.sh --aplicar deja todo
        como estaba (la foto de antes) y shasum -c en OK. Devuelve una lista de problemas (vacía si todo bien)."""
        problemas = []
        if revisar_integridad:
            for revisa in (self.preset_integro, self.manifiesto_integro):
                p = revisa()
                if p:
                    problemas.append(p)
        r = self.regresar()
        despues = self.foto()
        ok_man, n_ok, _ = self.shasum_ok()
        sin_estado = "no hay nada que regresar" in r["salida"]
        if despues != antes:
            problemas.append("regresar no dejó todo como estaba: " + "; ".join(self.diferencias(antes, despues)))
        if not ok_man:
            problemas.append("shasum -c del manifiesto no da OK en todas las líneas (%d en OK)" % n_ok)
        if r["codigo"] != 0 and not sin_estado:
            problemas.append("regresar salió con %d: %s" % (r["codigo"], " | ".join(r["salida"].strip().splitlines()[-4:])))
        return problemas
