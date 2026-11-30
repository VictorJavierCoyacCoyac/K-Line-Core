"""Análisis al terminar un trayecto: resumen numérico y hallazgos con explicación en español."""

from __future__ import annotations

from statistics import mean

from k_line_core.analisis import consumo
from k_line_core.analisis.transmision import contar_patinajes


def _h(codigo: str, nivel: str, titulo: str, detalle: str) -> dict:
    return {"codigo": codigo, "nivel": nivel, "titulo": titulo, "detalle": detalle}


def _pendiente(puntos: list[tuple[float, float]]) -> float | None:
    """°C por minuto (regresión lineal)."""
    if len(puntos) < 4:
        return None
    n = len(puntos)
    mt = sum(p[0] for p in puntos) / n
    me = sum(p[1] for p in puntos) / n
    den = sum((p[0] - mt) ** 2 for p in puntos)
    if den == 0:
        return None
    return sum((p[0] - mt) * (p[1] - me) for p in puntos) / den * 60


def _serie(tabla: dict, clave: str) -> list:
    return tabla.get(clave) or [None] * len(tabla.get("t", []))


def _rellenada(tabla: dict, clave: str) -> list:
    """Serie con huecos rellenados con el último valor (los datos lentos no se leen en cada ciclo)."""
    out, ultimo = [], None
    for v in _serie(tabla, clave):
        ultimo = v if v is not None else ultimo
        out.append(ultimo)
    return out


def _tramos(t, cond) -> list[tuple[int, int]]:
    """Índices [ini, fin] de tramos consecutivos donde cond(i) es verdadero."""
    out, ini = [], None
    for i in range(len(t)):
        if cond(i):
            ini = i if ini is None else ini
        elif ini is not None:
            out.append((ini, i - 1))
            ini = None
    if ini is not None:
        out.append((ini, len(t) - 1))
    return out


def analizar(tabla: dict, eventos: list[dict], ajustes: dict | None = None) -> tuple[dict, list[dict]]:
    aj = ajustes or {}
    aviso = float(aj.get("aviso_c", 100))
    critico = float(aj.get("critico_c", 106))
    t = tabla.get("t", [])
    resumen: dict = {"muestras": len(t)}
    hallazgos: list[dict] = []
    if len(t) < 2:
        return resumen, hallazgos

    ect, vel, rpm = _serie(tabla, "ect"), _serie(tabla, "vel"), _serie(tabla, "rpm")
    pr = pm = None
    carga, volt = _rellenada(tabla, "carga"), _serie(tabla, "volt")
    dur = t[-1] - t[0]
    resumen["duracion_s"] = round(dur, 1)
    resumen["frecuencia_hz"] = round(len(t) / dur, 2) if dur > 0 else None

    # ------------------------------------------------ distancia y consumo
    vh = aj.get("vehiculo", {})
    est = consumo.estimar(tabla, float(vh.get("cilindrada_l", 3.2)), float(aj.get("eficiencia_volumetrica", 0.85)),
                          float(aj.get("factor_consumo", 1.0)))
    resumen["distancia_km"] = est["distancia_km"]
    resumen["litros_est"] = est["litros"]
    resumen.update({f"{k}_est": v for k, v in consumo.rendimiento(est["distancia_km"], est["litros"]).items()})

    # ------------------------------------------------ temperatura
    pares = [(ti, e) for ti, e in zip(t, ect) if e is not None]
    if pares:
        valores = [e for _, e in pares]
        resumen["ect_max"] = max(valores)
        resumen["ect_min"] = min(valores)
        calientes = [e for e in valores if e >= 80]
        resumen["ect_prom_caliente"] = round(mean(calientes), 1) if calientes else None
        seg_aviso = sum(t2 - t1 for (t1, e1), (t2, _) in zip(pares, pares[1:]) if e1 >= aviso)
        resumen["min_sobre_aviso"] = round(seg_aviso / 60, 1)

        if resumen["ect_max"] >= critico:
            hallazgos.append(_h("ect_critico", "critico", f"Llegó a {resumen['ect_max']:.0f} °C",
                                f"Estuvo {resumen['min_sobre_aviso']} min arriba de {aviso:.0f} °C. Con cabezas de "
                                "aluminio, seguir manejando así puede deformarlas o dañar la junta."))
        elif resumen["ect_max"] >= aviso:
            hallazgos.append(_h("ect_alto", "aviso", f"Temperatura máxima {resumen['ect_max']:.0f} °C",
                                f"{resumen['min_sobre_aviso']} min arriba de {aviso:.0f} °C."))

        # calentamiento (termostato)
        if pares[0][1] < 50:
            t80 = next((ti - pares[0][0] for ti, e in pares if e >= 80), None)
            resumen["min_a_80"] = round(t80 / 60, 1) if t80 is not None else None
            if t80 is None and dur > 20 * 60:
                hallazgos.append(_h("termostato_abierto", "aviso", "No llegó a 80 °C en más de 20 minutos",
                                    "Termostato pegado abierto: gasta más gasolina y puede dar P0128."))
            elif t80 is not None and t80 < 3 * 60:
                hallazgos.append(_h("calienta_rapido", "aviso", f"Llegó a 80 °C en {t80 / 60:.1f} min",
                                    "Demasiado rápido: poco refrigerante, aire en el sistema o mala circulación. "
                                    "Revisa el nivel del radiador en frío."))

        # sensor en vapor (caídas bruscas estando caliente)
        caidas = 0
        for (t1, e1), (t2, e2) in zip(pares, pares[1:]):
            if e1 >= 95 and e1 - e2 >= 10 and t2 - t1 <= 6:
                caidas += 1
        resumen["caidas_bruscas"] = caidas
        if caidas:
            hallazgos.append(_h("sensor_vapor", "critico", f"La temperatura 'cayó' de golpe {caidas} {'vez' if caidas == 1 else 'veces'}",
                                "Con el motor caliente, una caída brusca indica que el sensor quedó rodeado de vapor "
                                "o aire: falta refrigerante y el motor está más caliente de lo que marca. Es la "
                                "aguja que 'se apagó'."))

        # saltos erráticos (burbujas)
        saltos = sum(1 for (t1, e1), (t2, e2) in zip(pares, pares[1:])
                     if e1 >= 80 and abs(e2 - e1) >= 4 and t2 - t1 <= 5) - caidas
        resumen["saltos_ect"] = max(0, saltos)
        if saltos >= 3:
            hallazgos.append(_h("ect_erratica", "aviso", f"{saltos} saltos bruscos de temperatura",
                                "Burbujas de aire o gas pasando por el sensor. Purga el sistema; si vuelven, haz la "
                                "prueba química de CO2 (junta de cabeza)."))

        # ralentí vs movimiento (motor caliente)
        def pend(cond):
            vals = []
            for a, b in _tramos(t, lambda i: ect[i] is not None and ect[i] >= 85 and cond(vel[i])):
                if t[b] - t[a] >= 45:
                    p = _pendiente([(t[i], ect[i]) for i in range(a, b + 1) if ect[i] is not None])
                    if p is not None:
                        vals.append(p)
            vals.sort()
            return vals[len(vals) // 2] if vals else None

        pr = pend(lambda s: s is not None and s < 2)
        pm = pend(lambda s: s is not None and s > 40)
        resumen["pend_ralenti"] = round(pr, 2) if pr is not None else None
        resumen["pend_movimiento"] = round(pm, 2) if pm is not None else None

        # heat soak: carga alta (subida) y luego detenido
        soaks = 0
        for a, b in _tramos(t, lambda i: vel[i] is not None and vel[i] < 2):
            if t[b] - t[a] < 30 or ect[a] is None:
                continue
            previos = [i for i in range(max(0, a - 120), a) if t[a] - t[i] <= 120]
            alta = [i for i in previos if carga[i] is not None and carga[i] >= 60]
            if alta and len(alta) * (dur / len(t)) >= 30:
                fin = [ect[i] for i in range(a, b + 1) if ect[i] is not None]
                if fin and max(fin) - ect[a] >= 3:
                    soaks += 1
        resumen["calentamientos_detenido"] = soaks
        if soaks:
            hallazgos.append(_h("heat_soak", "aviso", "Subió la temperatura al detenerte tras una subida"
                                + (f" ({soaks} veces)" if soaks > 1 else ""), "Es el patrón del semáforo después de la subida: sin aire que pase por el "
                                "radiador, todo depende del ventilador."))

    # ------------------------------------------------ ventilador y A/C (eventos manuales)
    fan_on = [e for e in eventos if e.get("tipo") == "ventilador_on" and e.get("t") is not None]
    ac_on = [e for e in eventos if e.get("tipo") == "ac_on" and e.get("t") is not None]

    def ect_en(tt: float) -> float | None:
        cand = [(abs(ti - tt), e) for ti, e in pares if abs(ti - tt) <= 10] if pares else []
        return min(cand)[1] if cand else None

    if fan_on:
        temps = [x for x in (ect_en(e["t"]) for e in fan_on) if x is not None]
        if temps:
            resumen["ect_ventilador"] = temps[0]
            primer_fan_t = fan_on[0]["t"]
            # Si el A/C se encendió poco antes (o poco después) de marcar el ventilador, lo
            # más probable es que el ventilador NO haya entrado solo por temperatura, sino
            # que lo forzó el relevador del A/C (confirmado en vivo con el TL 2003: a 97 °C
            # sin A/C los abanicos seguían apagados, y entraron en cuanto se encendió el
            # A/C). El "después" con margen corto cubre el caso real visto el 30-nov-2026:
            # Víctor marcó primero "ventilador" al verlo girar y, unos segundos más tarde,
            # marcó "A/C" — mismo evento físico, solo invertido el orden de los botones.
            ac_cerca = [e for e in ac_on if -15 <= primer_fan_t - e["t"] <= 30]
            if ac_cerca:
                hallazgos.append(_h(
                    "ventilador_forzado_ac", "aviso",
                    f"El ventilador solo entró al encender el A/C (a {temps[0]:.0f} °C)",
                    "No entró por sí solo por temperatura: el circuito del ventilador funciona (por eso "
                    "gira con el A/C), pero falla su activación automática. Revisa el interruptor de "
                    "temperatura del ventilador (Fan Switch), su conector o el relé."))
            elif temps[0] >= 103:
                hallazgos.append(_h("ventilador_tarde", "aviso", f"El ventilador entró hasta {temps[0]:.0f} °C",
                                    "Entra demasiado tarde: interruptor del ventilador (Fan Switch) fuera de "
                                    "calibración."))
            else:
                hallazgos.append(_h("ventilador_ok", "info", f"El ventilador entró a {temps[0]:.0f} °C",
                                    "Dentro de lo esperado."))
    elif pares and resumen.get("min_sobre_aviso", 0) > 0.5 and pr is not None and pr > 0.5:
        hallazgos.append(_h("ventilador_sin_marcar", "aviso",
                            f"Pasó de {aviso:.0f} °C detenido sin que marcaras el ventilador",
                            "Si el ventilador del radiador no giró, la falla está en su activación por temperatura "
                            "(Fan Switch, conector o relé). Usa el botón 'Ventilador' la próxima vez."))
    for e in ac_on:
        antes = [(ti, x) for ti, x in pares if e["t"] - 90 <= ti < e["t"]]
        despues = [(ti, x) for ti, x in pares if e["t"] + 20 <= ti <= e["t"] + 180]
        pa, pd = _pendiente(antes), _pendiente(despues)
        ect_ev = ect_en(e["t"])
        caliente = (pa is not None and pa > 1) or (ect_ev is not None and ect_ev >= aviso - 4)
        if caliente and ect_ev is not None and pd is not None and pd < -1 and not fan_on:
            hallazgos.append(_h("ac_rescata", "aviso", "Con el A/C encendido la temperatura bajó",
                                f"Estaba en {ect_ev:.0f} °C y al encender el A/C empezó a bajar {abs(pd):.1f} °C por minuto. Los ventiladores "
                                "funcionan por el circuito del A/C: lo que falla es su activación por temperatura "
                                "(Fan Switch A, su conector o el relé)."))
            break

    # ------------------------------------------------ mezcla
    for b in ("1", "2"):
        s, lt = _serie(tabla, f"stft{b}"), _serie(tabla, f"ltft{b}")
        tot = [x + y for x, y, e in zip(s, lt, ect) if x is not None and y is not None and e is not None and e >= 80]
        if not tot:
            lt_val = [y for y in lt if y is not None]
            s_val = [x for x in s if x is not None]
            if lt_val and s_val:
                tot = [mean(s_val) + mean(lt_val)]
        if tot:
            resumen[f"trim_b{b}"] = round(mean(tot), 1)
    if "trim_b1" in resumen and "trim_b2" in resumen:
        for b in ("1", "2"):
            val = resumen[f"trim_b{b}"]
            if abs(val) > 10:
                hallazgos.append(_h(f"mezcla_b{b}", "aviso", f"Banco {b} corrige la mezcla {val:+.1f} %",
                                    "Fuera de lo normal (±10 %): fuga de vacío, inyector, sensor de oxígeno, o "
                                    "refrigerante afectando la combustión de ese banco."))
        dif = resumen["trim_b1"] - resumen["trim_b2"]
        if abs(dif) > 5:
            hallazgos.append(_h("bancos_distintos", "aviso", f"Diferencia de {dif:+.1f} % entre bancos",
                                "Un banco trabaja distinto al otro: compara bujías y revisa fugas de ese lado."))

    # ------------------------------------------------ voltaje y arranque
    marcha = [v for v, r in zip(volt, rpm) if v is not None and r and r > 600]
    if marcha:
        resumen["volt_marcha"] = round(mean(marcha), 2)
        if resumen["volt_marcha"] < 13.2:
            hallazgos.append(_h("carga_baja", "aviso", f"Voltaje en marcha {resumen['volt_marcha']} V",
                                "Bajo para un alternador sano (13.8–14.5 V): revisa alternador, banda y terminales."))
    reposo = [v for v, r in zip(volt, rpm) if v is not None and (r is None or r == 0)]
    if reposo:
        resumen["volt_reposo"] = round(max(reposo), 2)
    arranques = analizar_arranque(t, rpm, volt)
    resumen.update(arranques["resumen"])
    hallazgos.extend(arranques["hallazgos"])

    # ------------------------------------------------ transmisión
    n_pat = contar_patinajes(tabla)
    resumen["patinajes"] = n_pat
    if n_pat:
        hallazgos.append(_h("patinaje", "aviso", (f"{n_pat} posibles patinajes de la transmisión" if n_pat > 1 else "Un posible patinaje de la transmisión"),
                            "Las RPM subieron sin subir la velocidad en una misma marcha. Revisa el ATF (color y olor) "
                            "y maneja suave; es el punto débil de este modelo."))

    orden = {"critico": 0, "aviso": 1, "info": 2}
    hallazgos.sort(key=lambda h: orden.get(h["nivel"], 3))
    return resumen, hallazgos


def analizar_arranque(t: list, rpm: list, volt: list) -> dict:
    """Detecta intentos de arranque fallidos y los clasifica por la caída de voltaje."""
    res: dict = {}
    hall: list[dict] = []
    reposo = [v for v, r in zip(volt, rpm) if v is not None and (r is None or r == 0)]
    if not reposo:
        return {"resumen": res, "hallazgos": hall}
    base = max(reposo)
    intentos_sin_giro = 0
    intentos_debiles = 0
    en_caida = False
    for i, (v, r) in enumerate(zip(volt, rpm)):
        if v is None:
            continue
        motor_gira = r is not None and r > 100
        caida = base - v
        if not en_caida and caida >= 0.15 and not motor_gira:
            en_caida = True
            minimo = v
        elif en_caida:
            minimo = min(minimo, v)
            if caida < 0.1 or motor_gira:
                en_caida = False
                if motor_gira:
                    continue
                if base - minimo < 1.0:
                    intentos_sin_giro += 1
                elif minimo < 9.6:
                    intentos_debiles += 1
    res["intentos_sin_giro"] = intentos_sin_giro
    if intentos_sin_giro >= 2:
        hall.append(_h("cable_arranque", "aviso", f"{intentos_sin_giro} intentos de arranque sin que girara el motor",
                       "El voltaje casi no bajó: la corriente no llegó al motor de arranque. Es el patrón del cable "
                       "o conector sucio de aceite (como ya te pasó). Limpia la conexión del motor de arranque."))
    if intentos_debiles:
        hall.append(_h("arranque_debil", "aviso", "Intentos de arranque con caída fuerte de voltaje",
                       "El voltaje bajó de 9.6 V sin que arrancara: batería débil o motor trabado. No insistas."))
    return {"resumen": res, "hallazgos": hall}
