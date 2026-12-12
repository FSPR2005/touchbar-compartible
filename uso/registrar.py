#!/usr/bin/python3
"""Registro local de uso de la Touch Bar. Solo conteos y nombres cortos; nunca contenido. Detalle: datos/LEEME.md.

  registrar.py toque <boton> <app|-> ok|fallo [permiso]   un toque de la barra (acciones.sh, en segundo plano)
  registrar.py app <nombre>                               la app que pasó al frente (el guion del muñequito)
  registrar.py claudes                                    cuántas sesiones de Claude hay y en qué estado
  registrar.py foto <archivo.json>                        carga un análisis (A, B, C...) como foto; repetirlo no duplica
  registrar.py limpiar                                    borra lo crudo de más de 90 días (los resúmenes se quedan)
  registrar.py iniciar | estado                           crea la base | muestra integridad y conteos

Siempre sale con 0: si algo falla, lo anota en datos/errores.log (hora y tipo de error) y no estorba a quien lo llamó.
Se corre así (el código vive en uso_nucleo.py para que Python lo tenga ya compilado):
  /usr/bin/python3 -I -S -X pycache_prefix=$HOME/Library/Caches/com.apple.python registrar.py <orden> ...
"""
import os
import sys

try:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))   # al final: nada de esta carpeta puede tapar a la biblioteca estándar
    import uso_nucleo
except BaseException as error:   # el núcleo no carga (archivo borrado o con un error): la barra no debe enterarse
    try:
        datos = os.environ.get("TB_USO_DATOS") or os.path.join(os.path.expanduser("~"), "touchbar", "datos")
        if os.path.isdir(datos):
            import time
            fd = os.open(os.path.join(datos, "errores.log"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            os.write(fd, ("%s importar %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), type(error).__name__)).encode("utf-8"))
            os.close(fd)
    except BaseException:
        pass
    os._exit(0)

uso_nucleo.principal(sys.argv[1:])
