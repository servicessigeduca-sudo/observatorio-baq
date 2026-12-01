"""Capa de homicidios (ArcGIS, GeoJSON) → conteos publicables.

El archivo original trae nombre de la víctima, dirección, hora y descripción
de los hechos. Nada de eso sale de aquí: solo se publican conteos por mes,
municipio, localidad, barrio, zona de cuadrícula fusionada, sexo y modalidad.
El archivo original nunca se guarda en el repositorio.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from scraper.clasificar import normalizar

from .cuadricula import DLAT, DLON, celda, zonas
from .limpieza import MUNICIPIOS, normalizar_municipio, normalizar_sexo
from .nombres_barrio import Referencia, clave

BOGOTA = timezone(timedelta(hours=-5))

MODALIDADES = {"sicariato": "Sicariato", "rina": "Riña", "por hurtarle": "Hurto", "hurto": "Hurto",
               "por establecer": "Por establecer"}
LOCALIDADES_BAQ = ["Riomar", "Norte-Centro Histórico", "Suroccidente", "Suroriente", "Metropolitana"]
_LOC_CLAVES = {normalizar(x).replace("-", " "): x for x in LOCALIDADES_BAQ}


def normalizar_modalidad_registro(texto: str | None) -> str:
    """Corrige errores de digitación ("SICARITO", "RILA", "RIÑAS"); un texto largo pegado en la columna queda "Sin dato"."""
    t = normalizar(str(texto or "")).strip()
    if not t or len(t) > 30:
        return "Sin dato"
    t = t.rstrip("s") if t.endswith("as") else t
    if t in MODALIDADES:
        return MODALIDADES[t]
    cerca = difflib.get_close_matches(t, list(MODALIDADES), n=1, cutoff=0.75)
    return MODALIDADES[cerca[0]] if cerca else "Sin dato"


def normalizar_sexo_registro(texto: str | None) -> str:
    t = normalizar(str(texto or "")).strip()
    if len(t) > 15:
        return "Sin dato"
    for nombre, valor in (("masculino", "Hombre"), ("femenino", "Mujer")):
        if t == nombre or difflib.SequenceMatcher(None, t, nombre).ratio() >= 0.8:
            return valor
    return normalizar_sexo(t)


def normalizar_localidad(texto: str | None, municipio: str) -> str:
    if municipio != "Barranquilla":
        return municipio
    t = normalizar(str(texto or "")).replace("-", " ").strip()
    t = t.replace("centri", "centro").replace("norte centro historico", "norte centro historico")
    if t in _LOC_CLAVES:
        return _LOC_CLAVES[t]
    if t.startswith("metr"):
        return "Metropolitana"
    cerca = difflib.get_close_matches(t, list(_LOC_CLAVES), n=1, cutoff=0.75)
    return _LOC_CLAVES[cerca[0]] if cerca else "Sin dato"


# Errores de digitación evidentes en la capa (clave sin tildes y en minúsculas → nombre correcto).
CORRECCIONES_BARRIO = {
    "santo domino": "Santo Domingo", "santodomingo": "Santo Domingo", "simon boliar": "Simon Bolivar",
    "me quejo": "Mequejo", "las america": "Las Americas", "el condcord": "El Concord", "villarica 2": "Villa Rica 2",
    "el manaltial": "El Manantial", "el manatial": "El Manantial", "la arboledad": "La Arboleda", "lasc moras": "Las Moras",
    "las nuebes": "Las Nubes", "los mantiales": "Los Manantiales", "san vicentes": "San Vicente",
    "villakatanga": "Villa Katanga", "vista hermoso": "Vista Hermosa", "los olivos ii": "Los Olivos 2",
}


# Textos de la columna barrio que no son un barrio: vías, kilómetros, hospitales, monumentos, «por establecer».
_NO_BARRIO = re.compile(r"^(km|kilometro|via|avenida|av|hospital|monumento|trocha|por establecer|sin dato|n/?a)\b|\bsentido\b")
_ROMANO = re.compile(r"\b(Ii|Iii|Iv|Vi|Vii|Viii|Ix)\b")


def limpiar_barrio(t: str | None) -> str | None:
    """Corrige mayúsculas y errores de digitación, y devuelve None si el texto no es un barrio."""
    if not t:
        return None
    if _NO_BARRIO.search(normalizar(t).lower()):
        return None
    t = re.sub(r"\s*-\s*(v[ií]a|sector)\b.*$", "", t, flags=re.I)  # «La Loma de los Chivos- Vía Juan Mina»
    t = _ROMANO.sub(lambda m: m.group(1).upper(), t)
    return t.replace("Correguimiento", "Corregimiento")


def nombre_barrio(texto: str | None) -> str | None:
    if not texto or not str(texto).strip():
        return None
    t = " ".join(str(texto).split())
    t = CORRECCIONES_BARRIO.get(normalizar(t).lower(), t).title()
    for chico in (" De ", " Del ", " La ", " Las ", " Los ", " El ", " Y "):
        t = t.replace(chico, chico.lower())
    return limpiar_barrio(t)


def fecha_del_hecho(p: dict) -> tuple[date | None, str | None]:
    """Fecha del hecho (hora de Bogotá) y, si año o mes no coinciden con ella, el motivo."""
    ms = p.get("hora")
    f = datetime.fromtimestamp(ms / 1000, BOGOTA).date() if isinstance(ms, (int, float)) else None
    anio, mes = p.get("año"), p.get("mesennumero")
    if f is None:
        try:
            f = date(int(anio), int(mes), 1)
        except (TypeError, ValueError):
            return None, "sin_fecha"
        return f, "solo_mes"
    if anio != f.year or mes != f.month:
        return f, "anio_o_mes_inconsistente"
    return f, None


# Caja del área metropolitana, con margen. Un punto fuera de ella es una coordenada de relleno:
# en noviembre de 2026 la capa trae los casos en una cuadrícula en el mar frente a Puerto Colombia.
LAT_AREA, LON_AREA = (10.70, 11.12), (-75.00, -74.68)


def coordenada_valida(lat, lon) -> bool:
    return (isinstance(lat, (int, float)) and isinstance(lon, (int, float))
            and LAT_AREA[0] < lat < LAT_AREA[1] and LON_AREA[0] < lon < LON_AREA[1])


def _centro_anillo(anillo: list) -> tuple[float, float, float]:
    """Centroide (lat, lon) y área de un anillo, con la fórmula del polígono (sin shapely)."""
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(anillo, anillo[1:] + anillo[:1]):
        k = x0 * y1 - x1 * y0
        a += k
        cx += (x0 + x1) * k
        cy += (y0 + y1) * k
    if not a:
        xs, ys = [p[0] for p in anillo], [p[1] for p in anillo]
        return sum(ys) / len(ys), sum(xs) / len(xs), 0.0
    return cy / (3 * a), cx / (3 * a), abs(a) / 2


def centros_barrios(geojson: dict | None) -> dict[tuple[str, str], tuple[float, float]]:
    """(municipio, nombre oficial) → centro del polígono más grande del barrio."""
    out = {}
    for f in (geojson or {}).get("features", []):
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        polis = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates") or [] if g.get("type") == "MultiPolygon" else []
        centros = [_centro_anillo([tuple(c[:2]) for c in poli[0]]) for poli in polis if poli and poli[0]]
        if centros and p.get("municipio") and p.get("barrio"):
            lat, lon, _ = max(centros, key=lambda c: c[2])
            out[(p["municipio"], p["barrio"])] = (lat, lon)
    return out


def dias_sin_casos(fechas: list[date], minimo: int = 4) -> list[dict]:
    """Tramos de `minimo` días o más sin ningún caso en el área: casi seguro, días que no se cargaron."""
    if not fechas:
        return []
    hay, out = set(fechas), []
    d, fin, ini = min(fechas), max(fechas), None
    while d <= fin:
        if d not in hay:
            ini = ini or d
        elif ini:
            if (d - ini).days >= minimo:
                out.append({"desde": ini.isoformat(), "hasta": (d - timedelta(days=1)).isoformat()})
            ini = None
        d += timedelta(days=1)
    return out


_PALABRAS_COMUNES = {"de", "del", "la", "las", "los", "el", "y", "alias", "jose", "maria", "luis", "carlos", "juan"}


def _tokens_nombre(nombre: str | None) -> set[str]:
    t = re.sub(r"[^a-z ]+", " ", normalizar(str(nombre or "")))
    return {w for w in t.split() if len(w) >= 4 and w not in _PALABRAS_COMUNES}


def _coinciden_nombre(nombre: set[str], palabras: set[str]) -> bool:
    """Al menos dos palabras del nombre en el texto, aceptando una letra de diferencia («Estefany» = «Estefanny»)."""
    cerca = lambda w: w in palabras or any(abs(len(w) - len(x)) <= 1 and difflib.SequenceMatcher(None, w, x).ratio() >= 0.85
                                           for x in palabras if len(x) >= 4)
    return sum(1 for w in nombre if cerca(w)) >= 2


def cruzar_prensa(base: list[dict], casos: list[dict], notas: list[dict], ref: Referencia | None, corte: date) -> tuple[list[str], int]:
    """Notas de prensa de homicidios que ya están en la base, para no contarlas dos veces.

    Un caso de prensa es el mismo hecho que uno de la base si la fecha está entre un día antes y
    tres días después (la prensa a veces fecha por la publicación) y coincide el barrio, el titular
    nombra el barrio de la base o comparte al menos dos palabras del nombre de la víctima. Solo se revisan los casos de prensa hasta tres días
    después del corte de la base. Devuelve las notas cruzadas y cuántos casos quedaron sin cruzar.
    """
    por_nota = {n["id"]: n for n in notas}
    oficial = lambda b, m: clave((ref.oficial(b, m) if ref else None) or b) if b else None
    base_k = [{**b, "k": oficial(b["barrio"], b["municipio"]), "nom": _tokens_nombre(b.get("nombre"))} for b in base]
    cruzadas, sin_cruzar = set(), 0
    for c in casos:
        if c.get("estado") == "descartado" or c.get("tipo") not in ("homicidio", "feminicidio") or not c.get("fecha"):
            continue
        try:
            fp = date.fromisoformat(c["fecha"])
        except ValueError:
            continue
        if fp > corte + timedelta(days=3):
            continue
        ns = [por_nota[i] for i in c.get("notas") or [] if i in por_nota]
        texto = normalizar(" ".join(f"{n.get('titular') or ''} {n.get('resumen') or ''}" for n in ns)
                           + " " + " ".join(f.get("titular") or "" for f in c.get("fuentes") or []))
        palabras = set(re.sub(r"[^a-z ]+", " ", texto).split())
        muni = normalizar_municipio(c.get("municipio")) or (ref.municipio_unico(c.get("barrio")) if ref else None)
        k = oficial(c.get("barrio"), muni)
        frase = " " + " ".join(clave(texto).split()) + " "
        igual = any(-1 <= (fp - b["fecha"]).days <= 3
                    and ((k and k == b["k"]) or _coinciden_nombre(b["nom"], palabras)
                         # El barrio de la base nombrado en el titular («dos muertos en Las Moras y Santa María»).
                         or (b["k"] and len(b["k"]) >= 5 and f" {b['k']} " in frase))
                    for b in base_k)
        if igual:
            cruzadas.update(c.get("notas") or [])
        elif fp <= corte:
            sin_cruzar += 1
    return sorted(cruzadas), sin_cruzar


def procesar(geojson: dict, hoy: date | None = None, ref: Referencia | None = None, centros: dict | None = None,
             casos: list[dict] | None = None, notas: list[dict] | None = None) -> dict:
    """`ref` y `centros` ubican por barrio los casos con coordenadas de relleno; `casos` y `notas`
    (prensa) sirven para marcar qué notas ya están en la base."""
    hoy = hoy or datetime.now(BOGOTA).date()
    centros = centros or {}
    filas, alertas, fuera, ubic = [], Counter(), Counter(), Counter()
    for feat in geojson.get("features", []):
        p = feat.get("properties") or {}
        muni = normalizar_municipio(p.get("municipio"))
        if muni not in MUNICIPIOS:
            fuera[p.get("municipio") or "sin municipio"] += 1
            continue
        f, alerta = fecha_del_hecho(p)
        if f is None or f > hoy:
            alertas["futura" if f else "sin_fecha"] += 1
            continue
        if alerta:
            alertas[alerta] += 1
        coords = (feat.get("geometry") or {}).get("coordinates") or [None, None]
        barrio = nombre_barrio(p.get("barrio"))
        if not coordenada_valida(coords[1], coords[0]):
            c = centros.get((muni, ref.oficial(barrio, muni))) if ref and barrio else None
            ubic["ubicados_por_barrio" if c else "sin_ubicacion"] += 1
            coords = [c[1], c[0]] if c else [None, None]
        filas.append({
            "mes": f"{f.year:04d}-{f.month:02d}", "municipio": muni,
            "localidad": normalizar_localidad(p.get("localidad"), muni), "barrio": barrio,
            "sexo": normalizar_sexo_registro(p.get("SEXO")), "modalidad": normalizar_modalidad_registro(p.get("MODALIDAD")),
            "lat": coords[1], "lon": coords[0], "fecha": f, "nombre": p.get("NOMBRE_DEL_OCCISO"),
        })
    lista_zonas, de = zonas([(f["lat"], f["lon"]) for f in filas], prefijo="h")
    # Centro de barrio: promedio de los centros de celda de sus casos, solo si tiene 3 casos o más.
    por_barrio = defaultdict(list)
    for f in filas:
        if f["barrio"] and f["lat"] is not None:
            i, j = celda(f["lat"], f["lon"])
            por_barrio[(f["municipio"], f["barrio"])].append(((i + 0.5) * DLAT, (j + 0.5) * DLON))
    barrios = []
    for (m, b), pts in sorted(por_barrio.items()):
        centro = [round(sum(x for x, _ in pts) / len(pts), 3), round(sum(y for _, y in pts) / len(pts), 3)] if len(pts) >= 3 else None
        barrios.append({"municipio": m, "barrio": b, "centro": centro})
    conteo = Counter()
    for f, z in zip(filas, de):
        conteo[(f["mes"], f["municipio"], f["localidad"], f["barrio"] or "Sin barrio", z, f["sexo"], f["modalidad"])] += 1
    fechas = [f["fecha"] for f in filas]
    corte = max(fechas) if fechas else None
    en_base, sin_cruzar = cruzar_prensa(filas, casos, notas or [], ref, corte) if casos and corte else ([], None)
    return {
        "fuente": "Base de homicidios 2026 (capa ArcGIS del Atlántico), usada con autorización de su propietario",
        "corte": corte.isoformat() if corte else None,
        "desde": min(fechas).isoformat() if fechas else None,
        "columnas": ["mes", "municipio", "localidad", "barrio", "zona", "sexo", "modalidad", "casos"],
        "filas": [list(k) + [n] for k, n in sorted(conteo.items(), key=lambda x: tuple(str(v) for v in x[0]))],
        "zonas": lista_zonas,
        "barrios": barrios,
        # Días sin ningún caso cargado (no se publica la fecha de cada caso, solo estos tramos).
        "dias_sin_casos": dias_sin_casos(fechas),
        # Notas de prensa que cuentan el mismo hecho que un caso de la base (ver cruzar_prensa).
        "prensa_en_base": en_base,
        "calidad": {"registros": len(geojson.get("features", [])), "en_el_area": len(filas),
                    "fuera_del_area": sum(fuera.values()), "alertas_fecha": dict(alertas),
                    "coordenadas_de_relleno": dict(ubic), "prensa_sin_cruzar_hasta_el_corte": sin_cruzar},
    }


def leer(ruta: Path) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))
