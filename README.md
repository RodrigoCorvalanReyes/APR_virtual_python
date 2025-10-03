# PM2120 Water Level Sensor Simulator

Simulador de sensor de nivel de agua PM2120 con estados de bombas usando Modbus TCP.

## Características

- **Simulación PM2120**: Todos los parámetros eléctricos del PM2120 basados en el archivo JSON
- **Nivel de agua**: Simulación de 0% a 100% con lógica realista
- **Control de bombas**: 2 bombas con estados ON/OFF (0/1) con lógica automática
- **Servidor Modbus TCP**: Comunicación estándar Modbus TCP
- **Actualización configurable**: Intervalo de actualización personalizable
- **Logging detallado**: Modo verbose para monitoreo

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

### Básico
```bash
python pm2120_simulator.py
```

### Con parámetros personalizados
```bash
python pm2120_simulator.py -v -t 30 -H 192.168.1.100 -p 1502 -u 2
```

### Argumentos disponibles

- `-v, --verbose`: Muestra información detallada en la terminal
- `-h, --help`: Muestra ayuda y termina
- `-t, --update-interval`: Intervalo de actualización en segundos (defecto: 60)
- `-H, --host`: Dirección IP del servidor (defecto: 0.0.0.0)
- `-p, --port`: Puerto del servidor (defecto: 502)
- `-u, --unit-id`: ID del dispositivo Modbus (defecto: 1)

## Mapa de Registros

### PM2120 (Parámetros Eléctricos)
- **3000-4000**: Parámetros según archivo `register_table_PM2120.json`
  - Corrientes (A, B, C, N, G)
  - Voltajes (L-L, L-N)
  - Potencias (Activa, Reactiva, Aparente)
  - Factor de potencia
  - Frecuencia
  - Energías acumuladas

### Nivel de Agua y Bombas
- **4000**: Nivel de agua (0-100%)
- **4001**: Estado Bomba 1 (0=APAGADA, 1=ENCENDIDA)
- **4002**: Estado Bomba 2 (0=APAGADA, 1=ENCENDIDA)

## Lógica de Control

### Nivel de Agua
- Varía automáticamente entre 0% y 100%
- Cambio gradual con tendencia aleatoria
- Simula condiciones reales de llenado/vaciado

### Control de Bombas
- **Bomba 1**: 
  - Enciende cuando nivel < 30%
  - Apaga cuando nivel > 70%
- **Bomba 2**: 
  - Enciende cuando nivel < 20%
  - Apaga cuando nivel > 80%

## Ejemplos de Clientes Modbus

### Python con pymodbus
```python
from pymodbus.client.sync import ModbusTcpClient

client = ModbusTcpClient('localhost', port=502)
client.connect()

# Leer nivel de agua
result = client.read_holding_registers(4000, 1, unit=1)
water_level = result.registers[0]
print(f"Nivel de agua: {water_level}%")

# Leer estados de bombas
result = client.read_holding_registers(4001, 2, unit=1)
pump1_state = result.registers[0]
pump2_state = result.registers[1]
print(f"Bomba 1: {'ENCENDIDA' if pump1_state else 'APAGADA'}")
print(f"Bomba 2: {'ENCENDIDA' if pump2_state else 'APAGADA'}")
print(f"Bomba 1: {'ON' if pump1_state else 'OFF'}")
print(f"Bomba 2: {'ON' if pump2_state else 'OFF'}")

client.close()
```

### Monitoreo con mbpoll
```bash
# Instalar mbpoll (Linux/Mac)
sudo apt-get install mbpoll  # Ubuntu/Debian
brew install mbpoll          # macOS

# Leer nivel de agua
mbpoll -t 4 -r 4000 -c 1 localhost

# Leer estados de bombas
mbpoll -t 4 -r 4001 -c 2 localhost

# Leer parámetros PM2120 (ejemplo: corriente A)
mbpoll -t 4 -r 3000 -c 2 localhost
```

## Notas Técnicas

- **Tipos de datos**: FLOAT32 usa 2 registros consecutivos
- **Endianness**: Big-endian para valores FLOAT32
- **Actualización**: Los valores se actualizan cada intervalo especificado
- **Persistencia**: Los datos no se guardan entre sesiones

## Troubleshooting

### Puerto en uso
```bash
# Linux/Mac - encontrar proceso usando puerto 502
sudo lsof -i :502
sudo kill <PID>

# Windows - encontrar proceso usando puerto 502
netstat -ano | findstr :502
taskkill /PID <PID> /F
```

### Permisos puerto 502
```bash
# Usar puerto alternativo (>1024) si no tienes permisos de administrador
python pm2120_simulator.py -p 1502
```