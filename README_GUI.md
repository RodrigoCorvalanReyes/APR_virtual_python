# 🎮 Simulador PM2120 con Interfaz Gráfica

Interfaz gráfica completa para controlar el simulador PM2120 con nivel de agua y bombas.

## ✨ Características Principales

### 🎛️ **Pestaña de Control**
- **🖥️ Estado del Servidor**: Iniciar/detener servidor Modbus TCP
- **💧 Control de Nivel de Agua**:
  - 🔄 **Modo Automático**: Simulación realista con tendencias
  - 🎛️ **Modo Manual**: Control deslizante 0-100%
- **⚙️ Control de Bombas**:
  - 🔄 **Modo Automático**: Lógica basada en nivel de agua
  - 🎛️ **Modo Manual**: Botones ON/OFF independientes
- **ℹ️ Información de Registros**: Mapa detallado de direcciones Modbus

### 📊 **Pestaña de Monitoreo**
- **🔑 Parámetros Clave PM2120**: Corriente, Voltaje, Potencia, Frecuencia
- **📋 Registro de Eventos**: Log en tiempo real con timestamps
- **🗑️ Control de Logs**: Limpiar historial

### ⚙️ **Pestaña de Configuración**
- **🌐 Configuración Modbus TCP**: Host, Puerto, Unit ID
- **⏱️ Intervalo de Actualización**: Configurable en segundos
- **💻 Información del Sistema**: Versiones y estadísticas

## 🚀 Instalación y Uso

### Requisitos
```bash
pip install pymodbus==3.6.2
```

### Ejecutar Interfaz Gráfica
```bash
# Opción 1: Python directo
python pm2120_simulator_gui.py

# Opción 2: Doble clic en archivo batch
Iniciar_PM2120_GUI.bat
```

## 🎯 Guía de Uso

### 1️⃣ **Iniciar el Simulador**
1. Abrir la aplicación
2. Ir a pestaña **🎛️ Control**
3. Configurar puerto si es necesario (ej: 1502)
4. Hacer clic en **▶️ Iniciar Servidor**
5. Verificar estado: **● EJECUTÁNDOSE** (verde)

### 2️⃣ **Control de Nivel de Agua**
- **Automático** ✅: Variación realista entre 0-100%
- **Manual**: Usar deslizador para nivel específico
- **Indicador visual**: Color según nivel (rojo<20%, naranja<50%, verde≥50%)

### 3️⃣ **Control de Bombas**
- **Automático** ✅: 
  - Bomba 1: ON < 30%, OFF > 70%
  - Bomba 2: ON < 20%, OFF > 80%
- **Manual**: Botones independientes ON/OFF

### 4️⃣ **Monitoreo en Tiempo Real**
- **Pestaña 📊 Monitoreo**: Ver parámetros PM2120 actualizados
- **Logs**: Seguir eventos de bombas y cambios de estado
- **Parámetros clave**: Valores eléctricos en tiempo real

## 📡 Conexión Modbus

### Registros Disponibles
| Dirección | Descripción | Valores |
|-----------|-------------|---------|
| **4000** | Nivel de agua | 0-100% |
| **4001** | Estado Bomba 1 | 0=OFF, 1=ON |
| **4002** | Estado Bomba 2 | 0=OFF, 1=ON |
| **3000-3716** | Parámetros PM2120 | 76 registros eléctricos |

### Cliente de Prueba
```python
from pymodbus.client import ModbusTcpClient

client = ModbusTcpClient('localhost', port=1502)
client.connect()

# Leer nivel de agua
water = client.read_holding_registers(4000, 1, unit=1).registers[0]
print(f"Nivel: {water}%")

# Leer bombas
pumps = client.read_holding_registers(4001, 2, unit=1).registers
print(f"Bomba 1: {'ON' if pumps[0] else 'OFF'}")
print(f"Bomba 2: {'ON' if pumps[1] else 'OFF'}")

client.close()
```

## 🔧 Configuración Avanzada

### Puertos Recomendados
- **502**: Puerto estándar Modbus (requiere permisos admin)
- **1502**: Puerto alternativo (recomendado para desarrollo)
- **5020**: Puerto personalizado

### Intervalos de Actualización
- **1-2 segundos**: Monitoreo detallado
- **5 segundos**: Uso normal (por defecto)
- **10+ segundos**: Simulaciones largas

## 🎨 Características de la Interfaz

### 🎨 **Elementos Visuales**
- ✅ **Emojis**: Navegación intuitiva con iconos
- ✅ **Colores dinámicos**: Estados visuales claros
- ✅ **Pestañas organizadas**: Funcionalidad separada
- ✅ **Responsive**: Redimensionable

### 🔄 **Actualizaciones en Tiempo Real**
- ✅ **UI actualizada**: Cada 1 segundo
- ✅ **Datos Modbus**: Según intervalo configurado
- ✅ **Logs automáticos**: Eventos importantes
- ✅ **Threading seguro**: Sin bloqueos de interfaz

## 🐛 Resolución de Problemas

### Error: "Puerto en uso"
```bash
# Cambiar puerto en configuración o detener procesos
netstat -ano | findstr :502
taskkill /PID <PID> /F
```

### Error: "No se encontró register_table_PM2120.json"
- Verificar que el archivo JSON esté en la misma carpeta
- El archivo debe contener los 76 registros PM2120

### Interfaz no responde
- Verificar que tkinter esté instalado
- En Linux: `sudo apt-get install python3-tk`
- Reiniciar la aplicación

## 📋 Funcionalidades Implementadas

- ✅ **Interfaz gráfica completa** con tkinter
- ✅ **Control dual**: Automático y manual
- ✅ **Servidor Modbus TCP** integrado
- ✅ **76 registros PM2120** con valores realistas
- ✅ **Monitoreo en tiempo real** de parámetros
- ✅ **Sistema de logs** con timestamps
- ✅ **Configuración flexible** de red
- ✅ **Threading seguro** para UI y servidor
- ✅ **Manejo de errores** robusto

## 🎉 ¡Simulador Completo!

Esta interfaz gráfica te permite:
- 🎮 **Controlar visualmente** el simulador PM2120
- 📊 **Monitorear en tiempo real** todos los parámetros
- 🔄 **Alternar entre modos** automático y manual
- 🌐 **Servir datos por Modbus TCP** a cualquier cliente
- 📋 **Registrar eventos** para análisis posterior

¡Perfecto para desarrollo, pruebas y demostraciones de sistemas SCADA! 🚀