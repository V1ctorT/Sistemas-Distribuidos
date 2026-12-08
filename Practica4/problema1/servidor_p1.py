#!/usr/bin/env python3
"""
Práctica 4. RPC - Problema 1: Servidor RPC (calculadora).
Sistemas Distribuidos - Prof. Carmen Lucia Bustillo Hernández.

Expone por RPC la operación `calcular`, basada en el problema 2 de la
práctica 3: el cliente pide el tipo de operación (suma, resta,
multiplicación o división) y la serie de números; el servidor calcula
y regresa el resultado.

Uso:
    python3 servidor_p1.py [--puerto 3001]

El servidor escucha en 0.0.0.0 para que el cliente de la otra
computadora pueda conectarse por el cable de red.
"""

import argparse
import math
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCServer

PUERTO_DEFECTO = 3001

# Alias aceptados, igual que en la práctica 3.
ALIAS = {
    "+": "suma",
    "-": "resta",
    "*": "multiplicacion",
    "mult": "multiplicacion",
    "/": "division",
    "div": "division",
}


def _formatear_resultado(valor):
    """Regresa entero si el resultado es entero (60, no 60.0)."""
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


def calcular(operacion, numeros):
    """Calcula operacion sobre la serie de numeros, de izquierda a derecha.

    operacion: suma, resta, multiplicacion o division (o +, -, *, /).
    numeros: lista de números, por ejemplo [10, 20, 30].
    Regresa un diccionario {"ok": True, "resultado": X} o
    {"ok": False, "error": "..."}.
    """
    op = str(operacion).strip().lower()
    op = ALIAS.get(op, op)

    if op not in ("suma", "resta", "multiplicacion", "division"):
        return {"ok": False,
                "error": "Operación no soportada (%s). Usa suma, resta, "
                         "multiplicacion o division." % operacion}

    try:
        valores = [float(n) for n in numeros]
    except (TypeError, ValueError):
        return {"ok": False, "error": "Todos los valores deben ser números."}

    if not valores:
        return {"ok": False,
                "error": "Debe proporcionar al menos un número."}

    resultado = valores[0]
    if op == "suma":
        for v in valores[1:]:
            resultado += v
    elif op == "resta":
        for v in valores[1:]:
            resultado -= v
    elif op == "multiplicacion":
        for v in valores[1:]:
            resultado *= v
    else:  # division
        for v in valores[1:]:
            if v == 0:
                return {"ok": False, "error": "División entre cero."}
            resultado /= v

    if not math.isfinite(resultado):
        return {"ok": False, "error": "Resultado numérico fuera de rango."}

    return {"ok": True, "resultado": _formatear_resultado(resultado)}


def ping():
    """Prueba de conexión: regresa 'pong' si el servidor responde."""
    return "pong"


class ServidorRPC(ThreadingMixIn, SimpleXMLRPCServer):
    """Servidor XML-RPC con hilos, para atender a varios clientes a la vez."""
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(
        description="Servidor RPC Problema 1 (calculadora).")
    parser.add_argument("--puerto", type=int, default=PUERTO_DEFECTO,
                        help="Puerto de escucha (por defecto 3001).")
    args = parser.parse_args()

    servidor = ServidorRPC(("0.0.0.0", args.puerto), allow_none=True)
    servidor.register_function(calcular, "calcular")
    servidor.register_function(ping, "ping")
    servidor.register_introspection_functions()

    print("[Servidor P1 - Calculadora RPC] Escuchando en puerto %d ..."
          % args.puerto)
    print("Operaciones: suma, resta, multiplicacion, division.")
    print("Presiona Ctrl+C para detener el servidor.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
        servidor.shutdown()


if __name__ == "__main__":
    main()
