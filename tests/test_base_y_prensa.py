"""Base de homicidios cortada a mitad de mes: coordenadas de relleno, días sin carga y cruce con la prensa."""

import json
from datetime import date, datetime, timedelta, timezone

from publico.construir import construir
from publico.nombres_barrio import Referencia
from publico.registro import centros_barrios, coordenada_valida, cruzar_prensa, dias_sin_casos, procesar

BOGOTA = timezone(timedelta(hours=-5))
BARRIOS = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"barrio": "Rebolo", "municipio": "Barranquilla"},
     "geometry": {"type": "Polygon", "coordinates": [[[-74.78, 10.95], [-74.77, 10.95], [-74.77, 10.96], [-74.78, 10.96], [-74.78, 10.95]]]}},
    {"type": "Feature", "properties": {"barrio": "Las Moras", "municipio": "Soledad"},
     "geometry": {"type": "Polygon", "coordinates": [[[-74.77, 10.90], [-74.76, 10.90], [-74.76, 10.91], [-74.77, 10.91], [-74.77, 10.90]]]}},
]}


def _ms(y, m, d):
    return int(datetime(y, m, d, 12, tzinfo=BOGOTA).timestamp() * 1000)


def _caso(lon, lat, muni, barrio, dia, nombre="Pedro Pablo Pérez Gómez", mes=11):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"municipio": muni, "barrio": barrio, "año": 2026, "mesennumero": mes, "hora": _ms(2026, mes, dia),
                           "NOMBRE_DEL_OCCISO": nombre, "SEXO": "MASCULINO", "MODALIDAD": "SICARIATO"}}


def test_coordenada_valida():
    assert coordenada_valida(10.95, -74.78)
    assert not coordenada_valida(11.15, -75.10)  # cuadrícula de relleno en el mar
    assert not coordenada_valida(None, None)


def test_coordenadas_de_relleno_se_ubican_por_barrio():
    ref = Referencia(BARRIOS)
    capa = {"features": [_caso(-75.10, 11.15, "BARRANQUILLA", "Rebolo", 3), _caso(-75.098, 11.15, "BARRANQUILLA", "Barrio Inventado", 4)]}
    reg = procesar(capa, hoy=date(2026, 12, 1), ref=ref, centros=centros_barrios(BARRIOS))
    assert reg["calidad"]["coordenadas_de_relleno"] == {"ubicados_por_barrio": 1, "sin_ubicacion": 1}
    assert all(coordenada_valida(*z["centro"]) for z in reg["zonas"])
    assert "11.15" not in json.dumps(reg) and "-75.1" not in json.dumps(reg)


def test_dias_sin_casos():
    f = [date(2026, 10, d) for d in (24, 25, 26)] + [date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 4)]
    assert dias_sin_casos(f) == [{"desde": "2026-10-27", "hasta": "2026-10-31"}]  # un día suelto sin casos no cuenta


def _base():
    return [{"fecha": date(2026, 11, 12), "municipio": "Barranquilla", "barrio": "Rebolo", "nombre": "Brayan Manuel Moreno Herrera"},
            {"fecha": date(2026, 11, 13), "municipio": "Soledad", "barrio": "Las Moras", "nombre": "Andrés Danilo Tejedor Torres"},
            {"fecha": date(2026, 11, 11), "municipio": "Soledad", "barrio": "Villa Cecilia", "nombre": "Estefanny Pahola Barraza De La Hoz"}]


def _prensa(cid, fecha, muni, barrio, titular):
    return {"caso_id": cid, "tipo": "homicidio", "fecha": fecha, "municipio": muni, "barrio": barrio, "estado": "pendiente",
            "notas": [f"n{cid}"], "fuentes": [{"medio": "Zona Cero", "titular": titular}]}


def test_cruce_con_la_prensa():
    casos = [
        _prensa("1", "2026-11-12", "Barranquilla", "Rebolo", "Muere hombre tras ataque a bala"),               # mismo barrio
        _prensa("2", "2026-11-14", None, None, "Ataques sicariales dejan dos muertos en Las Moras y Santa María"),  # barrio en el titular
        _prensa("3", "2026-11-12", "Soledad", None, "Atacan a Estefany Barraza frente a su hija"),          # nombre, con una letra de diferencia
        _prensa("4", "2026-11-12", "Soledad", None, "Asesinan a un hombre en Soledad"),                      # sin datos para cruzar
        _prensa("5", "2026-11-20", "Barranquilla", "Rebolo", "Otro homicidio en Rebolo"),                     # lejos en fecha
    ]
    notas, sin = cruzar_prensa(_base(), casos, [], Referencia(BARRIOS), date(2026, 11, 13))
    assert notas == ["n1", "n2", "n3"]
    assert sin == 1  # el caso 4: antes del corte y sin cruzar; el 5 es posterior al corte


def test_mes_del_corte_suma_base_y_prensa_sin_duplicar(tmp_path):
    data = tmp_path / "data"
    (data / "publico").mkdir(parents=True)
    notas = [{"id": f"n{k}", "medio": "Zona Cero", "url": f"https://zc.co/{k}", "titular": "Homicidio", "resumen": "",
              "fecha_publicacion": "2026-11-15T08:00:00-05:00", "fecha_captura": "2026-11-12T08:00:00-05:00"} for k in range(1, 5)]
    casos = [_prensa("1", "2026-11-12", "Barranquilla", "Rebolo", "Homicidio"),   # antes del corte: lo cuenta la base
             _prensa("2", "2026-11-14", "Soledad", "Las Moras", "Homicidio"),     # después del corte pero ya en la base
             _prensa("3", "2026-11-18", "Soledad", "Las Moras", "Homicidio"),     # se suma
             _prensa("4", "2026-11-20", "Barranquilla", "Rebolo", "Homicidio")]   # se suma
    registro = {"fuente": "x", "corte": "2026-11-13", "desde": "2026-01-01",
                "columnas": ["mes", "municipio", "localidad", "barrio", "zona", "sexo", "modalidad", "casos"],
                "filas": [["2026-10", "Barranquilla", "Suroriente", "Rebolo", "", "Hombre", "Sicariato", 30],
                          ["2026-11", "Barranquilla", "Suroriente", "Rebolo", "", "Hombre", "Sicariato", 10],
                          ["2026-11", "Soledad", "Soledad", "Las Moras", "", "Hombre", "Sicariato", 5]],
                "zonas": [], "barrios": [], "dias_sin_casos": [{"desde": "2026-10-27", "hasta": "2026-10-31"}],
                "prensa_en_base": ["n1", "n2"], "calidad": {}}
    (data / "notas.json").write_text(json.dumps(notas))
    (data / "casos.json").write_text(json.dumps(casos))
    (data / "publico" / "registro.json").write_text(json.dumps(registro))
    (data / "oficiales.json").write_text(json.dumps({"ultimo_mes": {"anio": 2026, "mes": 9}, "tablas": {"mensual": {"filas": []}}}))
    construir(tmp_path, hoy=date(2026, 12, 1), ahora=datetime(2026, 12, 1, 6, tzinfo=BOGOTA))
    nov = json.loads((data / "publico" / "informes" / "2026-11.json").read_text())
    assert nov["estado"] == "incompleto" and nov["fuente_principal"] == "combinado"
    cifra = {c["etiqueta"]: c["valor"] for c in nov["cifras"]}
    assert cifra["Homicidios: base y prensa"] == 17 and cifra["Homicidios en la base 2026"] == 15
    assert {m["nombre"]: m["casos"] for m in nov["zonas"]["municipios"]} == {"Barranquilla": 11, "Soledad": 6}
    assert nov["tarjetas"][0]["tipo"] == "combinado" and nov["tarjetas"][0]["parcial"] == "Cifra parcial"
    assert not any("retraso" in m for m in nov["motivos"])
    octubre = json.loads((data / "publico" / "informes" / "2026-10.json").read_text())
    assert octubre["estado"] == "incompleto" and any("del 27 al 31 de octubre" in m for m in octubre["motivos"])
