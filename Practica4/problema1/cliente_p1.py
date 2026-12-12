#!/usr/bin/env python3
"""
Práctica 4. RPC - Problema 1: Cliente RPC (calculadora).
Sistemas Distribuidos - Prof. Carmen Lucia Bustillo Hernández.

Se conecta al servidor RPC del problema 1 y pide el cálculo de una
operación (suma, resta, multiplicación o división) sobre una serie
de números. El servidor regresa el resultado.
"""

import argparse
import sys
from xmlrpc.client import ServerProxy

IP_DEFECTO = "192.168.42.185"
PUERTO_DEFECTO = 3001


def conectar(ip, puerto):
    """Crea el proxy RPC hacia el servidor."""
    return ServerProxy("http://%s:%d/" % (ip, puerto), allow_none=True)


def pedir_calculo(proxy, operacion, numeros):
    """Llama al RPC calcular y regresa (exito, texto)."""
    try:
        respuesta = proxy.calcular(operacion, numeros)
    except Exception as error:  # noqa: BLE001 - el error se muestra al usuario
        return False, "No se pudo comunicar con el servidor: %s" % error
    if respuesta.get("ok"):
        return True, "OK %s" % respuesta["resultado"]
    return False, "ERROR: %s" % respuesta.get("error", "Error desconocido.")


def modo_directo(proxy, operacion, numeros_texto):
    """Una sola operación por línea de comandos, como en la práctica 3."""
    try:
        numeros = [float(n) for n in numeros_texto.split()]
    except ValueError:
        print("ERROR: Todos los valores deben ser números.")
        return 2
    exito, texto = pedir_calculo(proxy, operacion, numeros)
    print(texto)
    return 0 if exito else 2


def modo_interactivo(proxy):
    """Menú interactivo, igual al cliente de la práctica 3."""
    print("=== Calculadora Distribuida (RPC) ===")
    opciones = {
        "1": "suma",
        "2": "resta",
        "3": "multiplicacion",
        "4": "division",
    }
    while True:
        print("\nSeleccione operación:")
        print("  1. Suma")
        print("  2. Resta")
        print("  3. Multiplicación")
        print("  4. División")
        print("  0. Salir")
        opcion = input("Opción: ").strip()
        if opcion == "0":
            break
        operacion = opciones.get(opcion)
        if operacion is None:
            print("Opción inválida.")
            continue
        numeros_texto = input(
            "Ingrese la serie de números separados por espacio: ").strip()
        if not numeros_texto:
            print("Entrada vacía.")
            continue
        try:
            numeros = [float(n) for n in numeros_texto.split()]
        except ValueError:
            print("ERROR: Todos los valores deben ser números.")
            continue
        exito, texto = pedir_calculo(proxy, operacion, numeros)
        print("Respuesta del servidor: %s" % texto)
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Cliente RPC Problema 1 (calculadora).")
    parser.add_argument("ip", nargs="?", default=IP_DEFECTO,
                        help="IP del servidor (por defecto 192.168.10.1).")
    parser.add_argument("--puerto", type=int, default=PUERTO_DEFECTO,
                        help="Puerto del servidor (por defecto 3001).")
    parser.add_argument("--op", default="",
                        help="Operación: suma, resta, multiplicacion o "
                             "division.")
    parser.add_argument("--nums", default="",
                        help='Serie de números entre comillas, por ejemplo '
                             '"10 20 30".')
    args = parser.parse_args()

    proxy = conectar(args.ip, args.puerto)

    if args.op and args.nums:
        return modo_directo(proxy, args.op, args.nums)
    if args.op or args.nums:
        print("ERROR: Para el modo directo se necesitan --op y --nums.")
        return 2
    return modo_interactivo(proxy)


if __name__ == "__main__":
    sys.exit(main())
