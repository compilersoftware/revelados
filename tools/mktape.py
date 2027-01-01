#!/usr/bin/env python3
"""Monta una cinta TZX o TAP de ZX Spectrum con bloques estándar (los de la ROM).

  mktape.py [--format tzx|tap] salida BLOQUE...

Cada BLOQUE es uno de:
  tap:fichero.tap              todos los bloques de un TAP (p. ej. el BASIC que genera bas2tap)
  code:NOMBRE:DIR:fichero      un bloque CODE (cabecera + datos), como SAVE "NOMBRE" CODE DIR,LON

El formato sale de --format o, si no se da, de la extensión de la salida. En el TZX todos los
bloques llevan detrás una pausa de --pause ms (1000, como la cinta original); el TAP no tiene pausas.
--param2 es el segundo parámetro de las cabeceras CODE (SAVE pone 32768; en la cinta original
de Another Brick On The Wall 2 es 32871).
"""
import argparse, struct, sys

def block(flag, data):
    b = bytes([flag]) + data
    x = 0
    for c in b:
        x ^= c
    return b + bytes([x])

def read_tap(path):
    d = open(path, 'rb').read()
    out, p = [], 0
    while p < len(d):
        l = struct.unpack('<H', d[p:p + 2])[0]
        out.append(d[p + 2:p + 2 + l]); p += 2 + l
    return out

def code_blocks(name, addr, data, param2):
    if addr + len(data) > 65536:
        sys.exit(f"{name}: no cabe en la memoria ({addr}+{len(data)})")
    hdr = bytes([3]) + name.ljust(10).encode('latin1')[:10] + struct.pack('<HHH', len(data), addr, param2)
    return [block(0, hdr), block(255, data)]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('out'); ap.add_argument('blocks', nargs='+')
    ap.add_argument('--format', choices=('tzx', 'tap'))
    ap.add_argument('--pause', type=int, default=1000)
    ap.add_argument('--param2', type=int, default=32768)
    o = ap.parse_args()
    blocks = []
    for spec in o.blocks:
        kind, _, rest = spec.partition(':')
        if kind == 'tap':
            blocks += read_tap(rest)
        elif kind == 'code':
            name, addr, path = rest.split(':', 2)
            blocks += code_blocks(name, int(addr), open(path, 'rb').read(), o.param2)
        else:
            sys.exit(f"bloque no válido: {spec}")
    fmt = o.format or ('tap' if o.out.lower().endswith('.tap') else 'tzx')
    if fmt == 'tap':
        d = b''.join(struct.pack('<H', len(b)) + b for b in blocks)
    else:
        d = b'ZXTape!\x1a\x01\x14'
        for b in blocks:
            d += b'\x10' + struct.pack('<HH', o.pause, len(b)) + b
    open(o.out, 'wb').write(d)

if __name__ == '__main__':
    main()
