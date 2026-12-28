# Principios SOLID — Recursos complementarios

Dos laboratorios reproducibles detrás de la guía
[Principios SOLID, medidos](https://stackpractices.com/es/guides/solid-principles-guide/)
([English version](README.md)).

Ambos laboratorios ponen a prueba la misma pregunta honesta: ¿los principios
SOLID realmente reducen el coste del cambio?, ¿y puede un pipeline de CI
realmente hacerlos cumplir? La respuesta que dan los datos es "a veces sí, a
veces no" — y los laboratorios existen para que puedas comprobar los números
por tu cuenta en lugar de creerle a nadie.

## Qué hay dentro

| Directorio | Qué mide | Artefacto de resultados |
| --- | --- | --- |
| `change-lab/` | Coste de tres peticiones de cambio realistas en un servicio de checkout acoplado vs uno guiado por SOLID — archivos tocados, líneas modificadas/añadidas — en Python, Java y TypeScript | `change-lab/results/change-cost-matrix.json` |
| `ci-lab/` | Qué violaciones de principios detecta tooling real de CI (import-linter, ArchUnit, dependency-cruiser, compiladores, contract tests) y cuáles no | `ci-lab/results/ci-detection-matrix.json` |
| `viz/` | Script que genera las figuras de la guía a partir de los datos | `viz/out/*.svg` |

Cada ejecución de herramienta queda capturada verbatim en `change-lab/outputs/`
y `ci-lab/outputs/` — esos transcripts son la evidencia detrás de la guía.
El diff unificado de cada archivo que un escenario modifica se publica por celda en
`change-lab/results/diffs/`, para poder auditar los recuentos línea a línea.

## Requisitos

- Python 3.11+ con `pip install import-linter pytest`
- Un JDK 17+ (`javac` y `java` en el PATH)
- Node.js 20+

Las dependencias Java (ArchUnit, JUnit) están commiteadas en `ci-lab/java/lib/`
así que no hace falta instalar Maven ni Gradle. El tooling de TypeScript se
instala con `npm ci` dentro de `ci-lab/typescript/`.

## Cómo ejecutar los laboratorios

Un solo comando corre todo y sale con error si alguna celda falla:

```bash
python verify.py
```

O ejecuta cada harness por separado:

```bash
python change-lab/harness/run_change_lab.py
python ci-lab/harness/run_ci_lab.py
```

Los harnesses copian cada baseline a un directorio temporal, aplican el overlay
del escenario (o la muestra violatoria), corren la verificación y miden el diff
contra el baseline intacto. Nada se mide in-place, así que las fuentes
commiteadas son siempre el estado "antes".

## La versión corta de lo que muestran los datos

- El coste base es real: la variante guiada por SOLID arranca con 2–3× las
  líneas no vacías de la acoplada en los tres lenguajes.
- Algunos cambios son dramáticamente más baratos en la variante SOLID —
  previsualizar totales sin efectos secundarios cuesta 0 líneas contra 9–14,
  porque el pricing ya era puro.
- Algunos cambios son más baratos pero no gratis — añadir un tipo de descuento
  o un canal de notificación implica editar el composition root más añadir
  archivos, contra editar una god-class.
- CI puede hacer cumplir la dirección de dependencias (DIP) de forma fiable en
  los tres ecosistemas. No puede detectar violaciones de SRP u OCP con las
  herramientas mainstream probadas. LSP es invisible para los compiladores pero
  los contract tests lo atrapan barato. ISP es parcialmente visible para los
  typecheckers estáticos en Java/TypeScript, invisible en Python.

Lee la guía para el análisis completo, incluyendo qué dice la evidencia
empírica externa y cuándo los principios no valen lo que cuestan.
