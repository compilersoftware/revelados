# syntax=docker/dockerfile:1

# Contenedor con las herramientas para construir Revelados. Todo se compila desde las fuentes,
# fijadas por etiqueta o commit:
#
#   bas2tap  tokenizador de BASIC del Spectrum (texto -> TAP)
#            https://github.com/speccyorg/bas2tap
#   pasmo    ensamblador Z80 (monta el bloque "bin": textos, gráficos y la rutina de volcado)
#            https://github.com/compilersoftware/pasmo
#   iDSK     herramienta de imágenes de disco DSK (disco +3)
#            https://github.com/cpcsdk/idsk
#
# Para actualizar una herramienta, cambia su etiqueta o commit (y su suma, si la tiene).
ARG BAS2TAP_COMMIT=a2e7815d0554bd1d73c940ebeffc1269f8779565
ARG BAS2TAP_SHA256=d80fea77af2fe4aff525d60319ca59fa146438a0b6902ecfa187dbd47641fcba
ARG PASMO_TAG=0.5.5
ARG IDSK_COMMIT=995b9abc81861cc83aabb758e2e1577eab634b70
ARG IDSK_SHA256=b0a777f213c5d36c15aa48500961d4f658b4a81f72f73bf70e1b24b6ba6ba14a

# bas2tap y pasmo
FROM debian:bookworm-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git gcc g++ libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/build

# bas2tap: un solo fichero C (de un tar.gz comprobando su suma).
ARG BAS2TAP_COMMIT
ARG BAS2TAP_SHA256
RUN curl -fsSL -o bas2tap.tar.gz \
        "https://github.com/speccyorg/bas2tap/archive/${BAS2TAP_COMMIT}.tar.gz" \
    && echo "${BAS2TAP_SHA256}  bas2tap.tar.gz" | sha256sum -c - \
    && mkdir bas2tap \
    && tar -xzf bas2tap.tar.gz --strip-components=1 -C bas2tap \
    && cd bas2tap \
    && gcc -O2 -w -static -o bas2tap bas2tap.c -lm \
    && strip bas2tap

# pasmo, como en sokobIAn. Los ficheros de autotools son anteriores a ARM64, así que se compilan
# las fuentes directamente (la lista es la de pasmo_SOURCES en Makefile.am).
ARG PASMO_TAG
RUN git clone -q --depth 1 --branch "${PASMO_TAG}" https://github.com/compilersoftware/pasmo.git pasmo \
    && cd pasmo \
    && g++ -O2 -static -DVERSION="\"${PASMO_TAG}\"" -o pasmo \
        pasmo.cxx asm.cxx asmerror.cxx asmfile.cxx cpc.cxx macro.cxx \
        nullstream.cxx pasmotypes.cxx spectrum.cxx tap.cxx token.cxx tzx.cxx \
    && strip pasmo

# iDSK, estático, como en sokobIAn (de un tar.gz comprobando su suma).
FROM debian:bookworm-slim AS idsk-build

ARG IDSK_COMMIT
ARG IDSK_SHA256

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl cmake make g++ \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/idsk

RUN curl -fsSL -o idsk.tar.gz \
        "https://github.com/cpcsdk/idsk/archive/${IDSK_COMMIT}.tar.gz" \
    && echo "${IDSK_SHA256}  idsk.tar.gz" | sha256sum -c - \
    && mkdir src \
    && tar -xzf idsk.tar.gz --strip-components=1 -C src

# Las fuentes usan especificaciones de excepción dinámicas, anteriores a C++17.
RUN cmake -S src -B build -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_CXX_STANDARD=14 -DCMAKE_EXE_LINKER_FLAGS=-static \
    && cmake --build build \
    && strip build/iDSK

FROM debian:bookworm-slim

# Las herramientas están en /usr/local/bin. Los scripts del proyecto (tools/*.py) corren con
# Python (con Pillow, para los PNG) desde el volumen montado. No hay ENTRYPOINT: todo se invoca
# explícitamente (docker run --rm IMAGEN bas2tap ...).
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pil \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /tmp/build/bas2tap/bas2tap /usr/local/bin/bas2tap
COPY --from=build /tmp/build/pasmo/pasmo /usr/local/bin/pasmo
COPY --from=idsk-build /tmp/idsk/build/iDSK /usr/local/bin/iDSK
