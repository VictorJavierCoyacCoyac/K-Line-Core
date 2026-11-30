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
- [ ] Confirmar si se repite el patrón "arranque en caliente cae más
      voltaje que en frío" (visto el 30-nov-2026, ver entrada abajo) en
      más arranques — si se repite, refuerza priorizar limpieza/apriete
      de terminales antes que otras causas.
- [ ] (Código, no auto) Corregir en K-Line Core la regla de
      `ventilador_forzado_ac` para que busque `ac_on` en una ventana de
      ±30 s alrededor de `ventilador_on`, no solo antes — hoy dio un
      falso "ok" por el orden invertido de los botones (ver entrada del
      30-nov-2026).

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

### Recorrido completo del día (3 trayectos) — 30 de noviembre de 2026
Víctor grabó 3 trayectos reales en un solo día: Casa→Universidad (ida),
y la vuelta partida en Universidad→Tienda y Tienda→Casa (parada corta
en una tienda). Identificados en `k-line-core trayectos` como:
- **#4** Casa a Universidad — 11:33:50, 18.6 min, 5.83 km, ECT máx 103 °C.
- **#7** Universidad a casa — 14:07:00, 17.9 min, 5.73 km, ECT máx 98 °C.
  (El nombre que puso la app dice "Universidad a casa" pero por las
  notas (`nota: "parada en tienda"` al final) es en realidad el tramo
  **Universidad→Tienda**; el nombre quedó mal puesto, no es un trayecto
  nuevo ni una confusión del análisis.)
- **#9** Tienda a casa — 14:29:34, solo 4.4 min, 0.69 km, ECT máx 96 °C.
  Confirmado con notas propias de Víctor ("De tienda a casa" / "Llegué
  a casa").

Se corrió `k-line-core analizar` y `k-line-core exportar` (CSV+JSON) en
los 3. Exportes en `~/k-line-core-exportes/trayecto_0004_*`,
`trayecto_0007_*`, `trayecto_0009_*`.

**Voltaje en cada arranque real del día** (además de los 3 trayectos,
hubo un **cuarto arranque** escondido dentro del trayecto #4: Víctor
paró a cargar gasolina a la mitad del camino y volvió a arrancar — se
ve clarísimo en el CSV, voltaje de reposo cae de ~12.7 V a 11.3 V y el
motor marca `rpm=0` justo antes de la caída de arranque):

| Arranque | Hora aprox. | Tipo | V reposo | V mínimo en la caída | Tiempo caída→prendido |
|---|---|---|---|---|---|
| #4 inicio (Casa) | 11:33 | Frío (ECT 26 °C) | 11.8 V | **6.2 V** | ~2.3 s |
| #4 a medio trayecto (gasolinera) | ~11:47 | Caliente (motor corrió ~13 min seguidos) | 11.3 V | **5.5 V** | ~1.65 s |
| #7 inicio (saliendo de Universidad) | 14:07 | Tibio (ECT arrancó en 56 °C, llevaba horas parado en el sol, 32 °C ambiente) | 11.1 V | **5.9 V** | ~1.2 s (el más rápido) |
| #9 inicio (saliendo de la tienda) | 14:29 | Caliente (ECT 88 °C, parada muy corta) | 11.2 V | **4.7 V** | ~2.3 s |

Los 4 arranques fueron limpios y de un solo intento
(`intentos_sin_giro: 0` en los 4) — **no se repitió el patrón de
"gira y se detiene" de la falla del 26 de noviembre**. Pero hay un
patrón nuevo y contraintuitivo: **el arranque en frío de la mañana fue
el que menos voltaje perdió (6.2 V); los tres arranques en tibio/
caliente del resto del día cayeron todos más hondo (5.9, 5.5 y 4.7 V),
y el más caliente de todos (Tienda→Casa, 88 °C) fue el que más cayó**.
Normalmente esperaríamos lo contrario (motor frío = aceite más denso
y batería menos eficiente = caída más profunda). Esto **no contradice
la hipótesis ya documentada de una conexión con resistencia alta por
contaminación de aceite** — al contrario, la refuerza un poco: una
batería tibia debería ayudar a que la caída sea MENOR, así que si pese
a eso cae más hondo en caliente, lo más probable es que el extra de
resistencia esté en una conexión/terminal que empeora con el calor del
motor (el aceite contaminante puede volverse más fluido y extenderse
más en el conector, o un contacto ya oxidado se comporta peor caliente
que frío). **Esto es una hipótesis derivada de los datos de hoy, no una
conclusión de taller — no se midió resistencia real en el arnés.**
Dato de calidad: igual que el 29-nov, 1-2 lecturas de RPM salen en
blanco justo en el punto más bajo de voltaje por el ruido eléctrico del
propio arranque (pasó en el arranque de #4 y en el de #7).

**Ventilador:** mismo patrón ya documentado el 29-nov, reconfirmado hoy
sin cambios — el camino por A/C sigue funcionando perfecto (0.63–1.2 s
de respuesta en los 2 eventos limpios de hoy, trayectos #7 a 56-57 °C y
#9 a 96 °C), y el camino térmico sigue sin activarse solo, ahora
confirmado hasta 96 °C otra vez (en #4 se llegó a 103 °C, el máximo
registrado hasta ahora, pero no sirve como prueba limpia porque el
A/C ya se había encendido desde el minuto 1 del trayecto y se quedó
encendido toda la ida, así que no se puede saber si el switch térmico
hubiera entrado solo). No cambia el diagnóstico ni las sospechas ya
anotadas (Switch A, Switch B, relevador del ventilador del radiador).

**Aclaración de Víctor (post-análisis):** los dos picos de temperatura
del día (103 °C en #4, 98 °C en #7) no fueron casualidad — en ambos
casos Víctor apagó el A/C unos momentos a propósito, para ver si el
motor se calentaba sin él. Y en los dos casos sí se calentó. Esto en
realidad es una prueba MÁS limpia de lo que se pensó al escribir el
párrafo de arriba: con el A/C apagado, el único camino que sí prende el
ventilador (el del A/C) queda desactivado a propósito, y aun así el
ventilador no entró solo por temperatura ni a 103 °C ni a 98 °C — otra
confirmación más de que el switch térmico (camino independiente del
A/C) no está funcionando, ahora con el motor deliberadamente dejado sin
ventilación forzada.

**Quirk nuevo encontrado en K-Line Core:** en el trayecto #4, Víctor
marcó el evento `ventilador_on` (t=61.08s) **antes** de marcar `ac_on`
(t=67.95s, ~7s después) — al revés del orden normal. La regla de
`analisis/reglas.py` que corrige el falso "ok" del ventilador solo
busca `ac_on` en los 30 s **anteriores** a `ventilador_on`; como aquí
el orden de los botones quedó invertido (muy probablemente porque
Víctor vio girar el ventilador y tocó ese botón primero, y tardó unos
segundos en tocar también "A/C"), la regla no lo detectó y el análisis
de #4 reportó "El ventilador entró a 27 °C — dentro de lo esperado",
lo cual es **físicamente imposible** como activación térmica (el
switch térmico no actúa ni a 96-103 °C, mucho menos iba a actuar a
27 °C recién arrancado el motor). Es decir: el ventilador de #4 también
fue forzado por A/C, el "ok" fue un falso positivo de la herramienta
por el orden de los botones, no una mejora real del ventilador.
Pendiente (en el código, no en el auto): que la regla busque `ac_on`
en una ventana de ±30 s alrededor de `ventilador_on`, no solo antes.

**Códigos (DTC):** los 3 trayectos de hoy relanzaron exactamente los
mismos 3 códigos ya conocidos — **P0118, P0135, P1740** — y el aviso de
MIL encendido, sin ningún código nuevo. (Nota técnica: la regla de
alertas de K-Line Core mezcla "guardados" y "pendientes" en un mismo
aviso `dtc_<código>` sin distinguir cuál es cuál en el mensaje — no se
pudo confirmar por este medio si alguno pasó de pendiente a guardado o
viceversa, solo que no apareció ningún código *nuevo*. No hubo fotos
DTC nuevas guardadas hoy en la tabla `dtc_foto`, las últimas son del
29-nov.)

**Patinajes de transmisión — revisar con cautela:** el analizador
marcó 4 avisos de "posible patinaje" en #4 y 5 en #7 (0 en #9, muy
corto). Se revisó el RPM/velocidad/acelerador crudo alrededor de cada
aviso: la mayoría coincide con aceleraciones normales (RPM y velocidad
subiendo juntos) o con crucero ligero cuesta arriba/con viento (RPM
subiendo muy poco, ~60 rpm en 10 s, con el acelerador parejo) — **no se
ve la firma clásica de un patinaje real** (RPM disparándose mientras la
velocidad se queda plana o cae en la misma marcha). Probablemente la
regla de patinaje es sensible a transiciones normales de maneja. No es
una alarma nueva, pero sí vale la pena seguir vigilando el ATF como ya
estaba pendiente, sin generar pánico por el número de avisos.

Pendiente nuevo: seguir vigilando si el patrón "caliente cae más
voltaje que frío" se repite en futuros arranques — si se confirma de
forma consistente, es un argumento más fuerte para priorizar la
limpieza/apriete de terminales antes de perseguir otras causas.

### Piezas exactas de P0118/P0135/P1740 y foco D5 — 30 de noviembre de 2026

Investigación adicional (WebSearch, AcuraZine/techinfo.honda.com bloquean
fetch directo, se trabajó con fragmentos indexados — confianza indicada
en cada punto, ninguno viene de un manual de taller con suscripción
tipo ALLDATA/Helm):

- **P0118 — sensor ECT, circuito en alto.** Pieza: sensor de temperatura
  del refrigerante del motor. **Ojo:** este auto tiene DOS sensores casi
  idénticos cerca del motor — uno alimenta al PCM (el relevante para este
  código) y otro solo alimenta el indicador del tablero; varios dueños en
  AcuraZine reportan haber cambiado el equivocado. Confirmar con el
  mecánico/escáner cuál es antes de comprar. Ubicación típica reportada:
  cerca del alojamiento del termostato/cuerpo de aceleración (confianza
  media-baja, no verificado contra manual de fábrica del J32A1).
- **P0135 — calentador del sensor de oxígeno, banco 1 sensor 1.** Es el
  sensor de oxígeno primario/upstream (antes del catalizador). En el
  J32A1 (V6 transversal), **Banco 1 = banco trasero, lado del cortafuegos
  (firewall)**, cilindros 1-2-3 (confianza media-alta). Referencia de
  pieza encontrada específica para Acura CL/TL 2001-2003: Denso 234-4727
  / NTK 24585, listada como "upstream, Bank 1 Sensor 1".
- **P1740 — confirmado con más fuerza.** Un procedimiento de diagnóstico
  Honda citado textualmente dice: *"DTC P1740: PROBLEM IN 4TH CLUTCH
  TRANSMISSION FLUID PRESSURE SWITCH CIRCUIT"* — confirma la hipótesis
  del 29-nov. Pieza: **4th Clutch Pressure Switch**, interruptor de un
  solo cable, normalmente abierto, que hace tierra por su propia carcasa
  contra la caja de la transmisión; tiene una cúpula metálica calibrada
  que se cierra solo con presión hidráulica real en el circuito del
  embrague de 4ta (así la TCM confirma que el embrague sí se aplicó).
  Ubicación: exterior de la caja de la transmisión, lado opuesto al
  drenaje del torque converter, generalmente accesible sin bajar la
  válvula body completa (confianza media — descripción más detallada
  es de la transmisión de la 3G TL 2004-2006, familia similar no
  idéntica). P1739 (3ra) y P1740 (4ta) comparten diseño y suelen
  cambiarse como par.

**Foco verde "D5" del tablero — SÍ es una falla que no esté encendido.**
Confirmado con múltiples hilos específicos del 2G TL/CL (1999-2003) que
tratan la ausencia de esa luz como avería (foco fundido o switch de
posición/rango desajustado), nunca como comportamiento normal. El
auto NO tiene una posición de palanca "D4" — es un botón en la palanca
que, al presionarlo estando en D, bloquea la transmisión en máximo 4
velocidades (para bajadas/tráfico) y enciende un indicador "D4"
*distinto* del D5. En manejo normal (D4 sin presionar) el indicador
**"D5" debería estar encendido en verde**; que Víctor no lo haya visto
hoy manejando en D5 normal es una señal a revisar, no algo esperado.
Señal de alarma según manual Acura (MDX, mismo lenguaje aplica a TL):
si el indicador "D" **parpadea** junto con el check engine, es una
falla real del control de la transmisión — evitar aceleración brusca y
revisar pronto.

**Importante — límite real de K-Line Core, no un bug a corregir:** el
testigo "Trans. (D5)" de la interfaz (`Testigos.tsx`) es un indicador
calculado a partir de la OBD (códigos P07xx o patinaje detectado), **no
lee el foco físico del tablero ni el switch de posición/rango
directamente** — el puerto OBD no expone "¿está encendido este foco
del tablero?", eso es un circuito aparte del cluster de instrumentos
que el PCM/TCM no reporta. Por eso hoy no se marcó nada raro en ese
testigo (no hay P07xx nuevo) aunque el foco D5 no se haya visto — un
foco fundido es invisible para cualquier escáner OBD-II, no solo para
K-Line Core. Prueba sugerida para diferenciar causa: presionar el botón
D4 y ver si SÍ enciende su propio indicador — si D4 sí enciende y D5
nunca lo hace en modo normal, apunta a foco fundido o switch de
rango/posición, no a algo que OBD vaya a poder confirmar directamente.

Pendiente nuevo: preguntar/revisar si el foco "D4" enciende bien al
presionar ese botón (ayuda a distinguir foco vs switch de rango).

## Plantilla para la próxima entrada

```
### <título corto> — <fecha>
<qué se probó, qué se encontró, qué se concluyó, qué queda pendiente>
```
