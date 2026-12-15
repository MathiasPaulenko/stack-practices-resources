# Extraer Archivos Zip de Forma Segura con Python

Este companion contiene el extractor con límites y el corpus de fixtures usado
por la receta de StackPractices:

<https://stackpractices.com/es/recipes/python-zip-file-extraction/>

## Archivos

- `safe_extract.py`: extractor con la biblioteca estándar, validaciones del
  directorio central, staging atómico y runner de la matriz de resultados.
- `tools/build_fixtures.py`: genera el corpus ZIP y el manifest SHA-256.
- `tools/render_results_chart.py`: renderiza como SVG sin dependencias la
  distribución de decisiones desde `evidence/results.json`.
- `fixtures/`: archivos pequeños para probar traversal, paths absolutos y con
  drive, entradas duplicadas, límites de tamaño y ratio, archivos anidados,
  corrupción y nombres válidos.
- `tests/test_safe_extract.py`: cuatro casos `unittest` que cubren el contrato.
- `evidence/results.json`: salida de la corrida registrada con los fixtures.
- `evidence/results-chart*.svg`: gráficos EN/ES para escritorio y móvil
  derivados de la matriz de resultados.

## Ejecución

```text
python tools/build_fixtures.py
python -m unittest discover -s tests -v
python safe_extract.py --fixtures fixtures/manifest.json --out evidence/results.json
python tools/render_results_chart.py
```

La política de los fixtures usa límites deliberadamente pequeños (`4` entradas,
`32` bytes declarados y un ratio de compresión de `50x`) para que el laboratorio
sea seguro en local. Ajusta esos valores al contrato de entrada de tu aplicación.
El extractor también cuenta los bytes leídos durante la extracción: revisar solo
los metadatos no basta para defenderse de todas las ZIP bombs.
