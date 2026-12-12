"""Lista, sin imprimir los íconos en base64, cada botón de un items-v2.json con su ancho, su tipo y la acción que llama (también los de los paneles).
Uso: /usr/bin/python3 -I -S acciones_items.py <items-v2.json>"""
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
P = "__CASA__/touchbar/mtmr/color/v2/"
def recorre(lst, pref):
    for i, it in enumerate(lst):
        ruta = pref + str(i)
        acc = []
        for a in it.get("actions", []):
            if a.get("action") == "shellScript":
                acc.append("%s: %s %s" % (a.get("trigger"), a.get("executablePath", "").replace(P, "v2/"), " ".join(a.get("shellArguments", [])).replace(P, "v2/")))
            else:
                acc.append("%s: %s" % (a.get("trigger"), a.get("action")))
        print("%-9s %-24s w=%-4s %-22s %s" % (ruta, it.get("type"), it.get("width", "-"), (it.get("title", "") or "")[:20].replace("\n", " "), " | ".join(acc)))
        if it.get("type") == "group":
            recorre(it.get("items", []), ruta + ".")
recorre(d, "")
