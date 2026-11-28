"""Descripciones en español de códigos genéricos (SAE J2012) relevantes para el TL 2003.

Los códigos P1xxx son de Honda y NO se interpretan: dar una descripción genérica
podría llevar a un diagnóstico equivocado.
"""

from __future__ import annotations

DTC_ES: dict[str, str] = {
    # Aire / medición
    "P0105": "Circuito del sensor MAP (presión de admisión)",
    "P0106": "Sensor MAP fuera de rango o desempeño",
    "P0107": "Sensor MAP: señal baja",
    "P0108": "Sensor MAP: señal alta",
    "P0110": "Circuito del sensor de temperatura del aire de admisión (IAT)",
    "P0112": "Sensor IAT: señal baja",
    "P0113": "Sensor IAT: señal alta",
    # Refrigerante
    "P0115": "Circuito del sensor de temperatura del refrigerante (ECT)",
    "P0116": "Sensor ECT fuera de rango o desempeño",
    "P0117": "Sensor ECT: señal baja",
    "P0118": "Sensor ECT: señal alta",
    "P0125": "El motor tarda en llegar a la temperatura para lazo cerrado",
    "P0128": "Termostato: refrigerante por debajo de la temperatura de regulación",
    # Acelerador
    "P0120": "Circuito del sensor de posición del acelerador (TPS)",
    "P0121": "Sensor TPS fuera de rango o desempeño",
    "P0122": "Sensor TPS: señal baja",
    "P0123": "Sensor TPS: señal alta",
    # Sensores de oxígeno / mezcla
    "P0130": "Sensor O2/AF banco 1 sensor 1: circuito",
    "P0133": "Sensor O2/AF banco 1 sensor 1: respuesta lenta",
    "P0135": "Calentador del sensor O2 banco 1 sensor 1",
    "P0136": "Sensor O2 banco 1 sensor 2: circuito",
    "P0137": "Sensor O2 banco 1 sensor 2: voltaje bajo",
    "P0138": "Sensor O2 banco 1 sensor 2: voltaje alto",
    "P0141": "Calentador del sensor O2 banco 1 sensor 2",
    "P0150": "Sensor O2/AF banco 2 sensor 1: circuito",
    "P0153": "Sensor O2/AF banco 2 sensor 1: respuesta lenta",
    "P0155": "Calentador del sensor O2 banco 2 sensor 1",
    "P0156": "Sensor O2 banco 2 sensor 2: circuito",
    "P0161": "Calentador del sensor O2 banco 2 sensor 2",
    "P0171": "Mezcla pobre, banco 1",
    "P0172": "Mezcla rica, banco 1",
    "P0174": "Mezcla pobre, banco 2",
    "P0175": "Mezcla rica, banco 2",
    # Encendido
    "P0300": "Fallas de encendido aleatorias o en varios cilindros",
    "P0301": "Falla de encendido, cilindro 1",
    "P0302": "Falla de encendido, cilindro 2",
    "P0303": "Falla de encendido, cilindro 3",
    "P0304": "Falla de encendido, cilindro 4",
    "P0305": "Falla de encendido, cilindro 5",
    "P0306": "Falla de encendido, cilindro 6",
    "P0325": "Circuito del sensor de detonación",
    "P0335": "Circuito del sensor de posición del cigüeñal (CKP)",
    "P0340": "Circuito del sensor de posición del árbol de levas (CMP)",
    # Emisiones
    "P0401": "Flujo de EGR insuficiente",
    "P0420": "Eficiencia del catalizador por debajo del umbral, banco 1",
    "P0430": "Eficiencia del catalizador por debajo del umbral, banco 2",
    "P0440": "Sistema EVAP (vapores de gasolina): falla",
    "P0441": "Sistema EVAP: flujo de purga incorrecto",
    "P0442": "Sistema EVAP: fuga pequeña",
    "P0446": "Sistema EVAP: control de ventilación",
    "P0451": "Sensor de presión del tanque EVAP",
    "P0455": "Sistema EVAP: fuga grande (revisa el tapón de gasolina)",
    "P0456": "Sistema EVAP: fuga muy pequeña",
    # Ralentí / velocidad / eléctrico
    "P0500": "Sensor de velocidad del vehículo (VSS)",
    "P0505": "Sistema de control del ralentí (IAC)",
    "P0506": "Ralentí más bajo de lo esperado",
    "P0507": "Ralentí más alto de lo esperado",
    "P0560": "Voltaje del sistema",
    "P0562": "Voltaje del sistema bajo",
    "P0563": "Voltaje del sistema alto",
    # Transmisión (lo que avisaría el indicador D5 parpadeando)
    "P0700": "La computadora de la transmisión reporta una falla",
    "P0705": "Interruptor de posición de la palanca de cambios",
    "P0710": "Sensor de temperatura del aceite de la transmisión (ATF)",
    "P0711": "Sensor de temperatura del ATF: fuera de rango",
    "P0715": "Sensor de velocidad de entrada / turbina de la transmisión",
    "P0720": "Sensor de velocidad de salida de la transmisión",
    "P0725": "Señal de velocidad del motor hacia la transmisión",
    "P0730": "Relación de marcha incorrecta (posible patinaje)",
    "P0731": "Relación incorrecta en 1ª",
    "P0732": "Relación incorrecta en 2ª",
    "P0733": "Relación incorrecta en 3ª",
    "P0734": "Relación incorrecta en 4ª",
    "P0735": "Relación incorrecta en 5ª",
    "P0740": "Embrague del convertidor de par (lock-up)",
    "P0750": "Solenoide de cambios A",
    "P0755": "Solenoide de cambios B",
    "P0760": "Solenoide de cambios C",
    "P0765": "Solenoide de cambios D",
    "P0770": "Solenoide de cambios E",
    "P0780": "Falla en el cambio de marcha",
}


def describir(codigo: str, descripcion_lib: str = "") -> str:
    codigo = (codigo or "").upper().strip()
    if codigo in DTC_ES:
        return DTC_ES[codigo]
    if len(codigo) == 5 and codigo[1] in "13":
        return "Código de fabricante (Honda): búscalo en el manual de servicio; no supongas su significado."
    if descripcion_lib:
        return f"{descripcion_lib} (descripción en inglés de python-OBD)"
    return "Código sin descripción en la tabla local."


def es_transmision(codigo: str) -> bool:
    c = (codigo or "").upper()
    return c.startswith("P07") or c.startswith("P08") or c.startswith("P09")
