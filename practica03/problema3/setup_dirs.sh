#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="$(cd "$(dirname "$0")" && pwd)/servidor_archivos"
mkdir -p "$BASE_DIR"

for d in 1 2 3 4 5; do
    DIR="$BASE_DIR/dir$d"
    mkdir -p "$DIR"
    for f in 1 2 3; do
        FILE="$DIR/archivo_${d}_${f}.txt"
        cat > "$FILE" <<EOF
=== Archivo ${f} del Directorio ${d} ===
Practica 3 - Sistemas Distribuidos (UNAM)
Ruta en servidor: dir${d}/archivo_${d}_${f}.txt
Contenido de prueba para transferencia cliente-servidor mediante sockets.
Linea de verificacion #${d}${f}
EOF
    done
done

echo "Generados 5 directorios con 3 archivos de texto cada uno en: $BASE_DIR"
