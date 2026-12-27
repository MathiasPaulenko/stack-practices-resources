# Guía de Domain-Driven Design — repositorio companion de evidencia

Este repositorio es el paquete de evidencia detrás de la guía de
StackPractices *Domain-Driven Design, medido*. Nada aquí es ilustrativo:
cada número que la guía cita sale de ejecutar los scripts de este repo.

## Qué contiene

### 1. El agregado canónico, en tres lenguajes

Un agregado `Order` deliberadamente ordinario —pedidos, líneas, dinero,
ciclo confirmar/cancelar— implementado byte a byte igual en Python
(`python/order_aggregate.py`), Java (`java/OrderAggregate.java`) y
JavaScript (`javascript/order-aggregate.js`). Cada implementación trae
una suite de tests que viola a propósito cada invariante documentado:

| Suite | Comando | Resultado 2026-12-27 |
|---|---|---|
| Python (pytest) | `cd python && python -m pytest test_order_aggregate.py -v` | 16/16 pasados |
| Java (JUnit 5) | ver abajo | 15/15 pasados |
| JavaScript (node:test) | `cd javascript && node --test order-aggregate.test.js` | 16/16 pasados |

Java no necesita herramienta de build: descarga
`junit-platform-console-standalone.jar` de Maven Central y luego:

```bash
cd java
mkdir out && javac -d out -cp ruta/al/junit-platform-console-standalone.jar OrderAggregate.java OrderAggregateTest.java
java -jar ruta/al/junit-platform-console-standalone.jar execute -cp out --scan-classpath
```

Transcripts completos con versiones: `results/test-run-20261227.txt`.

### 2. Mutation testing de la suite de invariantes

`mutation/run_mutation.py` aplica 15 mutantes escritos a mano sobre el
agregado Python —cada uno mapeado 1:1 a un invariante documentado— y
ejecuta la suite contra cada uno. Resultado: **12/15 matados, 80% de
mutation score, 3 supervivientes** (`results/mutation-20261227.txt`),
incluido un hallazgo real: el guard de pedido vacío es parcialmente
redundante con el guard de total positivo, y la suite no distingue qué
guard disparó.

Por qué mutantes a mano: mutmut 3.x no puede parsear fuentes de Python
3.15 (su generador basado en parso muere de forma reproducible). El
harness curado además es pedagógicamente mejor: cada mutante es un
experimento etiquetado, no una aplicación anónima de operadores.

```bash
python mutation/run_mutation.py
```

### 3. El estudio de corpus

`corpus/repos.yml` pinea seis implementaciones de referencia DDD públicas
(dotnet/eShop, kgrzybek/modular-monolith-with-ddd, citerus/dddsample-core,
VaughnVernon/IDDD_Samples, Sairyss/domain-driven-hexagon,
cosmicpython/code) a commits exactos. `corpus/analyze.py` no clona nada
por sí mismo — clona los seis repos en cualquier carpeta en sus commits
pineados (usando los nombres de `clone_dir`) y ejecuta:

```bash
python corpus/analyze.py --repos-root <esa carpeta> --out results/corpus-YYYYMMDD.csv
```

Produce los números de `results/corpus-20261227.csv`: cuánto de cada
repo es código de dominio (2,9%–56,0%) y cuánto de su testing ejercita
la capa de dominio (0%–47,2%). Criterios de selección, reglas de
codificación y caveats: `results/methodology.md`.

### 4. Figuras

`figures/render_corpus_figures.py` renderiza los gráficos SVG publicados
en la guía (desktop/móvil, EN/ES) desde el CSV. Requiere matplotlib.

### 5. La checklist de revisión

`checklist/domain-model-review.md` es el artefacto en blanco que la guía
ofrece para copiar. `checklist/domain-model-review-filled.md` es la misma
checklist aplicada al agregado de este propio repositorio —incluidas las
preguntas que no pasa.

### 6. Notas de evidencia

`results/evidence-notes.md` mapea cada fuente externa (arXiv:2607.06471,
arXiv:2606.23984, el reporte industrial de Springer 2023, el paper de
Evans sobre legacy) a las afirmaciones concretas de la guía que respalda.

## Requisitos

Python 3.11+ con pytest (ver `requirements.txt`; matplotlib solo para
las figuras), un JDK 21+ para la suite Java, Node.js 20+ para la suite
JavaScript. Desarrollado y medido en Windows 11 con Python 3.15.2,
OpenJDK 21.0.13, Node.js 26.13.1 — nada aquí es específico de plataforma.
