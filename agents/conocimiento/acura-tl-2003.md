# Bitácora de conocimiento — Acura 3.2TL 2003 (J32A1) y K-Line Core

Este archivo lo mantiene el agente `mecanico-acura-tl`. Está pensado para
crecer con el tiempo: cada sesión nueva debe **leerlo completo al empezar**
y **añadir una entrada nueva al final** (nunca borrar entradas viejas,
salvo que algo se corrija explícitamente — en ese caso tachar/corregir con
una nota, no eliminar en silencio).

---

## Datos fijos del vehículo

- **Auto:** Acura 3.2 TL 2003, motor **J32A1** (V6 SOHC VTEC 3.2L), transmisión
  automática de 5 velocidades.
- **Protocolo OBD-II:** ISO 9141-2 (línea K) — confirmado, se detecta solo.
- **Adaptador:** OBDLink EX (chip FTDI), Linux lo ve como `/dev/ttyUSB0` sin
  driver adicional. Usuario debe estar en el grupo `uucp` (Arch) para
  permisos — se confirmó ya hecho el 29-nov-2026.
- El alias del vehículo ("Acura 3.2 TL 2003", motor "J32A1 3.2 L V6",
  protocolo esperado ISO 9141-2) se guarda a mano en los ajustes de la
  app (`~/.config/k-line-core/ajustes.json`), no se detecta automático
  por VIN — el VIN no se pide ni se guarda en los resúmenes exportados.

## Cómo usar K-Line Core (el programa)

- Comandos: `k-line-core doctor` (revisa adaptador/permisos),
  `k-line-core foto` (foto de diagnóstico de un instante: protocolo,
  voltaje, códigos guardados/pendientes, monitores, freeze frame),
  `k-line-core ui` (abre la interfaz web en http://127.0.0.1:8765, lee en
  vivo y graba trayectos automáticamente al detectar RPM > 300),
  `k-line-core trayectos` (lista), `k-line-core analizar <id>` (corre las
  reglas de análisis sobre un trayecto y muestra hallazgos),
  `k-line-core exportar <id>` (genera CSV + JSON en
  `~/k-line-core-exportes/`).
- La API REST/WebSocket del servidor web expone `/api/estado` (estado +
  valores en vivo + catálogo de PIDs + ajustes) y `POST /api/evento`
  (marcar eventos a mano: `{"tipo": "...", "nota": "..."}`, tipos válidos:
  ventilador_on/off, ac_on/off, humo, manguera_dura, burbujas,
  aguja_alta, nota).
- Base de datos: `~/.local/share/k-line-core/k-line-core.db`. Exportes:
  `~/k-line-core-exportes/<trayecto>.csv` y `.json` (el JSON trae
  `eventos`, `hallazgos`, `resumen`/métricas agregadas, y
  `serie_cada_10s`).
- **Instalación vía `uv tool install .`** — ¡ojo!, `uv` puede **reusar una
  compilación en caché y NO tomar cambios nuevos** aunque se use
  `--force`. Si un fix no se refleja tras reinstalar, comparar
  `ls -la` del archivo fuente vs. el instalado en
  `~/.local/share/uv/tools/k-line-core/lib/python3.*/site-packages/...`;
  si las fechas no coinciden, correr `uv cache clean k-line-core` +
  `uv tool uninstall k-line-core` + `uv tool install .` desde cero.
- El código fuente vive en este mismo repo
  (`github.com/VictorJavierCoyacCoyac/K-Line-Core`).

### Quirks de K-Line Core ya corregidos (ver commits en el repo)

- `core/fuentes.py`: el comando `FREEZE_DTC` (0102) es "modo 1" en la
  tabla de python-OBD aunque es diagnóstico; se forzaba mal y el ECU de
  este auto lo rechazaba como "no soportado". Ya corregido para forzarlo
  siempre — pero el ECU de este auto **genuinamente no guarda freeze
  frame** para sus códigos actuales (confirmado con lectura cruda:
  responde "NO DATA" a 0102 y a 020C). No es un bug, es una limitación
  real de este ECU/ECM.
- `analisis/reglas.py`: la regla "El ventilador entró a X °C" ignoraba si
  el A/C se había encendido justo antes (por eso decía "dentro de lo
  esperado" cuando en realidad el ventilador solo entraba forzado). Ya
  corregido: si hay un evento `ac_on` en los 30 s antes del primer
  `ventilador_on`, reporta "ventilador_forzado_ac" en vez de "ok".

## Historial de fallas conocidas

### Falla de arranque por corriente — 26 de noviembre de 2026
Fuente: `falla-arranque-26-nov-2026.md` (pídesela al usuario si la
necesitas completa, es un documento personal fuera de este repo).
Resumen: el motor se sobrecalentó, se apagó, y al querer arrancar en frío
el motor de arranque giraba un instante y se detenía — causa:
cable/terminal empapado de aceite (fuga en tapas de punterías/sellos de
bujías) subiendo la resistencia y tumbando el voltaje al dar marcha. Se
resolvió temporalmente limpiando con afloja-todo. **Ya había pasado una
vez antes con la misma causa.** Pendiente de raíz: reparar la fuga de
aceite (tapas de punterías), limpiar/apretar terminales de batería y
tierra, grasa dieléctrica.

### Códigos guardados (confirmados en vivo, 29-nov-2026)
- **P0118** — Sensor ECT: señal alta (circuito de temperatura del motor
  reportando señal anormal).
- **P0135** — Calentador del sensor O2 banco 1 sensor 1.
- **P1740** — Código de fabricante Honda; no asumir significado sin
  manual de servicio.
- Sin códigos pendientes. MIL encendido.

### Ventilador del radiador no entra por temperatura — confirmado 29-nov-2026
Prueba en vivo (trayecto #3, ~18 min, motor en marcha mínima, llave en ON
→ arranque real a los 59 s de la grabación):
- Subió de 27 °C a 97 °C sin que los ventiladores entraran solos (**9
  confirmaciones manuales del usuario** de "ventilador apagado" entre el
  minuto 4 y el 11.7 del trayecto, incluida una nota explícita).
- **3 pruebas separadas** de encender el A/C: las 3 veces el ventilador
  entró en 0.02–1.3 segundos. Patrón 100% consistente.
- Diagnóstico: el ventilador tiene dos caminos de activación
  independientes en este auto (confirmado con diagrama eléctrico de
  fábrica del 3.2TL 2003):
  - Por temperatura: **Switch A** (arriba, parte trasera del motor, a la
    izquierda del cuerpo de aceleración, cerca del termostato) y
    **Switch B** (arriba, lado izquierdo del motor) → activan el
    **relevador del ventilador del radiador**.
  - Por A/C: compresor → **relevador del ventilador del condensador**
    (relevador distinto al de arriba, motores de ventilador también
    físicamente distintos — radiador vs. condensador).
  - Como el camino de A/C funciona, quedan descartados los motores y el
    cableado principal. Sospecha enfocada en: Switch A, Switch B, y el
    relevador del ventilador del **radiador** (no el del condensador).
  - Existe un **boletín de servicio de fábrica de Acura** (2000
    3.2TL/2001 3.2CL) llamado "Radiator or Condenser Fan Operates
    Continuously" que trata estos dos relevadores como piezas separadas
    — mencionárselo al mecánico.
  - Umbral de activación estimado (de plataformas Honda hermanas, no
    específico de este TL): ~93 °C / 199 °F. El auto llegó a 96–97 °C sin
    que el switch actuara, lo que respalda la sospecha.
  - Posible relación con el aceite (hipótesis, **no confirmada** por
    ninguna fuente): el conector de alguno de los switches podría estar
    contaminado por la misma fuga de aceite del incidente de arranque.
    Revisar visualmente.
- Pendiente: revisar conectores de Switch A/B por aceite/corrosión,
  probar continuidad en agua caliente (~93 °C), probar intercambiar el
  relevador del radiador con el del condensador como diagnóstico.

### Voltaje durante el arranque real (trayecto #3, 29-nov-2026)
El arranque real fue a los 59 s de iniciada la grabación (antes solo
estaba la llave en ON). Secuencia exacta:
```
t=57.40s  volt=10.4V  rpm=0     (empieza a caer, motor de arranque entra)
t=57.70s  volt=7.0V   rpm=—     (lectura de RPM falló por ruido eléctrico)
t=58.00s  volt=4.5V   rpm=—     (punto más bajo)
t=58.92s  volt=6.1V   rpm=100   (ya girando)
t=59.96s  volt=14.0V  rpm=589   (¡prendió! recuperación instantánea)
```
Arranque limpio de ~2.5 s, UN solo intento continuo (no se repitió el
patrón de "gira y se detiene" del 26 de noviembre — `intentos_sin_giro: 0`
en el análisis automático). Pero la caída hasta 4.5–6 V es más profunda de
lo ideal (lo sano suele quedarse arriba de ~9 V), consistente con que el
problema de resistencia del 26 de noviembre probablemente sigue sin
resolverse del todo, aunque hoy no impidió el arranque. Nota de calidad de
dato: 2 lecturas de RPM salieron en blanco justo en el punto más bajo por
el ruido eléctrico del propio arranque — el "4.5 V" es real pero tomarlo
con cierta cautela.

### Producto recomendado para limpiar conectores
Limpiador de contactos eléctricos (no afloja-todo ni WD-40 normal, esos
dejan película aceitosa). Opciones en México: CRC Limpiador de Contactos
Eléctricos, o WD-40 Specialist Contacto Eléctrico (lata azul, producto
distinto al WD-40 normal).

---

## Pendientes activos (actualizar según avancen)

- [ ] Reparar la fuga de aceite (tapas de punterías) — causa raíz de la
      falla de arranque.
- [ ] Limpiar y apretar terminales de batería, tierra y motor de arranque.
- [ ] Revisar Switch A, Switch B y el relevador del ventilador del
      radiador por el tema de que no entra solo por temperatura.
- [ ] Confirmar si hay aceite en los conectores de los switches del
      ventilador (hipótesis sin confirmar).
- [x] Averiguar significado real de P1740 — investigado 29-nov-2026 (ver
      entrada abajo), resultado razonablemente confiable pero sin cruzar
      aún con manual de servicio oficial.

### Investigación del significado de P1740 — 29 de noviembre de 2026
Se buscó el significado del código de fabricante Honda/Acura P1740
(hasta ahora solo estaba registrado como "guardado", sin significado
confirmado). Fuentes consultadas por WebSearch: OBDAdvisor, el listado
"Honda/Acura P1600 to P1895" de EricTheCarGuy, un resumen técnico de
IATN, y — lo más relevante — varios reportes de dueños de **2G TL
1999-2003** (la misma plataforma/años que este auto) en foros de
AcuraZine reportando el mismo código.

**Coinciden en:** P1740 = *"A/T 4th Clutch Pressure Switch Circuit
Malfunction"* — falla en el circuito del interruptor de presión del
embrague de 4ta marcha, dentro de la transmisión automática. La PCM lo
marca cuando detecta un voltaje inesperado en ese circuito (p. ej. el
switch reporta "presurizado"/"no presurizado" de forma inconsistente
con la marcha en la que está la transmisión), o un corto a tierra / a
voltaje del sistema en el cableado. Un hilo técnico (IATN) menciona el
procedimiento de diagnóstico Honda: revisar corto a tierra entre el
pin **B19** del conector de la PCM y el switch de presión del embrague
de 4ta — **este número de pin no está verificado contra el manual de
este TL específico, tomarlo como referencia, no como dato duro**.

Varios dueños del mismo 2G TL resolvieron el código **limpiando el
switch** (brake cleaner / limpiador de contactos) en vez de
reemplazarlo, con el código sin volver por 16,000–20,000 millas.

**Caveat importante:** son foros de dueños y bases de datos
aftermarket (OBDAdvisor, go-parts, etc.), **no el manual de taller
oficial de Acura** — la coincidencia entre múltiples fuentes
independientes (incluyendo dueños del mismo auto exacto) le da
bastante confianza, pero no es 100% verificado. Una fuente (go-parts)
asigna el switch de 4ta a P1719 en vez de P1740 — probable error de esa
fuente puntual, ya que el resto coincide en P1740.

**Diagnóstico diferencial (de más simple/barato a más caro), si se
decide perseguir este código:**
1. Switch de presión del embrague de 4ta sucio/contaminado → limpiar
   primero (es lo que funcionó para varios dueños del mismo auto).
2. Conector/cableado del switch con corrosión o corto a tierra (pin
   B19 de la PCM, sin verificar en este auto) → revisar continuidad y
   estado del conector.
3. ATF sucio o nivel bajo → revisar nivel/color/olor del líquido.
4. Switch de presión dañado internamente → reemplazar (es barato y
   fácil de acceder según varios dueños).
5. Desgaste real del embrague de 4ta dentro de la transmisión → la
   causa más cara y menos probable si no hay síntomas de manejo
   (patinado, golpe al cambiar a 4ta, etc.).

**No hay relación conocida con la fuga de aceite del motor** — son
sistemas distintos (transmisión automática/ATF vs. tapas de punterías
y sellos de bujías del motor). No asumir que es la misma causa raíz sin
evidencia.

Pendiente: confirmar con manual de servicio oficial si se consigue;
revisar nivel/condición del ATF; si se interviene, empezar por limpiar
el switch antes de reemplazarlo.

## Plantilla para la próxima entrada

```
### <título corto> — <fecha>
<qué se probó, qué se encontró, qué se concluyó, qué queda pendiente>
```
