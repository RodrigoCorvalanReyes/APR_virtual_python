#!/usr/bin/env python3
"""
Simulador de Sensor de Nivel de Agua PM2120 con Estados de Bombas
===============================================================

Simula un medidor de energía PM2120 con monitoreo adicional de nivel de agua
y control de estados de bombas vía Modbus TCP.

Características:
- Simulación de parámetros eléctricos del PM2120
- Monitoreo de nivel de agua (0-100%)
- Control dual de bombas (ON/OFF)
- Servidor Modbus TCP
- Intervalos de actualización configurables
- Soporte de logging detallado
"""

import argparse
import json
import random
import struct
import time
import threading
import sys
from datetime import datetime
from pymodbus.server import StartTcpServer
from pymodbus.device import ModbusDeviceIdentification
from pymodbus.datastore import ModbusSequentialDataBlock, ModbusSlaveContext, ModbusServerContext
import logging

# Suprimir logs de debug de pymodbus a menos que esté habilitado el modo verbose
logging.getLogger("pymodbus").setLevel(logging.WARNING)

class PM2120Simulator:
    """Simula medidor de energía PM2120 con nivel de agua y controles de bombas."""
    
    def __init__(self, config_file="register_table_PM2120.json", update_interval=60, verbose=False, verbose_all=False):
        """
        Inicializa el simulador.
        
        Args:
            config_file (str): Ruta al archivo de configuración JSON
            update_interval (int): Intervalo de actualización en segundos
            verbose (bool): Habilitar logging detallado básico
            verbose_all (bool): Habilitar logging de TODOS los registros PM2120
        """
        self.config_file = config_file
        self.update_interval = update_interval
        self.verbose = verbose
        self.verbose_all = verbose_all
        self.running = False
        
        # Water level and pump states
        self.water_level = 50  # 0-100%
        self.pump1_state = 0   # 0=OFF, 1=ON
        self.pump2_state = 0   # 0=OFF, 1=ON
        
        # Setup logging first
        self._setup_logging()
        
        # Load PM2120 configuration
        self.registers = self._load_config()
        
        # Initialize datastore
        self.datastore = self._initialize_datastore()
        
        # Setup automatic water level and pump logic
        self.water_trend = 1  # 1 for increasing, -1 for decreasing
        
    def _setup_logging(self):
        """Configurar el sistema de logging."""
        level = logging.INFO if self.verbose else logging.WARNING
        logging.basicConfig(
            level=level,
            format='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        self.logger = logging.getLogger(__name__)
        
    def _load_config(self):
        """Cargar configuración de registros PM2120 desde archivo JSON."""
        try:
            with open(self.config_file, 'r') as f:
                config = json.load(f)
            self.logger.info(f"Cargados {len(config)} registros desde {self.config_file}")
            return config
        except FileNotFoundError:
            self.logger.error(f"Archivo de configuración {self.config_file} no encontrado")
            return []
        except json.JSONDecodeError as e:
            self.logger.error(f"Error analizando configuración JSON: {e}")
            return []
    
    def _initialize_datastore(self):
        """Inicializa el almacén de datos Modbus con valores por defecto."""
        # Crear almacén de registros holding (suficientemente grande para todas las direcciones)
        # Usar base 1 para direccionamiento Modbus correcto
        hr_block = ModbusSequentialDataBlock(1, [0] * 10000)
        
        # Inicializar registros PM2120 con valores por defecto
        for register in self.registers:
            address = register['address']
            self._set_register_value(hr_block, address, register)
        
        # Agregar nivel de agua y estados de bombas en direcciones específicas
        # Ajustar para direccionamiento Modbus correcto (+1 offset)
        # Nivel de agua en dirección 4001 para que sea leído como 4000
        hr_block.setValues(4001, [self.water_level])
        
        # Estados de bombas en direcciones 4002 y 4003 para que sean leídos como 4001 y 4002
        hr_block.setValues(4002, [self.pump1_state])
        hr_block.setValues(4003, [self.pump2_state])
        
        self.logger.info(f"Inicializado nivel de agua: {self.water_level}%, bomba1: {self.pump1_state}, bomba2: {self.pump2_state}")
        
        # Crear contexto esclavo
        slave_context = ModbusSlaveContext(
            di=ModbusSequentialDataBlock(1, [0] * 100),  # Entradas discretas
            co=ModbusSequentialDataBlock(1, [0] * 100),  # Bobinas
            hr=hr_block,  # Registros holding
            ir=ModbusSequentialDataBlock(1, [0] * 100)   # Registros de entrada
        )
        
        return ModbusServerContext(slaves=slave_context, single=True)
    
    def _set_register_value(self, datastore, address, register):
        """Configurar valor de registro basado en su tipo de dato y parámetros de generación."""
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
                # Generar timestamp actual
                timestamp = int(time.time())
                # Dividir en valores de 32-bit para tipo DATETIME
                high = (timestamp >> 16) & 0xFFFF
                low = timestamp & 0xFFFF
                datastore.setValues(address, [high, low])
                return
            else:
                value = 0.0
            
            # Convertir valor basado en tipo de dato
            if data_type == 'FLOAT32' or data_type == '4Q_FP_PF':
                # FORMATO PARA MODSCAN: Word swapped (CDAB) - intercambiar registros
                packed = struct.pack('>f', float(value))
                high, low = struct.unpack('>HH', packed)
                datastore.setValues(address, [low, high])  # Intercambiar orden
            elif data_type == 'INT64':
                # Convertir int64 a cuatro registros de 16-bit
                packed = struct.pack('>Q', int(value))
                regs = struct.unpack('>HHHH', packed)
                datastore.setValues(address, list(regs))
            elif data_type == 'INT16' or data_type == 'INT16U':
                datastore.setValues(address, [int(value) & 0xFFFF])
            else:
                datastore.setValues(address, [int(value) & 0xFFFF])
                
        except Exception as e:
            self.logger.error(f"Error configurando registro {address}: {e}")
            datastore.setValues(address, [0])
    
    def _update_water_level_and_pumps(self):
        """Actualizar nivel de agua y estados de bombas con lógica realista."""
        # Actualizar nivel de agua con tendencia
        if self.water_level >= 95:
            self.water_trend = -1  # Comenzar a decrecer
        elif self.water_level <= 5:
            self.water_trend = 1   # Comenzar a incrementar
        
        # Variación aleatoria en el cambio de nivel de agua
        change = random.randint(1, 3) * self.water_trend
        self.water_level = max(0, min(100, self.water_level + change))
        
        # Lógica de control de bombas basada en el nivel de agua
        # Bomba 1: Se enciende cuando nivel < 30%, se apaga cuando nivel > 70%
        if self.water_level < 30 and self.pump1_state == 0:
            self.pump1_state = 1
            self.logger.info("Bomba 1 ENCENDIDA - Nivel de agua bajo")
        elif self.water_level > 70 and self.pump1_state == 1:
            self.pump1_state = 0
            self.logger.info("Bomba 1 APAGADA - Nivel de agua alto")
        
        # Bomba 2: Se enciende cuando nivel < 20%, se apaga cuando nivel > 80%
        if self.water_level < 20 and self.pump2_state == 0:
            self.pump2_state = 1
            self.logger.info("Bomba 2 ENCENDIDA - Nivel de agua muy bajo")
        elif self.water_level > 80 and self.pump2_state == 1:
            self.pump2_state = 0
            self.logger.info("Bomba 2 APAGADA - Nivel de agua muy alto")
    
    def _update_registers(self):
        """Actualizar todos los valores de registros."""
        hr_block = self.datastore[0].store['h']
        
        # Actualizar registros PM2120
        for register in self.registers:
            address = register['address']
            self._set_register_value(hr_block, address, register)
        
        # Actualizar nivel de agua y estados de bombas
        self._update_water_level_and_pumps()
        
        # Configurar y actualizar registros de nivel de agua y estados de bombas
        hr_block.setValues(4001, [self.water_level])  # Será leído como 4000
        hr_block.setValues(4002, [self.pump1_state])  # Será leído como 4001
        hr_block.setValues(4003, [self.pump2_state])  # Será leído como 4002
        
        if self.verbose:
            self.logger.info(f"Nivel de Agua: {self.water_level}% | Bomba1: {'ON' if self.pump1_state else 'OFF'} | Bomba2: {'ON' if self.pump2_state else 'OFF'}")
            
            if self.verbose_all:
                # Mostrar TODOS los parámetros eléctricos PM2120 generados
                self.logger.info("=" * 80)
                self.logger.info("📊 PARÁMETROS ELÉCTRICOS PM2120 GENERADOS:")
                self.logger.info("=" * 80)
                
                # Organizar por categorías para mejor legibilidad
                corrientes = []
                voltajes = []
                potencias = []
                factores_potencia = []
                energias = []
                demandas = []
                otros = []
                
                for register in self.registers:
                    address = register['address']
                    description = register['description']
                    data_type = register['data_type']
                    
                    try:
                        if data_type in ['FLOAT32', '4Q_FP_PF']:
                            value = self._get_float_from_registers(hr_block, address)
                            formatted_value = f"{value:.2f}"
                            unit = self._get_unit_for_description(description)
                        elif data_type == 'INT64':
                            regs = hr_block.getValues(address, 4)
                            packed = struct.pack('>HHHH', regs[0], regs[1], regs[2], regs[3])
                            value = struct.unpack('>Q', packed)[0]
                            formatted_value = f"{value:,}"
                            unit = self._get_unit_for_description(description)
                        elif data_type == 'DATETIME':
                            regs = hr_block.getValues(address, 2)
                            timestamp = (regs[0] << 16) | regs[1]
                            formatted_value = datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
                            unit = ""
                        else:
                            regs = hr_block.getValues(address, 1)
                            value = regs[0]
                            formatted_value = str(value)
                            unit = self._get_unit_for_description(description)
                        
                        # Clasificar por categoría
                        desc_lower = description.lower()
                        full_line = f"  [{address:04d}] {description}: {formatted_value} {unit}".strip()
                        
                        if 'current' in desc_lower:
                            corrientes.append(full_line)
                        elif 'voltage' in desc_lower:
                            voltajes.append(full_line)
                        elif 'power' in desc_lower:
                            potencias.append(full_line)
                        elif 'factor' in desc_lower:
                            factores_potencia.append(full_line)
                        elif 'energy' in desc_lower:
                            energias.append(full_line)
                        elif 'demand' in desc_lower:
                            demandas.append(full_line)
                        elif 'frequency' in desc_lower:
                            otros.insert(0, f"  [{address:04d}] {description}: {formatted_value} Hz")  # Frecuencia al inicio
                        else:
                            otros.append(full_line)
                            
                    except Exception as e:
                        self.logger.error(f"Error leyendo registro {address} ({description}): {e}")
                
                # Mostrar por categorías
                if corrientes:
                    self.logger.info("🔸 CORRIENTES:")
                    for item in corrientes:
                        self.logger.info(item)
                        
                if voltajes:
                    self.logger.info("🔸 VOLTAJES:")
                    for item in voltajes:
                        self.logger.info(item)
                        
                if potencias:
                    self.logger.info("🔸 POTENCIAS:")
                    for item in potencias:
                        self.logger.info(item)
                        
                if factores_potencia:
                    self.logger.info("🔸 FACTORES DE POTENCIA:")
                    for item in factores_potencia:
                        self.logger.info(item)
                        
                if energias:
                    self.logger.info("🔸 ENERGÍAS ACUMULADAS:")
                    for item in energias:
                        self.logger.info(item)
                        
                if demandas:
                    self.logger.info("🔸 DEMANDAS:")
                    for item in demandas:
                        self.logger.info(item)
                        
                if otros:
                    self.logger.info("🔸 OTROS PARÁMETROS:")
                    for item in otros:
                        self.logger.info(item)
                
                self.logger.info("=" * 80)
            else:
                # Modo verbose básico - solo parámetros clave
                current_a = self._get_float_from_registers(hr_block, 3000)
                voltage_avg = self._get_float_from_registers(hr_block, 3026)
                power_total = self._get_float_from_registers(hr_block, 3060)
                frequency = self._get_float_from_registers(hr_block, 3110)
                
                self.logger.info(f"Corriente A: {current_a:.2f}A | Voltaje Prom: {voltage_avg:.2f}V | Potencia: {power_total:.2f}W | Freq: {frequency:.2f}Hz")
    
    def _get_float_from_registers(self, datastore, address):
        """Obtener valor float desde dos registros consecutivos - FORMATO WORD SWAPPED."""
        try:
            regs = datastore.getValues(address, 2)
            # Word swapped: intercambiar registros para leer valor correcto
            packed = struct.pack('>HH', regs[1], regs[0])  # Intercambiar orden
            return struct.unpack('>f', packed)[0]
        except:
            return 0.0
    
    def _get_unit_for_description(self, description):
        """Obtener la unidad apropiada basada en la descripción del registro."""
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
        """Bucle principal de actualización ejecutándose en hilo de fondo."""
        # Esperar un poco antes de iniciar las actualizaciones para evitar duplicación inicial
        time.sleep(1)
        
        while self.running:
            try:
                self._update_registers()
                time.sleep(self.update_interval)
            except Exception as e:
                self.logger.error(f"Error en bucle de actualización: {e}")
                time.sleep(1)
    
    def start_server(self, host='0.0.0.0', port=502, unit_id=1):
        """Iniciar el servidor Modbus TCP."""
        self.logger.info(f"Iniciando Simulador PM2120 en {host}:{port} (Unit ID: {unit_id})")
        self.logger.info(f"Intervalo de actualización: {self.update_interval} segundos")
        self.logger.info(f"Registro de nivel de agua: 4000")
        self.logger.info(f"Registro de estado bomba 1: 4001")
        self.logger.info(f"Registro de estado bomba 2: 4002")
        self.logger.info(f"Registros PM2120: {len(self.registers)} total")
        
        # Inicializar valores inmediatamente (solo una vez)
        self._update_registers()
        
        # Iniciar hilo de actualización
        self.running = True
        self.update_thread = threading.Thread(target=self._update_loop, daemon=True)
        self.update_thread.start()
        
        # Configurar identificación del dispositivo
        identity = ModbusDeviceIdentification()
        identity.VendorName = 'Simulador PM2120'
        identity.ProductCode = 'PM2120-SIM'
        identity.VendorUrl = 'https://github.com/simulador'
        identity.ProductName = 'Simulador de Sensor de Nivel de Agua PM2120'
        identity.ModelName = 'PM2120-WL'
        identity.MajorMinorRevision = '1.0'
        
        try:
            # Iniciar el servidor  
            StartTcpServer(
                context=self.datastore,
                identity=identity,
                address=(host, port)
            )
        except KeyboardInterrupt:
            self.logger.info("Servidor detenido por el usuario")
        except Exception as e:
            self.logger.error(f"Error del servidor: {e}")
        finally:
            self.running = False


def main():
    """Función principal con análisis de argumentos."""
    parser = argparse.ArgumentParser(
        description='Simulador de Sensor de Nivel de Agua PM2120 con Modbus TCP',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python pm2120_simulator.py                                    # Iniciar con valores por defecto
  python pm2120_simulator.py -v -t 30 -H 192.168.1.100         # Modo verbose básico, actualizaciones cada 30s
  python pm2120_simulator.py -vv -t 10 -p 1502                 # Modo verbose COMPLETO (todos los 76 registros PM2120)
  python pm2120_simulator.py -p 1502 -u 2                      # Puerto y unit ID personalizados
  
Mapa de Registros:
  3000-4000: Parámetros eléctricos PM2120 (ver configuración JSON)
  4000:      Nivel de agua (0-100%%)
  4001:      Estado bomba 1 (0=APAGADA, 1=ENCENDIDA)
  4002:      Estado bomba 2 (0=APAGADA, 1=ENCENDIDA)
        """
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='count',
        default=0,
        help='Muestra información detallada (-v básico, -vv completo con todos los registros PM2120)'
    )
    
    parser.add_argument(
        '-t', '--update-interval',
        type=int,
        default=60,
        metavar='INTERVALO_ACTUALIZACION',
        help='Intervalo de actualización en segundos (por defecto: 60)'
    )
    
    parser.add_argument(
        '-H', '--host',
        type=str,
        default='0.0.0.0',
        metavar='HOST',
        help='Dirección IP del servidor Modbus TCP (por defecto: 0.0.0.0)'
    )
    
    parser.add_argument(
        '-p', '--port',
        type=int,
        default=502,
        metavar='PUERTO',
        help='Puerto del servidor Modbus TCP (por defecto: 502)'
    )
    
    parser.add_argument(
        '-u', '--unit-id',
        type=int,
        default=1,
        metavar='UNIT_ID',
        help='ID del dispositivo Modbus TCP (por defecto: 1)'
    )
    
    args = parser.parse_args()
    
    # Validar argumentos
    if args.update_interval < 1:
        print("Error: El intervalo de actualización debe ser al menos 1 segundo")
        sys.exit(1)
    
    if not (1 <= args.port <= 65535):
        print("Error: El puerto debe estar entre 1 y 65535")
        sys.exit(1)
    
    if not (1 <= args.unit_id <= 255):
        print("Error: El Unit ID debe estar entre 1 y 255")
        sys.exit(1)
    
    # Determinar niveles de verbose
    verbose_basic = args.verbose >= 1
    verbose_all = args.verbose >= 2
    
    if verbose_all:
        print("🔍 Modo verbose completo: Se mostrarán TODOS los 76 registros PM2120")
    elif verbose_basic:
        print("🔍 Modo verbose básico: Se mostrarán parámetros clave")
    
    # Crear e iniciar simulador
    try:
        simulator = PM2120Simulator(
            update_interval=args.update_interval,
            verbose=verbose_basic,
            verbose_all=verbose_all
        )
        simulator.start_server(
            host=args.host,
            port=args.port,
            unit_id=args.unit_id
        )
    except Exception as e:
        print(f"Error iniciando simulador: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()