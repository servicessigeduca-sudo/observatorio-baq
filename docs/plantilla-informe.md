# Plantilla del informe

Cada informe tiene siempre las mismas siete secciones, en el mismo orden. `python -m publico` genera un informe por mes en `data/publico/informes/AAAA-MM.json`, y `informes.html?p=AAAA-MM` lo muestra. El archivo de todos los informes está en `informes/index.json`.

## Encabezado
- **Título:** «Informe de ‹mes› de ‹año›».
- **Estado:** `completo` o `incompleto`. Es incompleto si el mes no ha terminado, si la fuente llega solo hasta una fecha dentro del mes, o si el mes tiene menos del 60 % de la mediana de los seis meses anteriores en los dos últimos meses antes del corte (posible retraso en la carga). El motivo se muestra siempre.
- **Fuente principal y fecha de corte.**

## 1. Resumen
Tres o cuatro frases en lenguaje claro, sin adjetivos que dramaticen ni minimicen:
1. Cuántos casos hubo y según qué fuente.
5. Si el mes aún no tiene datos de la Policía ni de la base de homicidios, la cifra de cierre de prensa de mayor alcance, con el medio y «cifra de prensa, no oficial».
2. Comparación con el mes anterior, solo si ambos meses están completos.
3. Barrio con más casos, solo si tiene 3 o más.
4. Cifra de la Policía del mismo mes, si ya está publicada.

## 2. Cifras clave
Tarjetas: homicidios según el registro (con variación), según la Policía, según la prensa, y la participación de la modalidad más frecuente.

## 3. Tarjetas del mes
Una tarjeta por fuente, cada una con botón para compartirla como imagen (`compartir.js`): la cifra del mes, la variación frente al mes anterior y frente al mismo mes del año anterior.
- **Policía (SIEDCO)** y **base de homicidios 2026**, cuando tienen el mes.
- **Cifras de cierre de prensa:** solo en los meses que aún no tienen datos de la Policía ni de la base de homicidios. Solo de los medios que sigue el scraper (Zona Cero, Diario La Libertad, Emisora Atlántico, Impacto News y CTV Barranquilla) y solo para Barranquilla y su área metropolitana, no para el departamento. Una por ámbito (área metropolitana, Barranquilla, Soledad…). Si varios medios dan cifras distintas, sale la que más medios repiten. La tarjeta dice «Informado por ‹medio›» y «Cifra de prensa, no oficial». Si la cifra va hasta un día del mes, lo dice.
- El mes anterior se compara con la Policía; si no la hay, con la cifra de prensa del mismo ámbito. Las «muertes violentas» que reporta la prensa también se comparan con los homicidios de la Policía. El año anterior sale de la Policía (o, si no la hay, de la cifra que dé la misma nota). Cuando la comparación usa otra fuente, la tarjeta lo dice.

Debajo, en esos mismos meses, la lista de todas las cifras de cierre que publicaron los medios, con enlace.

Las cifras salen de `data/cifras_prensa.json` (revisadas a mano) y de las notas del scraper con frases como «cerró octubre con 25 homicidios» (`publico/cierres.py`), que salen como «sin revisar» hasta que se copian al archivo.

## 4. Zonas
Casos por municipio y barrios con 3 casos o más. Los barrios con menos no se nombran.

## 5. Tendencia
Los últimos 12 meses de cada fuente. El título del gráfico dice la conclusión (por ejemplo, «Junio fue el mes con más homicidios del año»), y debajo hay un resumen en texto. El último mes incompleto se dibuja con trama.

## 6. Comparación con cifras oficiales
Registro, Policía y prensa del mismo mes. Si la Policía aún no publica el mes, se dice así, y no se pone un cero.

## 7. Limitaciones
Lista fija más las que apliquen ese mes:
- La prensa no cubre todos los casos.
- El registro y la Policía pueden diferir por fecha de corte, criterio y municipio asignado.
- Los barrios con menos de 3 casos no se nombran.
- Los datos muestran cuántos casos hubo, dónde y cuándo, pero no permiten atribuir causas.
- Cobertura parcial de prensa antes del inicio de la recolección automática.

## Pie
Descarga del informe en JSON, licencia y cita sugerida:

> Observatorio BAQ (‹año›). Informe de ‹mes› de ‹año›. Datos abiertos sobre delitos en Barranquilla y su área metropolitana. https://servicessigeduca-sudo.github.io/observatorio-baq/informes.html?p=‹AAAA-MM›
