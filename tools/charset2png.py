#!/usr/bin/env python3
"""Convierte caracteres de 8x8 (UDG o juego de caracteres) a PNG, uno por carácter.

  charset2png.py gfx.bin PRIMERO assets/gfx/charset [--skip N] [--count N]

Lee de un binario --count caracteres de 8 bytes a partir del byte
--skip y escribe <dir>/<código>-<nombre>.png en blanco sobre negro, empezando por el código
PRIMERO. Es la operación inversa de png2charset.py. Los nombres de los códigos 32-127 son los
de los caracteres ASCII del Spectrum (96 es £ y 127 ©) y los de 144-164 la letra del UDG.
"""
import argparse, os, sys

NAMES = {32: 'espacio', 33: 'exclamacion', 34: 'comillas', 35: 'almohadilla', 36: 'dolar',
         37: 'porcentaje', 38: 'ampersand', 39: 'apostrofo', 40: 'abre-parentesis',
         41: 'cierra-parentesis', 42: 'asterisco', 43: 'mas', 44: 'coma', 45: 'guion', 46: 'punto',
         47: 'barra', 58: 'dos-puntos', 59: 'punto-y-coma', 60: 'menor', 61: 'igual', 62: 'mayor',
         63: 'interrogacion', 64: 'arroba', 91: 'abre-corchete', 92: 'barra-invertida',
         93: 'cierra-corchete', 94: 'circunflejo', 95: 'subrayado', 96: 'libra',
         123: 'abre-llave', 124: 'barra-vertical', 125: 'cierra-llave', 126: 'tilde',
         127: 'copyright'}


def name(code):
    if code in NAMES:
        return NAMES[code]
    if 48 <= code <= 57 or 65 <= code <= 90:
        return chr(code)
    if 97 <= code <= 122:                    # en macOS a.png y A.png serían el mismo fichero
        return chr(code) + '-minuscula'
    if 144 <= code <= 164:
        return 'udg-' + chr(code - 144 + 65)
    return 'codigo'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('src'); ap.add_argument('first', type=int); ap.add_argument('dir')
    ap.add_argument('--skip', type=int, default=0)
    ap.add_argument('--count', type=int)
    a = ap.parse_args()
    from PIL import Image
    data = open(a.src, 'rb').read()[a.skip:]
    count = a.count if a.count is not None else len(data) // 8
    if len(data) < count * 8:
        sys.exit(f"{a.src}: no hay {count} caracteres")
    os.makedirs(a.dir, exist_ok=True)
    for i in range(count):
        im = Image.new('RGB', (8, 8))
        for y, byte in enumerate(data[i * 8:i * 8 + 8]):
            for x in range(8):
                if byte & (0x80 >> x):
                    im.putpixel((x, y), (255, 255, 255))
        code = a.first + i
        im.save(os.path.join(a.dir, f'{code:03d}-{name(code)}.png'))
    print(f"{count} caracteres -> {a.dir}")


if __name__ == '__main__':
    main()
