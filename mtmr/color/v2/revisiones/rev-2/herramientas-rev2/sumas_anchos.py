"""Suma independiente de los anchos de cada barra y panel de un items-v2.json, con el modelo medido en la foto real de la v1:
bisel visible = width - 2; 8 pt entre botones de la izquierda (y de un panel); el centro empieza 8 pt despues del ultimo de la izquierda; 1 pt entre los del centro;
el boton `close` mide 30 pt (TouchBarController.swift:116)."""
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
SEP_IZQ, SEP_CENTRO, ANCHO = 8, 1, 1085
def w(it):
    if it.get("type") == "close":
        return 30
    return it["width"]
def principal(lst):
    izq = [it for it in lst if it.get("align") == "left"]
    cen = [it for it in lst if it.get("align") == "center"]
    sumaI = sum(w(i) for i in izq) + SEP_IZQ * (len(izq) - 1)
    inicio_centro = sumaI + SEP_IZQ
    sumaC = sum(w(i) for i in cen) + SEP_CENTRO * (len(cen) - 1)
    fin = inicio_centro + sumaC
    print("principal: izquierda %d botones = %s + %d x %d = %d; el centro empieza en %d; %d botones del centro = %s + %d x %d = %d; fin = %d de %d (hueco %d)" % (
        len(izq), "+".join(str(w(i)) for i in izq), len(izq) - 1, SEP_IZQ, sumaI, inicio_centro, len(cen), "+".join(str(w(i)) for i in cen), len(cen) - 1, SEP_CENTRO, sumaC, fin, ANCHO, ANCHO - fin))
    # el bisel visible del ultimo termina 1 pt antes
    return fin
def panel(nombre, hijos):
    n = len(hijos)
    suma = sum(w(i) for i in hijos) + SEP_IZQ * (n - 1)
    print("%-16s %2d botones = %s + %d x %d = %d de %d (hueco %d)" % (nombre, n, "+".join(str(w(i)) for i in hijos), n - 1, SEP_IZQ, suma, ANCHO, ANCHO - suma))
    return suma
fines = {"principal": principal(d)}
def recorre(lst, pref):
    for it in lst:
        if it.get("type") == "group":
            nombre = (pref + "/" if pref else "") + (it["title"].split()[-2] if it["title"].endswith("▸") else it["title"])
            fines[nombre] = panel(nombre, it["items"])
            recorre(it["items"], nombre)
recorre(d, "")
malos = [k for k, v in fines.items() if v != ANCHO]
print("TODAS suman %d" % ANCHO if not malos else "NO SUMAN %d: %s" % (ANCHO, malos))
