import json

from conftest import correr_sim

from k_line_core.analisis import consumo
from k_line_core.cli import _tabla_desde_csv
from k_line_core.analisis.reglas import analizar
from k_line_core.datos.exportar import csv_trayecto, exportar_archivos, json_resumen, reporte_html


def test_mantenimiento_precargado(entorno):
    db, _ = entorno
    titulos = [m["titulo"] for m in db.mantenimiento()]
    assert any("Takata" in t for t in titulos)
    assert any("Fan Switch" in t for t in titulos)


def test_exportaciones_sin_vin(entorno, tmp_path):
    db, aj = entorno
    aj.actualizar({"vehiculo": {"vin": "19UUA56623A000000"}})
    tr, _ = correr_sim(db, aj, "sano", segundos=400)
    texto = csv_trayecto(db, tr["id"])
    assert texto.splitlines()[0].startswith("t_seg,")
    resumen = json_resumen(db, tr["id"], aj.todos())
    assert "vin" not in resumen["vehiculo"]
    assert resumen["estadisticas"]["ect"]["max"] >= 80
    rutas = exportar_archivos(db, tr["id"], tmp_path / "x", aj.todos())
    assert all(p.exists() for p in rutas)
    assert json.loads(rutas[1].read_text("utf-8"))["trayecto"]["id"] == tr["id"]
    html = reporte_html(db, aj.todos())
    assert "Reporte de diagnóstico" in html and "19UUA" not in html


def test_exportacion_automatica_al_cerrar(entorno, tmp_path):
    db, aj = entorno
    correr_sim(db, aj, "sano", segundos=300)
    assert list((tmp_path / "exportes").glob("trayecto_*.json"))


def test_consumo_linea_base():
    r = consumo.rendimiento(38 * consumo.KM_POR_MILLA, 10.5)
    assert 13.5 <= r["mpg"] <= 14.0
    assert 5.7 <= r["km_l"] <= 5.9
    res = consumo.resumen_cargas([{"litros": 10.5, "millas_b": 38, "pesos": 300}])
    assert res["n"] == 1 and res["pesos_km"] > 4


def test_analizar_csv_de_escanner_tl(tmp_path):
    """Compatibilidad con los CSV del primer script (escanner_tl.py)."""
    ruta = tmp_path / "viejo.csv"
    filas = ["t_seg,hora,COOLANT_TEMP,RPM,SPEED,volt_adaptador,nota"]
    for i in range(400):
        ect = min(40 + i * 0.25, 104)
        nota = "ventilador_radiador_ON" if i == 380 else ""
        filas.append(f"{i},00:00:00,{ect},{750},{0},{14.1},{nota}")
    ruta.write_text("\n".join(filas), "utf-8")
    tabla, eventos = _tabla_desde_csv(str(ruta))
    resumen, hallazgos = analizar(tabla, eventos, {"aviso_c": 100, "critico_c": 106})
    assert resumen["ect_max"] == 104
    assert resumen["ect_ventilador"] >= 100
    assert any(h["codigo"] == "ventilador_tarde" for h in hallazgos)
