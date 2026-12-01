from publico.cierres import detectar, frase, principal, reunir


def nota(titular, resumen="", fecha="2026-11-02T10:00:00-05:00", medio="Zona Cero", url="https://x/1"):
    return {"titular": titular, "resumen": resumen, "fecha_publicacion": fecha, "medio": medio, "url": url}


def test_detecta_cierre_de_mes():
    c = detectar([nota("Barranquilla cerró octubre con 25 homicidios, la cifra más baja del año")])
    assert len(c) == 1
    assert (c[0]["mes"], c[0]["ambito"], c[0]["valor"], c[0]["completo"], c[0]["revisado"]) == ("2026-10", "Barranquilla", 25, True, False)


def test_detecta_area_metropolitana_y_mes_en_curso():
    c = detectar([nota("Van 93 homicidios en noviembre en el área metropolitana", fecha="2026-11-29T08:00:00-05:00")])
    assert (c[0]["mes"], c[0]["ambito"], c[0]["completo"], c[0]["hasta"]) == ("2026-11", "Área metropolitana", False, "2026-11-29")


def test_diciembre_publicado_en_enero_es_del_anio_anterior():
    c = detectar([nota("Atlántico cerró diciembre con 70 homicidios", fecha="2027-01-02T08:00:00-05:00")])
    assert c[0]["mes"] == "2026-12" and c[0]["ambito"] == "Atlántico"


def test_ignora_notas_de_un_solo_caso():
    assert detectar([nota("Asesinan a hombre en Rebolo"), nota("Capturan a alias El Mello por 3 homicidios")]) == []


def test_reunir_no_repite_lo_revisado_y_elige_la_cifra_mas_citada():
    revisadas = [
        {"mes": "2026-10", "ambito": "Barranquilla", "delito": "homicidio", "valor": 25, "hasta": None, "completo": True,
         "medio": "Zona Cero", "url": "https://s/1", "fecha_publicacion": "2026-11-03", "revisado": True},
        {"mes": "2026-10", "ambito": "Barranquilla", "delito": "homicidio", "valor": 26, "hasta": None, "completo": True,
         "medio": "Impacto News", "url": "https://n/1", "fecha_publicacion": "2026-11-03", "revisado": True},
    ]
    por_mes = reunir(revisadas, [nota("Barranquilla cerró octubre con 25 homicidios", medio="Diario La Libertad", url="https://l/1")])
    assert len(por_mes["2026-10"]) == 3
    p = principal(por_mes["2026-10"], "Barranquilla")
    assert p["valor"] == 25 and {m["medio"] for m in p["medios"]} == {"Zona Cero", "Diario La Libertad"}
    assert "no oficial" in frase("octubre de 2026", por_mes["2026-10"])
    # La misma nota ya revisada no se vuelve a sumar.
    assert len(reunir(revisadas, [nota("Barranquilla cerró octubre con 25 homicidios", medio="Zona Cero", url="https://s/1")])["2026-10"]) == 2


def test_tarjetas_comparan_con_mes_y_anio_anterior():
    from datetime import date
    from publico.construir import tarjetas
    oficial = {("2025-11", m, "hom"): 10 for m in ["Barranquilla", "Soledad", "Malambo", "Galapa", "Puerto Colombia"]}
    oficial[("2026-10", "Barranquilla", "hom")] = 30
    cm = [{"ambito": "Barranquilla", "delito": "homicidio", "valor": 40, "hasta": None, "completo": True, "medio": "El Norte",
           "url": "https://n/1", "fecha_publicacion": "2026-12-01", "revisado": True}]
    ts = tarjetas("2026-11", reg=None, reg_ant=None, of=None, of_ant=None, pr=None, pr_ant=None, incompleto=True,
                  oficial=oficial, ultimo_oficial="2026-10", cierres=cm, cierres_ant=[], hoy=date(2026, 12, 1))
    t = ts[0]
    assert t["fuente"] == "Informado por El Norte"
    assert (t["vs_mes"]["valor"], t["vs_mes"]["pct"]) == (30, 33)
    assert (t["vs_anio"]["valor"], t["vs_anio"]["pct"]) == (10, 300)


def test_informe_usa_cifras_de_medios_solo_sin_datos_propios():
    from datetime import date
    from publico.construir import informes
    comp = [{"mes": "2026-10", "municipio": "Barranquilla", "delito": "hom", "prensa": 0, "oficial": 30, "registro": None}]
    c = {"ambito": "Barranquilla", "delito": "homicidio", "valor": 25, "hasta": None, "completo": True, "medio": "Semana",
         "url": "https://s/1", "fecha_publicacion": "2026-11-03", "anio_anterior": None, "revisado": True}
    cierres = {"2026-10": [c], "2026-11": [dict(c, fecha_publicacion="2026-12-01")]}
    _, docs = informes([], comp, None, {"ultimo_mes": {"anio": 2026, "mes": 10}}, date(2026, 12, 1), None, cierres, {})
    assert docs["2026-10"]["prensa_cierre"] == [] and all(t["tipo"] != "prensa_cierre" for t in docs["2026-10"]["tarjetas"])
    assert docs["2026-11"]["prensa_cierre"] and docs["2026-11"]["tarjetas"][0]["fuente"] == "Informado por Semana"


def test_solo_medios_confiables_y_area_metropolitana():
    base = {"mes": "2026-11", "delito": "homicidio", "valor": 79, "hasta": None, "completo": True,
            "fecha_publicacion": "2026-12-01", "revisado": True}
    revisadas = [dict(base, ambito="Atlántico", medio="Zona Cero", url="https://z/1"),
                 dict(base, ambito="Barranquilla", medio="El Tiempo", url="https://t/1"),
                 dict(base, ambito="Barranquilla", medio="Zona Cero", url="https://z/2")]
    notas = [nota("Atlántico cerró noviembre con 80 homicidios", fecha="2026-12-01T08:00:00-05:00", url="https://z/3"),
             nota("Barranquilla cerró noviembre con 40 homicidios", fecha="2026-12-01T08:00:00-05:00", medio="El Heraldo", url="https://h/1")]
    assert [(c["ambito"], c["medio"]) for c in reunir(revisadas, notas)["2026-11"]] == [("Barranquilla", "Zona Cero")]


def test_cifra_publicada_desde_el_dia_1_del_mes_siguiente_cierra_el_mes():
    base = {"mes": "2026-11", "ambito": "Área metropolitana", "delito": "homicidio", "valor": 93, "hasta": None,
            "completo": False, "medio": "Diario La Libertad", "url": "https://l/1", "revisado": True}
    assert reunir([dict(base, fecha_publicacion="2026-12-01")], [])["2026-11"][0]["completo"] is True
    assert reunir([dict(base, fecha_publicacion="2026-11-29")], [])["2026-11"][0]["completo"] is False


def test_mes_sin_datos_propios_se_cierra_con_la_cifra_de_prensa():
    from datetime import date
    from publico.construir import informes
    comp = [{"mes": "2026-11", "municipio": "Barranquilla", "delito": "hom", "prensa": 40, "oficial": None, "registro": None}]
    c = {"ambito": "Área metropolitana", "delito": "homicidio", "valor": 93, "hasta": None, "completo": True, "medio": "Diario La Libertad",
         "url": "https://l/1", "fecha_publicacion": "2026-12-01", "anio_anterior": 49, "revisado": True}
    lista, docs = informes([], comp, None, {"ultimo_mes": {"anio": 2026, "mes": 10}}, date(2026, 12, 1), date(2026, 11, 12), {"2026-11": [c]}, {})
    assert docs["2026-11"]["estado"] == "completo" and docs["2026-11"]["fuente_principal"] == "prensa_cierre"
    assert lista[0]["homicidios"] == 93 and lista[0]["prensa_recogidos"] == 40
    # Sin cifra de cierre, el mes queda incompleto.
    _, docs = informes([], comp, None, {"ultimo_mes": {"anio": 2026, "mes": 10}}, date(2026, 12, 1), date(2026, 11, 12), {}, {})
    assert docs["2026-11"]["estado"] == "incompleto"


def test_cifra_por_municipio_desde_el_acumulado_del_anio():
    from publico.construir import _derivar_municipios
    from publico.limpieza import MUNICIPIOS
    oficial = {("2026-10", m, "hom"): 10 for m in MUNICIPIOS}
    base = {"mes": "2026-11", "delito": "homicidio", "hasta": None, "completo": True, "medio": "Diario La Libertad", "url": "u",
            "fecha_publicacion": "2026-12-01", "revisado": True, "anio_anterior": None}
    amb = dict(base, ambito="Área metropolitana", valor=15, acumulado=None)
    acum = [dict(base, ambito=m, valor=None, acumulado={"desde": "2026-10", "valor": 13}) for m in MUNICIPIOS]
    out = _derivar_municipios([amb] + acum, "2026-11", oficial, "2026-10")
    assert sorted(c["valor"] for c in out if c["ambito"] != "Área metropolitana") == [3, 3, 3, 3, 3]
    # Si no suman la cifra del área, no se usan.
    assert _derivar_municipios([dict(amb, valor=16)] + acum, "2026-11", oficial, "2026-10") == [dict(amb, valor=16)]
