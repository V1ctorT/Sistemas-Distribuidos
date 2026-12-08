#!/usr/bin/env python3
"""
Práctica 4. RPC - Problema 3: Cliente RPC (reservación de vuelos).
Sistemas Distribuidos - Prof. Carmen Lucia Bustillo Hernández.

Varios clientes se conectan al mismo servidor RPC (problema 2) para
consultar vuelos y reservar o cancelar asientos. El servidor se
encarga del control de las reservaciones.

Uso:
    python3 cliente_p3.py 192.168.10.1 listar
    python3 cliente_p3.py 192.168.10.1 buscar Cancún
    python3 cliente_p3.py 192.168.10.1 buscar "" nocturno
    python3 cliente_p3.py 192.168.10.1 reservar 3 "Ana López"
    python3 cliente_p3.py 192.168.10.1 cancelar 1
    python3 cliente_p3.py 192.168.10.1 reservaciones
    python3 cliente_p3.py 192.168.10.1 reservaciones 3
    python3 cliente_p3.py 192.168.10.1            (menú interactivo)

Opciones:
    <ip>        IP del servidor (por defecto 192.168.10.1).
    --puerto N  Puerto del servidor (por defecto 3002).
"""

import argparse
import sys
from xmlrpc.client import ServerProxy

IP_DEFECTO = "10.112.206.111"
PUERTO_DEFECTO = 3002


def conectar(ip, puerto):
    """Crea el proxy RPC hacia el servidor."""
    return ServerProxy("http://%s:%d/" % (ip, puerto), allow_none=True)


def imprimir_vuelos(vuelos):
    """Imprime la lista de vuelos en forma de tabla."""
    if not vuelos:
        print("No se encontraron vuelos.")
        return
    print("%-4s %-13s %-18s %-15s %-13s %-11s %s" % (
        "ID", "Aerolínea", "Origen", "Destino", "Tipo", "Horario",
        "Disponibles"))
    print("-" * 95)
    for vuelo in vuelos:
        print("%-4d %-13s %-18s %-15s %-13s %-11s %d/%d" % (
            vuelo["id"], vuelo["aerolinea"], vuelo["origen"],
            vuelo["destino"], vuelo["tipo"], vuelo["horario"],
            vuelo["asientos_disponibles"], vuelo["asientos_totales"]))


def imprimir_reservaciones(reservaciones):
    """Imprime la lista de reservaciones en forma de tabla."""
    if not reservaciones:
        print("No hay reservaciones.")
        return
    print("%-6s %-8s %-22s %-8s %s" % (
        "Resv.", "Vuelo", "Pasajero", "Asiento", "Estado"))
    print("-" * 60)
    for reserva in reservaciones:
        print("%-6d %-8d %-22s %-8d %s" % (
            reserva["id"], reserva["vuelo_id"], reserva["pasajero"],
            reserva["asiento"], reserva["estado"]))


def cmd_listar(proxy):
    imprimir_vuelos(proxy.listar_vuelos())
    return 0


def cmd_buscar(proxy, destino, horario, tipo):
    imprimir_vuelos(proxy.buscar_vuelos(destino or "", horario or "",
                                        tipo or ""))
    return 0


def cmd_reservar(proxy, vuelo_id, pasajero):
    try:
        respuesta = proxy.reservar(int(vuelo_id), pasajero)
    except Exception as error:  # noqa: BLE001
        print("ERROR: No se pudo comunicar con el servidor: %s" % error)
        return 2
    if respuesta.get("ok"):
        print("Reservación confirmada:")
        print("  Reserva ID: %d" % respuesta["reserva_id"])
        print("  Pasajero: %s" % respuesta["pasajero"])
        print("  Vuelo %d: %s -> %s (%s, %s)"
              % (respuesta["vuelo_id"], respuesta["origen"],
                 respuesta["destino"], respuesta["aerolinea"],
                 respuesta["horario"]))
        print("  Asiento: %d" % respuesta["asiento"])
        print("  Asientos disponibles ahora: %d"
              % respuesta["asientos_disponibles"])
        return 0
    print("ERROR: %s" % respuesta.get("error", "Error desconocido."))
    return 2


def cmd_cancelar(proxy, reserva_id):
    try:
        respuesta = proxy.cancelar(int(reserva_id))
    except Exception as error:  # noqa: BLE001
        print("ERROR: No se pudo comunicar con el servidor: %s" % error)
        return 2
    if respuesta.get("ok"):
        print("Reservación %d cancelada." % respuesta["reserva_id"])
        print("  Pasajero: %s" % respuesta["pasajero"])
        print("  Vuelo %d, asiento %d liberado."
              % (respuesta["vuelo_id"], respuesta["asiento"]))
        return 0
    print("ERROR: %s" % respuesta.get("error", "Error desconocido."))
    return 2


def cmd_reservaciones(proxy, vuelo_id):
    imprimir_reservaciones(proxy.listar_reservaciones(int(vuelo_id or 0)))
    return 0


def modo_interactivo(proxy):
    """Menú interactivo para reservar y cancelar asientos."""
    print("=== Reservación de Vuelos (RPC) ===")
    while True:
        print("\n1. Ver todos los vuelos")
        print("2. Buscar vuelo por destino")
        print("3. Reservar un asiento")
        print("4. Cancelar una reservación")
        print("5. Ver reservaciones")
        print("0. Salir")
        opcion = input("Opción: ").strip()
        if opcion == "0":
            break
        if opcion == "1":
            cmd_listar(proxy)
        elif opcion == "2":
            destino = input("Destino (vacío = todos): ").strip()
            horario = input("Horario (matutino, vespertino, nocturno o "
                            "vacío): ").strip()
            cmd_buscar(proxy, destino, horario, "")
        elif opcion == "3":
            vuelo_id = input("ID del vuelo: ").strip()
            pasajero = input("Nombre del pasajero: ").strip()
            if vuelo_id and pasajero:
                cmd_reservar(proxy, vuelo_id, pasajero)
            else:
                print("Faltan datos.")
        elif opcion == "4":
            reserva_id = input("ID de la reservación: ").strip()
            if reserva_id:
                cmd_cancelar(proxy, reserva_id)
            else:
                print("Falta el ID de la reservación.")
        elif opcion == "5":
            vuelo_id = input("ID del vuelo (vacío = todas): ").strip()
            cmd_reservaciones(proxy, vuelo_id or "0")
        else:
            print("Opción inválida.")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Cliente RPC Problema 3 (reservación de vuelos).")
    parser.add_argument("ip", nargs="?", default=IP_DEFECTO,
                        help="IP del servidor (por defecto 192.168.10.1).")
    parser.add_argument("comando", nargs="?", default="",
                        choices=["", "listar", "buscar", "reservar",
                                 "cancelar", "reservaciones"],
                        help="Comando (vacío = menú interactivo).")
    parser.add_argument("arg1", nargs="?", default="")
    parser.add_argument("arg2", nargs="?", default="")
    parser.add_argument("--puerto", type=int, default=PUERTO_DEFECTO,
                        help="Puerto del servidor (por defecto 3002).")
    args = parser.parse_args()

    proxy = conectar(args.ip, args.puerto)
    try:
        if proxy.ping() != "pong":
            print("ERROR: El servidor no responde en %s:%d."
                  % (args.ip, args.puerto))
            return 2
    except Exception as error:  # noqa: BLE001
        print("ERROR: No se pudo conectar con el servidor %s:%d: %s"
              % (args.ip, args.puerto, error))
        return 2

    if args.comando == "":
        return modo_interactivo(proxy)
    if args.comando == "listar":
        return cmd_listar(proxy)
    if args.comando == "buscar":
        return cmd_buscar(proxy, args.arg1, args.arg2, "")
    if args.comando == "reservar":
        if not args.arg1 or not args.arg2:
            print("Uso: reservar <id_vuelo> \"<pasajero>\"")
            return 2
        return cmd_reservar(proxy, args.arg1, args.arg2)
    if args.comando == "cancelar":
        if not args.arg1:
            print("Uso: cancelar <id_reservacion>")
            return 2
        return cmd_cancelar(proxy, args.arg1)
    if args.comando == "reservaciones":
        return cmd_reservaciones(proxy, args.arg1 or "0")
    return 2


if __name__ == "__main__":
    sys.exit(main())
