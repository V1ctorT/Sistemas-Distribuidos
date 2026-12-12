# Guía rápida: conexión Ethernet

Estos pasos permiten ejecutar el Problema 2 (calculadora) y el Problema 3 (transferencia de archivos) entre dos computadoras conectadas por cable Ethernet.

## Datos de conexión

- **Servidor (Linux):** `192.168.10.1`
- **Cliente (Windows con WSL):** `192.168.10.2`
- **Interfaz Ethernet de Linux:** `eno1`

No configuren la misma IP en las dos computadoras.

## 1. Preparar la conexión

### Servidor Linux

Comprueba que la interfaz tenga la IP correcta:

```bash
ip -4 -br addr show eno1
```

Debe mostrar `192.168.10.1/24`. Si no aparece, configura la interfaz:

```bash
sudo ip link set eno1 up
sudo ip addr add 192.168.10.1/24 dev eno1
```

Si indica que la dirección ya existe, no es necesario agregarla otra vez.

### Cliente Windows

En las propiedades IPv4 de la interfaz **Ethernet**, configura:

- Dirección IP: `192.168.10.2`
- Máscara: `255.255.255.0`
- Puerta de enlace y DNS: en blanco

En PowerShell, comprueba la conexión:

```powershell
ping 192.168.10.1
```

## 2. Preparar el proyecto

En el servidor Linux, abre una terminal en la carpeta del proyecto y compila:

```bash
cd /ruta/a/practica03
make all
```

El proyecto también debe estar disponible dentro de WSL en la computadora cliente. En WSL, abre otra terminal en la raíz del proyecto y compila:

```bash
cd /ruta/a/practica03
make all
```

Reemplaza `/ruta/a/practica03` por la ruta real de la carpeta en cada computadora. Los programas cliente deben ejecutarse desde WSL, no directamente desde PowerShell.

Las reglas de `ufw` se ejecutan en una terminal del **servidor Linux** (no en PowerShell ni en la terminal WSL del cliente). Comprueba primero el estado:

```bash
sudo ufw status
```

Si `ufw` está activo, permite los protocolos que usa cada programa:

```bash
sudo ufw allow 3002/udp
sudo ufw allow 3002/tcp
sudo ufw allow 3003/tcp
sudo ufw allow 3003/udp
sudo ufw status
```

El Problema 2 usa UDP por defecto; si inicias el servidor con `--tcp`, también necesitas la regla TCP. El Problema 3 puede usar TCP o UDP. Si `ufw` indica `inactive`, no está bloqueando estas conexiones; no lo actives sin revisar antes las reglas existentes, especialmente si administras el servidor por SSH.

## 3. Problema 2: calculadora por TCP

### Servidor Linux

En la raíz del proyecto, ejecuta y deja abierta esta terminal:

```bash
./bin/servidor_p2 --puerto 3002 --tcp
```

### Cliente WSL

En la raíz del proyecto, ejecuta el cliente interactivo:

```bash
./bin/cliente_p2 192.168.10.1 --puerto 3002 --tcp
```

O prueba una suma directamente:

```bash
./bin/cliente_p2 192.168.10.1 --puerto 3002 --tcp --op suma --nums "10 20 30"
```

El resultado esperado es `OK 60`.

## 4. Problema 3: transferencia de archivos por TCP

### Servidor Linux

En otra terminal, desde la raíz del proyecto, ejecuta y deja abierto el servidor:

```bash
./bin/servidor_p3 --puerto 3003 --tcp --dir problema3/servidor_archivos
```

### Cliente WSL

Solicita un archivo que exista en `problema3/servidor_archivos`:

```bash
./bin/cliente_p3 192.168.10.1 dir2/archivo_2_3.txt --puerto 3003 --tcp
```

El cliente guardará la copia en `descargas/archivo_2_3.txt`, dentro del entorno donde ejecutaste el cliente (WSL). Puedes cambiar `dir2/archivo_2_3.txt` por otro archivo del servidor, por ejemplo `dir5/archivo_5_1.txt`.

## 5. Problema 3: transferencia de archivos por UDP

Detén el servidor TCP del Problema 3 con `Ctrl+C` antes de iniciar el servidor UDP. Usa las mismas dos computadoras y el mismo puerto.

### Servidor Linux

```bash
./bin/servidor_p3 --puerto 3003 --udp --dir problema3/servidor_archivos
```

### Cliente WSL

```bash
./bin/cliente_p3 192.168.10.1 dir4/archivo_4_2.txt --puerto 3003 --udp
```

La copia se guardará en `descargas/archivo_4_2.txt` dentro de WSL.

## Si no funciona

- Inicia primero el servidor y déjalo ejecutándose mientras usas el cliente.
- Verifica que cliente y servidor usen el mismo puerto y protocolo: TCP o UDP.
- Si falla el `ping`, revisa el cable, las IP y que estén configuradas en la interfaz Ethernet.
- Si el `ping` funciona pero el programa no conecta, revisa el firewall del servidor y confirma que permitiste el puerto y protocolo correspondiente.
- Para detener cualquier servidor, vuelve a su terminal y presiona `Ctrl+C`.
