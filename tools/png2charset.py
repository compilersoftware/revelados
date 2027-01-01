#!/usr/bin/env python3
"""Genera el binario de uno o varios juegos de caracteres a partir de directorios de PNG de 8x8.

  png2charset.py out.bin assets/gfx/udg assets/gfx/charset

Cada PNG es un carácter y se llama <código>-<nombre>.png (p. ej. 065-A.png): el código decimal
da el orden y el nombre es solo descriptivo. En cada directorio los códigos deben ser
consecutivos. Cada carácter son 8 bytes, uno por fila, sin atributos: el negro es el papel y
cualquier otro color es tinta, el formato de los UDG y del juego de caracteres de la ROM.

Los directorios se escriben uno detrás de otro, en el orden en que se dan. Viene del
png2charset.py de sokobIAn, que genera un .asm; aquí los bytes van directos a un binario.
"""
import argparse, os, re, sys

NAME = re.compile(r'^(\d+)-(.+)\.png$', re.I)


def png2char(png):
    from PIL import Image
    im = Image.open(png).convert('RGB')
    if im.size != (8, 8):
        sys.exit(f"{png}: debe ser 8x8 (es {im.size[0]}x{im.size[1]})")
    px = im.load()
    char = []
    for y in range(8):
        byte = 0
        for x in range(8):
            byte = (byte << 1) | (px[x, y] != (0, 0, 0))
        char.append(byte)
    return char


def charset(dir):
    """Los bytes de los caracteres de un directorio, en el orden de sus códigos."""
    chars = {}                               # código -> fichero
    for f in os.listdir(dir):
        if not f.lower().endswith('.png'):
            continue
        m = NAME.match(f)
        if not m:
            sys.exit(f"{dir}/{f}: el nombre debe ser <código>-<nombre>.png")
        code = int(m.group(1))
        if code in chars:
            sys.exit(f"{dir}/{f}: código {code} repetido (ya está en {chars[code]})")
        chars[code] = f
    if not chars:
        sys.exit(f"{dir}: no hay ningún PNG")
    codes = sorted(chars)
    missing = sorted(set(range(codes[0], codes[-1] + 1)) - set(codes))
    if missing:
        sys.exit(f"{dir}: faltan los códigos {', '.join(map(str, missing))}")
    return bytes(b for code in codes for b in png2char(os.path.join(dir, chars[code])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('dirs', nargs='+')
    a = ap.parse_args()
    data = b''.join(charset(d) for d in a.dirs)
    with open(a.out, 'wb') as f:
        f.write(data)


if __name__ == '__main__':
    main()
