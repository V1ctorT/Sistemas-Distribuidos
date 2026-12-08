#!/usr/bin/env python3
"""Interfaz Tkinter para los servicios XML-RPC de archivos y vuelos."""
import os
import posixpath
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from xmlrpc.client import ServerProxy, Transport

from cliente_p3 import IP_DEFECTO, PUERTO_DEFECTO

BASE = Path(__file__).resolve().parent


class Transporte(Transport):
    def make_connection(self, host):
        conexion = super().make_connection(host)
        conexion.timeout = 12
        return conexion


def proxy(ip, puerto):
    return ServerProxy(f'http://{ip}:{puerto}/', allow_none=True, transport=Transporte())


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('RPC | Archivos y vuelos')
        self.geometry('1120x740')
        self.minsize(850, 620)
        self.configure(bg='#edf2f7')
        self.eventos = queue.Queue()
        self.ocupado = False
        self.servidor = None
        self.ip = tk.StringVar(value=IP_DEFECTO)
        self.puerto = tk.StringVar(value=str(PUERTO_DEFECTO))
        self.estado = tk.StringVar(value='Sin comprobar conexión')
        self.acciones = []
        self.estilo()
        self.cabecera()
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill='both', expand=True, padx=20, pady=(10, 14))
        self.archivos = ttk.Frame(self.tabs, padding=18)
        self.vuelos = ttk.Frame(self.tabs, padding=18)
        self.admin = ttk.Frame(self.tabs, padding=18)
        self.tabs.add(self.archivos, text='  01  Transferencia de archivos  ')
        self.tabs.add(self.vuelos, text='  02  Reservación de vuelos  ')
        self.tabs.add(self.admin, text='  03  Servidor local  ')
        self.crear_archivos()
        self.crear_vuelos()
        self.crear_admin()
        self.ip.trace_add("write", self.cambio_conexion)
        self.puerto.trace_add("write", self.cambio_conexion)
        ttk.Label(self, text='Práctica 4  •  Sistemas Distribuidos  /  XML-RPC sobre HTTP', style='Muted.TLabel').pack(anchor='w', padx=22, pady=(0, 12))
        self.protocol('WM_DELETE_WINDOW', self.cerrar)
        self.after(60, self.procesar_eventos)

    def cambio_conexion(self, *_):
        self.estado.set("Sin comprobar conexión")
        for tabla in (self.tabla_v, self.tabla_r, self.tabla_remota):
            self.llenar(tabla, [])
        self.remota = ""
        self.ruta_remota.set("servidor_archivos/")
        self.resumen_v.set("Conexión modificada. Consulta los vuelos nuevamente.")
        self.resumen_r.set("Comprueba la conexión o pulsa Ver todas.")
        self.subtabs.tab(self.pagina_r,text="  Reservaciones  ")

    def estilo(self):
        s = ttk.Style(self)
        s.theme_use('clam')
        s.configure('.', font=('Segoe UI', 10), background='#edf2f7', foreground='#17324d')
        s.configure('TFrame', background='#edf2f7')
        s.configure('TLabel', background='#edf2f7')
        s.configure('Muted.TLabel', foreground='#52677c')
        s.configure('Heading.TLabel', font=('Segoe UI', 17, 'bold'))
        s.configure('TButton', padding=(10, 7))
        s.configure('Accent.TButton', background='#155e86', foreground='white')
        s.map('Accent.TButton', background=[('disabled', '#8ba3b5'), ('active', '#0e4568')], foreground=[('disabled', '#e9eff4')])
        s.configure('TNotebook', borderwidth=0)
        s.configure('TNotebook.Tab', padding=(12, 10))
        s.map('TNotebook.Tab', background=[('selected', '#ffffff')], foreground=[('selected', '#155e86')])
        s.configure('Treeview', rowheight=27, fieldbackground='white', background='white')
        s.configure('Treeview.Heading', font=('Segoe UI', 10, 'bold'), background='#d9e5ef', padding=5)
        s.map('Treeview', background=[('selected', '#155e86')], foreground=[('selected', 'white')])

    def cabecera(self):
        header = tk.Frame(self, bg='#17324d', padx=22, pady=15)
        header.pack(fill='x')
        tk.Label(header, text='RPC  /  Centro de servicios', bg='#17324d', fg='white', font=('Segoe UI', 23, 'bold')).pack(anchor='w')
        tk.Label(header, text='Transferencia remota de archivos y gestión de vuelos', bg='#17324d', fg='#b9d5e7', font=('Segoe UI', 11)).pack(anchor='w')
        bar = ttk.Frame(self, padding=(22, 12, 22, 0)); bar.pack(fill='x')
        ttk.Label(bar, text='IP del servidor').pack(side='left')
        self.ip_entry = ttk.Entry(bar, textvariable=self.ip, width=19); self.ip_entry.pack(side='left', padx=(8, 16))
        ttk.Label(bar, text='Puerto').pack(side='left')
        self.port_entry = ttk.Entry(bar, textvariable=self.puerto, width=7); self.port_entry.pack(side='left', padx=8)
        self.boton(bar, 'Comprobar conexión', self.conectar, accent=True).pack(side='left', padx=8)
        self.indicador = ttk.Label(bar, textvariable=self.estado, style='Muted.TLabel'); self.indicador.pack(side='left', padx=10)

    def boton(self, padre, texto, comando, accent=False, bloquear=True):
        b = ttk.Button(padre, text=texto, command=comando, style='Accent.TButton' if accent else 'TButton')
        if bloquear: self.acciones.append(b)
        return b

    def titulo(self, padre, titulo, subtitulo):
        ttk.Label(padre, text=titulo, style='Heading.TLabel').pack(anchor='w')
        ttk.Label(padre, text=subtitulo, style='Muted.TLabel', wraplength=780).pack(anchor='w', pady=(3, 14))

    def direccion(self):
        ip = self.ip.get().strip()
        try:
            p = int(self.puerto.get())
            if not 1 <= p <= 65535 or not ip or any(c in ip for c in '/: '): raise ValueError()
        except ValueError:
            raise ValueError('Escribe una IP o nombre de host válido y un puerto entre 1 y 65535.')
        return ip, p

    def ejecutar(self, trabajo, fin, estado='Procesando…'):
        if self.ocupado: return
        try: direccion = self.direccion()
        except ValueError as e: messagebox.showerror('Configuración', str(e)); return
        self.ocupado = True
        self.estado.set(estado)
        for b in self.acciones: b.configure(state='disabled')
        self.ip_entry.configure(state='disabled'); self.port_entry.configure(state='disabled')
        def tarea():
            try: self.eventos.put(('fin', fin, trabajo(*direccion)))
            except Exception as e: self.eventos.put(('error', str(e)))
        threading.Thread(target=tarea, daemon=True).start()

    def liberar(self):
        self.ocupado = False
        for b in self.acciones: b.configure(state='normal')
        self.ip_entry.configure(state='normal'); self.port_entry.configure(state='normal')

    def procesar_eventos(self):
        while True:
            try: evento = self.eventos.get_nowait()
            except queue.Empty: break
            tipo, *datos = evento
            if tipo == 'fin':
                self.liberar(); self.estado.set('Operación finalizada')
                try: datos[0](datos[1])
                except Exception as e: messagebox.showerror('Error', str(e))
            elif tipo == 'error':
                self.liberar(); self.estado.set('Error en la operación'); messagebox.showerror('Error RPC', datos[0])
            elif tipo == 'archivo_log': self.log(self.log_archivos, datos[0])
            elif tipo == 'servidor_log': self.log(self.log_servidor, datos[0])
            elif tipo == 'servidor_fin':
                if self.servidor is datos[0]:
                    self.servidor = None; self.estado_server.set(f'Servidor detenido (código {datos[1]})')
                    self.iniciar_btn.configure(state='normal'); self.detener_btn.configure(state='disabled')
        self.after(60, self.procesar_eventos)

    def conectar(self):
        def trabajo(ip, p):
            with proxy(ip,p) as rpc: return rpc.ping(), rpc.listar('')
        def fin(r):
            if r[0] != 'pong': raise RuntimeError('Respuesta inesperada del servidor')
            if r[1].get('ok'): self.mostrar_remoto('',r[1])
            else: self.log(self.log_archivos,r[1].get('error','Error al listar')+'\n')
            self.estado.set('Conectado  •  pong recibido')
            messagebox.showinfo('Conexión RPC', 'El servidor respondió correctamente.')
            self.actualizar_ambas()
        self.ejecutar(trabajo, fin, 'Conectando…')

    def consola(self, padre, alto=8):
        marco = ttk.Frame(padre); marco.pack(fill='both', expand=True, pady=(6,0))
        t = tk.Text(marco, height=alto, bg='#17324d', fg='#e4eff8', insertbackground='white', font=('Consolas', 10), wrap='word', relief='flat', padx=10, pady=8, state='disabled')
        scroll = ttk.Scrollbar(marco, orient='vertical', command=t.yview); t.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y'); t.pack(side='left', fill='both', expand=True)
        return t

    def log(self, consola, texto):
        consola.configure(state='normal'); consola.insert('end', texto); consola.see('end'); consola.configure(state='disabled')

    def tabla(self, padre, columnas, alto=6):
        marco = ttk.Frame(padre); marco.pack(fill='both', expand=True, pady=(4,8))
        ids = [x[0] for x in columnas]
        t = ttk.Treeview(marco, columns=ids, show='headings', height=alto, selectmode='browse')
        for key, nombre, ancho in columnas:
            t.heading(key, text=nombre); t.column(key, width=ancho, minwidth=48, anchor='center' if ancho < 100 else 'w')
        y = ttk.Scrollbar(marco, orient='vertical', command=t.yview); x = ttk.Scrollbar(marco, orient='horizontal', command=t.xview)
        t.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        marco.columnconfigure(0, weight=1); marco.rowconfigure(0, weight=1)
        t.grid(row=0,column=0,sticky='nsew'); y.grid(row=0,column=1,sticky='ns'); x.grid(row=1,column=0,sticky='ew')
        t.tag_configure('par', background='#f0f5fa')
        return t

    @staticmethod
    def llenar(tabla, filas):
        tabla.delete(*tabla.get_children())
        for i, fila in enumerate(filas): tabla.insert('', 'end', values=fila, tags=('par',) if i%2 else ())

    def crear_archivos(self):
        self.titulo(self.archivos, 'Transferencia de archivos y carpetas',
                    'Selecciona uno o varios elementos. Haz doble clic en una carpeta para abrirla; el destino es la carpeta abierta en el otro panel.')
        self.raiz_cliente = BASE / 'cliente_archivos'
        self.raiz_cliente.mkdir(exist_ok=True)
        self.local = ''
        self.remota = ''
        self.ruta_local = tk.StringVar(value='cliente_archivos/')
        self.ruta_remota = tk.StringVar(value='servidor_archivos/')
        paneles = ttk.Frame(self.archivos)
        paneles.pack(fill='both', expand=True)
        for i in (0, 2): paneles.columnconfigure(i, weight=1, uniform='archivos')
        paneles.rowconfigure(0, weight=1)
        izq = ttk.Frame(paneles); izq.grid(row=0,column=0,sticky='nsew')
        der = ttk.Frame(paneles); der.grid(row=0,column=2,sticky='nsew')
        centro = ttk.Frame(paneles, padding=8); centro.grid(row=0,column=1)
        self.boton(centro,'Subir →',lambda:self.transferir('subir'),True).pack(fill='x',pady=5)
        self.boton(centro,'← Bajar',lambda:self.transferir('bajar'),True).pack(fill='x',pady=5)
        columnas = [('nombre','Nombre',180),('tipo','Tipo',85),('size','Bytes',75)]
        for panel, titulo, ruta, anterior, actualizar in (
                (izq,'Cliente (local)',self.ruta_local,self.nivel_local,self.listar_local),
                (der,'Servidor (remoto)',self.ruta_remota,self.nivel_remoto,self.listar_remoto)):
            ttk.Label(panel,text=titulo,font=('Segoe UI',12,'bold')).pack(anchor='w')
            ttk.Label(panel,textvariable=ruta,style='Muted.TLabel',wraplength=300).pack(anchor='w',pady=4)
            barra=ttk.Frame(panel); barra.pack(fill='x')
            self.boton(barra,'↑ Nivel anterior',anterior).pack(side='left')
            self.boton(barra,'Actualizar',actualizar).pack(side='left',padx=4)
        self.tabla_local=self.tabla(izq,columnas,5)
        self.tabla_remota=self.tabla(der,columnas,5)
        for tabla in (self.tabla_local,self.tabla_remota):
            tabla.configure(selectmode='extended')
        self.tabla_local.bind('<Double-1>',self.abrir_local)
        self.tabla_remota.bind('<Double-1>',self.abrir_remota)
        ttk.Label(self.archivos,text='Registro de transferencia').pack(anchor='w')
        registro=ttk.Frame(self.archivos,height=105); registro.pack(fill='x')
        registro.pack_propagate(False)
        self.log_archivos=self.consola(registro,4)
        self.listar_local()

    def ruta_cliente(self, relativa):
        raiz=self.raiz_cliente.resolve()
        ruta=(raiz / relativa).resolve()
        if os.path.commonpath([str(raiz),str(ruta)]) != str(raiz):
            raise ValueError('Ruta fuera de cliente_archivos')
        return ruta

    def listar_local(self, ruta=None):
        if self.ocupado: return
        ruta=self.local if ruta is None else ruta
        try:
            carpeta=self.ruta_cliente(ruta)
            filas=[]
            for e in sorted(carpeta.iterdir(),key=lambda e:(not e.is_dir(),e.name.casefold())):
                if e.is_symlink(): continue
                if e.is_dir(): filas.append((e.name,'directorio',0))
                elif e.is_file(): filas.append((e.name,'archivo',e.stat().st_size))
            self.local=ruta
            self.ruta_local.set('cliente_archivos/'+ruta)
            self.llenar(self.tabla_local,filas)
        except (OSError,ValueError) as e:
            messagebox.showerror('Carpeta local',str(e))

    def nivel_local(self):
        self.listar_local(posixpath.dirname(self.local))

    def abrir_local(self,event):
        if self.ocupado: return
        item=self.tabla_local.identify_row(event.y)
        if item:
            nombre,tipo=self.tabla_local.set(item,'nombre'),self.tabla_local.set(item,'tipo')
            if tipo=='directorio': self.listar_local(posixpath.join(self.local,nombre))

    def mostrar_remoto(self,ruta,r):
        if not r.get('ok'): raise RuntimeError(r.get('error','Error al listar'))
        self.remota=ruta
        self.ruta_remota.set('servidor_archivos/'+ruta)
        entradas=sorted(r['entradas'],key=lambda e:(e['tipo']!='directorio',e['nombre'].casefold()))
        self.llenar(self.tabla_remota,[(e['nombre'],e['tipo'],e['tamano']) for e in entradas])

    def listar_remoto(self,ruta=None):
        ruta=self.remota if ruta is None else ruta
        def trabajo(ip,p):
            with proxy(ip,p) as rpc: return rpc.listar(ruta)
        self.ejecutar(trabajo,lambda r:self.mostrar_remoto(ruta,r),'Consultando servidor…')

    def nivel_remoto(self):
        self.listar_remoto(posixpath.dirname(self.remota))

    def abrir_remota(self,event):
        if self.ocupado: return
        item=self.tabla_remota.identify_row(event.y)
        if item:
            nombre,tipo=self.tabla_remota.set(item,'nombre'),self.tabla_remota.set(item,'tipo')
            if tipo=='directorio': self.listar_remoto(posixpath.join(self.remota,nombre))

    def transferir(self,modo):
        if self.ocupado: return
        tabla=self.tabla_local if modo=='subir' else self.tabla_remota
        nombres=[tabla.set(i,'nombre') for i in tabla.selection()]
        if not nombres:
            messagebox.showwarning('Transferencia','Selecciona archivos o carpetas en el panel de origen.'); return
        local,remota=self.local,self.remota
        destino=('servidor_archivos/'+remota) if modo=='subir' else ('cliente_archivos/'+local)
        if not messagebox.askyesno('Confirmar transferencia',f'¿{modo.capitalize()} {len(nombres)} elemento(s) a {destino}?\nLos archivos con el mismo nombre pueden sobrescribirse.'): return
        self.log(self.log_archivos,f'\n--- {modo.upper()} | {len(nombres)} elemento(s) ---\n')
        def trabajo(ip,p):
            with proxy(ip,p) as rpc:
                if rpc.ping() != 'pong': raise RuntimeError('El servidor no responde.')
            codigos=[]
            for nombre in nombres:
                if not nombre or nombre in ('.','..') or any(c in nombre for c in '/\\:\x00'):
                    self.eventos.put(('archivo_log',f'[ERROR] Nombre no permitido: {nombre!r}\n')); codigos.append(1); continue
                ruta_l=str(self.raiz_cliente / local / nombre)
                ruta_r=posixpath.join(remota,nombre)
                origen,dest=(ruta_l,ruta_r) if modo=='subir' else (ruta_r,ruta_l)
                args=[sys.executable,'-u',str(BASE/'cliente_p2.py'),ip,modo,origen,dest,'--puerto',str(p),'--raiz-local',str(self.raiz_cliente)]
                with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'}) as proc:
                    for linea in proc.stdout: self.eventos.put(('archivo_log',linea))
                    codigos.append(proc.wait())
            try:
                with proxy(ip,p) as rpc: listado=rpc.listar(remota)
            except Exception as e: listado={'ok':False,'error':str(e)}
            return codigos,listado
        def fin(datos):
            codigos,listado=datos
            self.listar_local()
            if listado.get('ok'): self.mostrar_remoto(remota,listado)
            else: self.log(self.log_archivos,f'No se pudo actualizar el servidor: {listado.get("error")}\n')
            exitos=sum(c==0 for c in codigos)
            texto=f'{exitos}/{len(codigos)} elementos transferidos correctamente.'
            self.log(self.log_archivos,texto+'\n')
            if all(c==0 for c in codigos): messagebox.showinfo('Transferencia',texto)
            else: messagebox.showwarning('Transferencia',texto+' Consulta el registro de errores.')
        self.ejecutar(trabajo,fin,'Transfiriendo…')

    def crear_vuelos(self):
        self.f_dest = tk.StringVar(); self.f_hor = tk.StringVar(value='Todos'); self.f_tipo = tk.StringVar(value='Todos')
        self.pasajero = tk.StringVar(); self.id_filtro = tk.StringVar()
        self.subtabs = ttk.Notebook(self.vuelos); self.subtabs.pack(fill='both',expand=True)
        pagina_v = ttk.Frame(self.subtabs,padding=10); pagina_r = ttk.Frame(self.subtabs,padding=10)
        self.subtabs.add(pagina_v,text='  Vuelos disponibles  ')
        self.subtabs.add(pagina_r,text='  Reservaciones  ')
        self.pagina_r = pagina_r
        filtros = ttk.Frame(pagina_v); filtros.pack(fill='x')
        ttk.Label(filtros,text='Destino').grid(row=0,column=0,sticky='w'); ttk.Entry(filtros,textvariable=self.f_dest,width=17).grid(row=0,column=1,sticky='w',padx=(5,12))
        ttk.Label(filtros,text='Horario').grid(row=0,column=2,sticky='w'); ttk.Combobox(filtros,textvariable=self.f_hor,values=['Todos','matutino','vespertino','nocturno'],state='readonly',width=11).grid(row=0,column=3,sticky='w',padx=(5,12))
        ttk.Label(filtros,text='Tipo').grid(row=0,column=4,sticky='w'); ttk.Combobox(filtros,textvariable=self.f_tipo,values=['Todos','nacional','internacional'],state='readonly',width=12).grid(row=0,column=5,sticky='w',padx=5)
        botones = ttk.Frame(pagina_v); botones.pack(fill='x',pady=5)
        self.boton(botones,'Buscar',self.actualizar_vuelos,True).pack(side='left')
        self.boton(botones,'Ver todos',self.todos_vuelos).pack(side='left',padx=5)
        self.boton(botones,'Ver reservaciones',lambda:self.subtabs.select(pagina_r)).pack(side='left')
        self.boton(botones,'Actualizar ambas tablas',self.actualizar_ambas).pack(side='left',padx=5)
        r = ttk.Frame(pagina_v); r.pack(side='bottom',fill='x',pady=(5,0))
        ttk.Label(r,text='Pasajero').pack(side='left'); ttk.Entry(r,textvariable=self.pasajero,width=25).pack(side='left',padx=8)
        self.boton(r,'Reservar vuelo seleccionado',self.reservar,True).pack(side='left')
        self.resumen_v = tk.StringVar(value='Pulsa «Ver todos» para consultar los vuelos disponibles.')
        ttk.Label(pagina_v,textvariable=self.resumen_v,style='Muted.TLabel').pack(side='bottom',anchor='w')
        self.tabla_v = self.tabla(pagina_v,[('id','ID',52),('aero','Aerolínea',135),('ori','Origen',165),('des','Destino',155),('tipo','Tipo',110),('hor','Horario',105),('libres','Disponibles',100)],5)
        r = ttk.Frame(pagina_r); r.pack(fill='x')
        ttk.Label(r,text='ID de vuelo (opcional)').pack(side='left'); ttk.Entry(r,textvariable=self.id_filtro,width=8).pack(side='left',padx=5)
        self.boton(r,'Actualizar',self.actualizar_reservas).pack(side='left',padx=5)
        self.boton(r,'Ver todas',self.todas_reservas,True).pack(side='left')
        r = ttk.Frame(pagina_r); r.pack(side='bottom',fill='x',pady=(5,0))
        self.boton(r,'Cancelar seleccionada',self.cancelar).pack(side='left')
        self.boton(r,'Ver detalle',self.detalle).pack(side='left',padx=5)
        self.resumen_r = tk.StringVar(value='Comprueba la conexión o pulsa Ver todas.')
        ttk.Label(pagina_r,textvariable=self.resumen_r,style='Muted.TLabel',wraplength=680).pack(side='bottom',anchor='w')
        self.tabla_r = self.tabla(pagina_r,[('id','Reserva ID',90),('vuelo','Vuelo ID',80),('pas','Pasajero',245),('as','Asiento',80),('est','Estado',140)],7)
        self.tabla_r.bind('<Double-1>',lambda e: self.detalle() if self.tabla_r.identify_row(e.y) and not self.ocupado else None)

    def todas_reservas(self):
        self.id_filtro.set(''); self.actualizar_reservas()

    def actualizar_ambas(self):
        filtros = self.filtros(); n = self.filtro_reservas()
        if n is None: return
        def trabajo(ip,p):
            with proxy(ip,p) as rpc:
                return rpc.buscar_vuelos(*filtros),rpc.listar_reservaciones(n)
        def fin(datos):
            self.mostrar_vuelos(datos[0]); self.mostrar_reservas(datos[1])
        self.ejecutar(trabajo,fin,'Consultando vuelos y reservaciones…')

    def filtros(self):
        return self.f_dest.get().strip(), '' if self.f_hor.get()=='Todos' else self.f_hor.get(), '' if self.f_tipo.get()=='Todos' else self.f_tipo.get()

    def filtro_reservas(self):
        valor = self.id_filtro.get().strip()
        try:
            n = int(valor or '0')
            if n<0: raise ValueError()
            return n
        except ValueError: messagebox.showwarning('Filtro','El ID debe ser un número positivo o quedar vacío.'); return None

    def mostrar_vuelos(self, vuelos):
        self.llenar(self.tabla_v,[(v['id'],v['aerolinea'],v['origen'],v['destino'],v['tipo'],v['horario'],f"{v['asientos_disponibles']}/{v['asientos_totales']}") for v in vuelos])
        self.resumen_v.set(f'{len(vuelos)} vuelos encontrados  |  {sum(v["asientos_disponibles"] for v in vuelos)} asientos disponibles en los resultados')

    def mostrar_reservas(self, reservas):
        self.llenar(self.tabla_r,[(r['id'],r['vuelo_id'],r['pasajero'],r['asiento'],r['estado']) for r in reservas])
        activas = sum(r['estado'] in ('activa','confirmada') for r in reservas)
        canceladas = sum(r['estado']=='cancelada' for r in reservas)
        self.resumen_r.set(f'{len(reservas)} reservaciones encontradas | {activas} activas/confirmadas | {canceladas} canceladas' if reservas else 'No se encontraron reservaciones para este filtro.')
        self.subtabs.tab(self.pagina_r,text=f'  Reservaciones ({len(reservas)})  ')

    def todos_vuelos(self):
        self.f_dest.set(''); self.f_hor.set('Todos'); self.f_tipo.set('Todos'); self.actualizar_vuelos()

    def actualizar_vuelos(self):
        filtros = self.filtros()
        def trabajo(ip,p):
            with proxy(ip,p) as rpc: return rpc.buscar_vuelos(*filtros) if any(filtros) else rpc.listar_vuelos()
        self.ejecutar(trabajo,self.mostrar_vuelos,'Consultando vuelos…')

    def actualizar_reservas(self):
        n = self.filtro_reservas()
        if n is None: return
        def trabajo(ip,p):
            with proxy(ip,p) as rpc: return rpc.listar_reservaciones(n)
        self.ejecutar(trabajo,self.mostrar_reservas,'Consultando reservaciones…')

    def seleccionado(self,tabla,texto):
        sel = tabla.selection()
        if not sel: messagebox.showwarning('Selecciona un registro',texto); return None
        return int(tabla.item(sel[0],'values')[0])

    def reservar(self):
        id_ = self.seleccionado(self.tabla_v,'Selecciona un vuelo de la tabla.'); nombre = self.pasajero.get().strip()
        if id_ is None: return
        if not nombre: messagebox.showwarning('Pasajero','Escribe el nombre del pasajero.'); return
        if messagebox.askyesno('Confirmar',f'¿Reservar un asiento en el vuelo {id_} para {nombre}?'):
            self.mutar('reservar',(id_,nombre))

    def cancelar(self):
        id_ = self.seleccionado(self.tabla_r,'Selecciona una reservación.');
        if id_ is None: return
        if messagebox.askyesno('Cancelar',f'¿Cancelar la reservación {id_} y liberar su asiento?'):
            self.mutar('cancelar',(id_,))

    def mutar(self,metodo,args):
        filtros = self.filtros(); n = self.filtro_reservas()
        if n is None: return
        def trabajo(ip,p):
            with proxy(ip,p) as rpc:
                resultado = getattr(rpc,metodo)(*args)
                if not resultado.get('ok'): return resultado,None,None,None
                try: return resultado,rpc.buscar_vuelos(*filtros),rpc.listar_reservaciones(n),None
                except Exception as e: return resultado,None,None,str(e)
        def fin(datos):
            r,v,rs,error = datos
            if not r.get('ok'): messagebox.showwarning('Respuesta del servidor',r.get('error','Error desconocido')); return
            if v is not None: self.mostrar_vuelos(v); self.mostrar_reservas(rs)
            if metodo=='reservar':
                self.pasajero.set(''); texto=f"Reserva: {r['reserva_id']}\nPasajero: {r['pasajero']}\nVuelo: {r['vuelo_id']}\nAsiento: {r['asiento']}\nDisponibles: {r['asientos_disponibles']}"
            else: texto=f"Reserva {r['reserva_id']} cancelada. Asiento {r['asiento']} liberado."
            if error: texto+='\nNo se pudieron actualizar las tablas; actualízalas manualmente.'
            messagebox.showinfo('Operación confirmada',texto)
        self.ejecutar(trabajo,fin,'Enviando solicitud RPC…')

    def detalle(self):
        id_ = self.seleccionado(self.tabla_r,'Selecciona una reservación.')
        if id_ is None: return
        def trabajo(ip,p):
            with proxy(ip,p) as rpc: return rpc.ver_reservacion(id_)
        def fin(r):
            if not r.get('ok'): raise RuntimeError(r.get('error'))
            messagebox.showinfo('Detalle de reservación',f"Reserva {r['id']} | {r['estado']}\nPasajero: {r['pasajero']}\nVuelo {r['vuelo_id']} · {r['aerolinea']}\n{r['origen']} → {r['destino']}\nHorario: {r['horario']}\nAsiento: {r['asiento']}")
        self.ejecutar(trabajo,fin)

    def crear_admin(self):
        self.titulo(self.admin,'Servidor RPC local','Inicia ambos servicios en esta computadora, o utiliza los clientes para conectarte a otra máquina de la red.')
        self.estado_server = tk.StringVar(value='Servidor local detenido')
        f=ttk.Frame(self.admin); f.pack(fill='x')
        self.iniciar_btn=self.boton(f,'Iniciar servidor local',self.iniciar_server,True,False); self.iniciar_btn.pack(side='left')
        self.detener_btn=self.boton(f,'Detener servidor',self.detener_server,bloquear=False); self.detener_btn.pack(side='left',padx=8); self.detener_btn.configure(state='disabled')
        self.boton(f,'Usar IP local',lambda: self.ip.set('127.0.0.1'),bloquear=True).pack(side='left')
        ttk.Label(self.admin,textvariable=self.estado_server,style='Muted.TLabel').pack(anchor='w',pady=12)
        ttk.Label(self.admin,text=f'Base de datos: {BASE / "vuelos.db"}\nCarpeta remota: {BASE / "servidor_archivos"}',wraplength=800).pack(anchor='w',pady=(0,12))
        ttk.Label(self.admin,text='Consola del servidor').pack(anchor='w')
        self.log_servidor=self.consola(self.admin,14)
        ttk.Label(self.admin,text='Usar únicamente en una red de confianza: el servidor original no tiene autenticación ni cifrado.',style='Muted.TLabel',wraplength=800).pack(anchor='w',pady=10)

    def iniciar_server(self):
        if self.servidor or self.ocupado: return
        try: _,p=self.direccion()
        except ValueError as e: messagebox.showerror('Configuración',str(e)); return
        try:
            proc=subprocess.Popen([sys.executable,'-u',str(BASE/'servidor_p2.py'),'--puerto',str(p)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        except OSError as e: messagebox.showerror('Servidor',str(e)); return
        self.servidor=proc; self.ip.set('127.0.0.1'); self.estado_server.set(f'Proceso iniciado · puerto {p}. Comprueba conexión.'); self.iniciar_btn.configure(state='disabled'); self.detener_btn.configure(state='normal')
        def leer():
            with proc.stdout:
                for linea in proc.stdout: self.eventos.put(('servidor_log',linea))
            self.eventos.put(('servidor_fin',proc,proc.wait()))
        threading.Thread(target=leer,daemon=True).start()

    def detener_server(self):
        if self.servidor and not self.ocupado:
            self.servidor.terminate(); self.estado_server.set('Deteniendo servidor…')
        elif self.ocupado: messagebox.showwarning('Operación en curso','Espera a que finalice la operación antes de detener el servidor.')

    def cerrar(self):
        if self.ocupado: messagebox.showwarning('Operación en curso','Espera a que finalice la operación antes de cerrar.'); return
        if self.servidor:
            if not messagebox.askyesno('Cerrar','¿Detener el servidor local y cerrar?'): return
            self.servidor.terminate()
        self.destroy()


if __name__ == '__main__':
    Aplicacion().mainloop()
