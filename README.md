# Radar urbano · Providencia

Mapa independiente de los decretos de clausura comercial de la Municipalidad de Providencia, Chile. Permite revisar los actos y ubicar direcciones para después verificar los antecedentes en el documento municipal.

## Abrir

Clona el repositorio o descomprime el ZIP y abre `docs/index.html` en un navegador moderno. En celular usa **Ver mapa**. El sitio funciona sin conexión salvo los enlaces externos. No requiere claves, base de datos ni instalación. La copia local es una instantánea. El sitio publicado por Actions se actualiza cuando el flujo se ejecuta correctamente. Vuelve a cargar la página para consultar el último resultado.

## Actualización diaria

[Ver mapa en GitHub Pages](https://pelipelipeli-1.github.io/radar-providencia/) · [Ver ejecuciones](https://github.com/pelipelipeli-1/radar-providencia/actions)

En **Actions → Actualizar mapa de Providencia → Run workflow** puedes solicitar una nueva ejecución sobre `main`. El flujo se ejecuta también con cada push a main y a las **08:17 de Santiago** cada día. Puede haber retrasos. GitHub puede suspender la programación tras 60 días sin actividad en un repositorio público. Revisa **Actions** si la fecha de consulta queda atrás y reactiva el flujo si hace falta. [Documentación](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Criterios de lectura

- [Tabla oficial de clausuras](https://transparencia.providencia.cl/Carpeta/VerTabla/10402/1) y [CSV municipal](https://transparencia.providencia.cl/tabla/export/10402?exportType=csv). Se consideran actos con fecha desde el 1 de enero de 2026, incluido el cambio de año. El corte usa la fecha del acto, porque el campo de año puede diferir. Solo se cubre Providencia. La publicación municipal puede tener rezago.
- La prioridad indica antigüedad del decreto en Chile. Rojo para hoy y seis días anteriores, naranja para 7 a 29 días transcurridos, verde para 30 o más. El gris identifica un alzamiento vinculado sin indicación de temporalidad o parcialidad. El orden inicial usa la fecha de clausura más reciente de cada dirección. Un alzamiento no reinicia la antigüedad. Selecciona **Filtros → Sin alzamiento total vinculado** si quieres acotar la búsqueda.
- Los pines reúnen las clausuras por dirección. Si hay varias, el color prioriza el decreto más reciente que no tenga alzamiento total vinculado. Los números son conteos de decretos, no de negocios. Las fichas separan unidades y muestran el giro, el motivo resumido, la fecha, los actos vinculados y los enlaces al texto original. Se omiten propietarios y RUT. El número de días no indica urgencia legal ni necesidad de obras.
- Las vinculaciones exigen una referencia al número y año sin ambigüedad. El botón de información muestra los actos sin vincular, incluidos los de clausuras anteriores a 2026. El procesamiento automático puede omitir vínculos o confundir expresiones. Los PDF 871, 1383, 1117, 741 y la modificación 816 de 2026 se usaron para completar o precisar datos concretos del extracto. Verifica siempre la situación actual con el municipio o el local.
- Las posiciones salen del índice local de numeración de OpenStreetMap. Cuando no hay coincidencia, se interpola entre números próximos de la misma calle o se indica una referencia cercana. No representan la entrada exacta. Sin coincidencia razonable, el decreto se deja en la lista sin pin. El radio de 2 km se calcula en línea recta desde la estación Baquedano y no amplía la cobertura municipal.

## Mantenimiento

- `docs/` se publica como sitio estático. `app.js` controla filtros, fichas y prioridad. `map.js` dibuja calles, marcadores y distancias. `styles.css` contiene la presentación.
- `python scripts/update.py` usa Python 3.12 en Linux, descarga el CSV y genera `docs/datos.js`. También acepta una ruta a un CSV ya descargado. En Windows puede ser necesario `python -m pip install tzdata`. Los datos originales no se incluyen. La ejecución en Actions actualiza el artefacto publicado, sin hacer commits en el repositorio. Ante una descarga fallida o datos claramente incompletos, el despliegue se cancela y continúa disponible la última publicación correcta. Los controles de regresión usan como referencia la instantánea del repositorio.
- `python -m unittest discover -s tests -v` ejecuta las pruebas del lector. `python scripts/standalone.py` reúne todo en un HTML portátil.
- Para reconstruir la cartografía de manera opcional, instala `osmium` y `Pillow`, descarga [Santiago.osm.pbf de BBBike](https://download.bbbike.org/osm/bbbike/Santiago/Santiago.osm.pbf) y ejecuta `python scripts/cartography.py Santiago.osm.pbf`. Después ejecuta el actualizador y revisa el resultado antes de publicarlo. El flujo diario no descarga cartografía.

## Atribución

Mapa, índice de numeración y coordenadas derivadas © [OpenStreetMap y colaboradores](https://www.openstreetmap.org/copyright), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Extracto de [BBBike](https://download.bbbike.org/osm/bbbike/Santiago/). Las bases geográficas derivadas incluidas en este proyecto están disponibles bajo ODbL. Leaflet 1.9.4 bajo BSD-2-Clause y DM Sans bajo SIL OFL, con licencias en `docs/vendor/`. Los actos y documentos provienen de Transparencia Activa de la Municipalidad de Providencia. Este proyecto no representa al municipio.
