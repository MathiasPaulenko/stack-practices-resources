# Guía de migración de monolito a microservicios — repositorio companion de evidencia

Este repositorio es el paquete de evidencia detrás de la guía de
StackPractices *De monolito a microservicios: elegir el primer seam con
evidencia*. La guía no pide confiar en una historia genérica de migración.
Su ejemplo medido sale de ejecutar los scripts de este repositorio contra
un monolito open source real.

## Qué contiene

### 1. Un análisis de seams reproducible sobre NetBox

`analysis/analyze_netbox_seams.py` lee NetBox en el commit pineado
`f0c1444a0e4d820a9e6805bbb766aed3d6fcda20` y mide la ventana de doce meses
que termina el 2026-12-29:

- 1.630 commits en la ventana del repositorio completo;
- 582 edges contados de imports estáticos entre módulos;
- 83 edges contados de relaciones de modelos Django entre módulos;
- siete módulos de dominio puntuados como candidatos de extracción;
- cuatro módulos de plataforma medidos pero excluidos deliberadamente del
  ranking de extracción.

NetBox es una aplicación Django pública y mantenida activamente. Sirve como
sujeto de medición porque sus límites de apps son explícitos. El análisis
**no** afirma que NetBox debería adoptar microservicios.

Para reproducirlo:

```bash
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/MathiasPaulenko/stack-practices-resources.git companion
cd companion
git sparse-checkout set resources/guides/architecture/monolith-to-microservices-migration-guide
cd resources/guides/architecture/monolith-to-microservices-migration-guide
python -m pip install -r requirements.txt
git clone --filter=blob:none --single-branch --branch main \
  https://github.com/netbox-community/netbox.git .cache/netbox
git -C .cache/netbox checkout f0c1444a0e4d820a9e6805bbb766aed3d6fcda20
python analysis/analyze_netbox_seams.py --repo .cache/netbox --out results
python analysis/render_figures.py
```

El inventario de módulos y el juicio de roles están en
`analysis/netbox-modules.yml`. Las reglas exactas de conteo, el modelo de
scoring y los caveats están en `results/methodology.md`.

### 2. Datasets crudos

`results/` contiene los artefactos CSV y JSON citados en la guía:

| Artefacto | Qué contiene |
|---|---|
| `netbox-import-edges.csv` | cada edge de import entre módulos, con archivo, línea y superficie importada |
| `netbox-edge-layers.csv` | contactos de imports entrantes y salientes por módulo y superficie |
| `netbox-data-edges.csv` | cada edge de relación de modelos Django, con archivo y línea |
| `netbox-seam-metrics.csv` / `.json` | métricas crudas por módulo, decisiones de rol, scores y procedencia |
| `netbox-sensitivity.csv` | rankings bajo cinco esquemas de pesos de fricción |
| `validation-sample.csv` | muestra determinista para validación manual |
| `analysis-run-20261229.txt` | resumen compacto de la ejecución |
| `methodology.md` | reglas de medición y scoring |
| `validation-notes.md` | resultados de la revisión de muestra y límites de precisión |
| `evidence-notes.md` | afirmaciones de casos externos mapeadas a fuentes |

Ranking principal, medido el 2026-12-29:

| Rank | Módulo | Score | Por qué cae ahí |
|---:|---|---:|---|
| 1 | circuits | 58,6 | presión media, acoplamiento comparativamente bajo |
| 2 | virtualization | 52,6 | presión moderada, cohesión más débil y muchos imports salientes |
| 3 | ipam | 52,5 | presión alta, pero acoplamiento entrante amplio |
| 4 | wireless | 48,7 | menor fricción, menor presión |
| 5 | dcim | 45,2 | mayor presión, mayor fricción |
| 6 | vpn | 45,1 | menor fricción, baja presión |
| 7 | tenancy | 23,9 | cohesionado pero muy dependido |

El hallazgo importante no es el orden en sí. Es que el módulo más caliente
(`dcim`, 362 commits que lo tocan) no es la primera extracción más segura,
mientras que el módulo pequeño más cohesionado (`tenancy`) es una
dependencia compartida, no un primer servicio limpio.

### 3. Análisis de sensibilidad

`results/netbox-sensitivity.csv` aumenta cada componente de fricción un 20%,
renormaliza y añade una variante con pesos iguales. `circuits` sigue primero
en las cinco variantes. `virtualization` e `ipam` intercambian segundo y
tercer puesto, y `dcim` entra en el top tres con pesos iguales. El ranking
es una forma de abrir la conversación, no un oráculo.

### 4. Figuras

`analysis/render_figures.py` renderiza los gráficos SVG publicados en la
guía desde los artefactos generados. Escribe variantes desktop/móvil en
inglés y español en `results/figures/`:

- `monolith-microservices-extraction-landscape*.svg` — presión de cambio
  frente a fricción de acoplamiento.
- `monolith-microservices-dependency-edges*.svg` — mayores puentes de
  dependencia no dirigidos entre módulos candidatos.
- `monolith-microservices-edge-layers*.svg` — composición de contactos de
  imports salientes y entrantes por superficie importada.

### 5. Worksheets

`worksheets/extraction-seam-scorecard.md` es el artefacto en blanco que los
lectores pueden copiar en su propio taller de migración.
`worksheets/netbox-scorecard-filled.md` es la misma worksheet completada con
los datos medidos de NetBox, incluidos los puntos donde el análisis estático
no basta para decidir.

## Validación

La muestra determinista contiene 20 edges de imports y 10 edges de datos.
Cada fila muestreada se revisó manualmente contra el fuente pineado de
NetBox el 2026-12-30: 20/20 filas de imports y 10/10 filas de datos
coincidieron con el archivo, la línea y el target registrados. Ver
`results/validation-notes.md` para ejemplos y límites. La exclusión de
archivos de test y la clasificación por superficie tienen una pequeña suite
de tests de stdlib:

```bash
python -m unittest analysis/test_analyze_netbox_seams.py
```

## Requisitos

Python 3.11+ con los paquetes de `requirements.txt`; Git para clonar el
repositorio pineado de NetBox. Medido en Windows 11 con Python 3.15.2,
PyYAML 6.0.5 y matplotlib 3.11.2. Los scripts no usan APIs específicas de
plataforma.

## Nota de licencia

Este companion contiene mediciones y pequeñas referencias a ubicaciones del
código de NetBox, no una copia de NetBox. NetBox está disponible en
[`netbox-community/netbox`](https://github.com/netbox-community/netbox).
