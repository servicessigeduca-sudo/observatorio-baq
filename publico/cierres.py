"""Cifras de cierre de mes que publican los medios.

Los datos de la Policía (SIEDCO) y la base de homicidios llegan con semanas de
retraso. Mientras tanto, los medios publican balances del mes («Barranquilla
cerró octubre con 25 homicidios»). Este módulo los reúne para mostrarlos en el
informe del mes, siempre marcados como cifras de prensa y con su enlace.

Dos orígenes:
- data/cifras_prensa.json: cifras revisadas a mano (medio, enlace, ámbito,
  valor y fecha de corte; «nota» es un apunte interno que no se publica, y
  «anio_anterior» la cifra del mismo mes del año anterior si la nota la da).
- data/notas.json: el scraper ya trae las notas de los medios locales; aquí se
  buscan en el titular y el resumen frases como «N homicidios en noviembre».
  Lo que se detecta así sale como «Sin revisar» hasta que alguien lo copie a
  data/cifras_prensa.json.

Se publica el medio, el enlace, la fecha, el ámbito y la cifra. No se publica
el titular, por la misma regla que el resto de la prensa.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from scraper.clasificar import normalizar
from scraper.fuentes import FUENTES

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
# Solo Barranquilla y su área metropolitana (no el departamento), en este orden en el informe.
AMBITOS = ["Área metropolitana", "Barranquilla", "Soledad", "Malambo", "Galapa", "Puerto Colombia"]
# Solo los medios que sigue el scraper, los mismos que definimos como confiables.
MEDIOS = {f.nombre for f in FUENTES}
_AMBITO_TXT = [
    ("Área metropolitana", r"area metropolitana|area metro\b|barranquilla y (su )?(area|municipios)"),
    ("Atlántico", r"\b(el |del )?atlantico\b|departamento"),
    ("Soledad", r"\bsoledad\b"),
    ("Malambo", r"\bmalambo\b"),
    ("Galapa", r"\bgalapa\b"),
    ("Puerto Colombia", r"puerto colombia"),
    ("Barranquilla", r"\bbarranquilla\b|la ciudad|el distrito"),
]
_MES = "(" + "|".join(MESES) + ")"
_DELITO = r"(homicidios|asesinatos|muertes violentas|crimenes)"
# «cerró noviembre con 93 homicidios», «93 homicidios en noviembre», «en noviembre hubo 93 homicidios»
_PATRONES = [
    re.compile(rf"cerr(o|aron|ara)\s+(el mes de\s+)?{_MES}\s+con\s+(\d{{1,4}})\s+{_DELITO}"),
    re.compile(rf"\b(\d{{1,4}})\s+{_DELITO}\s+(se registraron |se reportaron |hubo )?(en|durante)\s+(el mes de\s+)?{_MES}\b"),
    re.compile(rf"\b(en|durante)\s+(el mes de\s+)?{_MES}\s*,?\s+(se registraron|se reportaron|hubo|van|fueron|registro|sumo)\s+(\d{{1,4}})\s+{_DELITO}"),
]


def _grupos(m: re.Match) -> tuple[str, int, str]:
    """(mes, valor, delito) de cualquiera de los tres patrones."""
    g = [x for x in m.groups() if x]
    mes = next(x for x in g if x in MESES)
    valor = int(next(x for x in g if x.isdigit()))
    delito = next(x for x in g if re.fullmatch(_DELITO, x))
    return mes, valor, delito


def _ambito(texto: str) -> str | None:
    for nombre, patron in _AMBITO_TXT:
        if re.search(patron, texto):
            return nombre
    return None


def detectar(notas: list[dict]) -> list[dict]:
    """Cifras de cierre de mes en las notas del scraper (sin revisar)."""
    out = []
    for n in notas:
        texto = normalizar(f"{n.get('titular') or ''}. {n.get('resumen') or ''}")
        pub = (n.get("fecha_publicacion") or "")[:10]
        if not pub:
            continue
        for p in _PATRONES:
            m = p.search(texto)
            if not m:
                continue
            nombre_mes, valor, delito = _grupos(m)
            num = MESES.index(nombre_mes) + 1
            anio = int(pub[:4]) - (1 if num > int(pub[5:7]) else 0)
            mes = f"{anio:04d}-{num:02d}"
            # Solo balances publicados en el mes o en los 45 días siguientes, y cifras plausibles.
            if not (mes <= pub[:7] and (date.fromisoformat(pub) - date(anio, num, 1)).days <= 75 and 0 < valor < 1000):
                break
            ambito = _ambito(texto[max(0, m.start() - 120): m.end() + 80]) or _ambito(texto)
            if not ambito:
                break
            # Un balance publicado desde el día 1 del mes siguiente cuenta como cierre del mes.
            fin_mes = pub[:7] > mes
            out.append({"mes": mes, "ambito": ambito, "delito": "homicidio" if delito in ("homicidios", "asesinatos", "crimenes") else "muertes violentas",
                        "valor": valor, "hasta": None if fin_mes else pub, "completo": fin_mes,
                        "medio": n.get("medio"), "url": n.get("url"), "fecha_publicacion": pub,
                        "revisado": False})
            break
    return out


def reunir(revisadas: list[dict], notas: list[dict]) -> dict[str, list[dict]]:
    """Cifras por mes: las revisadas y las detectadas que no estén ya (mismo enlace o misma cifra del mismo medio).

    Solo entran los medios confiables (MEDIOS) y los ámbitos del área metropolitana (AMBITOS).
    """
    valida = lambda c: c.get("medio") in MEDIOS and c.get("ambito") in AMBITOS
    revisadas = [c for c in revisadas if valida(c)]
    notas = [n for n in notas if n.get("medio") in MEDIOS]
    vistas = {(c["url"], c["mes"], c["ambito"]) for c in revisadas} | {(c["medio"], c["mes"], c["ambito"], c["valor"]) for c in revisadas}
    todas = list(revisadas)
    for c in detectar(notas):
        if not valida(c):
            continue
        if (c["url"], c["mes"], c["ambito"]) in vistas or (c["medio"], c["mes"], c["ambito"], c["valor"]) in vistas:
            continue
        vistas.add((c["url"], c["mes"], c["ambito"]))
        todas.append(c)
    por_mes: dict[str, list[dict]] = defaultdict(list)
    for c in todas:
        c = dict(c)
        # Regla de cierre: si el medio publica la cifra desde el día 1 del mes siguiente y no da
        # otra fecha de corte, se toma como la cifra del mes completo. Es provisional: cuando
        # llegan los datos de la Policía (SIEDCO), el informe usa esos y deja de mostrar esta.
        if not c.get("hasta") and (c.get("fecha_publicacion") or "")[:7] > c["mes"]:
            c["completo"] = True
        por_mes[c["mes"]].append({k: c.get(k) for k in ("ambito", "delito", "valor", "hasta", "completo", "medio", "url",
                                                        "fecha_publicacion", "anio_anterior", "revisado", "acumulado")})
    orden = lambda c: (AMBITOS.index(c["ambito"]) if c["ambito"] in AMBITOS else 99, not c["revisado"], c["fecha_publicacion"])
    return {m: sorted(v, key=orden) for m, v in por_mes.items()}


def frase(mes_nombre: str, cifras: list[dict]) -> str | None:
    """Una frase para el resumen con la cifra de prensa de mayor alcance."""
    if not cifras:
        return None
    c = cifras[0]
    donde = {"Área metropolitana": "el área metropolitana", "Atlántico": "el Atlántico"}.get(c["ambito"], c["ambito"])
    corte = f" hasta el {int(c['hasta'][8:])} de {MESES[int(c['hasta'][5:7]) - 1]}" if c["hasta"] and not c["completo"] else ""
    tipo = "parcial de prensa" if not c["completo"] and not c["hasta"] else "de prensa"
    unidad = "homicidios" if c["delito"] == "homicidio" else c["delito"]
    if c["completo"]:
        return (f"Según {c['medio']}, {donde} cerró {mes_nombre} con {c['valor']} {unidad} "
                "(cifra de prensa, no oficial: se confirmará con los datos de la Policía).")
    return f"{c['medio']} reportó {c['valor']} {unidad} en {donde} en {mes_nombre}{corte} (cifra {tipo}, no oficial)."


def principal(cifras: list[dict], ambito: str) -> dict | None:
    """La cifra de prensa de un ámbito: la que más medios repiten; si empatan, la más reciente.

    Devuelve la cifra con la lista de medios que la informaron.
    """
    del_ambito = [c for c in cifras if c["ambito"] == ambito]
    if not del_ambito:
        return None
    grupos: dict[tuple, list[dict]] = defaultdict(list)
    for c in del_ambito:
        grupos[(c["valor"], c["delito"], c["hasta"])].append(c)
    mejor = max(grupos.values(), key=lambda g: (any(c["revisado"] for c in g), any(c["completo"] for c in g), len(g), max(c["fecha_publicacion"] for c in g)))
    base = dict(mejor[0])
    base["medios"] = [{"medio": c["medio"], "url": c["url"]} for c in mejor]
    base["anio_anterior"] = next((c["anio_anterior"] for c in mejor if c.get("anio_anterior") is not None), None)
    return base
