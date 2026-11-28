"""Cada escenario del simulador debe producir las alertas y hallazgos que corresponden a la falla real."""

from conftest import correr_sim


def codigos(tr):
    return {h["codigo"] for h in tr["hallazgos"]}


def test_sano_sin_alarmas(entorno):
    tr, alertas = correr_sim(*entorno, "sano")
    assert not alertas
    assert not [h for h in tr["hallazgos"] if h["nivel"] != "info"]
    assert 85 <= tr["resumen"]["ect_max"] <= 99
    assert 13.8 <= tr["resumen"]["volt_marcha"] <= 14.5


def test_ventilador_falla_y_rescate_con_ac(entorno):
    marcado = {"ac": False}

    def paso(s):
        a = s.fuente.auto
        if not marcado["ac"] and a.ect_real > 104 and a.vel == 0:
            s.evento("ac_on")
            marcado["ac"] = True

    tr, alertas = correr_sim(*entorno, "ventilador_falla", segundos=1600, al_paso=paso)
    assert {"ect_alto", "calienta_detenido"} <= alertas
    hall = codigos(tr)
    assert "heat_soak" in hall
    assert "ac_rescata" in hall


def test_sensor_en_vapor(entorno):
    tr, alertas = correr_sim(*entorno, "sensor_vapor")
    assert "sensor_vapor" in alertas
    assert "sensor_vapor" in codigos(tr)


def test_junta(entorno):
    tr, alertas = correr_sim(*entorno, "junta")
    assert "dtc_P0302" in alertas
    assert "mil" in alertas
    assert "bancos_distintos" in codigos(tr)


def test_patinaje_reemplaza_al_d5(entorno):
    tr, alertas = correr_sim(*entorno, "patinaje")
    assert {"patinaje", "transmision"} <= alertas
    assert tr["resumen"]["patinajes"] > 0


def test_cable_de_arranque(entorno):
    tr, _ = correr_sim(*entorno, "cable_arranque", segundos=400)
    assert tr["resumen"]["intentos_sin_giro"] >= 2
    assert "cable_arranque" in codigos(tr)
