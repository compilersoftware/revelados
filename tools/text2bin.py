#!/usr/bin/env python3
"""Convierte un texto de Revelados (UTF-8) en los bytes que muestra el visor del juego.

  text2bin.py assets/texts/01.txt build/texts/01.bin

El visor (líneas 9600-9660 del listado BASIC) imprime los bytes uno detrás de otro con
PRINT AT y CHR$, de la columna 4 a la 31 (28 caracteres por fila), y para en el 255. El texto
no tiene saltos de línea: cada fila de la pantalla es una línea del fichero, que aquí se rellena
con espacios hasta 28 caracteres (menos la última), así que los espacios del final no hacen
falta. Así se ve en el fichero tal y como sale en la pantalla, con el justificado y los
guiones del original.

Las letras acentuadas y la eñe son UDG (assets/gfx/udg): á=A é=B í=C ó=D ú=E ñ=F. El resto
tiene que ser ASCII imprimible (32-126). Al final se añade el 255. El visor empieza en la fila 3
y no comprueba dónde acaba, así que un texto no puede pasar de 19 líneas (hasta la fila 21).
"""
import argparse, sys

WIDTH = 28
ROWS = 19          # de la fila 3 a la 21: el visor no lo comprueba y en la 22 daría error
END = 255
UDG = {'á': 0x90, 'é': 0x91, 'í': 0x92, 'ó': 0x93, 'ú': 0x94, 'ñ': 0x95}


def text2bin(path):
    with open(path, encoding='utf-8') as f:
        lines = f.read().split('\n')
    while lines and lines[-1].strip() == '':
        lines.pop()
    if not lines:
        sys.exit(f"{path}: el texto está vacío")
    if len(lines) > ROWS:
        sys.exit(f"{path}: el texto tiene {len(lines)} líneas (máximo {ROWS})")
    out = bytearray()
    for n, line in enumerate(lines, 1):
        if len(line) > WIDTH:
            sys.exit(f"{path}:{n}: la línea tiene {len(line)} caracteres (máximo {WIDTH})")
        if n < len(lines):
            line = line.ljust(WIDTH)
        for c in line:
            if c in UDG:
                out.append(UDG[c])
            elif ' ' <= c <= '~':
                out.append(ord(c))
            else:
                sys.exit(f"{path}:{n}: carácter no válido {c!r} (solo ASCII, áéíóú y ñ)")
    return bytes(out) + bytes([END])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('src'); ap.add_argument('out')
    a = ap.parse_args()
    data = text2bin(a.src)
    with open(a.out, 'wb') as f:
        f.write(data)


if __name__ == '__main__':
    main()
