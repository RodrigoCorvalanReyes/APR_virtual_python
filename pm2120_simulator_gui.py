#!/usr/bin/env python3
"""
Simulador PM2120 con Interfaz Gráfica
====================================

Interfaz gráfica para controlar el simulador PM2120 con:
- Control manual/automático del nivel de agua
- Control manual/automático de bombas
- Visualización en tiempo real de parámetros PM2120
- Control del servidor Modbus TCP
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import json
import random
import struct
import time
import sys
from datetime import datetime
from pymodbus.server import StartTcpServer
from pymodbus.device import ModbusDeviceIdentification
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext
import logging

class PM2120SimulatorGUI:
    """Interfaz gráfica para el simulador PM2120."""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Simulador PM2120 - Control de Nivel de Agua y Bombas")
        self.root.geometry("1000x700")
        self.root.resizable(True, True)
        
        # Variables de control
        self.server_running = False
        self.update_thread = None
        self.server_thread = None
        self.datastore = None
        self.registers = []
        
        # Variables de estado
        self.water_level = tk.IntVar(value=50)
        self.pump1_state = tk.BooleanVar(value=False)
        self.pump2_state = tk.BooleanVar(value=False)
        self.auto_water = tk.BooleanVar(value=True)
        self.auto_pumps = tk.BooleanVar(value=True)
        self.water_trend = 1  # 1 para subir, -1 para bajar
        
        # Variables de configuración
        self.host = tk.StringVar(value="0.0.0.0")
        self.port = tk.IntVar(value=502)
        self.unit_id = tk.IntVar(value=1)
        self.update_interval = tk.IntVar(value=5)
        
        # Cargar configuración PM2120
        self._load_pm2120_config()
        
        # Crear interfaz
        self._create_ui()
        
        # Configurar logging
        self._setup_logging()
        
        # Inicializar datastore
        self._initialize_datastore()
        
        # Vincular eventos de cierre
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        
    def _load_pm2120_config(self):
        """Cargar configuración PM2120 desde JSON."""
        try:
            with open("register_table_PM2120.json", 'r') as f:
                self.registers = json.load(f)
        except FileNotFoundError:
            messagebox.showerror("Error", "No se encontró el archivo register_table_PM2120.json")
            self.registers = []
    
    def _setup_logging(self):
        """Configurar sistema de logging."""
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        
    def _create_ui(self):
        """Crear la interfaz gráfica."""
        # Frame principal con notebook para pestañas
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Pestaña de Control
        self.control_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.control_frame, text="🎛️ Control")
        
        # Pestaña de Monitoreo
        self.monitor_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.monitor_frame, text="📊 Monitoreo")
        
        # Pestaña de Configuración
        self.config_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.config_frame, text="⚙️ Configuración")
        
        self._create_control_tab()
        self._create_monitor_tab()
        self._create_config_tab()
        
    def _create_control_tab(self):
        """Crear pestaña de control."""
        # Frame de estado del servidor
        server_frame = ttk.LabelFrame(self.control_frame, text="🖥️ Estado del Servidor", padding=10)
        server_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.server_status = ttk.Label(server_frame, text="● DETENIDO", foreground="red", font=("Arial", 12, "bold"))
        self.server_status.pack(side=tk.LEFT)
        
        self.start_button = ttk.Button(server_frame, text="▶️ Iniciar Servidor", command=self._start_server)
        self.start_button.pack(side=tk.RIGHT, padx=5)
        
        self.stop_button = ttk.Button(server_frame, text="⏹️ Detener Servidor", command=self._stop_server, state=tk.DISABLED)
        self.stop_button.pack(side=tk.RIGHT)
        
        # Frame de control de agua
        water_frame = ttk.LabelFrame(self.control_frame, text="💧 Control de Nivel de Agua", padding=10)
        water_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Modo automático/manual agua
        mode_water_frame = ttk.Frame(water_frame)
        mode_water_frame.pack(fill=tk.X, pady=5)
        
        ttk.Checkbutton(mode_water_frame, text="🔄 Modo Automático", variable=self.auto_water, 
                       command=self._toggle_water_mode).pack(side=tk.LEFT)
        
        # Control manual de agua
        manual_water_frame = ttk.Frame(water_frame)
        manual_water_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(manual_water_frame, text="Nivel:").pack(side=tk.LEFT)
        self.water_scale = tk.Scale(manual_water_frame, from_=0, to=100, orient=tk.HORIZONTAL, 
                                   variable=self.water_level, length=300)
        self.water_scale.pack(side=tk.LEFT, padx=10)
        
        self.water_label = ttk.Label(manual_water_frame, text="50%", font=("Arial", 14, "bold"))
        self.water_label.pack(side=tk.LEFT, padx=10)
        
        # Frame de control de bombas
        pumps_frame = ttk.LabelFrame(self.control_frame, text="⚙️ Control de Bombas", padding=10)
        pumps_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Modo automático/manual bombas
        mode_pumps_frame = ttk.Frame(pumps_frame)
        mode_pumps_frame.pack(fill=tk.X, pady=5)
        
        ttk.Checkbutton(mode_pumps_frame, text="🔄 Modo Automático", variable=self.auto_pumps,
                       command=self._toggle_pumps_mode).pack(side=tk.LEFT)
        
        # Control manual de bombas
        manual_pumps_frame = ttk.Frame(pumps_frame)
        manual_pumps_frame.pack(fill=tk.X, pady=5)
        
        pump1_frame = ttk.Frame(manual_pumps_frame)
        pump1_frame.pack(side=tk.LEFT, padx=20)
        
        ttk.Label(pump1_frame, text="Bomba 1:").pack()
        self.pump1_button = ttk.Button(pump1_frame, text="⚫ APAGADA", command=self._toggle_pump1)
        self.pump1_button.pack(pady=5)
        
        pump2_frame = ttk.Frame(manual_pumps_frame)
        pump2_frame.pack(side=tk.LEFT, padx=20)
        
        ttk.Label(pump2_frame, text="Bomba 2:").pack()
        self.pump2_button = ttk.Button(pump2_frame, text="⚫ APAGADA", command=self._toggle_pump2)
        self.pump2_button.pack(pady=5)
        
        # Frame de información
        info_frame = ttk.LabelFrame(self.control_frame, text="ℹ️ Información de Registros", padding=10)
        info_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        info_text = """
📍 MAPA DE REGISTROS MODBUS:

🔸 Nivel de Agua: Registro 4000 (0-100%)
🔸 Estado Bomba 1: Registro 4001 (0=APAGADA, 1=ENCENDIDA)  
🔸 Estado Bomba 2: Registro 4002 (0=APAGADA, 1=ENCENDIDA)
🔸 Parámetros PM2120: Registros 3000-3716 (76 parámetros eléctricos)

🔄 LÓGICA AUTOMÁTICA:
• Bomba 1: ON cuando nivel < 30%, OFF cuando nivel > 70%
• Bomba 2: ON cuando nivel < 20%, OFF cuando nivel > 80%
• Nivel de agua: Variación gradual realista con tendencias
        """
        
        ttk.Label(info_frame, text=info_text, justify=tk.LEFT, font=("Consolas", 9)).pack()
        
    def _create_monitor_tab(self):
        """Crear pestaña de monitoreo."""
        # Frame de estado del sistema
        status_frame = ttk.LabelFrame(self.monitor_frame, text="📊 Estado del Sistema", padding=10)
        status_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Grid para estado del sistema
        status_grid = ttk.Frame(status_frame)
        status_grid.pack(fill=tk.X)
        
        self.system_water_label = ttk.Label(status_grid, text="💧 Nivel: --% ", font=("Arial", 10, "bold"))
        self.system_water_label.grid(row=0, column=0, padx=10, pady=2, sticky=tk.W)
        
        self.system_pump1_label = ttk.Label(status_grid, text="⚙️ Bomba 1: --", font=("Arial", 10))
        self.system_pump1_label.grid(row=0, column=1, padx=10, pady=2, sticky=tk.W)
        
        self.system_pump2_label = ttk.Label(status_grid, text="⚙️ Bomba 2: --", font=("Arial", 10))
        self.system_pump2_label.grid(row=0, column=2, padx=10, pady=2, sticky=tk.W)
        
        # Frame con notebook para categorías de datos
        data_notebook = ttk.Notebook(self.monitor_frame)
        data_notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Pestaña de Corrientes
        self.currents_frame = ttk.Frame(data_notebook)
        data_notebook.add(self.currents_frame, text="⚡ Corrientes")
        
        # Pestaña de Voltajes  
        self.voltages_frame = ttk.Frame(data_notebook)
        data_notebook.add(self.voltages_frame, text="🔌 Voltajes")
        
        # Pestaña de Potencias
        self.powers_frame = ttk.Frame(data_notebook)
        data_notebook.add(self.powers_frame, text="🔋 Potencias")
        
        # Pestaña de Energías
        self.energies_frame = ttk.Frame(data_notebook)
        data_notebook.add(self.energies_frame, text="📈 Energías")
        
        # Pestaña de Otros
        self.others_frame = ttk.Frame(data_notebook)
        data_notebook.add(self.others_frame, text="🔧 Otros")
        
        # Crear widgets para cada categoría
        self._create_category_widgets()
        
        # Frame de logs
        logs_frame = ttk.LabelFrame(self.monitor_frame, text="📋 Registro de Eventos", padding=10)
        logs_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Área de texto para logs (más pequeña)
        self.log_text = scrolledtext.ScrolledText(logs_frame, height=8, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Botones de control de logs
        log_buttons = ttk.Frame(logs_frame)
        log_buttons.pack(fill=tk.X, pady=5)
        
        ttk.Button(log_buttons, text="🗑️ Limpiar Logs", command=self._clear_logs).pack(side=tk.LEFT)
        
        # Checkbox para auto-scroll
        self.auto_scroll = tk.BooleanVar(value=True)
        ttk.Checkbutton(log_buttons, text="📜 Auto-scroll", variable=self.auto_scroll).pack(side=tk.RIGHT)
        
    def _create_category_widgets(self):
        """Crear widgets para mostrar datos de cada categoría con scroll funcional."""
        # Diccionario para almacenar labels de cada parámetro
        self.parameter_labels = {}
        
        # Configurar cada pestaña con scroll COMPLETAMENTE FUNCIONAL
        for frame_name, frame in [
            ('currents', self.currents_frame),
            ('voltages', self.voltages_frame), 
            ('powers', self.powers_frame),
            ('energies', self.energies_frame),
            ('others', self.others_frame)
        ]:
            # Crear frame contenedor principal
            container = ttk.Frame(frame)
            container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
            
            # Canvas para scroll
            canvas = tk.Canvas(container, highlightthickness=0, bg='white')
            
            # Scrollbar vertical
            v_scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
            
            # Frame scrollable dentro del canvas
            scrollable_frame = ttk.Frame(canvas)
            
            # Configurar scroll
            def configure_scroll(event, canvas=canvas):
                canvas.configure(scrollregion=canvas.bbox("all"))
            
            scrollable_frame.bind("<Configure>", configure_scroll)
            
            # Crear ventana dentro del canvas
            canvas_frame = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            
            # Configurar scroll con rueda del mouse
            def on_mousewheel(event, canvas=canvas):
                if canvas.winfo_exists():
                    canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            
            # Bind eventos de scroll
            canvas.bind("<MouseWheel>", on_mousewheel)
            scrollable_frame.bind("<MouseWheel>", on_mousewheel)
            
            # Configurar scrollbar
            canvas.configure(yscrollcommand=v_scrollbar.set)
            
            # Configurar ancho del canvas para ajustarse al contenido
            def configure_canvas_width(event, canvas=canvas, canvas_frame=canvas_frame):
                canvas.itemconfig(canvas_frame, width=event.width)
            
            canvas.bind("<Configure>", configure_canvas_width)
            
            # Pack elementos - ORDEN IMPORTANTE
            canvas.pack(side="left", fill="both", expand=True)
            v_scrollbar.pack(side="right", fill="y")
            
            # Almacenar referencias
            setattr(self, f'{frame_name}_canvas', canvas)
            setattr(self, f'{frame_name}_scrollable_frame', scrollable_frame)
            setattr(self, f'{frame_name}_container', container)
        
        # Crear labels para cada registro PM2120
        self._create_parameter_labels()
        
    def _create_config_tab(self):
        """Crear pestaña de configuración."""
        # Frame de configuración Modbus
        modbus_frame = ttk.LabelFrame(self.config_frame, text="🌐 Configuración Modbus TCP", padding=10)
        modbus_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Grid para configuración
        config_grid = ttk.Frame(modbus_frame)
        config_grid.pack(fill=tk.X)
        
        ttk.Label(config_grid, text="Host/IP:").grid(row=0, column=0, padx=5, pady=5, sticky=tk.W)
        ttk.Entry(config_grid, textvariable=self.host, width=15).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Label(config_grid, text="Puerto:").grid(row=0, column=2, padx=5, pady=5, sticky=tk.W)
        ttk.Entry(config_grid, textvariable=self.port, width=8).grid(row=0, column=3, padx=5, pady=5)
        
        ttk.Label(config_grid, text="Unit ID:").grid(row=1, column=0, padx=5, pady=5, sticky=tk.W)
        ttk.Entry(config_grid, textvariable=self.unit_id, width=8).grid(row=1, column=1, padx=5, pady=5)
        
        ttk.Label(config_grid, text="Intervalo (s):").grid(row=1, column=2, padx=5, pady=5, sticky=tk.W)
        ttk.Entry(config_grid, textvariable=self.update_interval, width=8).grid(row=1, column=3, padx=5, pady=5)
        
        # Frame de información del sistema
        system_frame = ttk.LabelFrame(self.config_frame, text="💻 Información del Sistema", padding=10)
        system_frame.pack(fill=tk.X, padx=10, pady=5)
        
        system_info = f"""
🔧 Simulador PM2120 v1.0
📊 Registros PM2120 cargados: {len(self.registers)}
🐍 Python: {sys.version.split()[0]}
🖥️ Sistema: {sys.platform}
        """
        
        ttk.Label(system_frame, text=system_info, justify=tk.LEFT).pack()
        
    def _initialize_datastore(self):
        """Inicializar almacén de datos Modbus."""
        # Crear datastore con direccionamiento corregido
        hr_block = ModbusSequentialDataBlock(1, [0] * 10000)
        
        # Inicializar registros PM2120
        for register in self.registers:
            address = register['address']
            self._set_register_value(hr_block, address, register)
        
        # Inicializar agua y bombas
        hr_block.setValues(4001, [self.water_level.get()])  # Leído como 4000
        hr_block.setValues(4002, [int(self.pump1_state.get())])  # Leído como 4001
        hr_block.setValues(4003, [int(self.pump2_state.get())])  # Leído como 4002
        
        # Crear contexto
        slave_context = ModbusSlaveContext(
            di=ModbusSequentialDataBlock(1, [0] * 100),
            co=ModbusSequentialDataBlock(1, [0] * 100),
            hr=hr_block,
            ir=ModbusSequentialDataBlock(1, [0] * 100)
        )
        
        self.datastore = ModbusServerContext(slaves=slave_context, single=True)
        
    def _set_register_value(self, datastore, address, register):
        """Configurar valor de registro PM2120 - FORMATO WORD SWAPPED."""
        data_type = register['data_type']
        generation = register['generation']
        
        try:
            if generation['type'] == 'uniform':
                min_val, max_val = generation['params']
                value = random.uniform(min_val, max_val)
            elif generation['type'] == 'randint':
                min_val, max_val = generation['params']
                value = random.randint(min_val, max_val)
            elif generation['type'] == 'fixed':
                value = generation['params'][0]
            elif generation['type'] == 'timestamp':
                timestamp = int(time.time())
                high = (timestamp >> 16) & 0xFFFF
                low = timestamp & 0xFFFF
                datastore.setValues(address, [high, low])
                return
            else:
                value = 0.0
            
            if data_type in ['FLOAT32', '4Q_FP_PF']:
                # FORMATO PARA MODSCAN: Word swapped (CDAB) - intercambiar registros
                packed = struct.pack('>f', float(value))
                high, low = struct.unpack('>HH', packed)
                datastore.setValues(address, [low, high])  # Intercambiar orden
            elif data_type == 'INT64':
                packed = struct.pack('>Q', int(value))
                regs = struct.unpack('>HHHH', packed)
                datastore.setValues(address, list(regs))
            else:
                datastore.setValues(address, [int(value) & 0xFFFF])
                
        except Exception as e:
            self._log(f"Error configurando registro {address}: {e}")
    
    def _create_parameter_labels(self):
        """Crear labels para todos los parámetros PM2120."""
        for register in self.registers:
            address = register['address']
            description = register['description']
            
            # Determinar categoría
            desc_lower = description.lower()
            if 'current' in desc_lower:
                parent = self.currents_scrollable_frame
                icon = "⚡"
            elif 'voltage' in desc_lower:
                parent = self.voltages_scrollable_frame  
                icon = "🔌"
            elif 'power' in desc_lower or 'factor' in desc_lower:
                parent = self.powers_scrollable_frame
                icon = "🔋"
            elif 'energy' in desc_lower:
                parent = self.energies_scrollable_frame
                icon = "📈"
            else:
                parent = self.others_scrollable_frame
                icon = "🔧"
            
            # Crear frame para este parámetro
            param_frame = ttk.Frame(parent)
            param_frame.pack(fill=tk.X, padx=5, pady=2)
            
            # Label con descripción
            desc_label = ttk.Label(param_frame, text=f"{icon} [{address}] {description}:", 
                                 font=("Arial", 9), width=40, anchor="w")
            desc_label.pack(side=tk.LEFT)
            
            # Label con valor (se actualizará)
            value_label = ttk.Label(param_frame, text="--", 
                                  font=("Arial", 9, "bold"), foreground="blue")
            value_label.pack(side=tk.RIGHT, padx=10)
            
            # Almacenar referencia
            self.parameter_labels[address] = value_label
    
    def _get_float_from_registers(self, datastore, address):
        """Obtener valor float desde dos registros - FORMATO WORD SWAPPED."""
        try:
            regs = datastore.getValues(address, 2)
            # Word swapped: intercambiar registros para leer valor correcto
            packed = struct.pack('>HH', regs[1], regs[0])  # Intercambiar orden
            return struct.unpack('>f', packed)[0]
        except Exception as e:
            return 0.0
            
    def _get_unit_for_description(self, description):
        """Obtener unidad apropiada para la descripción."""
        desc_lower = description.lower()
        if 'current' in desc_lower:
            return "A"
        elif 'voltage' in desc_lower:
            return "V"
        elif 'power' in desc_lower and 'factor' not in desc_lower:
            if 'active' in desc_lower:
                return "W"
            elif 'reactive' in desc_lower:
                return "VAR"
            elif 'apparent' in desc_lower:
                return "VA"
            else:
                return "W"
        elif 'frequency' in desc_lower:
            return "Hz"
        elif 'factor' in desc_lower:
            return ""
        elif 'energy' in desc_lower:
            return "Wh"
        elif 'unbalance' in desc_lower:
            return "%"
        elif 'duration' in desc_lower or 'time' in desc_lower:
            return "s"
        elif 'method' in desc_lower:
            return ""
        else:
            return ""
    
    def _update_loop(self):
        """Bucle de actualización de datos."""
        while self.server_running:
            try:
                self._update_data()
                time.sleep(self.update_interval.get())
            except Exception as e:
                self._log(f"Error en actualización: {e}")
                time.sleep(1)
    
    def _update_data(self):
        """Actualizar datos del simulador."""
        if not self.datastore:
            return
            
        hr_block = self.datastore[0].store['h']
        
        # Actualizar nivel de agua
        if self.auto_water.get():
            self._update_auto_water()
        
        # Actualizar bombas
        if self.auto_pumps.get():
            self._update_auto_pumps()
        
        # Actualizar registros PM2120
        for register in self.registers:
            address = register['address']
            self._set_register_value(hr_block, address, register)
        
        # Actualizar registros de agua y bombas
        hr_block.setValues(4001, [self.water_level.get()])
        hr_block.setValues(4002, [int(self.pump1_state.get())])
        hr_block.setValues(4003, [int(self.pump2_state.get())])
        
        # Actualizar UI
        self.root.after(0, self._update_ui)
        
    def _update_auto_water(self):
        """Actualizar nivel de agua automáticamente."""
        current_level = self.water_level.get()
        
        if current_level >= 95:
            self.water_trend = -1
        elif current_level <= 5:
            self.water_trend = 1
        
        change = random.randint(1, 3) * self.water_trend
        new_level = max(0, min(100, current_level + change))
        self.water_level.set(new_level)
        
    def _update_auto_pumps(self):
        """Actualizar bombas automáticamente."""
        level = self.water_level.get()
        
        # Bomba 1: ON < 30%, OFF > 70%
        if level < 30 and not self.pump1_state.get():
            self.pump1_state.set(True)
            self._log("🟢 Bomba 1 ENCENDIDA - Nivel bajo")
        elif level > 70 and self.pump1_state.get():
            self.pump1_state.set(False)
            self._log("🔴 Bomba 1 APAGADA - Nivel alto")
        
        # Bomba 2: ON < 20%, OFF > 80%
        if level < 20 and not self.pump2_state.get():
            self.pump2_state.set(True)
            self._log("🟢 Bomba 2 ENCENDIDA - Nivel muy bajo")
        elif level > 80 and self.pump2_state.get():
            self.pump2_state.set(False)
            self._log("🔴 Bomba 2 APAGADA - Nivel muy alto")
    
    def _update_ui(self):
        """Actualizar elementos de la interfaz."""
        # Actualizar etiqueta de nivel de agua
        level = self.water_level.get()
        self.water_label.config(text=f"{level}%")
        
        # Actualizar color del nivel según el valor
        if level < 20:
            color = "red"
        elif level < 50:
            color = "orange"
        else:
            color = "green"
        self.water_label.config(foreground=color)
        
        # Actualizar labels del sistema en monitoreo
        self.system_water_label.config(text=f"💧 Nivel: {level}%", foreground=color)
        
        # Actualizar botones de bombas
        if self.pump1_state.get():
            self.pump1_button.config(text="🟢 ENCENDIDA")
            self.system_pump1_label.config(text="⚙️ Bomba 1: ON", foreground="green")
        else:
            self.pump1_button.config(text="⚫ APAGADA")
            self.system_pump1_label.config(text="⚙️ Bomba 1: OFF", foreground="red")
            
        if self.pump2_state.get():
            self.pump2_button.config(text="🟢 ENCENDIDA")
            self.system_pump2_label.config(text="⚙️ Bomba 2: ON", foreground="green")
        else:
            self.pump2_button.config(text="⚫ APAGADA")
            self.system_pump2_label.config(text="⚙️ Bomba 2: OFF", foreground="red")
        
        # Actualizar todos los parámetros PM2120 si hay datastore
        if self.datastore:
            try:
                hr_block = self.datastore[0].store['h']
                
                # Actualizar cada parámetro registrado
                for register in self.registers:
                    address = register['address']
                    description = register['description']
                    data_type = register['data_type']
                    
                    if address in self.parameter_labels:
                        try:
                            if data_type in ['FLOAT32', '4Q_FP_PF']:
                                value = self._get_float_from_registers(hr_block, address)
                                unit = self._get_unit_for_description(description)
                                formatted_value = f"{value:.2f} {unit}".strip()
                                
                            elif data_type == 'INT64':
                                regs = hr_block.getValues(address, 4)
                                packed = struct.pack('>HHHH', regs[0], regs[1], regs[2], regs[3])
                                value = struct.unpack('>Q', packed)[0]
                                unit = self._get_unit_for_description(description)
                                formatted_value = f"{value:,} {unit}".strip()
                                
                            elif data_type == 'DATETIME':
                                regs = hr_block.getValues(address, 2)
                                timestamp = (regs[0] << 16) | regs[1]
                                formatted_value = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
                                
                            else:
                                regs = hr_block.getValues(address, 1)
                                value = regs[0]
                                unit = self._get_unit_for_description(description)
                                formatted_value = f"{value} {unit}".strip()
                            
                            # Actualizar label
                            self.parameter_labels[address].config(text=formatted_value)
                            
                        except Exception as e:
                            self.parameter_labels[address].config(text="Error", foreground="red")
                            
            except Exception as e:
                self._log(f"❌ Error actualizando parámetros: {e}")
        
        # Habilitar/deshabilitar controles según modo
        if self.auto_water.get():
            self.water_scale.config(state=tk.DISABLED)
        else:
            self.water_scale.config(state=tk.NORMAL)
            
        if self.auto_pumps.get():
            self.pump1_button.config(state=tk.DISABLED)
            self.pump2_button.config(state=tk.DISABLED)
        else:
            self.pump1_button.config(state=tk.NORMAL)
            self.pump2_button.config(state=tk.NORMAL)
    
    def _toggle_water_mode(self):
        """Cambiar modo de control de agua."""
        if self.auto_water.get():
            self._log("🔄 Modo automático de agua activado")
        else:
            self._log("🎛️ Modo manual de agua activado")
    
    def _toggle_pumps_mode(self):
        """Cambiar modo de control de bombas."""
        if self.auto_pumps.get():
            self._log("🔄 Modo automático de bombas activado")
        else:
            self._log("🎛️ Modo manual de bombas activado")
    
    def _toggle_pump1(self):
        """Alternar estado de bomba 1."""
        if not self.auto_pumps.get():
            self.pump1_state.set(not self.pump1_state.get())
            state = "ENCENDIDA" if self.pump1_state.get() else "APAGADA"
            self._log(f"🎛️ Bomba 1 {state} (manual)")
    
    def _toggle_pump2(self):
        """Alternar estado de bomba 2."""
        if not self.auto_pumps.get():
            self.pump2_state.set(not self.pump2_state.get())
            state = "ENCENDIDA" if self.pump2_state.get() else "APAGADA"
            self._log(f"🎛️ Bomba 2 {state} (manual)")
    
    def _start_server(self):
        """Iniciar servidor Modbus TCP."""
        try:
            if self.server_running:
                return
                
            # Reinicializar datastore
            self._initialize_datastore()
            
            # Iniciar servidor en hilo separado
            self.server_running = True
            self.server_thread = threading.Thread(target=self._run_server, daemon=True)
            self.server_thread.start()
            
            # Iniciar hilo de actualización
            self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
            self.update_thread.start()
            
            # Actualizar UI
            self.server_status.config(text="● EJECUTÁNDOSE", foreground="green")
            self.start_button.config(state=tk.DISABLED)
            self.stop_button.config(state=tk.NORMAL)
            
            self._log(f"🚀 Servidor iniciado en {self.host.get()}:{self.port.get()}")
            
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo iniciar el servidor: {e}")
            self._log(f"❌ Error iniciando servidor: {e}")
    
    def _run_server(self):
        """Ejecutar servidor Modbus TCP."""
        try:
            identity = ModbusDeviceIdentification()
            identity.VendorName = 'Simulador PM2120 GUI'
            identity.ProductCode = 'PM2120-GUI'
            identity.ProductName = 'Simulador PM2120 con Interfaz Gráfica'
            identity.ModelName = 'PM2120-GUI'
            identity.MajorMinorRevision = '1.0'
            
            StartTcpServer(
                context=self.datastore,
                identity=identity,
                address=(self.host.get(), self.port.get())
            )
        except Exception as e:
            self._log(f"❌ Error del servidor: {e}")
    
    def _stop_server(self):
        """Detener servidor Modbus TCP."""
        self.server_running = False
        
        # Actualizar UI
        self.server_status.config(text="● DETENIDO", foreground="red")
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        
        self._log("⏹️ Servidor detenido")
    
    def _log(self, message):
        """Agregar mensaje a los logs."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        def append_log():
            self.log_text.insert(tk.END, log_entry)
            if self.auto_scroll.get():
                self.log_text.see(tk.END)
        
        if threading.current_thread() == threading.main_thread():
            append_log()
        else:
            self.root.after(0, append_log)
    
    def _clear_logs(self):
        """Limpiar área de logs."""
        self.log_text.delete(1.0, tk.END)
        self._log("🗑️ Logs limpiados")
    
    def _on_closing(self):
        """Manejar cierre de la aplicación."""
        if self.server_running:
            self._stop_server()
        self.root.destroy()
    
    def run(self):
        """Ejecutar la aplicación."""
        self._log("🎮 Interfaz gráfica PM2120 iniciada")
        self._log("💡 Usa las pestañas para controlar el simulador")
        
        # Iniciar actualización de UI
        def ui_update():
            self._update_ui()
            self.root.after(1000, ui_update)  # Actualizar cada segundo
        
        ui_update()
        self.root.mainloop()

def main():
    """Función principal."""
    try:
        app = PM2120SimulatorGUI()
        app.run()
    except Exception as e:
        messagebox.showerror("Error Fatal", f"Error iniciando la aplicación: {e}")

if __name__ == '__main__':
    main()