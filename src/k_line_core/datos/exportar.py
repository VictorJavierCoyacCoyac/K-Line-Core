"""Exportación: CSV por trayecto, resumen JSON (para revisarlo con Claude) y reporte HTML para el mecánico."""

from __future__ import annotations

import csv
import html
import io
import json
from datetime import datetime
from pathlib import Path

from k_line_core.core.pids import POR_CLAVE
from k_line_core.datos.db import BaseDatos


def csv_trayecto(db: BaseDatos, trayecto_id: int) -> str:
    tabla = db.tabla(trayecto_id)
    eventos = db.eventos(trayecto_id)
    claves = [k for k in tabla if k != "t"]
    notas: dict[int, list[str]] = {}
    tiempos = tabla["t"]
    for e in eventos:
        if e.get("t") is None or not tiempos:
            continue
        i = min(range(len(tiempos)), key=lambda j: abs(tiempos[j] - e["t"]))
        notas.setdefault(i, []).append(e["tipo"] + (f": {e['nota']}" if e.get("nota") else ""))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["t_seg"] + claves + ["evento"])
    for i, t in enumerate(tiempos):
        w.writerow([t] + ["" if tabla[k][i] is None else tabla[k][i] for k in claves] + ["; ".join(notas.get(i, []))])
    return buf.getvalue()


def _estadisticas(tabla: dict) -> dict:
    out = {}
    for k, serie in tabla.items():
        if k == "t":
            continue
        vals = [v for v in serie if v is not None]
        if vals:
            out[k] = {"etiqueta": POR_CLAVE[k].etiqueta if k in POR_CLAVE else k,
                      "unidad": POR_CLAVE[k].unidad if k in POR_CLAVE else "",
                      "min": min(vals), "max": max(vals), "prom": round(sum(vals) / len(vals), 2), "n": len(vals)}
    return out


def _serie_reducida(tabla: dict, paso_s: float = 10.0) -> list[dict]:
    out, ultimo = [], -1e9
    for i, t in enumerate(tabla.get("t", [])):
        if t - ultimo >= paso_s:
            ultimo = t
            out.append({k: tabla[k][i] for k in ("t", "ect", "vel", "rpm", "carga", "volt") if k in tabla})
    return out


def json_resumen(db: BaseDatos, trayecto_id: int, ajustes: dict | None = None) -> dict:
    tr = db.obtener_trayecto(trayecto_id)
    if tr is None:
        raise KeyError(trayecto_id)
    tabla = db.tabla(trayecto_id)
    vh = dict((ajustes or {}).get("vehiculo", {}))
    vh.pop("vin", None)  # el resumen se comparte: no incluir el VIN
    return {
        "generado_por": "K-Line Core",
        "generado": datetime.now().isoformat(timespec="seconds"),
        "vehiculo": vh,
        "trayecto": {k: tr[k] for k in ("id", "inicio", "fin", "nombre", "etiquetas", "modo", "fuente",
                                        "duracion_s", "distancia_km")},
        "resumen": tr["resumen"],
        "hallazgos": tr["hallazgos"],
        "eventos": [{"t": e["t"], "tipo": e["tipo"], "nota": e["nota"]} for e in db.eventos(trayecto_id)],
        "alertas": [{"t": a["t"], "nivel": a["nivel"], "codigo": a["codigo"], "mensaje": a["mensaje"]}
                    for a in db.alertas(trayecto_id)],
        "estadisticas": _estadisticas(tabla),
        "serie_cada_10s": _serie_reducida(tabla),
    }


def exportar_archivos(db: BaseDatos, trayecto_id: int, carpeta: Path, ajustes: dict | None = None) -> list[Path]:
    carpeta = Path(carpeta).expanduser()
    carpeta.mkdir(parents=True, exist_ok=True)
    tr = db.obtener_trayecto(trayecto_id)
    fecha = (tr or {}).get("inicio", "").replace(":", "").replace("-", "")[:13] or "sinfecha"
    base = carpeta / f"trayecto_{trayecto_id:04d}_{fecha}"
    p_csv = base.with_suffix(".csv")
    p_json = base.with_suffix(".json")
    p_csv.write_text(csv_trayecto(db, trayecto_id), "utf-8")
    p_json.write_text(json.dumps(json_resumen(db, trayecto_id, ajustes), ensure_ascii=False, indent=2), "utf-8")
    return [p_csv, p_json]


# ------------------------------------------------------------------ reporte para el mecánico
def _e(x) -> str:
    return html.escape("" if x is None else str(x))


def reporte_html(db: BaseDatos, ajustes: dict, trayecto_id: int | None = None) -> str:
    vh = ajustes.get("vehiculo", {})
    foto = db.ultima_foto()
    trayectos = db.listar_trayectos(1) if trayecto_id is None else [db.obtener_trayecto(trayecto_id)]
    tr = trayectos[0] if trayectos and trayectos[0] else None
    pend = [m for m in db.mantenimiento() if m["estado"] != "hecho"]
    partes = [f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<title>Reporte K-Line Core — {_e(vh.get('alias'))}</title>
<style>
 body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;max-width:860px;margin:32px auto;padding:0 20px;
      color:#111;line-height:1.45}}
 h1{{font-size:24px;margin-bottom:2px}} h2{{font-size:17px;margin-top:28px;border-bottom:2px solid #111;
      padding-bottom:4px}} .sub{{color:#555}} table{{border-collapse:collapse;width:100%;font-size:14px}}
 td,th{{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}}
 .critico{{color:#b00020;font-weight:600}} .aviso{{color:#a15c00;font-weight:600}} .info{{color:#0b6b3a}}
 .codigo{{font-family:ui-monospace,monospace;font-weight:700}} .nota{{background:#f4f4f4;padding:8px 12px;
      border-radius:6px}} @media print{{body{{margin:0}}}}
</style></head><body>
<h1>Reporte de diagnóstico</h1>
<div class="sub">{_e(vh.get('alias'))} · {_e(vh.get('motor'))} · {_e(vh.get('transmision'))}<br>
Generado {datetime.now():%d/%m/%Y %H:%M} con K-Line Core (OBD-II genérico: solo motor y emisiones).</div>"""]
    partes.append("<h2>Códigos y estado de la computadora</h2>")
    if foto:
        mil = "ENCENDIDA" if foto.get("mil") else "apagada"
        partes.append(f"<p>Foto del {_e(foto.get('fecha'))} · Protocolo {_e(foto.get('protocolo'))} · "
                      f"Check engine: <b>{mil}</b> · Voltaje {_e(foto.get('voltaje'))} V</p>")
        filas = "".join(f"<tr><td class='codigo'>{_e(d['codigo'])}</td><td>{_e(tipo)}</td><td>{_e(d['descripcion'])}</td></tr>"
                        for tipo, lista in (("Guardado", foto.get("guardados", [])), ("Pendiente", foto.get("pendientes", [])))
                        for d in lista)
        partes.append(f"<table><tr><th>Código</th><th>Tipo</th><th>Descripción</th></tr>{filas or '<tr><td colspan=3>Sin códigos</td></tr>'}</table>")
        ff = foto.get("freeze_frame")
        if ff:
            celdas = "".join(f"<tr><td>{_e(POR_CLAVE[k].etiqueta if k in POR_CLAVE else k)}</td><td>{_e(v)}</td></tr>"
                             for k, v in ff.items())
            partes.append(f"<h3>Freeze frame</h3><table>{celdas}</table>")
        inc = [k for k, v in foto.get("monitores", {}).items() if v != "completo"]
        partes.append(f"<p>Monitores incompletos: {_e(', '.join(inc) or 'ninguno')}</p>")
        for n in foto.get("notas", []):
            partes.append(f"<p class='nota'>{_e(n)}</p>")
    else:
        partes.append("<p>Aún no se ha tomado una foto de diagnóstico.</p>")
    if tr:
        r = tr["resumen"]
        partes.append(f"<h2>Último trayecto registrado (#{tr['id']} · {_e(tr['inicio'])})</h2>")
        datos = [("Duración", f"{(r.get('duracion_s') or 0) / 60:.1f} min"),
                 ("Distancia", f"{(r.get('distancia_km') or 0) / 1.609344:.1f} mi ({r.get('distancia_km') or 0:.1f} km)"),
                 ("Temperatura máxima", f"{r.get('ect_max', '—')} °C"),
                 ("Minutos sobre el umbral de aviso", r.get("min_sobre_aviso", "—")),
                 ("Temperatura al entrar el ventilador", r.get("ect_ventilador", "no registrada")),
                 ("Corrección de mezcla banco 1 / 2", f"{r.get('trim_b1', '—')} % / {r.get('trim_b2', '—')} %"),
                 ("Voltaje en marcha", f"{r.get('volt_marcha', '—')} V"),
                 ("Posibles patinajes de transmisión", r.get("patinajes", 0))]
        partes.append("<table>" + "".join(f"<tr><td>{_e(a)}</td><td>{_e(b)}</td></tr>" for a, b in datos) + "</table>")
        if tr["hallazgos"]:
            partes.append("<h3>Hallazgos</h3><table>" + "".join(
                f"<tr><td class='{_e(h['nivel'])}'>{_e(h['nivel'].upper())}</td><td><b>{_e(h['titulo'])}</b><br>"
                f"{_e(h['detalle'])}</td></tr>" for h in tr["hallazgos"]) + "</table>")
    partes.append("<h2>Pendientes de mantenimiento</h2>")
    partes.append("<table>" + "".join(f"<tr><td>P{m['prioridad']}</td><td><b>{_e(m['titulo'])}</b><br>{_e(m['detalle'])}</td></tr>"
                                      for m in pend) + "</table>" if pend else "<p>Sin pendientes.</p>")
    partes.append("<p class='sub' style='margin-top:30px'>Este reporte orienta el diagnóstico; no sustituye las "
                  "pruebas físicas (presión, CO2, compresión).</p></body></html>")
    return "\n".join(partes)
