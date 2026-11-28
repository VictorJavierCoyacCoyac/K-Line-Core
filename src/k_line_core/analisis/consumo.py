"""Consumo de combustible estimado por densidad de aire (el J32 no tiene sensor MAF) y rendimiento real."""

from __future__ import annotations

R_AIRE = 287.05          # J/(kg·K)
AFR = 14.7               # relación estequiométrica gasolina
DENSIDAD_GASOLINA = 0.745  # kg/L
LITROS_POR_GALON = 3.78541
KM_POR_MILLA = 1.609344


def aire_gs(map_kpa: float, rpm: float, iat_c: float, cilindrada_l: float = 3.2, ve: float = 0.85) -> float:
    """Masa de aire en g/s para un motor de 4 tiempos."""
    if not map_kpa or not rpm:
        return 0.0
    t_k = (iat_c if iat_c is not None else 30.0) + 273.15
    vol_m3_s = (cilindrada_l / 1000.0) * (rpm / 60.0) / 2.0 * ve
    densidad = (map_kpa * 1000.0) / (R_AIRE * t_k)
    return vol_m3_s * densidad * 1000.0


def gasolina_lps(map_kpa, rpm, iat_c, stft=0.0, ltft=0.0, cilindrada_l=3.2, ve=0.85) -> float:
    corr = 1 + ((stft or 0) + (ltft or 0)) / 100.0
    kg_s = aire_gs(map_kpa, rpm, iat_c, cilindrada_l, ve) / 1000.0 / AFR * corr
    return kg_s / DENSIDAD_GASOLINA


def _rellenar(serie: list) -> list:
    out, ultimo = [], None
    for v in serie:
        if v is not None:
            ultimo = v
        out.append(ultimo)
    return out


def estimar(tabla: dict, cilindrada_l: float = 3.2, ve: float = 0.85, factor: float = 1.0) -> dict:
    """Integra distancia (km) y gasolina (L) a lo largo de un trayecto."""
    t = tabla.get("t", [])
    if len(t) < 2:
        return {"distancia_km": 0.0, "litros": 0.0}
    vel = _rellenar(tabla.get("vel", [None] * len(t)))
    rpm = _rellenar(tabla.get("rpm", [None] * len(t)))
    mp = _rellenar(tabla.get("map", [None] * len(t)))
    carga = _rellenar(tabla.get("carga", [None] * len(t)))
    iat = _rellenar(tabla.get("iat", [None] * len(t)))
    s1 = _rellenar(tabla.get("stft1", [None] * len(t)))
    l1 = _rellenar(tabla.get("ltft1", [None] * len(t)))
    km = litros = 0.0
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        if dt <= 0 or dt > 30:
            continue
        km += (vel[i] or 0) / 3600.0 * dt
        presion = mp[i] if mp[i] is not None else (20 + (carga[i] or 0) * 0.8 if carga[i] is not None else None)
        if presion and rpm[i]:
            litros += gasolina_lps(presion, rpm[i], iat[i], s1[i], l1[i], cilindrada_l, ve) * dt
    litros *= factor
    return {"distancia_km": round(km, 3), "litros": round(litros, 4)}


def rendimiento(km: float, litros: float) -> dict:
    if not litros or litros <= 0 or not km:
        return {"km_l": None, "mpg": None, "l_100km": None}
    millas = km / KM_POR_MILLA
    return {
        "km_l": round(km / litros, 2),
        "mpg": round(millas / (litros / LITROS_POR_GALON), 1),
        "l_100km": round(litros / km * 100, 1),
    }


def resumen_cargas(cargas: list[dict]) -> dict:
    """Rendimiento real a partir de las cargas registradas (millas del contador B / litros)."""
    validas = [c for c in cargas if c.get("litros") and c.get("millas_b")]
    if not validas:
        return {"n": 0}
    litros = sum(c["litros"] for c in validas)
    millas = sum(c["millas_b"] for c in validas)
    pesos = sum(c["pesos"] for c in validas if c.get("pesos"))
    km = millas * KM_POR_MILLA
    out = {"n": len(validas), "litros": round(litros, 2), "millas": round(millas, 1), "km": round(km, 1)}
    out.update(rendimiento(km, litros))
    if pesos:
        out["pesos_km"] = round(pesos / km, 2)
        out["pesos_litro"] = round(pesos / litros, 2)
    return out


def factor_sugerido(real_l_100km: float | None, estimado_l_100km: float | None, factor_actual: float) -> float | None:
    if not real_l_100km or not estimado_l_100km:
        return None
    return round(factor_actual * real_l_100km / estimado_l_100km, 3)
