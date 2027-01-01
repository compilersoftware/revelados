# Revelados

Código fuente de *Revelados* para ZX Spectrum 48K (Compiler Software, 2006): trece textos breves
de terror de Santiago Eximeno, numerados del I al XIII, que se leen sobre una pantalla de fondo.

- Textos: Santiago Eximeno (www.eximeno.com)
- Programa: Miguel G. Prada
- Testeo: Federico J. Alvarez

Es un programa en BASIC interpretado (sin compilar). El código máquina se reduce a una rutina de
12 bytes que vuelca la pantalla de fondo; el resto del bloque de código son datos: los textos, los
UDG de las letras acentuadas, la pantalla y el juego de caracteres.

## Compilación

Requisitos: Docker y `make`.

```sh
make
```

Esto construye la imagen `revelados-builder` a partir del `Dockerfile` y genera:

- `artifacts/revelados.tzx`: la cinta, como la original;
- `artifacts/revelados.tap`: los mismos bloques en formato TAP;
- `artifacts/revelados.dsk`: disco de +3 (ver «El disco +3»).

Otros objetivos:

```sh
make tzx      # solo la cinta TZX
make tap      # solo la cinta TAP
make dsk      # solo el disco +3
make bin      # solo el bloque de código (build/bin.bin)
make texts    # solo los textos (build/texts/NN.bin)
make screen   # solo la pantalla de fondo (build/screen.scr, PNG -> SCR)
make graphs   # solo los UDG y el juego de caracteres (build/udg.bin, build/charset.bin)
make check    # compara la cinta y el disco generados con los originales (ver «Comprobación»)
make image    # reconstruye la imagen Docker si cambió el Dockerfile
make clean    # borra build/ y los artefactos
```

La imagen compila desde sus fuentes, fijadas por etiqueta o commit:

- [bas2tap](https://github.com/speccyorg/bas2tap): tokenizador de BASIC (texto → TAP).
- [pasmo](https://github.com/compilersoftware/pasmo): ensamblador Z80.
- [iDSK](https://github.com/cpcsdk/idsk): imágenes de disco DSK.

Los scripts de `tools/` corren con el Python de la imagen (con Pillow, para los PNG).

## Cómo se construye la cinta

La cinta tiene la misma estructura que la original:

| Bloque | Tipo | Dirección | Contenido |
| --- | --- | --- | --- |
| `Revelados` | BASIC | | El programa (`src/bas/revelados.bas`), con autoarranque en la línea 9999 |
| `bin` | CODE | 53600-65534 | Textos, UDG, rutina de volcado, pantalla de fondo y juego de caracteres (`src/asm/bin.asm`) |

No hay cargador aparte: la línea 9999 del propio programa hace de cargador. Pone los colores,
hace `CLEAR 53599`, carga `bin` con `LOAD ""CODE`, apunta las variables del sistema `CHARS` y
`UDG` a la fuente y a los UDG del bloque y arranca el programa con `RUN`.

`bas2tap` tokeniza el listado y `tools/mktape.py` monta con los dos bloques el TZX (con pausas de
1 s entre bloques, como el original) y el TAP.

## El bloque `bin`

`src/asm/bin.asm` describe el bloque entero: dónde va cada cosa y la única rutina en código
máquina. `pasmo` lo ensambla incluyendo (`INCBIN`) los binarios que los scripts generan en
`build/` a partir de `assets/`:

| Dirección | Etiqueta | Contenido | Fuente |
| --- | --- | --- | --- |
| 53600-57521 | `TEXTO01`…`TEXTO13` | Los 13 textos, cada uno terminado en 255 | `assets/texts/NN.txt` (`tools/text2bin.py`) |
| 57535-57582 | `UDG` | UDG A-F: á é í ó ú ñ | `assets/gfx/udg/` (`tools/png2charset.py`) |
| 57585-57596 | `VOLCADO` | `LD HL,PANTALLA : LD DE,16384 : LD BC,6912 : LDIR : RET` | `src/asm/bin.asm` |
| 57599-64510 | `PANTALLA` | La pantalla de fondo | `assets/gfx/screen.png` (`tools/png2scr.py`) |
| 64511-64766 | `CHARS` | Los caracteres 0-31 (no se usan; a cero) | |
| 64767-65534 | `FUENTE` | El juego de caracteres, del 32 al 127 | `assets/gfx/charset/` (`tools/png2charset.py`) |

Los huecos entre zonas van a cero. `UDG`, `VOLCADO` y `FUENTE` tienen direcciones fijas; el
ensamblador da un error si lo de delante no cabe.

### Las direcciones en el listado BASIC

El programa BASIC lleva escritas las direcciones del bloque: `LET ldir=57585` (la rutina de
volcado, línea 10), la tabla de los textos (`DATA` de la línea 9360), `CLEAR 53599` y los `POKE`
de `UDG` y `CHARS` (línea 9999). `tools/checkbas.py` las compara, al generar el bloque, con la
tabla de símbolos de `pasmo` (`build/bin.sym`). Si no coinciden, la compilación falla y dice qué
poner en el listado. Es lo que pasa al cambiar la longitud de un texto: los siguientes se mueven y
hay que actualizar el `DATA`.

## Textos

Cada texto es un fichero UTF-8, `assets/texts/01.txt`… `13.txt` (en orden, del I al XIII), con
una línea por fila de la pantalla. El visor del programa (líneas 9600-9660) imprime los bytes
seguidos desde la columna 4 hasta la 31, 28 caracteres por fila, sin saltos de línea, hasta
encontrar el 255. Por eso el fichero es el texto tal y como sale en la pantalla, con el justificado
a base de espacios dobles y los guiones de partir palabras del original.

`tools/text2bin.py` rellena con espacios hasta 28 caracteres cada línea menos la última (los
espacios del final de línea no hacen falta), convierte las letras acentuadas y la eñe en sus UDG
(á=A, é=B, í=C, ó=D, ú=E, ñ=F) y añade el 255. Falla si una línea pasa de 28 caracteres, si el
texto pasa de 19 líneas (el visor empieza en la fila 3 y no comprueba dónde acaba: en la 22
daría error) o si hay un carácter que no sea ASCII imprimible, una vocal acentuada minúscula o la
ñ.

Los textos caben entre 53600 y 57534 (3935 bytes; ahora ocupan 3922). Los títulos del menú
(I…XIII) están en el `DATA` de la línea 9310 del listado.

## Gráficos

- `assets/gfx/screen.png`: la pantalla de fondo (la calavera con el título en vertical), 256x192 con
  la paleta del Spectrum. La vuelca `VOLCADO` al entrar en el menú, en cada texto y en los
  créditos; el BASIC escribe encima.
- `assets/gfx/udg/<código>-udg-<letra>-<nombre>.png`: los UDG A-F (códigos 144-149), las vocales
  acentuadas y la eñe.
- `assets/gfx/charset/<código>-<nombre>.png`: el juego de caracteres, del 32 al 127. Es una fuente
  propia, en negrita; el 96, que en el Spectrum es la £, es aquí una ñ (no se usa) y el 127 es el ©.
  Las minúsculas se llaman `a-minuscula.png`… porque en macOS `a.png` y `A.png` serían el mismo
  fichero.

Los caracteres son PNG de 8x8 en blanco sobre negro (el negro es el papel y cualquier otro color,
tinta), como en Another Brick On The Wall 2 y sokobIAn. El código decimal del nombre da el orden
(tienen que ser consecutivos); el resto del nombre es solo descriptivo. `tools/png2charset.py`
los convierte en binario y `tools/charset2png.py` hace lo contrario; con él se sacaron los PNG del
bloque original. Lo mismo con `tools/png2scr.py` y `tools/scr2png.py` para la pantalla.

## El disco +3

El DSK lleva los mismos ficheros que el disco original, que `tools/mkdsk.py` (el de Another Brick
On The Wall 2, que admite además nombres con extensión) graba en un disco de 180K con iDSK:

| Fichero | Tipo | Dirección | Contenido |
| --- | --- | --- | --- |
| `DISK` | BASIC | | Cargador (`src/bas/disk.bas`): `LOAD "Revelado.bas"` |
| `REVELADO.BAS` | BASIC | | El programa, con autoarranque en la línea 9999 |
| `CM.BIN` | CODE | 53600 | El bloque `bin` de la cinta |

El +3 arranca `DISK` desde la opción *Loader* del menú. En disco no vale `LOAD ""`, así que la
línea 9999 del programa carga el bloque por su nombre: el Makefile saca esa versión
(`build/revelados-disk.bas`) del mismo listado, cambiando `LOAD ""CODE` por
`LOAD "cm.bin"CODE`.

## Comprobación

`make check` compara la cinta (TZX y TAP) y el disco generados con los originales, que tienen que
estar en `original/` (`revelados.tzx`, `revelados.tap` y `revelados.dsk`; no están en el
repositorio). `tools/compare.py` compara las cintas bloque a bloque y los discos fichero a
fichero.

Todo sale idéntico byte a byte salvo la pantalla de fondo, que se compara a la vista (el color de
cada píxel): al pasar por el PNG se pierde qué color de cada celda era la tinta y cuál el papel, y
el atributo de las celdas sin píxeles, así que `png2scr.py` da la misma imagen pero no los mismos
bytes. Al programa le da igual: todo lo que escribe encima lo hace con `PRINT`, que pone sus
propios atributos. Las diferencias que no se comprueban son las que no son del juego: el bloque
de texto «Created by Spectaculator» del TZX original y el formato de la imagen de disco.

También se aceptan las correcciones hechas a propósito sobre el original, que el Makefile
enumera en `CHECK_ALLOW_PROG` (en bytes de los datos del programa BASIC) y se listan en
«Correcciones».

## Correcciones

Cambios hechos sobre el original:

- Línea 285: la opción de volver al menú que sale abajo al leer un texto decía «(M) Menu», sin
  tilde; ahora dice «(M) Menú» (`Men{E}`: la ú es el UDG E, el mismo que usan los textos). Ocupa
  lo mismo, así que no cambia ninguna dirección.

## Cómo se regeneró el código

La cinta trae el programa BASIC tal cual, así que el listado de `src/bas/revelados.bas` es el
original, destokenizado (con las correcciones de «Correcciones»); `bas2tap` lo vuelve a tokenizar
igual byte a byte, con los mismos espacios. El bloque `bin` se desmontó a partir de lo que usa el programa: la tabla de los textos,
la rutina de `ldir` (que dice dónde está la pantalla) y los `POKE` de `UDG` y `CHARS`. Los textos
se pasaron a UTF-8 con una línea por fila, y los gráficos a PNG.

## Estructura

- `src/bas/revelados.bas`: el programa. `src/bas/disk.bas`: el cargador del disco +3.
- `src/asm/bin.asm`: el bloque `bin`.
- `assets/texts/`: los textos. `assets/gfx/`: la pantalla de fondo, los UDG y el juego de caracteres.
- `tools/text2bin.py`: texto → bytes del visor.
- `tools/png2scr.py`, `tools/scr2png.py`: pantalla PNG ↔ SCR.
- `tools/png2charset.py`, `tools/charset2png.py`: caracteres de 8x8 PNG ↔ binario.
- `tools/checkbas.py`: comprueba las direcciones del listado BASIC con las del bloque.
- `tools/mktape.py`: monta el TZX y el TAP. `tools/mkdsk.py`: monta el disco +3.
- `tools/compare.py`: compara cintas o discos (`make check`). `tools/tapetool.py`: inspecciona
  cintas y extrae bloques.
- `extra/revelados-cover.jpg`: la portada.
