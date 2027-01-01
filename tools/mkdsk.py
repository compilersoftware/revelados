#!/usr/bin/env python3
"""Genera una imagen de disco +3 (.dsk) con iDSK.

  mkdsk.py out.dsk [--basic NOMBRE:fichero.tap ...] [--code NOMBRE:ADDR:fichero ...]

  --basic  el programa BASIC de un TAP (el primero que haya, p. ej. el que genera bas2tap),
           con su línea de autoarranque.
  --code   bloque CODE cargado en ADDR (16384 con 6912 bytes = SCREEN$).

  Los nombres son de 1-8 letras o números, con una extensión opcional de 1-3 (CM.BIN).

Ejemplo:
  mkdsk.py revelados.dsk --basic DISK:build/disk.tap --basic REVELADO.BAS:build/revelados-disk.tap \\
              --code CM.BIN:53600:build/bin.bin

Es el mkdsk.py de Another Brick On The Wall 2 (que viene del de sokobIAn, pero toma el BASIC ya
tokenizado de un TAP en lugar de tokenizarlo con zmakebas), con nombres con extensión. iDSK solo
sabe formatear discos de CPC, así que el disco vacío (formato +3: 40 pistas, 9 sectores de 512
bytes numerados 1..9, pista 0 reservada) lo crea este script. iDSK reconoce el sector 0x01 y pone el directorio en la pista 1, como el +3. Los
ficheros se importan en modo raw (-t 2), con la cabecera PLUS3DOS ya añadida aquí; iDSK toma
el nombre en disco del nombre del fichero.
"""
import argparse, os, struct, subprocess, sys, tempfile

TRACKS, SECTORS, SECTOR_SIZE = 40, 9, 512
# bloques de 1K libres: (39 pistas de datos * 9 sectores) / 2, menos 2 del directorio
FREE_BLOCKS = (TRACKS - 1) * SECTORS // 2 - 2

# ---------------------------------------------------------------- DSK vacío
def empty_plus3_dsk(out):
    img = bytearray(b'\xe5' * (TRACKS * SECTORS * SECTOR_SIZE))   # disco CP/M vacío = todo 0xE5
    # especificación de disco +3/PCW en el sector de arranque (180K, 40 pistas, 9 sect., 512 B):
    # formato 0, una cara, pistas, sectores, log2(512)-7, 1 pista reservada,
    # bloques de 1K (2^3 registros), 2 bloques de directorio, gaps de R/W y formateo
    img[0:16] = bytes([0, 0, TRACKS, SECTORS, 2, 1, 3, 2, 0x2A, 0x52, 0, 0, 0, 0, 0, 0])
    d = bytearray(b'MV - CPCEMU Disk-File\r\nDisk-Info\r\n')
    d += b'mkdsk'.ljust(14, b'\0')
    d += bytes([TRACKS, 1]) + struct.pack('<H', 0x100 + SECTORS * SECTOR_SIZE)
    d = d.ljust(256, b'\0')
    for t in range(TRACKS):
        ti = bytearray(b'Track-Info\r\n\0').ljust(16, b'\0')
        ti += bytes([t, 0, 0, 0, 2, SECTORS, 0x4E, 0xE5])
        for r in range(1, SECTORS + 1):
            ti += bytes([t, 0, r, 2, 0, 0]) + struct.pack('<H', SECTOR_SIZE)
        d += ti.ljust(256, b'\0')
        for r in range(1, SECTORS + 1):
            i = (t * SECTORS + r - 1) * SECTOR_SIZE
            d += img[i:i + SECTOR_SIZE]
    with open(out, 'wb') as f:
        f.write(d)

# ---------------------------------------------------------------- ficheros +3
def plus3dos(typ, data, p1, p2):
    h = bytearray(128)
    h[0:8] = b'PLUS3DOS'
    h[8] = 0x1a; h[9] = 1; h[10] = 0
    struct.pack_into('<I', h, 11, 128 + len(data))
    h[15] = typ
    struct.pack_into('<HHH', h, 16, len(data), p1, p2)
    h[127] = sum(h[:127]) & 0xff
    return bytes(h) + data

def run(cmd, **kw):
    try:
        return subprocess.run(cmd, check=True, **kw)
    except FileNotFoundError:
        sys.exit(f"falta '{cmd[0]}' (está en la imagen Docker: make image)")
    except subprocess.CalledProcessError as e:
        sys.exit(f"'{' '.join(cmd)}' ha fallado ({e.returncode})")

def basic_file(tap):
    """El primer programa BASIC de un TAP: cabecera (autoarranque, variables) y datos."""
    d = open(tap, 'rb').read()
    p = 0
    while p + 2 <= len(d):
        l = struct.unpack('<H', d[p:p + 2])[0]
        b = d[p + 2:p + 2 + l]
        if len(b) == 19 and b[0] == 0 and b[1] == 0:
            length, line, prog = struct.unpack('<HHH', b[12:18])
            n = p + 2 + l
            data = d[n + 3:n + 2 + struct.unpack('<H', d[n:n + 2])[0] - 1]   # sin flag ni checksum
            if len(data) != length:
                sys.exit(f"{tap}: el bloque del programa no mide lo que dice su cabecera")
            return plus3dos(0, data, line, prog)
        p += 2 + l
    sys.exit(f"{tap}: no hay ningún programa BASIC")

def code_file(addr, data):
    if addr == 16384 and len(data) != 6912:
        sys.exit("una pantalla (CODE 16384) debe medir 6912 bytes")
    if addr + len(data) > 65536:
        sys.exit(f"el bloque no cabe: {addr}+{len(data)} > 65536")
    return plus3dos(3, data, addr, 0x8000)

def disk_name(name):
    base, dot, ext = name.partition('.')
    if not base or len(base) > 8 or not base.isalnum() or len(ext) > 3 or (ext and not ext.isalnum()) \
            or (dot and not ext):
        sys.exit(f"nombre de fichero +3 no válido: '{name}' (1-8 letras/números y, si lleva, "
                 "una extensión de 1-3)")
    return name.upper()

def write_dsk(out, basics, codes):
    with tempfile.TemporaryDirectory() as tmp:
        files = {}
        for spec in basics:
            name, _, tap = spec.partition(':')
            files[disk_name(name)] = basic_file(tap)
        for spec in codes:
            name, addr, path = spec.split(':', 2)
            with open(path, 'rb') as f:
                files[disk_name(name)] = code_file(int(addr, 0), f.read())
        blocks = sum(-(-len(d) // 1024) for d in files.values())
        if blocks > FREE_BLOCKS:
            sys.exit(f"los ficheros no caben en el disco: {blocks}K > {FREE_BLOCKS}K")
        empty_plus3_dsk(out)
        for name, data in files.items():
            p = os.path.join(tmp, name)
            with open(p, 'wb') as f:
                f.write(data)
            run(['iDSK', out, '-i', p, '-t', '2', '-f'], stdout=subprocess.DEVNULL)
        run(['iDSK', out, '-l'])

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('--basic', action='append', default=[], metavar='NOMBRE:fichero.tap')
    ap.add_argument('--code', action='append', default=[], metavar='NOMBRE:ADDR:fichero')
    o = ap.parse_args()
    write_dsk(o.out, o.basic, o.code)

if __name__ == '__main__':
    main()
