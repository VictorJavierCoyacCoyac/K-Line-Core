<img src="ui/public/icono.svg" alt="Logo de K-Line Core" width="88">

# K-Line Core

Diagnóstico OBD-II en tiempo real para Linux. Lee la computadora del motor con un adaptador USB, avisa cuando algo se sale de lo normal, graba cada trayecto y lo analiza para decirte qué está pasando en palabras claras.

Nació para un Acura 3.2 TL 2003 que se sobrecalentaba en los semáforos después de una subida. Por eso trae reglas pensadas para fallas reales de ese auto: el ventilador del radiador que no entra, el sensor de temperatura que queda en vapor, el cable de arranque empapado de aceite y la transmisión que patina. Funciona con cualquier auto a gasolina con OBD-II (1996 en adelante en EE. UU.).

## Qué hace

- **En vivo:** medidor de temperatura estilo tablero, RPM, velocidad, voltaje, carga, mezcla por banco y gráficas de los últimos 15 minutos.
- **Testigos:** una fila de luces como las del tablero (motor, temperatura, transmisión D5, carga, mezcla, ventilador) que solo se encienden cuando algo merece atención.
- **Modo conducción:** la temperatura en grande, con color y alarma sonora, sin nada que tocar.
- **Alertas en tiempo real:**
  - temperatura alta y crítica;
  - caída brusca de temperatura con el motor caliente (sensor en vapor);
  - temperatura que sube estando detenido;
  - voltaje bajo del alternador;
  - mezcla fuera de rango;
  - patinaje de la transmisión;
  - códigos nuevos (los P07xx reemplazan al indicador D5).
- **Trayectos automáticos:** empiezan cuando arranca el motor (incluido el voltaje del arranque) y terminan al apagarlo. Se pueden renombrar, comparar y exportar.
- **Eventos marcados a mano:** "ventilador encendió", "A/C encendido", "humo"… La computadora no ve el ventilador; con estas marcas el análisis sabe a qué temperatura ocurrió cada cosa.
- **Análisis por trayecto:** termostato, ventilador, calentamiento al detenerse tras una subida, lecturas erráticas, mezcla por banco, carga eléctrica, intentos de arranque fallidos y patinaje.
- **Diagnóstico:** códigos guardados y pendientes con descripción en español, freeze frame, monitores y un reporte imprimible para el mecánico. Borrar códigos pide confirmación y guarda antes el freeze frame.
- **Salud del auto:** tendencias entre trayectos para ver si algo se deteriora.
- **Consumo:** registro de cargas en millas o kilómetros, rendimiento real y estimación por trayecto calibrada con tus cargas.
- **Mantenimiento:** bitácora de pendientes.
- **Simulador:** seis escenarios de falla para probar todo sin el auto. También reproduce CSV grabados.

## Lo que necesitas

- Linux con Python 3.10 o más nuevo y [uv](https://docs.astral.sh/uv/).
- Un adaptador OBD-II USB de calidad. Probado para el **OBDLink EX** (chip FTDI; Linux lo reconoce como `/dev/ttyUSB0` sin instalar nada). Los clones baratos de ELM327 suelen fallar con la línea K de los autos anteriores a 2008.
- Node.js 20 o más nuevo, solo para compilar la interfaz la primera vez.

## Instalación

```bash
git clone https://github.com/VictorJavierCoyacCoyac/K-Line-Core.git
cd K-Line-Core
bash instalar.sh
```

El script compila la interfaz, instala el comando `k-line-core` (también `klc`) y crea el acceso directo en el menú de aplicaciones.

**Permiso para el puerto USB** (una sola vez; después cierra sesión y vuelve a entrar):

```bash
sudo usermod -aG uucp $USER      # Arch
sudo usermod -aG dialout $USER   # Debian / Ubuntu / Mint
```

## Uso

| Comando | Para qué |
|---|---|
| `k-line-core` | Abre la interfaz en el navegador (http://127.0.0.1:8765) |
| `k-line-core ui --sim ventilador_falla` | Abre la interfaz con el simulador |
| `k-line-core ui --red` | Permite abrirla desde el teléfono, en la misma red Wi-Fi |
| `k-line-core foto` | Códigos, freeze frame y monitores en la terminal |
| `k-line-core registrar` | Graba trayectos sin interfaz; `v` + Enter marca el ventilador, `a` el A/C, `h` humo |
| `k-line-core trayectos` | Lista de trayectos guardados |
| `k-line-core analizar 12` | Hallazgos del trayecto 12 (o `--csv archivo.csv`) |
| `k-line-core exportar 12` | CSV y resumen JSON del trayecto (`--reporte` para el HTML del mecánico) |
| `k-line-core doctor` | Revisa el adaptador, los permisos y la instalación |
| `k-line-core escenarios` | Escenarios del simulador |

### El primer día con el adaptador

1. Conecta el OBDLink EX a la laptop y corre `k-line-core doctor`. Debe aparecer el adaptador FTDI con permiso de lectura y escritura.
2. Conéctalo al puerto OBD del auto (abajo del volante) y pon la llave en ON.
3. Corre `k-line-core foto`: confirma el protocolo, los datos que reporta la computadora y si hay códigos.
4. Si no conecta, fuerza el protocolo de la línea K: `k-line-core foto --protocolo 3`.
5. Abre la interfaz, arranca el motor y deja que se grabe el primer trayecto.

Seguridad: nadie debe usar la laptop mientras maneja. Para eso existe el modo conducción, o un acompañante que marque los eventos.

## Escenarios del simulador

| Escenario | Qué reproduce |
|---|---|
| `sano` | Ventilador entrando cerca de 96 °C; temperatura entre 85 y 96 °C |
| `ventilador_falla` | El ventilador no entra por temperatura; al marcar "A/C encendido", la temperatura baja |
| `sensor_vapor` | Pérdida de refrigerante: la temperatura sube y luego cae de golpe |
| `junta` | Burbujas en el sensor, falla de encendido P0302 y mezcla alta en un banco |
| `patinaje` | Patinaje en 3ª y 4ª con código P0730 |
| `cable_arranque` | Tres intentos sin giro con caída mínima de voltaje y después arranca |

## Tus datos

Todo se queda en tu equipo:

- **Base de datos:** `~/.local/share/k-line-core/k-line-core.db`.
- **Ajustes:** `~/.config/k-line-core/ajustes.json`.
- **Exportaciones automáticas:** `~/k-line-core-exportes/`.

El VIN se guarda solo en los ajustes y no se incluye en los resúmenes exportados ni en el reporte.

## Límites del OBD-II genérico

- Solo ve el motor y las emisiones. La transmisión se vigila de forma indirecta (relación RPM/velocidad y códigos P07xx); el ABS y las bolsas de aire no se leen.
- La línea K de los autos anteriores a 2008 es lenta: unas pocas lecturas por segundo. Por eso cada dato tiene una prioridad de lectura.
- No reprograma la computadora del auto.
- Una junta de cabeza dañada no genera un código propio: el análisis da pistas, pero se confirma con pruebas físicas (CO2 en el radiador, presión y compresión).

## Desarrollo

```bash
uv venv && uv pip install -e ".[dev]"
uv run pytest                       # pruebas con el simulador
cd ui && npm install && npm run dev # interfaz con recarga en caliente (necesita el servidor en :8765)
```

Estructura:

```
src/k_line_core/
  core/       conexión (python-OBD, simulador, reproducción), PIDs, planificador, sesión
  analisis/   alertas en vivo, reglas por trayecto, transmisión, consumo
  datos/      SQLite y exportación (CSV, JSON, reporte HTML)
  sim/        modelo del auto simulado y escenarios
  api/        servidor FastAPI + WebSocket
ui/           interfaz React + TypeScript + Tailwind (uPlot y ECharts)
```

## Licencia

MIT © 2026 Víctor Javier Coyac Coyac
