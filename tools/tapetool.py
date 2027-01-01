#!/usr/bin/env python3
"""Inspecciona cintas de ZX Spectrum (.tap/.tzx).

  tapetool.py info     fichero.tap|fichero.tzx
  tapetool.py extract  fichero.tap|fichero.tzx N out.bin   (datos del bloque N, ver 'info')

'info' numera todos los bloques; 'extract' cuenta solo los de datos estándar
(en un TAP coinciden).
"""
import argparse, struct, sys

# ---------------------------------------------------------------- lectura
def read_blocks(path):
    """Devuelve los bloques de un .tap/.tzx como (tipo, datos, extra).

    tipo 'data' = bloque estándar (flag + datos + checksum); el resto son
    bloques TZX que no llevan datos de la ROM ('pure', 'text', 'pause'...).
    Si encuentra un bloque TZX desconocido acaba con ('unsupported', b'', id).
    """
    d = open(path, 'rb').read()
    out = []
    if d[:7] != b'ZXTape!':
        p = 0
        while p < len(d):
            l = struct.unpack('<H', d[p:p+2])[0]; out.append(('data', d[p+2:p+2+l], None)); p += 2 + l
        return out
    p = 10
    while p < len(d):
        i = d[p]; p += 1
        if i == 0x10:
            pause, l = struct.unpack('<HH', d[p:p+4]); out.append(('data', d[p+4:p+4+l], f"(pausa {pause} ms)")); p += 4 + l
        elif i == 0x11:
            l = d[p+15] | d[p+16] << 8 | d[p+17] << 16; out.append(('data', d[p+18:p+18+l], "[TURBO 0x11]")); p += 18 + l
        elif i == 0x14:
            l = d[p+7] | d[p+8] << 8 | d[p+9] << 16; out.append(('pure', d[p+10:p+10+l], None)); p += 10 + l
        elif i == 0x20: out.append(('pause', b'', None)); p += 2
        elif i == 0x12: out.append(('tone', b'', None)); p += 4
        elif i == 0x13: p += 1 + 2 * d[p]; out.append(('pulses', b'', None))
        elif i in (0x30, 0x21): l = d[p]; out.append(('text', d[p+1:p+1+l], None)); p += 1 + l
        elif i == 0x22: out.append(('group_end', b'', None))
        elif i == 0x32: p += 2 + struct.unpack('<H', d[p:p+2])[0]; out.append(('archive', b'', None))
        else: out.append(('unsupported', b'', i)); break
    return out

# ---------------------------------------------------------------- info
def describe(b, n):
    if len(b) == 19 and b[0] == 0:
        t = {0: 'Program', 1: 'Number array', 2: 'Char array', 3: 'Bytes'}.get(b[1], '?')
        ln, p1, p2 = struct.unpack('<HHH', b[12:18])
        extra = f"autostart={p1}" if b[1] == 0 else f"addr={p1}"
        return f"{n:2d}: cabecera {t} '{b[2:12].decode('latin1')}' len={ln} {extra} p2={p2}"
    return f"{n:2d}: datos flag={b[0]} {len(b)-2} bytes útiles"

def info(path):
    for n, (kind, b, extra) in enumerate(read_blocks(path)):
        if kind == 'data': print(describe(b, n), *([extra] if extra else []))
        elif kind == 'pure': print(f"{n:2d}: datos puros {len(b)} bytes")
        elif kind == 'pause': print(f"{n:2d}: pausa")
        elif kind == 'tone': print(f"{n:2d}: tono")
        elif kind == 'pulses': print(f"{n:2d}: pulsos")
        elif kind == 'text': print(f"{n:2d}: texto '{b.decode('latin1')}'")
        elif kind == 'group_end': print(f"{n:2d}: fin de grupo")
        elif kind == 'archive': print(f"{n:2d}: archive info")
        else: print(f"bloque 0x{extra:02x} no soportado")

# ---------------------------------------------------------------- extract
def extract(path, idx, out):
    """Vuelca los datos (sin flag ni checksum) del bloque de datos idx de un .tap/.tzx."""
    entries = read_blocks(path)
    blocks = [b for kind, b, _ in entries if kind == 'data']
    if idx >= len(blocks):
        if entries and entries[-1][0] == 'unsupported':
            sys.exit(f"bloque TZX 0x{entries[-1][2]:02x} no soportado")
        sys.exit(f"no hay bloque de datos {idx} (hay {len(blocks)})")
    b = blocks[idx]
    x = 0
    for c in b: x ^= c
    if x:
        print(f"AVISO: checksum incorrecto en el bloque {idx}", file=sys.stderr)
    open(out, 'wb').write(b[1:-1])
    print(f"{out}: {len(b)-2} bytes")

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('info'); a.add_argument('file')
    a = sp.add_parser('extract'); a.add_argument('file'); a.add_argument('index', type=int); a.add_argument('out')
    o = ap.parse_args()
    if o.cmd == 'info': info(o.file)
    else: extract(o.file, o.index, o.out)

if __name__ == '__main__':
    main()
