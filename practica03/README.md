# Práctica 3: Sockets en C++ (Sistemas Distribuidos - UNAM)

## Estructura del proyecto

- `ejercicio1_2/`: Códigos de las Figuras 1 y 2 corregidos en C++17 (`cliente_ej1.cpp`, `servidor_ej2.cpp`).
- `problema1/`: Comunicación UDP interactiva en una sola máquina (`servidor_p1.cpp`, `cliente_p1.cpp`).
- `problema2/`: Calculadora distribuida cliente-servidor con soporte **UDP** (por defecto) y **TCP** (`--tcp`) para `suma`, `resta`, `multiplicacion` y `division` sobre una serie de números.
- `problema3/`: Transferencia de archivos cliente-servidor con soporte **TCP** (por defecto) y **UDP** (`--udp`), 5 directorios con 3 archivos de texto cada uno (`problema3/servidor_archivos/`), nombre de archivo por línea de comando y validación de permiso de escritura.
- `REPORTE_PRACTICA03.md`: Documentación de `recvfrom()`/`sendto()` (Ejercicio 3), pseudocódigos y diagramas de flujo (Mermaid) de los Problemas 1, 2 y 3.
- `tests/run_tests.sh`: Suite de pruebas automatizadas de extremo a extremo.

## Compilación y pruebas locales

```bash
make all    # Compila todos los binarios en bin/ y genera los 5x3 archivos de prueba
make test   # Ejecuta todas las pruebas automatizadas
```

## Ejecución en dos computadoras (conectadas por cable de red)

1. En la **Máquina Servidor**, consulta tu IP en la red local:
   ```bash
   hostname -I
   ```
   Si configuraste la IP Ethernet del servidor como `192.168.10.1`, usa esa dirección en los comandos siguientes. *(Si el firewall `ufw` está activo, permite los puertos `3000:3003/tcp` y `3000:3003/udp`.)*

2. **Problema 2 (Calculadora)**:
   - Máquina Servidor:
     ```bash
     ./bin/servidor_p2 --puerto 3002 --udp   # o --tcp
     ```
   - Máquina Cliente (usa la IP Ethernet del servidor):
     ```bash
     ./bin/cliente_p2 192.168.10.1 --puerto 3002 --udp
     ```

3. **Problema 3 (Transferencia de archivos)**:
   - Máquina Servidor:
     ```bash
     ./bin/servidor_p3 --puerto 3003 --tcp --dir problema3/servidor_archivos
     ```
   - Máquina Cliente (pasa el archivo por línea de comandos, ej. `dir2/archivo_2_3.txt` o `archivo_2_3.txt`):
     ```bash
     ./bin/cliente_p3 192.168.10.1 dir2/archivo_2_3.txt --puerto 3003 --tcp
     ```
