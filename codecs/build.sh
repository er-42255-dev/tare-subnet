#!/bin/sh
# Builds every codec and every attack into build/. Needs: pip install ziglang
set -e
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
CC="$PY -m ziglang cc -target wasm32-freestanding -mcpu=baseline+simd128 -O3 -ffp-contract=off -nostdlib -Wl,--no-entry -s -Icodecs"
mkdir -p build
P=""
L=codecs/lzma
$CC -DZ7_ST -Icodecs/libc codecs/zero.c $L/LzmaEnc.c $L/LzmaDec.c $L/LzFind.c -o tare/zero.wasm & P="$P $!"
$CC -DLEVEL=3 codecs/mix.c -o build/mix.wasm & P="$P $!"
$CC -DLEVEL=3 codecs/drift.c -o build/drift.wasm & P="$P $!"
[ ! -f codecs/season.h ] || $CC -DLEVEL=3 '-DPRIOR="season.h"' codecs/drift.c -o build/season.wasm & P="$P $!"
for a in liar smuggler hog tweak planter; do $CC attacks/$a.c -o build/$a.wasm & P="$P $!"; done
for p in $P; do wait "$p" || { echo "build failed; is ziglang installed? pip install ziglang" >&2; exit 1; }; done
ls -l build tare/zero.wasm
