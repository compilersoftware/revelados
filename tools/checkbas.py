#!/usr/bin/env python3
"""Comprueba que el listado BASIC usa las direcciones del bloque "bin".

  checkbas.py src/bas/revelados.bas build/bin.sym

El programa BASIC lleva escritas a mano las direcciones de lo que hay en el bloque "bin"
(src/asm/bin.asm). Si cambian (p. ej. porque un texto se alarga y los siguientes se mueven),
hay que cambiarlas también en el listado. Este script las compara con la tabla de símbolos
que genera pasmo y dice qué poner donde no coincidan:

  LET ldir=N                        VOLCADO
  DATA de la tabla de memoria       TEXTO01..TEXTO13 (el DATA que solo tiene 13 números)
  CLEAR N                           ORIGEN-1
  POKE 23675,lo: POKE 23676,hi      UDG (variable del sistema UDG)
  POKE 23606,lo: POKE 23607,hi      CHARS (variable del sistema CHARS)
"""
import argparse, re, sys

NTEXTS = 13


def symbols(path):
    """Tabla de símbolos de pasmo: líneas 'NOMBRE EQU 0D160H'."""
    syms = {}
    with open(path) as f:
        for line in f:
            m = re.match(r'\s*(\w+)\s+EQU\s+([0-9A-F]+)H\s*$', line, re.I)
            if m:
                syms[m.group(1).upper()] = int(m.group(2), 16)
    return syms


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('bas'); ap.add_argument('sym')
    a = ap.parse_args()
    syms = symbols(a.sym)
    with open(a.bas, encoding='latin1') as f:
        lines = [l.rstrip('\n') for l in f if l.strip()]
    text = '\n'.join(lines)
    errors = []

    def sym(name):
        if name not in syms:
            sys.exit(f"{a.sym}: falta el símbolo {name}")
        return syms[name]

    def one(regex, what):
        found = re.findall(regex, text)
        if len(found) != 1:
            sys.exit(f"{a.bas}: tiene que haber un {what} (hay {len(found)})")
        return found[0]

    def expect(what, got, want):
        if got != want:
            errors.append(f"{what}: el listado tiene {got} y tiene que ser {want}")

    expect('LET ldir', int(one(r'LET ldir=\s*(\d+)', 'LET ldir=')), sym('VOLCADO'))
    expect('CLEAR', int(one(r'CLEAR\s*(\d+)', 'CLEAR')), sym('ORIGEN') - 1)
    for var, addr, name in (('UDG', 23675, 'UDG'), ('CHARS', 23606, 'CHARS')):
        lo = int(one(rf'POKE {addr},\s*(\d+)', f'POKE {addr}'))
        hi = int(one(rf'POKE {addr + 1},\s*(\d+)', f'POKE {addr + 1}'))
        want = sym(name)
        if lo + 256 * hi != want:
            errors.append(f"variable {var}: el listado pone {lo + 256 * hi} y tiene que ser {want}: "
                          f"POKE {addr},{want & 255}: POKE {addr + 1},{want >> 8}")

    want = [sym(f'TEXTO{i:02d}') for i in range(1, NTEXTS + 1)]
    tables = []
    for line in lines:
        m = re.match(r'\s*(\d+)\s+DATA\s+([\d\s,]+)$', line)
        if m and len(m.group(2).split(',')) == NTEXTS:
            tables.append((m.group(1), [int(x) for x in m.group(2).split(',')]))
    if len(tables) != 1:
        sys.exit(f"{a.bas}: tiene que haber un DATA con las {NTEXTS} direcciones de los textos (hay {len(tables)})")
    num, got = tables[0]
    if got != want:
        errors.append(f"tabla de memoria (línea {num}): tiene que ser\n"
                      f"    {num} DATA {','.join(map(str, want))}")

    if errors:
        print(f"{a.bas} no usa las direcciones del bloque bin:", file=sys.stderr)
        for e in errors:
            print('  ' + e, file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
