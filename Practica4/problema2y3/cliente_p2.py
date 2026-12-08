#!/usr/bin/env python3
"""Práctica 4 RPC: copia de archivos y carpetas, un hilo por subdirectorio."""
import argparse
import os
import posixpath
import socket
import sys
import threading
from pathlib import Path
from xmlrpc.client import Binary, ServerProxy

IP_DEFECTO = '10.112.206.111'
PUERTO_DEFECTO = 3002
BASE = Path(__file__).resolve().parent


class Copiador:
    def __init__(self, ip, puerto, raiz_local=None):
        self.ip, self.puerto = ip, puerto
        self.raiz_local = Path(raiz_local).resolve() if raiz_local else None
        self.candado = threading.Lock()
        self.archivos_copiados = self.directorios_creados = self.hilos = 0
        self.errores = []

    def _proxy(self):
        return ServerProxy(f'http://{self.ip}:{self.puerto}/', allow_none=True)

    def _contar(self, atributo):
        with self.candado:
            setattr(self, atributo, getattr(self, atributo) + 1)

    def _error(self, mensaje):
        with self.candado:
            self.errores.append(str(mensaje))
        print(f'[ERROR] {mensaje}', flush=True)

    def _local(self, ruta):
        ruta = Path(ruta)
        if self.raiz_local:
            if not ruta.is_absolute():
                ruta = self.raiz_local / ruta
            if os.path.commonpath([str(ruta.resolve()), str(self.raiz_local)]) != str(self.raiz_local):
                raise ValueError(f'Ruta fuera de cliente_archivos: {ruta}')
        if ruta.is_symlink():
            raise ValueError(f'No se copian enlaces simbólicos: {ruta}')
        return ruta

    @staticmethod
    def _nombre(nombre):
        if not nombre or nombre in ('.', '..') or any(c in nombre for c in '/\\:\x00'):
            raise ValueError(f'Nombre de archivo no permitido: {nombre!r}')
        return nombre

    @staticmethod
    def _ok(respuesta):
        if not respuesta.get('ok'):
            raise RuntimeError(respuesta.get('error', 'Error RPC'))
        return respuesta

    def _hilo(self, funcion, origen, destino):
        def tarea():
            try:
                funcion(origen, destino)
            except Exception as error:
                self._error(f'{origen}: {error}')
        hilo = threading.Thread(target=tarea)
        hilo.start()
        self._contar('hilos')
        return hilo

    def _subir_archivo(self, rpc, origen, destino):
        datos = self._local(origen).read_bytes()
        r = self._ok(rpc.escribir_archivo(destino, Binary(datos)))
        self._contar('archivos_copiados')
        print(f'[OK] {origen} -> {destino} ({r["bytes"]} bytes)', flush=True)

    def _bajar_archivo(self, rpc, origen, destino):
        destino = self._local(destino)
        r = self._ok(rpc.leer_archivo(origen))
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r['datos'].data)
        self._contar('archivos_copiados')
        print(f'[OK] {origen} -> {destino} ({r["tamano"]} bytes)', flush=True)

    def subir_subdirectorio(self, origen, destino):
        origen = self._local(origen)
        hilos = []
        try:
            with self._proxy() as rpc:
                self._ok(rpc.crear_directorio(destino))
                self._contar('directorios_creados')
                for entrada in sorted(origen.iterdir()):
                    try:
                        entrada = self._local(entrada)
                        remoto = posixpath.join(destino, self._nombre(entrada.name))
                        if entrada.is_dir():
                            hilos.append(self._hilo(self.subir_subdirectorio, entrada, remoto))
                        elif entrada.is_file():
                            self._subir_archivo(rpc, entrada, remoto)
                        else:
                            raise ValueError('Tipo de archivo no admitido')
                    except Exception as error:
                        self._error(f'{entrada}: {error}')
        finally:
            for hilo in hilos:
                hilo.join()

    def bajar_subdirectorio(self, origen, destino):
        destino = self._local(destino)
        hilos = []
        try:
            with self._proxy() as rpc:
                entradas = self._ok(rpc.listar(origen))['entradas']
                destino.mkdir(parents=True, exist_ok=True)
                self._contar('directorios_creados')
                for entrada in entradas:
                    try:
                        nombre = self._nombre(entrada['nombre'])
                        remoto = posixpath.join(origen, nombre)
                        local = self._local(destino / nombre)
                        if entrada['tipo'] == 'directorio':
                            hilos.append(self._hilo(self.bajar_subdirectorio, remoto, local))
                        elif entrada['tipo'] == 'archivo':
                            self._bajar_archivo(rpc, remoto, local)
                        else:
                            raise ValueError('Tipo de archivo no admitido')
                    except Exception as error:
                        self._error(f'{entrada}: {error}')
        finally:
            for hilo in hilos:
                hilo.join()

    def subir(self, origen_local, destino_remoto=''):
        try:
            origen = self._local(origen_local)
            destino = destino_remoto or origen.resolve().name
            if origen.is_dir():
                self.subir_subdirectorio(origen, destino)
            elif origen.is_file():
                with self._proxy() as rpc:
                    self._subir_archivo(rpc, origen, destino)
            else:
                raise ValueError(f'No existe el archivo o carpeta: {origen}')
        except Exception as error:
            self._error(error)
        return self._resumen('Subida')

    def bajar(self, origen_remoto, destino_local=''):
        try:
            origen = origen_remoto.rstrip('/') or '.'
            destino = self._local(destino_local or posixpath.basename(origen))
            with self._proxy() as rpc:
                if origen == '.':
                    tipo = 'directorio'
                else:
                    padre, nombre = posixpath.split(origen)
                    entradas = self._ok(rpc.listar(padre))['entradas']
                    tipo = next((e['tipo'] for e in entradas if e['nombre'] == nombre), None)
                if tipo == 'archivo':
                    self._bajar_archivo(rpc, origen, destino)
                elif tipo == 'directorio':
                    self.bajar_subdirectorio(origen, destino)
                else:
                    raise ValueError(f'No existe el archivo o carpeta remota: {origen}')
        except Exception as error:
            self._error(error)
        return self._resumen('Bajada')

    def _resumen(self, accion):
        print(f'\n{accion} terminada: {self.archivos_copiados} archivos copiados, '
              f'{self.directorios_creados} directorios procesados, '
              f'{self.hilos} hilos usados, {len(self.errores)} errores.', flush=True)
        return 1 if self.errores else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ip', nargs='?', default=IP_DEFECTO)
    parser.add_argument('accion', choices=['subir', 'bajar'])
    parser.add_argument('origen')
    parser.add_argument('destino', nargs='?', default='')
    parser.add_argument('--puerto', type=int, default=PUERTO_DEFECTO)
    parser.add_argument('--raiz-local', default=None,
                        help='Limitar rutas locales a esta carpeta (la GUI usa cliente_archivos).')
    args = parser.parse_args()
    socket.setdefaulttimeout(60)
    copiador = Copiador(args.ip, args.puerto, args.raiz_local)
    return getattr(copiador, args.accion)(args.origen, args.destino)


if __name__ == '__main__':
    sys.exit(main())
