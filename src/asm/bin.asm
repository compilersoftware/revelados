; Revelados: el bloque "bin" (CODE 53600-65534, 11935 bytes), que carga la línea 9999 del listado BASIC.
;
; No hay más código máquina que la rutina VOLCADO: el resto son datos que usa el programa BASIC
; (src/bas/revelados.bas), que tienen que estar en las direcciones que este espera:
;
;   TEXTO01..TEXTO13  los textos, que terminan en 255 (tabla de la línea 9360, DATA)
;   UDG               á é í ó ú ñ como UDG A-F (POKE 23675,191: POKE 23676,224 en la 9999)
;   VOLCADO           copia PANTALLA en la pantalla (LET ldir=57585 en la línea 10)
;   PANTALLA          la pantalla de fondo, la calavera con el título
;   CHARS             el juego de caracteres: su valor de la variable del sistema CHARS, 256 bytes
;                     antes del carácter 32 (POKE 23606,255: POKE 23607,251 en la 9999)
;
; tools/checkbas.py comprueba, con la tabla de símbolos de pasmo, que el listado BASIC usa estas
; direcciones. Los textos, los UDG, la pantalla y el juego de caracteres los genera el Makefile
; en build/ a partir de assets/.

ORIGEN          equ 53600               ; CLEAR 53599 en la línea 9999
UDG_DIR         equ 57535
VOLCADO_DIR     equ 57585
FUENTE_DIR      equ 64767               ; el carácter 32
FIN_DIR         equ 65535               ; detrás del último byte del bloque (el 65534)

; Lo que usa el BASIC (PUBLIC: no se usan en el ensamblador y pasmo avisaría)
                public TEXTO01, TEXTO02, TEXTO03, TEXTO04, TEXTO05, TEXTO06, TEXTO07
                public TEXTO08, TEXTO09, TEXTO10, TEXTO11, TEXTO12, TEXTO13
                public UDG, VOLCADO, CHARS, FIN_TEXTOS

PANTALLA_SCR    equ 16384               ; la memoria de pantalla
PANTALLA_LON    equ 6912

                org ORIGEN

; --- Los 13 textos (assets/texts/NN.txt, con tools/text2bin.py) ---
TEXTO01:        incbin "build/texts/01.bin"
TEXTO02:        incbin "build/texts/02.bin"
TEXTO03:        incbin "build/texts/03.bin"
TEXTO04:        incbin "build/texts/04.bin"
TEXTO05:        incbin "build/texts/05.bin"
TEXTO06:        incbin "build/texts/06.bin"
TEXTO07:        incbin "build/texts/07.bin"
TEXTO08:        incbin "build/texts/08.bin"
TEXTO09:        incbin "build/texts/09.bin"
TEXTO10:        incbin "build/texts/10.bin"
TEXTO11:        incbin "build/texts/11.bin"
TEXTO12:        incbin "build/texts/12.bin"
TEXTO13:        incbin "build/texts/13.bin"
FIN_TEXTOS:

                if $ > UDG_DIR
                .error "Los textos no caben: pasan de la dirección de los UDG (57535)"
                endif
                defs UDG_DIR - $, 0

; --- UDG A-F: las letras acentuadas y la eñe (assets/gfx/udg) ---
UDG:            incbin "build/udg.bin"

                if $ > VOLCADO_DIR
                .error "Los UDG no caben: pasan de la dirección de VOLCADO (57585)"
                endif
                defs VOLCADO_DIR - $, 0

; --- VOLCADO: copia la pantalla de fondo en la memoria de pantalla ---
; RANDOMIZE USR ldir, al entrar en el menú, en un texto y en los créditos: borra la pantalla
; (también los atributos) y deja el fondo para que el BASIC escriba encima.
VOLCADO:        ld hl,PANTALLA
                ld de,PANTALLA_SCR
                ld bc,PANTALLA_LON
                ldir
                ret

                defs 2, 0

; --- La pantalla de fondo (assets/gfx/screen.png) ---
PANTALLA:       incbin "build/screen.scr"

; --- El juego de caracteres (assets/gfx/charset) ---
; CHARS apunta 256 bytes antes del carácter 32; los caracteres 0-31 no se imprimen nunca y su
; sitio queda a cero.
CHARS:          defs 256, 0
FUENTE:         incbin "build/charset.bin"

FIN:

; 96 caracteres (32-127): el último byte es el 65534, así que FIN es 65535.
                if FUENTE != FUENTE_DIR
                .error "El juego de caracteres tiene que empezar en 64767"
                endif
                if FIN != FIN_DIR
                .error "El juego de caracteres tiene que acabar en 65534 (96 caracteres, 32-127)"
                endif
