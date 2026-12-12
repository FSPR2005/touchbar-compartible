#!/usr/bin/python3
"""Sube o baja el brillo de la pantalla integrada con IOKit: no manda teclas y no pide Accesibilidad.

  brillo.py mas      sube un paso (1/16, como las teclas de brillo)
  brillo.py menos    baja un paso; nunca baja de 1/16 para no dejar la pantalla negra
  brillo.py ver      imprime el brillo actual (0 a 1)

Con BRILLO_SIMULAR=1 calcula y dice a qué valor iría, pero no escribe nada.
"""
import ctypes
import os
import sys

PASO = 1 / 16
MINIMO = 1 / 16


def abrir():
    iokit = ctypes.CDLL("/System/Library/Frameworks/IOKit.framework/IOKit")
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    iokit.IOServiceMatching.restype = ctypes.c_void_p
    iokit.IOServiceMatching.argtypes = [ctypes.c_char_p]
    iokit.IOServiceGetMatchingServices.argtypes = [ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    iokit.IOIteratorNext.argtypes = [ctypes.c_uint32]
    iokit.IOIteratorNext.restype = ctypes.c_uint32
    iokit.IOObjectRelease.argtypes = [ctypes.c_uint32]
    iokit.IODisplayGetFloatParameter.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float)]
    iokit.IODisplaySetFloatParameter.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_float]
    return iokit, cf.CFStringCreateWithCString(None, b"brightness", 0x08000100)


def pantallas(iokit):
    """Los servicios IODisplayConnect: uno por pantalla. Quien llama los suelta con IOObjectRelease."""
    it = ctypes.c_uint32(0)
    if iokit.IOServiceGetMatchingServices(0, iokit.IOServiceMatching(b"IODisplayConnect"), ctypes.byref(it)) != 0:
        raise OSError("IOKit no devolvió pantallas")
    servicios = []
    while True:
        s = iokit.IOIteratorNext(it.value)
        if not s:
            break
        servicios.append(s)
    iokit.IOObjectRelease(it.value)
    return servicios


def main(argv):
    if len(argv) != 1 or argv[0] not in ("mas", "menos", "ver"):
        sys.stderr.write(__doc__)
        return 2
    iokit, clave = abrir()
    try:
        servicios = pantallas(iokit)
    except OSError as error:
        sys.stderr.write("brillo: %s\n" % error)
        return 1
    leidas = 0
    try:
        for s in servicios:
            actual = ctypes.c_float(-1)
            if iokit.IODisplayGetFloatParameter(s, 0, clave, ctypes.byref(actual)) != 0:
                continue      # una pantalla externa sin control de brillo: se salta
            leidas += 1
            if argv[0] == "ver":
                print("%.4f" % actual.value)
                continue
            nuevo = actual.value + PASO if argv[0] == "mas" else actual.value - PASO
            nuevo = min(1.0, max(MINIMO, nuevo))
            if os.environ.get("BRILLO_SIMULAR") == "1":
                print("simulado: de %.4f a %.4f" % (actual.value, nuevo))
                continue
            if iokit.IODisplaySetFloatParameter(s, 0, clave, ctypes.c_float(nuevo)) != 0:
                sys.stderr.write("brillo: la pantalla no aceptó el cambio\n")
                return 1
    finally:
        for s in servicios:
            iokit.IOObjectRelease(s)
    if leidas == 0:
        sys.stderr.write("brillo: no encontré una pantalla con control de brillo\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
