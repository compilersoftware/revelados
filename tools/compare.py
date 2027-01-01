#!/usr/bin/env python3
"""Compara dos cintas (.tap/.tzx) o dos discos +3 (.dsk) de ZX Spectrum.

  compare.py original.tzx nueva.tzx [--screen DIR]... [--allow [NOMBRE:]INI-FIN]...
  compare.py original.dsk nuevo.dsk [--screen DIR]... [--allow [NOMBRE:]INI-FIN]...

Cintas: compara bloque a bloque los bloques de datos estándar (los de texto de un TZX, como el
«Created by Spectaculator» de la original, se saltan). Discos: compara los ficheros con el mismo
nombre (y avisa de los que solo están en uno): el tipo, la longitud, el primer parámetro
(autoarranque o dirección) y los datos; el segundo parámetro solo en los programas BASIC, porque
en los CODE no significa nada.

De los datos distintos dice qué rangos de direcciones cambian (en los bloques y ficheros CODE) o
de bytes (en el resto). --allow da rangos (inclusivos) en los que se aceptan diferencias:
  --allow DIR-DIR          direcciones, en cualquier bloque o fichero CODE
  --allow NOMBRE:INI-FIN   bytes de los datos (contando desde 0) del bloque que va detrás de la
                           cabecera NOMBRE (cinta) o del fichero NOMBRE (disco), sea del tipo que
                           sea; sirve para los cambios hechos a propósito en un programa BASIC.

--screen DIR dice que en la dirección DIR, dentro de un bloque o fichero CODE, hay una pantalla
(6912 bytes). Esa parte se compara a la vista (el color de cada píxel) y no byte a byte, porque la
misma imagen se puede codificar de varias maneras (tinta y papel intercambiados, el atributo de
una celda sin píxeles...), y al pasar por un PNG se pierde cuál era. El resto se compara byte a
byte.

Sale con 0 si todo es igual (o distinto solo donde se permite) y con 1 si no.
"""
import argparse, struct, sys

SCREEN = 6912


# ---------------------------------------------------------------- lectura
def tape_blocks(path):
    """Bloques de datos estándar de un TAP o TZX (flag + datos + checksum)."""
    d = open(path, 'rb').read()
    out = []
    if d[:7] != b'ZXTape!':
        p = 0
        while p < len(d):
            l = struct.unpack('<H', d[p:p + 2])[0]; out.append(d[p + 2:p + 2 + l]); p += 2 + l
        return out
    p = 10
    while p < len(d):
        i = d[p]; p += 1
        if i == 0x10:
            l = struct.unpack('<H', d[p + 2:p + 4])[0]; out.append(d[p + 4:p + 4 + l]); p += 4 + l
        elif i in (0x30, 0x21):
            p += 1 + d[p]
        elif i == 0x22:
            pass
        elif i == 0x32:
            p += 2 + struct.unpack('<H', d[p:p + 2])[0]
        else:
            sys.exit(f"{path}: bloque TZX 0x{i:02x} no soportado")
    return out


def tape_items(path):
    """(descripción, campos de la cabecera, dirección o None, datos, nombre) de cada bloque de una
    cinta; el nombre de un bloque de datos es el de su cabecera."""
    items, hdr = [], None
    for n, b in enumerate(tape_blocks(path)):
        if len(b) == 19 and b[0] == 0:
            name = b[2:12].decode('latin1').rstrip()
            items.append((f"{n}: cabecera '{name}'", ('cabecera', b[1:-1]), None, None, name))
            hdr = b
        else:
            base = struct.unpack('<H', hdr[14:16])[0] if hdr is not None and hdr[1] == 3 else None
            name = hdr[2:12].decode('latin1').rstrip() if hdr is not None else None
            items.append((f"{n}: datos ({len(b) - 2} bytes)", ('flag', b[0]), base, b[1:-1], name))
            hdr = None
    return items


def dsk_files(path):
    """Ficheros de un disco +3 (formato de 180K): {nombre: contenido con su cabecera PLUS3DOS}."""
    d = open(path, 'rb').read()
    ext = d[:8] == b'EXTENDED'
    if not ext and d[:8] != b'MV - CPC':
        sys.exit(f"{path}: no es una imagen DSK")
    tracks, sides = d[0x30], d[0x31]
    sectors, p = {}, 0x100
    for t in range(tracks * sides):
        size = d[0x34 + t] * 256 if ext else struct.unpack('<H', d[0x32:0x34])[0]
        if not size:
            continue
        ti = d[p:p + 256]
        if ti[:10] != b'Track-Info':
            sys.exit(f"{path}: pista {t} sin Track-Info")
        q = p + 256
        for s in range(ti[0x15]):
            c, h, r, n, _, _, l = struct.unpack('<BBBBBBH', ti[0x18 + 8 * s:0x20 + 8 * s])
            l = l if ext else 128 << n
            sectors[(ti[0x10], ti[0x11], r)] = d[q:q + l]; q += l
        p += size

    def block(b):                            # bloques de 1K: 2 sectores, detrás de la pista 0
        return b''.join(sectors[(1 + s // 9, 0, 1 + s % 9)] for s in (2 * b, 2 * b + 1))

    directory = block(0) + block(1)
    extents = {}
    for i in range(0, len(directory), 32):
        e = directory[i:i + 32]
        if e[0] == 0xE5 or e[0] > 15:
            continue
        name = bytes(c & 0x7F for c in e[1:12]).decode('latin1')
        name = (name[:8].rstrip() + '.' + name[8:].rstrip()).rstrip('.')
        extents.setdefault(name, []).append((e[12], e[15], [b for b in e[16:32] if b]))
    files = {}
    for name, es in extents.items():
        files[name] = b''.join(b''.join(block(b) for b in al)[:rc * 128] for _, rc, al in sorted(es))
    return files


def dsk_items(path):
    items = []
    for name, f in sorted(dsk_files(path).items()):
        if f[:8] != b'PLUS3DOS':
            items.append((name, ('sin cabecera',), None, f, name))
            continue
        typ = f[15]
        length, p1, p2 = struct.unpack('<HHH', f[16:22])
        fields = (typ, length, p1, p2 if typ == 0 else None)
        items.append((name, ('cabecera', fields), p1 if typ == 3 else None, f[128:128 + length], name))
    return items


# ---------------------------------------------------------------- comparación
def ranges(a, b, base):
    rs, st = [], None
    for i in range(max(len(a), len(b))):
        same = i < len(a) and i < len(b) and a[i] == b[i]
        if not same and st is None:
            st = i
        if same and st is not None:
            rs.append((base + st, base + i - 1)); st = None
    if st is not None:
        rs.append((base + st, base + max(len(a), len(b)) - 1))
    return rs


def render(scr):
    """Color de cada píxel de una pantalla: (color, brillo); el negro no tiene brillo."""
    out = []
    for y in range(192):
        for cx in range(32):
            byte = scr[((y & 0xC0) << 5) | ((y & 7) << 8) | ((y & 0x38) << 2) | cx]
            a = scr[6144 + (y >> 3) * 32 + cx]
            for x in range(8):
                c = a & 7 if byte & (0x80 >> x) else (a >> 3) & 7
                out.append((c, (a >> 6) & 1 if c else 0))
    return out


def compare_data(x, y, base, screens, allow):
    """(mensajes, ok) de dos bloques de datos; base es su dirección (None si no es CODE) y allow,
    los rangos permitidos, en direcciones si es CODE y en bytes si no."""
    if x == y:
        return ['igual'], True
    msgs, ok = [], True
    off = base if base is not None else 0
    if base is not None and len(x) == len(y):
        x, y = bytearray(x), bytearray(y)
        for s in screens:
            if base <= s and s + SCREEN <= base + len(x):
                i = s - base
                if render(x[i:i + SCREEN]) == render(y[i:i + SCREEN]):
                    msgs.append(f'pantalla en {s} igual a la vista')
                    y[i:i + SCREEN] = x[i:i + SCREEN]
                else:
                    msgs.append(f'pantalla en {s} distinta'); ok = False
    rs = ranges(x, y, off)
    if rs:
        bad = [r for r in rs if not any(lo <= r[0] and r[1] <= hi for lo, hi in allow)]
        unit = '' if base is not None else ' (bytes)'
        msgs.append(f"distinto en {', '.join(f'{lo}-{hi}' for lo, hi in rs)}{unit}" + ('' if bad else ' (permitido)'))
        ok = ok and not bad
    elif not msgs:
        msgs.append('igual')
    return msgs, ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--allow', action='append', default=[])
    ap.add_argument('--screen', type=int, action='append', default=[])
    o = ap.parse_args()
    allow_addr, allow_named = [], []
    for spec in o.allow:
        name, _, r = spec.rpartition(':')
        try:
            lo, hi = (int(v) for v in r.split('-'))
        except ValueError:
            sys.exit(f"--allow no válido: {spec} (DIR-DIR o NOMBRE:INI-FIN)")
        (allow_named.append((name, lo, hi)) if name else allow_addr.append((lo, hi)))
    disk = o.a.lower().endswith('.dsk')
    read = dsk_items if disk else tape_items
    A, B = read(o.a), read(o.b)
    ok = True
    if disk:
        na, nb = {i[0] for i in A}, {i[0] for i in B}
        for n in sorted(na - nb):
            print(f"{n}: solo en {o.a}"); ok = False
        for n in sorted(nb - na):
            print(f"{n}: solo en {o.b}"); ok = False
        B = {i[0]: i for i in B}
        pairs = [(i, B[i[0]]) for i in A if i[0] in B]
    else:
        if len(A) != len(B):
            print(f"distinto número de bloques: {len(A)} y {len(B)}"); ok = False
        pairs = list(zip(A, B))
    for (desc, ha, base, da, name), (_, hb, _, db, _) in pairs:
        msgs = []
        if ha != hb:
            msgs.append(f"cabecera distinta: {ha[1:]} y {hb[1:]}"); ok = False
        if da is not None:
            off = base if base is not None else 0
            allow = (allow_addr if base is not None else []) + \
                [(off + lo, off + hi) for n, lo, hi in allow_named if n == name]
            m, good = compare_data(da, db, base, o.screen, allow)
            msgs += m; ok = ok and good
        elif ha == hb:
            msgs.append('igual')
        print(f"{desc}: {'; '.join(msgs)}")
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
