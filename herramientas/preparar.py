#!/usr/bin/python3
"""Arma la copia instalable de este repo en ~/touchbar, con las rutas de esta Mac y las huellas recalculadas.

Por qué hace falta: los presets de MTMR y los guiones llevan rutas absolutas (MTMR no expande ~ en los argumentos de un
shellScript), y los scripts de instalación revisan la huella sha256 de cada preset y de cada script antes de tocar nada. En el
repo, la casa de la Mac va escrita como un marcador (dos guiones bajos, CASA y dos guiones bajos). Este programa:

  1. copia el repo (sin .git) a ~/touchbar, que no debe existir;
  2. cambia el marcador por tu HOME en todos los archivos de texto;
  3. cambia cada huella sha256 que apunta a un archivo del repo por la huella que ese archivo tiene en la copia (y repite,
     porque cambiar una huella cambia la huella del archivo que la trae), igual con los prefijos sueltos de 16, 12 y 8;
  4. revisa que no quede el marcador y que toda huella de 64 de un script apunte a un archivo de la copia.

Uso:  /usr/bin/python3 -I herramientas/preparar.py            arma ~/touchbar (se niega si ya existe)
      /usr/bin/python3 -I herramientas/preparar.py --revisar  solo revisa el repo (marcador y huellas), sin escribir nada

No instala nada, no abre MTMR y no toca ~/Library. Para ensayar sin tu HOME real: HOME=/ruta/de/prueba /usr/bin/python3 -I ...
Solo biblioteca estándar; autocontenido (corre con -I).
"""
import hashlib
import os
import re
import shutil
import sys

MARCADOR = "__" + "CASA" + "__"          # armado por partes para que este archivo no se cambie a sí mismo
DESTINO_RELATIVO = "touchbar"            # los scripts usan $HOME/touchbar: no se puede elegir otra carpeta
NO_COPIAR = {".git", "__pycache__", ".DS_Store"}
# Huellas de 64 que los scripts traen a propósito sin que sean de un archivo del repo:
EXTERNAS = {
    "cf0b1b8cb9d6758cd0b69d2c4c5f9f1a067416126a7daa76a8d94fea8189d608",   # MTMR-0.27.dmg (instalar.sh, igual al cask de Homebrew)
    "3a72686a7792bca5a08bd0187f07618edaeb03c3d8b0173e95b87a7ba4753658",   # preset de la v2 revisión 1.1 (historia; no se incluye)
}
RE_HUELLA = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
RE_CASA_SEGURA = re.compile(r"/[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")


def raiz_repo():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def recorrer(raiz):
    for d, sub, fs in os.walk(raiz):
        sub[:] = sorted(s for s in sub if s not in NO_COPIAR)
        for f in sorted(fs):
            if f not in NO_COPIAR:
                yield os.path.relpath(os.path.join(d, f), raiz)


def es_texto(rel):
    return not rel.endswith((".png", ".gif", ".jpg", ".icns", ".dmg"))


def huella(ruta):
    with open(ruta, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read()


def escribir(ruta, texto):
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)


def token(h):
    return re.compile(r"(?<![0-9a-f])" + h + r"(?![0-9a-f])")


def huellas_sueltas(raiz):
    """Huellas de 64 que no son de ningún archivo del árbol. En los .md se toleran (son registros de ensayos)."""
    conocidas = {huella(os.path.join(raiz, r)) for r in recorrer(raiz)}
    sueltas = []
    for r in recorrer(raiz):
        if not es_texto(r) or r.endswith(".md"):
            continue
        for h in sorted(set(RE_HUELLA.findall(leer(os.path.join(raiz, r))))):
            if h not in conocidas and h not in EXTERNAS:
                sueltas.append((r, h))
    return sueltas


def remapear(raiz, mapa):
    """mapa: huella vieja -> rutas. Cambia cada huella vieja por la actual de su archivo, hasta que nada cambie."""
    rels = list(recorrer(raiz))
    textos = {r: leer(os.path.join(raiz, r)) for r in rels if es_texto(r)}
    actual = {h: rs for h, rs in mapa.items() if rs}
    vistas = set(actual)
    for _ in range(50):
        hubo = False
        for h, rs in list(actual.items()):
            nuevas = {huella(os.path.join(raiz, r)) for r in rs}
            if len(nuevas) != 1:
                sys.exit("ERROR: la huella %s… era de %s y esos archivos ya no son iguales entre sí" % (h[:12], ", ".join(rs)))
            n = nuevas.pop()
            if n == h:
                continue
            otras = [x for x in vistas if x != h]
            for r, t in textos.items():
                t2, k = token(h).subn(n, t)
                for largo in (16, 12, 8):
                    if not any(o[:largo] == h[:largo] for o in otras):
                        t2, k2 = token(h[:largo]).subn(n[:largo], t2)
                        k += k2
                if k:
                    textos[r] = t2
                    escribir(os.path.join(raiz, r), t2)
            del actual[h]
            actual[n] = rs
            vistas.add(n)
            hubo = True
        if not hubo:
            return
    sys.exit("ERROR: las huellas no se acomodan (¿dos archivos que traen la huella uno del otro?)")


def revisar_repo(origen):
    problemas = 0
    sueltas = huellas_sueltas(origen)
    for r, h in sueltas:
        print("  huella sin archivo en el repo: %s… en %s" % (h[:12], r))
    problemas += len(sueltas)
    return problemas


def main(argv):
    origen = raiz_repo()
    if argv == ["--revisar"]:
        n = revisar_repo(origen)
        print("Repo revisado: %s" % ("sin problemas" if n == 0 else "%d problema(s)" % n))
        return 1 if n else 0
    if argv:
        print(__doc__)
        return 2

    casa = os.path.expanduser("~")
    if not RE_CASA_SEGURA.fullmatch(casa) or casa == "/":
        print("ERROR: tu HOME (%r) tiene caracteres que romperían los presets (solo letras, números, . _ - y /)." % casa)
        return 1
    destino = os.path.join(casa, DESTINO_RELATIVO)
    if os.path.lexists(destino):
        print("ERROR: ya existe %s. No lo piso: si es una instalación vieja, desinstálala y muévela antes." % destino)
        return 1
    if os.path.realpath(origen) == os.path.realpath(destino):
        print("ERROR: el repo está en %s; clónalo en otra carpeta y corre esto desde ahí." % destino)
        return 1

    print("Revisando el repo (%s)…" % origen)
    if revisar_repo(origen):
        print("ERROR: hay huellas que no apuntan a ningún archivo; arréglalas antes de preparar.")
        return 1

    rels = list(recorrer(origen))
    mapa = {}
    for r in rels:
        mapa.setdefault(huella(os.path.join(origen, r)), []).append(r)

    os.makedirs(destino, mode=0o755)
    con_marcador = 0
    for r in rels:
        src = os.path.join(origen, r)
        dst = os.path.join(destino, r)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)        # solo el contenido (ni banderas ni fechas)
        shutil.copymode(src, dst)
        if es_texto(r):
            t = leer(dst)
            if MARCADOR in t:
                escribir(dst, t.replace(MARCADOR, casa))
                con_marcador += 1
    remapear(destino, mapa)

    quedan = [r for r in recorrer(destino) if es_texto(r) and MARCADOR in leer(os.path.join(destino, r))]
    sueltas = huellas_sueltas(destino)
    for r in quedan:
        print("  ERROR: quedó el marcador en %s" % r)
    for r, h in sueltas:
        print("  ERROR: huella sin archivo en la copia: %s… en %s" % (h[:12], r))
    if quedan or sueltas:
        print("La copia en %s quedó a medias: bórrala (rm -rf con la ruta literal) y revisa el repo." % destino)
        return 1
    print("Listo: %s (%d archivos; %d con rutas de esta Mac; huellas recalculadas)." % (destino, len(rels), con_marcador))
    print("Sigue el LEEME.md de la raíz: bajar MTMR 0.27, instalar.sh (sin --aplicar primero) y los pasos en orden.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
