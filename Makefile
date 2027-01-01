# Revelados: Makefile principal (flujo Docker).
#
#   make            -> TZX, TAP y DSK
#   make tzx        -> artifacts/revelados.tzx (la cinta, como la original)
#   make tap        -> artifacts/revelados.tap (los mismos bloques que el TZX)
#   make dsk        -> artifacts/revelados.dsk (disco +3: DISK, REVELADO.BAS y CM.BIN)
#   make bin        -> build/bin.bin (el bloque "bin": textos, gráficos y la rutina de volcado)
#   make texts      -> build/texts/NN.bin (los textos, de assets/texts/NN.txt)
#   make screen     -> build/screen.scr (la pantalla de fondo, PNG -> SCR)
#   make graphs     -> build/udg.bin y build/charset.bin (UDG y juego de caracteres, de los PNG)
#   make check      -> compara la cinta y el disco generados con los originales (original/, que
#                      no está en el repositorio; ver «Comprobación»)
#   make image      -> reconstruye la imagen del contenedor (si cambió el Dockerfile)
#   make clean      -> borra build/ y los artefactos
#
# Revelados es un programa en BASIC (interpretado, sin compilar) que muestra 13 textos de
# Santiago Eximeno sobre una pantalla de fondo. La cinta (la misma estructura que la original):
#
#   Revelados (BASIC)  el programa (src/bas/revelados.bas), con autoarranque en la 9999: carga
#                      "bin", pone UDG y CHARS y hace RUN
#   bin       (CODE)   53600-65534 (src/asm/bin.asm): los textos, los UDG (á é í ó ú ñ), la
#                      rutina que vuelca la pantalla de fondo, la pantalla y el juego de caracteres
#
# Todo el trabajo corre dentro del contenedor; el directorio del proyecto se monta en /work.

DOCKER     ?= docker
IMAGE      ?= revelados-builder
IMAGE_TAG  ?= latest
IMAGE_REF  := $(IMAGE):$(IMAGE_TAG)

DOCKER_RUN = $(DOCKER) run --rm \
	--user "$$(id -u):$$(id -g)" \
	--volume "$(CURDIR):/work" \
	--workdir /work

# --- Herramientas (dentro del contenedor) ---
BAS2TAP ?= bas2tap
PASMO   ?= pasmo
PY      ?= python3
TEXT2BIN    := tools/text2bin.py
PNG2SCR     := tools/png2scr.py
PNG2CHARSET := tools/png2charset.py
CHECKBAS    := tools/checkbas.py
MKTAPE      := tools/mktape.py
MKDSK       := tools/mkdsk.py
COMPARE     := tools/compare.py

# --- Rutas ---
BAS_DIR := src/bas
ASM_DIR := src/asm
ASSETS  := assets
BUILD   := build
OUT     := artifacts
ORIG    := original

NAME    := revelados

# Programa BASIC. En la cinta carga el bloque con LOAD ""CODE; en el disco no vale LOAD "", así
# que la versión del disco se saca de la misma fuente cambiándolo por LOAD "cm.bin"CODE.
PROG_BAS   := $(BAS_DIR)/revelados.bas
PROG_TAP   := $(BUILD)/revelados.tap
PROG_NAME  := Revelados
PROG_LINE  := 9999
PROG_DISK_BAS := $(BUILD)/revelados-disk.bas
PROG_DISK_TAP := $(BUILD)/revelados-disk.tap
# Cargador del disco +3: el +3 lo arranca desde la opción Loader del menú
DISK_BAS   := $(BAS_DIR)/disk.bas
DISK_TAP   := $(BUILD)/disk.tap

# Bloque "bin"
BIN_ASM    := $(ASM_DIR)/bin.asm
BIN        := $(BUILD)/bin.bin
BIN_SYM    := $(BUILD)/bin.sym
BIN_ORG    := 53600
BIN_NAME   := bin
# Segundo parámetro de la cabecera CODE (el de la cinta original)
CODE_PARAM2 := 32873

TEXTS_TXT  := $(sort $(wildcard $(ASSETS)/texts/*.txt))
TEXTS_BIN  := $(patsubst $(ASSETS)/texts/%.txt,$(BUILD)/texts/%.bin,$(TEXTS_TXT))
SCREEN_PNG := $(ASSETS)/gfx/screen.png
SCREEN_SCR := $(BUILD)/screen.scr
SCREEN_ORG := 57599
UDG_DIR    := $(ASSETS)/gfx/udg
UDG_BIN    := $(BUILD)/udg.bin
CHARSET_DIR := $(ASSETS)/gfx/charset
CHARSET_BIN := $(BUILD)/charset.bin

TARGET_TZX := $(OUT)/$(NAME).tzx
TARGET_TAP := $(OUT)/$(NAME).tap
TARGET_DSK := $(OUT)/$(NAME).dsk

IMAGE_STAMP := $(BUILD)/.image

.PHONY: all tzx tap dsk bin texts screen graphs check image clean

all: tzx tap dsk
tzx: $(TARGET_TZX)
tap: $(TARGET_TAP)
dsk: $(TARGET_DSK)
bin: $(BIN)
texts: $(TEXTS_BIN)
screen: $(SCREEN_SCR)
graphs: $(UDG_BIN) $(CHARSET_BIN)

$(IMAGE_STAMP): Dockerfile | $(BUILD)
	$(DOCKER) build -t $(IMAGE_REF) .
	touch $@

image: $(IMAGE_STAMP)

$(BUILD) $(BUILD)/texts $(OUT):
	mkdir -p $@

# --- Programa BASIC y cargador del disco ---
# bas2tap fuerza la extensión .tap, así que no admite un temporal .tap.tmp; si falla, se borra
# la salida para no dejar un TAP a medias.
$(PROG_TAP): $(PROG_BAS) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(BAS2TAP) -q -a$(PROG_LINE) -s$(PROG_NAME) $< $@ || { rm -f $@; exit 1; }

$(PROG_DISK_BAS): $(PROG_BAS) | $(BUILD)
	sed 's/LOAD ""CODE/LOAD "cm.bin"CODE/' $< > $@.tmp
	@grep -q 'LOAD "cm.bin"CODE' $@.tmp || { echo "$<: no hay ningún LOAD \"\"CODE"; rm -f $@.tmp; exit 1; }
	mv $@.tmp $@

$(PROG_DISK_TAP): $(PROG_DISK_BAS) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(BAS2TAP) -q -a$(PROG_LINE) -s$(PROG_NAME) $< $@ || { rm -f $@; exit 1; }

$(DISK_TAP): $(DISK_BAS) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(BAS2TAP) -q -a10 -sDISK $< $@ || { rm -f $@; exit 1; }

# --- Datos del bloque "bin" ---
$(BUILD)/texts/%.bin: $(ASSETS)/texts/%.txt $(TEXT2BIN) | $(BUILD)/texts $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(TEXT2BIN) $< $@

$(SCREEN_SCR): $(SCREEN_PNG) $(PNG2SCR) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(PNG2SCR) $< $@

$(UDG_BIN): $(wildcard $(UDG_DIR)/*.png) $(PNG2CHARSET) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(PNG2CHARSET) $@ $(UDG_DIR)

$(CHARSET_BIN): $(wildcard $(CHARSET_DIR)/*.png) $(PNG2CHARSET) | $(BUILD) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(PNG2CHARSET) $@ $(CHARSET_DIR)

# --- Bloque "bin": se ensambla y se comprueba que el listado BASIC usa sus direcciones ---
$(BIN): $(BIN_ASM) $(TEXTS_BIN) $(SCREEN_SCR) $(UDG_BIN) $(CHARSET_BIN) $(PROG_BAS) $(CHECKBAS) | $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PASMO) --bin $(BIN_ASM) $@.tmp $(BIN_SYM) || { rm -f $@.tmp; exit 1; }
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(CHECKBAS) $(PROG_BAS) $(BIN_SYM) || { rm -f $@.tmp; exit 1; }
	mv $@.tmp $@

# --- Cinta, TZX y TAP ---
TAPE_BLOCKS = 'tap:$(PROG_TAP)' 'code:$(BIN_NAME):$(BIN_ORG):$(BIN)'

$(TARGET_TZX): $(PROG_TAP) $(BIN) $(MKTAPE) | $(OUT) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(MKTAPE) --format tzx $@ --param2 $(CODE_PARAM2) $(TAPE_BLOCKS)

$(TARGET_TAP): $(PROG_TAP) $(BIN) $(MKTAPE) | $(OUT) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(MKTAPE) --format tap $@ --param2 $(CODE_PARAM2) $(TAPE_BLOCKS)

# --- Disco +3 ---
# DISK carga REVELADO.BAS, que arranca en la 9999 y carga CM.BIN, como en la cinta.
$(TARGET_DSK): $(DISK_TAP) $(PROG_DISK_TAP) $(BIN) $(MKDSK) | $(OUT) $(IMAGE_STAMP)
	$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(MKDSK) $@ --basic 'DISK:$(DISK_TAP)' \
		--basic 'REVELADO.BAS:$(PROG_DISK_TAP)' --code 'CM.BIN:$(BIN_ORG):$(BIN)'

# --- Comprobación con la cinta y el disco originales ---
# La pantalla de fondo se compara a la vista (--screen): al pasar por el PNG se pierde qué color
# de cada celda es la tinta y cuál el papel (y el atributo de las celdas sin píxeles), así que
# png2scr.py no da los mismos bytes, pero sí la misma imagen.
# Correcciones hechas a propósito sobre el original (--allow, en bytes de los datos del programa,
# que son los mismos en la cinta y en el disco):
#   1284  línea 285: "(M) Menu" -> "(M) Men{E}" (la ú es el UDG E)
# Todo lo demás tiene que salir idéntico.
CHECK_ALLOW_PROG := 1284-1284
check: $(TARGET_TZX) $(TARGET_TAP) $(TARGET_DSK) | $(IMAGE_STAMP)
	@set -e; for f in $(NAME).tzx $(NAME).tap $(NAME).dsk; do \
		test -f $(ORIG)/$$f || { echo "falta $(ORIG)/$$f, el original (no está en el repositorio)"; exit 1; }; \
		case $$f in *.dsk) prog=REVELADO.BAS;; *) prog=$(PROG_NAME);; esac; \
		echo "== $$f"; \
		$(DOCKER_RUN) $(IMAGE_REF) $(PY) $(COMPARE) $(ORIG)/$$f $(OUT)/$$f --screen $(SCREEN_ORG) \
			$$(for r in $(CHECK_ALLOW_PROG); do echo --allow $$prog:$$r; done); \
	done

clean:
	rm -rf $(BUILD) $(TARGET_TZX) $(TARGET_TAP) $(TARGET_DSK)
