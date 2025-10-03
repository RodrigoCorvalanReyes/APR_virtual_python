#!/usr/bin/env python3
"""
Cliente de prueba simple para simulador PM2120
"""

import struct
from pymodbus.client import ModbusTcpClient
import time

def read_float32(client, address, unit=1):
    """Leer un valor FLOAT32 desde dos registros consecutivos - BIG-ENDIAN ESTÁNDAR."""
    try:
        result = client.read_holding_registers(address, 2, unit=unit)
        if result.isError():
            return None
        # Big-endian estándar (el servidor ya hace word swap internamente)
        packed = struct.pack('>HH', result.registers[0], result.registers[1])
        return struct.unpack('>f', packed)[0]
    except Exception as e:
        print(f"Error leyendo float en {address}: {e}")
        return None

def main():
    # Conectar al simulador
    client = ModbusTcpClient('localhost', port=1503)  # Cambio a puerto 1503
    
    if not client.connect():
        print("Error al conectar al simulador en localhost:1503")
        print("Asegúrate de que el simulador esté ejecutándose con: python pm2120_simulator.py -p 1503")
        return
    
    print("¡Conectado al Simulador PM2120!")
    print("=" * 50)
    
    try:
        for i in range(5):  # Leer 5 veces
            print(f"\nLectura #{i+1}:")
            
            # Leer nivel de agua y estados de bombas desde direcciones correctas
            result = client.read_holding_registers(4000, 3, unit=1)  # Leer registros 4000-4002
            if not result.isError():
                water_level = result.registers[0]
                pump1_state = result.registers[1]
                pump2_state = result.registers[2]
                
                print(f"Nivel de Agua: {water_level}%")
                print(f"Bomba 1: {'ENCENDIDA' if pump1_state else 'APAGADA'}")
                print(f"Bomba 2: {'ENCENDIDA' if pump2_state else 'APAGADA'}")
            else:
                print("Error leyendo nivel de agua y estados de bombas")
            
            # Leer algunos parámetros eléctricos PM2120
            current_a = read_float32(client, 3000)  # Corriente A
            voltage_avg = read_float32(client, 3026)  # Voltaje L-L Promedio
            power_total = read_float32(client, 3060)  # Potencia Activa Total
            frequency = read_float32(client, 3110)   # Frecuencia
            
            if current_a is not None:
                print(f"Corriente A: {current_a:.2f} A")
            if voltage_avg is not None:
                print(f"Voltaje Promedio: {voltage_avg:.2f} V")
            if power_total is not None:
                print(f"Potencia Total: {power_total:.2f} W")
            if frequency is not None:
                print(f"Frecuencia: {frequency:.2f} Hz")
            
            if i < 4:  # No esperar en la última iteración
                time.sleep(3)
                
    except KeyboardInterrupt:
        print("\nPrueba interrumpida por el usuario")
    finally:
        client.close()
        print("\nDesconectado del simulador")

if __name__ == '__main__':
    main()