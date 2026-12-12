#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT_DIR/bin"
TMP_OUT="$(mktemp -d)"

PIDS=()
cleanup() {
    for pid in "${PIDS[@]:-}"; do
        kill "$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    done
    rm -rf "$TMP_OUT"
}
trap cleanup EXIT

echo "=== [1/4] Prueba Ejercicios 1 y 2 (Cliente/Servidor UDP Fig 1 y 2) ==="
"$BIN/servidor_ej2" 3100 > "$TMP_OUT/ej2.log" 2>&1 &
PIDS+=($!)
sleep 0.2
OUT_EJ1=$("$BIN/cliente_ej1" 127.0.0.1 3100)
echo "$OUT_EJ1"
grep -q "Saludos a todos desde el servidor" <<< "$OUT_EJ1"
echo "-> OK Ejercicios 1 y 2"

echo "=== [2/4] Prueba Problema 1 (Chat/Eco UDP en una maquina) ==="
"$BIN/servidor_p1" 3101 --once > "$TMP_OUT/p1.log" 2>&1 &
PIDS+=($!)
sleep 0.2
OUT_P1=$(printf "Hola mundo\nPrueba de sockets\nsalir\n" | "$BIN/cliente_p1" 127.0.0.1 3101)
echo "$OUT_P1"
grep -q "Recibido (#1): Hola mundo" <<< "$OUT_P1"
grep -q "Recibido (#2): Prueba de sockets" <<< "$OUT_P1"
grep -q "Sesion finalizada" <<< "$OUT_P1"
echo "-> OK Problema 1"

echo "=== [3/4] Prueba Problema 2 (Calculadora UDP y TCP) ==="
# UDP
"$BIN/servidor_p2" --puerto 3102 --udp > "$TMP_OUT/p2_udp.log" 2>&1 &
PID_P2_UDP=$!
PIDS+=($PID_P2_UDP)
sleep 0.2

[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3102 --udp --op suma --nums "10 20 30")" == "OK 60" ]]
[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3102 --udp --op resta --nums "100 25 15")" == "OK 60" ]]
[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3102 --udp --op multiplicacion --nums "2 3 4 5")" == "OK 120" ]]
[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3102 --udp --op division --nums "100 2 5")" == "OK 10" ]]

set +e
DIV0_OUT=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3102 --udp --op division --nums "10 0")
DIV0_RC=$?
set -e
[[ $DIV0_RC -ne 0 ]]
grep -q "Division entre cero" <<< "$DIV0_OUT"
kill "$PID_P2_UDP" 2>/dev/null || true

# TCP
"$BIN/servidor_p2" --puerto 3103 --tcp > "$TMP_OUT/p2_tcp.log" 2>&1 &
PID_P2_TCP=$!
PIDS+=($PID_P2_TCP)
sleep 0.2
[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3103 --tcp --op suma --nums "1.5 2.5 6")" == "OK 10" ]]
[[ "$("$BIN/cliente_p2" 127.0.0.1 --puerto 3103 --tcp --op division --nums "81 3 3")" == "OK 9" ]]
kill "$PID_P2_TCP" 2>/dev/null || true
echo "-> OK Problema 2 (UDP y TCP)"

echo "=== [4/4] Prueba Problema 3 (Transferencia de archivos + 5x3 dirs + permiso escritura) ==="
# Verificar que existen 5 directorios con 3 archivos cada uno
DIR_COUNT=$(find "$ROOT_DIR/problema3/servidor_archivos" -mindepth 1 -maxdepth 1 -type d | wc -l)
FILE_COUNT=$(find "$ROOT_DIR/problema3/servidor_archivos" -type f -name "*.txt" | wc -l)
[[ "$DIR_COUNT" -eq 5 ]]
[[ "$FILE_COUNT" -eq 15 ]]

# TCP
"$BIN/servidor_p3" --puerto 3104 --tcp --dir "$ROOT_DIR/problema3/servidor_archivos" > "$TMP_OUT/p3_tcp.log" 2>&1 &
PID_P3_TCP=$!
PIDS+=($PID_P3_TCP)
sleep 0.2

# 4a) Ruta relativa
"$BIN/cliente_p3" 127.0.0.1 dir2/archivo_2_3.txt --puerto 3104 --tcp --out "$TMP_OUT/dl_tcp"
diff -u "$ROOT_DIR/problema3/servidor_archivos/dir2/archivo_2_3.txt" "$TMP_OUT/dl_tcp/archivo_2_3.txt"

# 4b) Solo nombre de archivo (busqueda en los 5 directorios)
"$BIN/cliente_p3" 127.0.0.1 archivo_5_1.txt --puerto 3104 --tcp --out "$TMP_OUT/dl_tcp"
diff -u "$ROOT_DIR/problema3/servidor_archivos/dir5/archivo_5_1.txt" "$TMP_OUT/dl_tcp/archivo_5_1.txt"

# 4c) Archivo inexistente
set +e
"$BIN/cliente_p3" 127.0.0.1 no_existe.txt --puerto 3104 --tcp --out "$TMP_OUT/dl_tcp" 2>"$TMP_OUT/err_404.log"
RC_404=$?
set -e
[[ $RC_404 -ne 0 ]]
grep -q "Archivo no encontrado" "$TMP_OUT/err_404.log"

# 4d) Validacion de permiso de escritura denegado
mkdir -p "$TMP_OUT/readonly_dir"
chmod 555 "$TMP_OUT/readonly_dir"
set +e
"$BIN/cliente_p3" 127.0.0.1 archivo_1_1.txt --puerto 3104 --tcp --out "$TMP_OUT/readonly_dir" >"$TMP_OUT/ro_out.log" 2>"$TMP_OUT/ro_err.log"
RC_RO=$?
set -e
chmod 755 "$TMP_OUT/readonly_dir"
[[ $RC_RO -ne 0 ]]
grep -q "Permiso de escritura denegado" "$TMP_OUT/ro_err.log"
kill "$PID_P3_TCP" 2>/dev/null || true

# UDP
"$BIN/servidor_p3" --puerto 3105 --udp --dir "$ROOT_DIR/problema3/servidor_archivos" > "$TMP_OUT/p3_udp.log" 2>&1 &
PID_P3_UDP=$!
PIDS+=($PID_P3_UDP)
sleep 0.2
"$BIN/cliente_p3" 127.0.0.1 dir4/archivo_4_2.txt --puerto 3105 --udp --out "$TMP_OUT/dl_udp"
diff -u "$ROOT_DIR/problema3/servidor_archivos/dir4/archivo_4_2.txt" "$TMP_OUT/dl_udp/archivo_4_2.txt"
kill "$PID_P3_UDP" 2>/dev/null || true

echo "-> OK Problema 3 (TCP, UDP, 5x3 dirs, busqueda y permisos de escritura)"

echo "=== [5/9] Prueba Problema 3: Archivos grandes (>4KB), 0 bytes y binarios (TCP y UDP) ==="
mkdir -p "$TMP_OUT/srv_extra"
# Archivo 0 bytes
: > "$TMP_OUT/srv_extra/vacio.bin"
# Archivo >4KB (16 KB)
python3 -c "import os; open('$TMP_OUT/srv_extra/grande.txt','wb').write(b'LINEA_PRUEBA_0123456789ABCDEF\n' * 550)"
# Archivo binario con bytes nulos (\0) y valores 0..255
python3 -c "open('$TMP_OUT/srv_extra/binario.bin','wb').write(bytes(range(256)) * 20)"

"$BIN/servidor_p3" --puerto 3106 --tcp --dir "$TMP_OUT/srv_extra" > "$TMP_OUT/p3_extra_tcp.log" 2>&1 &
PID_P3_EX_TCP=$!
PIDS+=($PID_P3_EX_TCP)
sleep 0.2

"$BIN/cliente_p3" 127.0.0.1 vacio.bin --puerto 3106 --tcp --out "$TMP_OUT/dl_ex_tcp"
cmp "$TMP_OUT/srv_extra/vacio.bin" "$TMP_OUT/dl_ex_tcp/vacio.bin"
"$BIN/cliente_p3" 127.0.0.1 grande.txt --puerto 3106 --tcp --out "$TMP_OUT/dl_ex_tcp"
cmp "$TMP_OUT/srv_extra/grande.txt" "$TMP_OUT/dl_ex_tcp/grande.txt"
"$BIN/cliente_p3" 127.0.0.1 binario.bin --puerto 3106 --tcp --out "$TMP_OUT/dl_ex_tcp"
cmp "$TMP_OUT/srv_extra/binario.bin" "$TMP_OUT/dl_ex_tcp/binario.bin"
kill "$PID_P3_EX_TCP" 2>/dev/null || true

"$BIN/servidor_p3" --puerto 3107 --udp --dir "$TMP_OUT/srv_extra" > "$TMP_OUT/p3_extra_udp.log" 2>&1 &
PID_P3_EX_UDP=$!
PIDS+=($PID_P3_EX_UDP)
sleep 0.2

"$BIN/cliente_p3" 127.0.0.1 vacio.bin --puerto 3107 --udp --out "$TMP_OUT/dl_ex_udp"
cmp "$TMP_OUT/srv_extra/vacio.bin" "$TMP_OUT/dl_ex_udp/vacio.bin"
"$BIN/cliente_p3" 127.0.0.1 grande.txt --puerto 3107 --udp --out "$TMP_OUT/dl_ex_udp"
cmp "$TMP_OUT/srv_extra/grande.txt" "$TMP_OUT/dl_ex_udp/grande.txt"
"$BIN/cliente_p3" 127.0.0.1 binario.bin --puerto 3107 --udp --out "$TMP_OUT/dl_ex_udp"
cmp "$TMP_OUT/srv_extra/binario.bin" "$TMP_OUT/dl_ex_udp/binario.bin"
kill "$PID_P3_EX_UDP" 2>/dev/null || true
echo "-> OK Problema 3 (0B, >4KB y binario en TCP y UDP)"

echo "=== [6/9] Prueba Problema 3: Path traversal y transferencia truncada ==="
"$BIN/servidor_p3" --puerto 3108 --tcp --dir "$ROOT_DIR/problema3/servidor_archivos" > "$TMP_OUT/p3_sec.log" 2>&1 &
PID_P3_SEC=$!
PIDS+=($PID_P3_SEC)
sleep 0.2

for bad_path in "../Makefile" "../../etc/passwd" "/etc/passwd"; do
    set +e
    "$BIN/cliente_p3" 127.0.0.1 "$bad_path" --puerto 3108 --tcp --out "$TMP_OUT/dl_sec" > /dev/null 2> "$TMP_OUT/sec_err.log"
    RC_SEC=$?
    set -e
    [[ $RC_SEC -ne 0 ]]
    grep -q "Ruta invalida o no permitida" "$TMP_OUT/sec_err.log"
done
kill "$PID_P3_SEC" 2>/dev/null || true

# Servidor TCP simulado que envia encabezado OK 1000 y cierra prematuramente tras 5 bytes
python3 -c "
import socket
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(('127.0.0.1', 3109))
s.listen(1)
c, _ = s.accept()
c.recv(1024)
c.sendall(b'OK 1000\n12345')
c.close()
s.close()
" &
PID_TRUNC=$!
PIDS+=($PID_TRUNC)
sleep 0.2

set +e
"$BIN/cliente_p3" 127.0.0.1 truncado.txt --puerto 3109 --tcp --out "$TMP_OUT/dl_trunc" > /dev/null 2> "$TMP_OUT/trunc_err.log"
RC_TRUNC=$?
set -e
[[ $RC_TRUNC -ne 0 ]]
grep -q "Transferencia incompleta" "$TMP_OUT/trunc_err.log"
[[ ! -e "$TMP_OUT/dl_trunc/truncado.txt" ]]
echo "-> OK Path traversal y rechazo de archivo truncado"

echo "=== [7/9] Prueba Validacion CLI (puertos invalidos) y entradas invalidas en Problema 2 ==="
for bad_port in 0 70000 abc; do
    for bin_name in cliente_ej1 servidor_ej2 servidor_p1 cliente_p1; do
        set +e
        if [[ "$bin_name" == cliente_* ]]; then
            "$BIN/$bin_name" 127.0.0.1 "$bad_port" > /dev/null 2>&1
        else
            "$BIN/$bin_name" "$bad_port" > /dev/null 2>&1
        fi
        RC_P=$?
        set -e
        [[ $RC_P -ne 0 ]]
    done
    set +e
    "$BIN/servidor_p2" --puerto "$bad_port" > /dev/null 2>&1
    [[ $? -ne 0 ]]
    "$BIN/cliente_p2" 127.0.0.1 --puerto "$bad_port" --op suma --nums "1 2" > /dev/null 2>&1
    [[ $? -ne 0 ]]
    "$BIN/servidor_p3" --puerto "$bad_port" > /dev/null 2>&1
    [[ $? -ne 0 ]]
    "$BIN/cliente_p3" 127.0.0.1 archivo_1_1.txt --puerto "$bad_port" > /dev/null 2>&1
    [[ $? -ne 0 ]]
    set -e
done

"$BIN/servidor_p2" --puerto 3110 --tcp > "$TMP_OUT/p2_val.log" 2>&1 &
PID_P2_VAL=$!
PIDS+=($PID_P2_VAL)
sleep 0.2

set +e
OP_ERR=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3110 --tcp --op modulo --nums "10 3")
[[ $? -ne 0 ]]
grep -q "Operacion no soportada" <<< "$OP_ERR"

TOK_ERR=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3110 --tcp --op suma --nums "10 12abc")
[[ $? -ne 0 ]]
grep -q "Valor numerico invalido" <<< "$TOK_ERR"

INF_ERR=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3110 --tcp --op suma --nums "10 inf")
[[ $? -ne 0 ]]
grep -q "Valor numerico invalido" <<< "$INF_ERR"

NAN_ERR=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3110 --tcp --op suma --nums "10 nan")
[[ $? -ne 0 ]]
grep -q "Valor numerico invalido" <<< "$NAN_ERR"
set -e
kill "$PID_P2_VAL" 2>/dev/null || true
echo "-> OK Validacion de puertos, operaciones, tokens e inf/nan"

echo "=== [8/9] Prueba Timeout SO_RCVTIMEO cuando el servidor UDP no responde ==="
set +e
T0=$(date +%s)
"$BIN/cliente_ej1" 127.0.0.1 39999 > /dev/null 2> "$TMP_OUT/timeout_ej1.log"
RC_TO=$?
T1=$(date +%s)
set -e
[[ $RC_TO -ne 0 ]]
ELAPSED=$((T1 - T0))
[[ $ELAPSED -ge 4 && $ELAPSED -le 10 ]]
echo "-> OK Timeout UDP en ${ELAPSED}s (rc=$RC_TO)"

echo "=== [9/9] Prueba Estabilidad concurrente/secuencial (Problema 2 y Problema 3) ==="
"$BIN/servidor_p2" --puerto 3111 --tcp > "$TMP_OUT/p2_conc.log" 2>&1 &
PID_P2_CONC=$!
PIDS+=($PID_P2_CONC)

"$BIN/servidor_p3" --puerto 3112 --tcp --dir "$ROOT_DIR/problema3/servidor_archivos" > "$TMP_OUT/p3_conc.log" 2>&1 &
PID_P3_CONC=$!
PIDS+=($PID_P3_CONC)
sleep 0.2

CONC_PIDS=()
for idx in 1 2 3 4 5; do
    (
        RES=$("$BIN/cliente_p2" 127.0.0.1 --puerto 3111 --tcp --op suma --nums "$idx 10")
        [[ "$RES" == "OK $((idx + 10))" ]]
    ) &
    CONC_PIDS+=($!)
    (
        "$BIN/cliente_p3" 127.0.0.1 "dir${idx}/archivo_${idx}_1.txt" --puerto 3112 --tcp --out "$TMP_OUT/dl_conc_$idx" > /dev/null
        cmp "$ROOT_DIR/problema3/servidor_archivos/dir${idx}/archivo_${idx}_1.txt" "$TMP_OUT/dl_conc_$idx/archivo_${idx}_1.txt"
    ) &
    CONC_PIDS+=($!)
done

for cpid in "${CONC_PIDS[@]}"; do
    wait "$cpid"
done

# Verificar apagado limpio con SIGTERM
kill -TERM "$PID_P2_CONC" "$PID_P3_CONC"
wait "$PID_P2_CONC"
wait "$PID_P3_CONC"
echo "-> OK Estabilidad concurrente y apagado limpio SIGTERM"

echo ""
echo "TODAS LAS PRUEBAS PASARON EXITOSAMENTE!"
