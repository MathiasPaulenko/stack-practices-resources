# Templating con Helm — laboratorio de renderizado

Código complementario de la receta de StackPractices
[Templating con Helm: renderiza y depura charts](https://stackpractices.com/es/recipes/kubernetes-helm-chart-templating/).

Este repositorio es un laboratorio pequeño de renderizado, no solo un chart de ejemplo. `my-chart/` es el chart copiable; `cases/` contiene inputs rotos y mutaciones de templates; `scripts/run-render-matrix.py` renderiza cada escenario y guarda stdout, stderr, códigos de salida y diffs en `evidence/`. No hace falta un cluster de Kubernetes.

## Estructura

| Ruta | Qué contiene |
|------|--------------|
| `my-chart/Chart.yaml` | Metadata del chart. La dependencia local `cache` se declara sin repository porque el subchart viene vendorizado descomprimido |
| `my-chart/values.yaml` | Defaults de réplicas, imagen, service, resources, ingress, config, cache y dominio global |
| `my-chart/values.schema.json` | Validación JSON Schema de claves requeridas, tipos, enums y rango de puertos |
| `my-chart/values/staging.yaml` | Overrides de staging |
| `my-chart/values/production.yaml` | Overrides de producción |
| `my-chart/templates/` | Deployment, Service, ConfigMap, Ingress y helpers usados por la matriz |
| `my-chart/charts/cache/` | Subchart local mínimo para probar values del padre, scope de subchart y globals |
| `cases/values/` | Values para coerción de tipos, fallos de schema, borrado con null, multi-document values y overrides de subchart |
| `cases/templates/` | Templates mutados para whitespace, output sin quote, pérdida de scope y colisión de named templates |
| `scripts/run-render-matrix.py` | Runner reproducible; copia el chart a un directorio temporal para cada escenario |
| `scripts/build-evidence-graphics.py` | Genera la comparación SVG bilingüe del resultado multi-document values desde el stdout registrado |
| `scripts/build-evidence-index.py` | Regenera `evidence/README.md` desde el CSV de la matriz y comprueba que cada artefacto enlazado existe |
| `evidence/` | Salida capturada de la corrida registrada |

El subchart `cache` está vendorizado como archivos legibles a propósito. No ejecutes `helm dependency update` en este laboratorio; la gestión de dependencias y la publicación quedan fuera del alcance de la receta.

## Ejecutar la matriz

Instala o descarga Helm y pasa uno o dos binarios al runner:

```bash
# Un binario
python scripts/run-render-matrix.py --helm /path/to/helm

# Helm 3 y Helm 4 lado a lado
python scripts/run-render-matrix.py \
  --helm3 /path/to/helm-3.22.2 \
  --helm4 /path/to/helm-4.3.3
```

En Windows, pasa la ruta completa a `helm.exe`. El runner devuelve un código distinto de cero si algún escenario produce un exit code inesperado.

## Escenarios

| Escenario | Qué demuestra |
|-----------|---------------|
| `valid-default` | El chart renderiza con sus defaults |
| `valid-production` | El override de producción renderiza las réplicas, imagen, host y dominio global esperados |
| `precedence-order` | Staging seguido de production hace ganar a production; `--set` gana al final |
| `precedence-reverse` | Invertir los mismos dos archivos hace ganar a staging |
| `merge-null-array` | `null` borra una key por defecto y los arrays se reemplazan, no se fusionan |
| `multidoc-values` | Helm 3 lee solo el primer documento YAML de un values file; Helm 4 fusiona los documentos |
| `subchart-global` | Los values del padre entran en el scope del subchart y los `global` siguen visibles ahí |
| `optional-default` | Un `LOG_LEVEL` opcional borrado cae en el default del template |
| `missing-no-guard` | Sin `default` ni `required`, el valor ausente renderiza como un escalar YAML vacío |
| `unquoted-types` | Sin `quote`, `off` renderiza como `false` y `2.0` como `2` |
| `bad-whitespace` | La indentación rota falla como error de parseo YAML antes de llegar a un cluster |
| `indent-vs-nindent` | Reemplazar `nindent` por `indent` quita la nueva línea inicial y deja un Deployment YAML inválido |
| `schema-wrong-type` | `values.schema.json` rechaza un string pasado como `service.port` |
| `schema-invalid-enum` | `values.schema.json` rechaza un `LOG_LEVEL` fuera del enum permitido |
| `schema-missing-required` | El schema rechaza una clave requerida borrada con `null` antes de ejecutar templates |
| `template-missing-required` | Sin schema, `required` falla durante la ejecución del template |
| `scope-dot-in-range` | Usar `.` en vez de `$` dentro de `range` pierde acceso al scope raíz |
| `helper-collision` | Un named template duplicado gana globalmente en la salida del padre y del subchart |

## Evidencia

- `evidence/README.md` — índice clicable de archivos stdout, stderr y diff de cada escenario.
- `evidence/render-matrix.csv` — una fila por escenario y versión de Helm, con comando, exit code, archivos, hashes y extracto de error.
- `evidence/*-stdout.txt` y `*-stderr.txt` — salida cruda de cada corrida.
- `evidence/diff-*-helm3-helm4.txt` — diffs de stdout entre Helm 3.22.2 y Helm 4.3.3.
- `evidence/lint-helm3.txt` y `lint-helm4.txt` — salida de lint; ambos pasan solo con el aviso opcional del icono del chart.
- `evidence/environment.txt` — fecha, plataforma, versión de Python y versiones exactas de Helm.
- `evidence/helm-multidoc-values-render-diff*.svg` — visualización bilingüe desktop/mobile de la única diferencia semántica de stdout, generada desde la salida registrada de Helm 3/4.

Después de repetir la matriz, regenera los artefactos derivados de evidencia con:

```bash
python scripts/build-evidence-index.py
python scripts/build-evidence-graphics.py
```

`stdout_sha256` es el hash crudo del output. `normalized_sha256` quita líneas en blanco antes de hashear porque Helm 4 emite líneas en blanco extra entre documentos renderizados; es una comparación rápida de los documentos renderizados, no un parser YAML canónico.
