#!/usr/bin/env python3
"""
Ejemplo completo de uso del simulador PM2120
============================================

Este script demuestra cómo usar el simulador PM2120 con nivel de agua
y estados de bombas mediante Modbus TCP.
"""

import subprocess
import time
import struct
from pymodbus.client import ModbusTcpClient
import threading
import signal
import sys

# Variables globales para el control del programa
simulator_process = None
running = True

def signal_handler(sig, frame):
    """Maneja la señal Ctrl+C para limpiar recursos."""
    global running, simulator_process
    print("\n\nDeteniendo simulador...")
    running = False
    if simulator_process:
        simulator_process.terminate()
    sys.exit(0)

def read_float32(client, address, unit=1):
    """Lee un valor FLOAT32 desde dos registros consecutivos."""
    try:
        result = client.read_holding_registers(address, 2, unit=unit)
        if result.isError():
            return None
        packed = struct.pack('>HH', result.registers[0], result.registers[1])
        return struct.unpack('>f', packed)[0]
    except Exception as e:
        print(f"Error leyendo float en {address}: {e}")
        return None

def monitor_simulator():
    """Función que monitorea el simulador en tiempo real."""
    print("Iniciando monitoreo del simulador...")
    print("Esperando 3 segundos para que el simulador se inicie...")
    time.sleep(3)
    
    # Conectar al simulador
    client = ModbusTcpClient('localhost', port=1502)
    
    if not client.connect():
        print("❌ Error: No se pudo conectar al simulador en localhost:1502")
        return
    
    print("✅ Conectado al simulador PM2120!")
    print("=" * 80)
    print("📊 MONITOREO EN TIEMPO REAL")
    print("=" * 80)
    print("Presiona Ctrl+C para detener el monitoreo")
    print()
    
    try:
        counter = 0
        while running:
            counter += 1
            print(f"\n📈 Lectura #{counter} - {time.strftime('%H:%M:%S')}")
            print("-" * 50)
            
            # Leer nivel de agua y estados de bombas
            try:
                # Usar registros corregidos: 4000, 4001, 4002
                result = client.read_holding_registers(4000, 3, unit=1)
                
                if not result.isError():
                    water_level = result.registers[0]
                    pump1_state = result.registers[1]
                    pump2_state = result.registers[2]
                    
                    # Emojis para estado visual
                    water_emoji = "🔵" if water_level > 50 else "🟡" if water_level > 20 else "🔴"
                    pump1_emoji = "🟢" if pump1_state else "⚫"
                    pump2_emoji = "🟢" if pump2_state else "⚫"
                    
                    print(f"💧 Nivel de Agua: {water_level}% {water_emoji}")
                    print(f"⚙️  Bomba 1: {'ENCENDIDA' if pump1_state else 'APAGADA'} {pump1_emoji}")
                    print(f"⚙️  Bomba 2: {'ENCENDIDA' if pump2_state else 'APAGADA'} {pump2_emoji}")
                else:
                    print("❌ Error leyendo nivel de agua y bombas")
                    
            except Exception as e:
                print(f"❌ Error en lectura de agua/bombas: {e}")
            
            # Leer algunos parámetros eléctricos PM2120
            try:
                current_a = read_float32(client, 3000)    # Corriente A
                voltage_avg = read_float32(client, 3026)  # Voltaje Promedio L-L
                power_total = read_float32(client, 3060)  # Potencia Activa Total
                frequency = read_float32(client, 3110)    # Frecuencia
                
                print(f"⚡ Parámetros Eléctricos PM2120:")
                if current_a is not None:
                    print(f"   📊 Corriente A: {current_a:.2f} A")
                if voltage_avg is not None:
                    print(f"   📊 Voltaje Prom: {voltage_avg:.2f} V")
                if power_total is not None:
                    print(f"   📊 Potencia Total: {power_total:.2f} W")
                if frequency is not None:
                    print(f"   📊 Frecuencia: {frequency:.2f} Hz")
                    
            except Exception as e:
                print(f"❌ Error leyendo parámetros eléctricos: {e}")
            
            # Esperar antes de la siguiente lectura
            if running:
                time.sleep(5)
                
    except KeyboardInterrupt:
        pass
    finally:
        client.close()
        print("\n🔌 Desconectado del simulador")

def main():
    """Función principal que inicia el simulador y el monitoreo."""
    global simulator_process
    
    # Configurar el manejador de señales
    signal.signal(signal.SIGINT, signal_handler)
    
    print("🚀 SIMULADOR PM2120 CON NIVEL DE AGUA")
    print("=" * 80)
    print("Este ejemplo demuestra el uso completo del simulador PM2120")
    print("con monitoreo de nivel de agua y control de bombas.")
    print()
    
    # Iniciar el simulador en modo verbose con intervalo de 5 segundos
    print("🔧 Iniciando simulador PM2120...")
    try:
        simulator_process = subprocess.Popen([
            'python', 'pm2120_simulator.py',
            '-v',           # Modo verbose
            '-t', '5',      # Actualizar cada 5 segundos
            '-p', '1502'    # Puerto 1502 (evita permisos de administrador)
        ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, 
           universal_newlines=True, bufsize=1)
        
        print("✅ Simulador iniciado en puerto 1502")
        
    except Exception as e:
        print(f"❌ Error iniciando simulador: {e}")
        return
    
    # Iniciar el monitoreo en un hilo separado
    monitor_thread = threading.Thread(target=monitor_simulator, daemon=True)
    monitor_thread.start()
    
    # Mostrar logs del simulador
    print("\n📝 LOGS DEL SIMULADOR:")
    print("-" * 50)
    
    try:
        while running and simulator_process.poll() is None:
            line = simulator_process.stdout.readline()
            if line:
                print(f"🔧 {line.strip()}")
            time.sleep(0.1)
                
    except KeyboardInterrupt:
        pass
    
    # Limpiar recursos
    if simulator_process:
        simulator_process.terminate()
        simulator_process.wait()
    
    print("\n👋 ¡Simulador detenido!")

if __name__ == '__main__':
    main()