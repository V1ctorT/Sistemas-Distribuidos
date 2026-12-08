#!/usr/bin/env python3
"""
Práctica 4. RPC - Problemas 2 y 3: Servidor RPC (dos servicios).
Sistemas Distribuidos - Prof. Carmen Lucia Bustillo Hernández.

Un solo servidor RPC con dos servicios, como pide el problema 3
("agregue un segundo servicio al servidor que creó en el punto
anterior"):

  Servicio 1 - Copia remota de archivos (problema 2):
      listar, leer_archivo, escribir_archivo, crear_directorio, existe.
      Los archivos del servidor viven en la carpeta servidor_archivos/
      junto a este script.

  Servicio 2 - Reservación de vuelos (problema 3):
      listar_vuelos, buscar_vuelos, reservar, cancelar,
      listar_reservaciones, ver_reservacion, contar_registros.
      Los datos viven en una base de datos SQLite (vuelos.db).
      Se manejan 3 aerolíneas, 5 destinos nacionales y 5
      internacionales, 30 asientos por vuelo, 3 horarios
      (matutino, vespertino y nocturno) y cancelación de reservación.

Uso:
    python3 servidor_p2.py [--puerto 3002] [--reset]

    --reset  Borra la base de datos y la vuelve a crear con los
             12 vuelos iniciales (30 asientos libres cada uno).
"""

import argparse
import os
import sqlite3
import threading
from socketserver import ThreadingMixIn
from xmlrpc.client import Binary
from xmlrpc.server import SimpleXMLRPCServer

PUERTO_DEFECTO = 3002
ASIENTOS_POR_VUELO = 30

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAIZ_ARCHIVOS = os.path.join(BASE_DIR, "servidor_archivos")
RUTA_BD = os.path.join(BASE_DIR, "vuelos.db")

# 12 vuelos iniciales: 3 aerolíneas, 6 destinos nacionales y 6
# internacionales (mínimo 5 y 5, como pide la práctica), con los
# 3 horarios repartidos. Cada vuelo tiene 30 asientos.
VUELOS_INICIALES = [
    # aerolínea, origen, destino, tipo, horario
    ("Aeroméxico", "Ciudad de México", "Guadalajara", "nacional", "matutino"),
    ("Aeroméxico", "Ciudad de México", "Monterrey", "nacional", "vespertino"),
    ("Volaris", "Ciudad de México", "Cancún", "nacional", "matutino"),
    ("Volaris", "Guadalajara", "Tijuana", "nacional", "nocturno"),
    ("Viva Aerobus", "Monterrey", "Ciudad de México", "nacional", "vespertino"),
    ("Aeroméxico", "Ciudad de México", "Nueva York", "internacional", "matutino"),
    ("Aeroméxico", "Ciudad de México", "Madrid", "internacional", "nocturno"),
    ("Volaris", "Guadalajara", "Los Ángeles", "internacional", "vespertino"),
    ("Viva Aerobus", "Cancún", "Bogotá", "internacional", "matutino"),
    ("Aeroméxico", "Ciudad de México", "París", "internacional", "nocturno"),
    ("Volaris", "Ciudad de México", "Mérida", "nacional", "nocturno"),
    ("Viva Aerobus", "Monterrey", "Houston", "internacional", "vespertino"),
]

# Un solo candado para la base de datos: el servidor atiende a varios
# clientes a la vez y dos reservaciones no deben tomar el mismo asiento.
candado_bd = threading.Lock()


# ----------------------------------------------------------------------
# Servicio 1: copia remota de archivos
# ----------------------------------------------------------------------

def _ruta_segura(ruta):
    """Convierte una ruta relativa en una ruta dentro de servidor_archivos.

    Rechaza rutas absolutas y ".." para que un cliente no pueda salir
    de la carpeta del servidor. Regresa la ruta absoluta o None.
    """
    if ruta is None:
        ruta = ""
    ruta = str(ruta).replace("\\", "/").strip()
    if ruta.startswith("/") or ":" in ruta:
        return None
    destino = os.path.realpath(os.path.join(RAIZ_ARCHIVOS, ruta))
    if destino != RAIZ_ARCHIVOS and not destino.startswith(RAIZ_ARCHIVOS + os.sep):
        return None
    return destino


def ping():
    """Prueba de conexión: regresa 'pong' si el servidor responde."""
    return "pong"


def listar(ruta=""):
    """Lista los archivos y subdirectorios de una ruta del servidor."""
    destino = _ruta_segura(ruta)
    if destino is None:
        return {"ok": False, "error": "Ruta no permitida: %s" % ruta}
    if not os.path.isdir(destino):
        return {"ok": False, "error": "No existe el directorio: %s" % ruta}
    entradas = []
    for nombre in sorted(os.listdir(destino)):
        ruta_completa = os.path.join(destino, nombre)
        if os.path.islink(ruta_completa):
            continue
        if os.path.isdir(ruta_completa):
            entradas.append({"nombre": nombre, "tipo": "directorio",
                             "tamano": 0})
        elif os.path.isfile(ruta_completa):
            entradas.append({"nombre": nombre, "tipo": "archivo",
                             "tamano": os.path.getsize(ruta_completa)})
    return {"ok": True, "entradas": entradas}


def leer_archivo(ruta):
    """Lee un archivo del servidor y lo regresa como datos binarios."""
    destino = _ruta_segura(ruta)
    if destino is None:
        return {"ok": False, "error": "Ruta no permitida: %s" % ruta}
    if not os.path.isfile(destino):
        return {"ok": False, "error": "No existe el archivo: %s" % ruta}
    try:
        with open(destino, "rb") as archivo:
            datos = archivo.read()
    except OSError as error:
        return {"ok": False, "error": "No se pudo leer el archivo: %s" % error}
    return {"ok": True, "datos": Binary(datos), "tamano": len(datos)}


def escribir_archivo(ruta, datos):
    """Escribe un archivo en el servidor (crea las carpetas necesarias)."""
    destino = _ruta_segura(ruta)
    if destino is None:
        return {"ok": False, "error": "Ruta no permitida: %s" % ruta}
    contenido = datos.data if isinstance(datos, Binary) else bytes(datos)
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as archivo:
            archivo.write(contenido)
    except OSError as error:
        return {"ok": False,
                "error": "No se pudo escribir el archivo: %s" % error}
    return {"ok": True, "bytes": len(contenido)}


def crear_directorio(ruta):
    """Crea un directorio (y sus padres) en el servidor."""
    destino = _ruta_segura(ruta)
    if destino is None:
        return {"ok": False, "error": "Ruta no permitida: %s" % ruta}
    try:
        os.makedirs(destino, exist_ok=True)
    except OSError as error:
        return {"ok": False,
                "error": "No se pudo crear el directorio: %s" % error}
    return {"ok": True}


def existe(ruta):
    """Regresa True si la ruta existe en el servidor."""
    destino = _ruta_segura(ruta)
    return bool(destino) and os.path.exists(destino)


# ----------------------------------------------------------------------
# Servicio 2: reservación de vuelos (base de datos SQLite)
# ----------------------------------------------------------------------

def _conectar_bd():
    conexion = sqlite3.connect(RUTA_BD, check_same_thread=False, timeout=10)
    conexion.row_factory = sqlite3.Row
    return conexion


def _inicializar_bd():
    """Crea las tablas y siembra los 12 vuelos iniciales si están vacías."""
    with candado_bd:
        conexion = _conectar_bd()
        try:
            conexion.execute(
                "CREATE TABLE IF NOT EXISTS vuelos ("
                "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "  aerolinea TEXT NOT NULL,"
                "  origen TEXT NOT NULL,"
                "  destino TEXT NOT NULL,"
                "  tipo TEXT NOT NULL,"
                "  horario TEXT NOT NULL,"
                "  asientos_totales INTEGER NOT NULL,"
                "  asientos_disponibles INTEGER NOT NULL)")
            conexion.execute(
                "CREATE TABLE IF NOT EXISTS reservaciones ("
                "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "  vuelo_id INTEGER NOT NULL,"
                "  pasajero TEXT NOT NULL,"
                "  asiento INTEGER NOT NULL,"
                "  estado TEXT NOT NULL,"
                "  FOREIGN KEY (vuelo_id) REFERENCES vuelos (id))")
            total = conexion.execute(
                "SELECT COUNT(*) FROM vuelos").fetchone()[0]
            if total == 0:
                for vuelo in VUELOS_INICIALES:
                    conexion.execute(
                        "INSERT INTO vuelos (aerolinea, origen, destino, "
                        "tipo, horario, asientos_totales, "
                        "asientos_disponibles) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (vuelo[0], vuelo[1], vuelo[2], vuelo[3], vuelo[4],
                         ASIENTOS_POR_VUELO, ASIENTOS_POR_VUELO))
                conexion.commit()
                print("[BD] Se sembraron %d vuelos iniciales."
                      % len(VUELOS_INICIALES))
        finally:
            conexion.close()


def _vuelo_a_dic(fila):
    return {"id": fila["id"], "aerolinea": fila["aerolinea"],
            "origen": fila["origen"], "destino": fila["destino"],
            "tipo": fila["tipo"], "horario": fila["horario"],
            "asientos_totales": fila["asientos_totales"],
            "asientos_disponibles": fila["asientos_disponibles"]}


def listar_vuelos():
    """Regresa todos los vuelos con sus asientos disponibles."""
    with candado_bd:
        conexion = _conectar_bd()
        try:
            filas = conexion.execute(
                "SELECT * FROM vuelos ORDER BY id").fetchall()
            return [_vuelo_a_dic(f) for f in filas]
        finally:
            conexion.close()


def buscar_vuelos(destino="", horario="", tipo=""):
    """Busca vuelos por destino, horario y/o tipo (nacional/internacional)."""
    with candado_bd:
        conexion = _conectar_bd()
        try:
            consulta = "SELECT * FROM vuelos WHERE 1 = 1"
            parametros = []
            if destino:
                consulta += " AND destino LIKE ?"
                parametros.append("%" + destino + "%")
            if horario:
                consulta += " AND horario = ?"
                parametros.append(horario)
            if tipo:
                consulta += " AND tipo = ?"
                parametros.append(tipo)
            consulta += " ORDER BY id"
            filas = conexion.execute(consulta, parametros).fetchall()
            return [_vuelo_a_dic(f) for f in filas]
        finally:
            conexion.close()


def reservar(vuelo_id, pasajero):
    """Reserva un asiento en un vuelo para un pasajero.

    Asigna el asiento libre más bajo (1 a 30) y descuenta un lugar.
    Regresa {"ok": True, "reserva_id": N, "asiento": N, ...} o un error
    si el vuelo no existe o ya está lleno.
    """
    pasajero = str(pasajero).strip()
    if not pasajero:
        return {"ok": False, "error": "El nombre del pasajero está vacío."}
    try:
        vuelo_id = int(vuelo_id)
    except (TypeError, ValueError):
        return {"ok": False, "error": "El id del vuelo debe ser un número."}

    with candado_bd:
        conexion = _conectar_bd()
        try:
            vuelo = conexion.execute(
                "SELECT * FROM vuelos WHERE id = ?",
                (vuelo_id,)).fetchone()
            if vuelo is None:
                return {"ok": False,
                        "error": "No existe el vuelo con id %d." % vuelo_id}
            if vuelo["asientos_disponibles"] <= 0:
                return {"ok": False,
                        "error": "El vuelo %d está lleno." % vuelo_id}
            ocupados = {fila[0] for fila in conexion.execute(
                "SELECT asiento FROM reservaciones "
                "WHERE vuelo_id = ? AND estado IN ('activa', 'confirmada')",
                (vuelo_id,)).fetchall()}
            asiento = None
            for candidato in range(1, ASIENTOS_POR_VUELO + 1):
                if candidato not in ocupados:
                    asiento = candidato
                    break
            if asiento is None:
                return {"ok": False,
                        "error": "El vuelo %d está lleno." % vuelo_id}
            cursor = conexion.execute(
                "INSERT INTO reservaciones (vuelo_id, pasajero, asiento, "
                "estado) VALUES (?, ?, ?, 'activa')",
                (vuelo_id, pasajero, asiento))
            conexion.execute(
                "UPDATE vuelos SET asientos_disponibles = "
                "asientos_disponibles - 1 WHERE id = ?", (vuelo_id,))
            conexion.commit()
            return {"ok": True, "reserva_id": cursor.lastrowid,
                    "vuelo_id": vuelo_id, "asiento": asiento,
                    "pasajero": pasajero,
                    "aerolinea": vuelo["aerolinea"],
                    "origen": vuelo["origen"],
                    "destino": vuelo["destino"],
                    "horario": vuelo["horario"],
                    "asientos_disponibles": vuelo["asientos_disponibles"] - 1}
        finally:
            conexion.close()


def cancelar(reserva_id):
    """Cancela una reservación y libera su asiento en el vuelo."""
    try:
        reserva_id = int(reserva_id)
    except (TypeError, ValueError):
        return {"ok": False,
                "error": "El id de la reservación debe ser un número."}
    with candado_bd:
        conexion = _conectar_bd()
        try:
            reserva = conexion.execute(
                "SELECT * FROM reservaciones WHERE id = ?",
                (reserva_id,)).fetchone()
            if reserva is None:
                return {"ok": False,
                        "error": "No existe la reservación %d." % reserva_id}
            if reserva["estado"] not in ("activa", "confirmada"):
                return {"ok": False,
                        "error": "La reservación %d ya está cancelada."
                                 % reserva_id}
            conexion.execute(
                "UPDATE reservaciones SET estado = 'cancelada' "
                "WHERE id = ?", (reserva_id,))
            conexion.execute(
                "UPDATE vuelos SET asientos_disponibles = "
                "asientos_disponibles + 1 WHERE id = ?",
                (reserva["vuelo_id"],))
            conexion.commit()
            return {"ok": True, "reserva_id": reserva_id,
                    "vuelo_id": reserva["vuelo_id"],
                    "asiento": reserva["asiento"],
                    "pasajero": reserva["pasajero"]}
        finally:
            conexion.close()


def listar_reservaciones(vuelo_id=0):
    """Lista las reservaciones (todas, o solo las de un vuelo)."""
    with candado_bd:
        conexion = _conectar_bd()
        try:
            if vuelo_id:
                filas = conexion.execute(
                    "SELECT * FROM reservaciones WHERE vuelo_id = ? "
                    "ORDER BY id", (int(vuelo_id),)).fetchall()
            else:
                filas = conexion.execute(
                    "SELECT * FROM reservaciones ORDER BY id").fetchall()
            return [{"id": f["id"], "vuelo_id": f["vuelo_id"],
                     "pasajero": f["pasajero"], "asiento": f["asiento"],
                     "estado": f["estado"]} for f in filas]
        finally:
            conexion.close()


def ver_reservacion(reserva_id):
    """Regresa una reservación con los datos de su vuelo."""
    try:
        reserva_id = int(reserva_id)
    except (TypeError, ValueError):
        return {"ok": False,
                "error": "El id de la reservación debe ser un número."}
    with candado_bd:
        conexion = _conectar_bd()
        try:
            fila = conexion.execute(
                "SELECT r.id, r.vuelo_id, r.pasajero, r.asiento, r.estado, "
                "v.aerolinea, v.origen, v.destino, v.horario "
                "FROM reservaciones r JOIN vuelos v ON v.id = r.vuelo_id "
                "WHERE r.id = ?", (reserva_id,)).fetchone()
            if fila is None:
                return {"ok": False,
                        "error": "No existe la reservación %d." % reserva_id}
            return {"ok": True, "id": fila["id"],
                    "vuelo_id": fila["vuelo_id"],
                    "pasajero": fila["pasajero"], "asiento": fila["asiento"],
                    "estado": fila["estado"], "aerolinea": fila["aerolinea"],
                    "origen": fila["origen"], "destino": fila["destino"],
                    "horario": fila["horario"]}
        finally:
            conexion.close()


def contar_registros():
    """Cuenta los registros de la base de datos (mínimo 10 vuelos)."""
    with candado_bd:
        conexion = _conectar_bd()
        try:
            vuelos = conexion.execute(
                "SELECT COUNT(*) FROM vuelos").fetchone()[0]
            reservaciones = conexion.execute(
                "SELECT COUNT(*) FROM reservaciones").fetchone()[0]
            return {"vuelos": vuelos, "reservaciones": reservaciones,
                    "total": vuelos + reservaciones}
        finally:
            conexion.close()


class ServidorRPC(ThreadingMixIn, SimpleXMLRPCServer):
    """Servidor XML-RPC con hilos, para atender a varios clientes a la vez."""
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(
        description="Servidor RPC Problemas 2 y 3 (archivos y vuelos).")
    parser.add_argument("--puerto", type=int, default=PUERTO_DEFECTO,
                        help="Puerto de escucha (por defecto 3002).")
    parser.add_argument("--reset", action="store_true",
                        help="Borra la base de datos y la vuelve a crear.")
    args = parser.parse_args()

    os.makedirs(RAIZ_ARCHIVOS, exist_ok=True)
    if args.reset and os.path.exists(RUTA_BD):
        os.remove(RUTA_BD)
        print("[BD] Base de datos reiniciada.")
    _inicializar_bd()

    servidor = ServidorRPC(("0.0.0.0", args.puerto), allow_none=True)
    for nombre, funcion in [
            ("ping", ping),
            ("listar", listar),
            ("leer_archivo", leer_archivo),
            ("escribir_archivo", escribir_archivo),
            ("crear_directorio", crear_directorio),
            ("existe", existe),
            ("listar_vuelos", listar_vuelos),
            ("buscar_vuelos", buscar_vuelos),
            ("reservar", reservar),
            ("cancelar", cancelar),
            ("listar_reservaciones", listar_reservaciones),
            ("ver_reservacion", ver_reservacion),
            ("contar_registros", contar_registros)]:
        servidor.register_function(funcion, nombre)
    servidor.register_introspection_functions()

    print("[Servidor P2/P3 - Archivos y Vuelos RPC] "
          "Escuchando en puerto %d ..." % args.puerto)
    print("Archivos del servidor: %s" % RAIZ_ARCHIVOS)
    print("Base de datos: %s" % RUTA_BD)
    print("Presiona Ctrl+C para detener el servidor.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
        servidor.server_close()


if __name__ == "__main__":
    main()
