# Patrón Visitor — Código complementario

Ejemplos ejecutables y artefactos de investigación para el recurso
[Patrón Visitor](https://stackpractices.com/es/patterns/visitor-pattern/)
de StackPractices.

Este repositorio no es solo una demo de `accept()`. Contiene el experimento de compilador y las mediciones de la interfaz JDK usadas por el artículo.

## Archivos

| Archivo | Descripción |
|------|-------------|
| `visitor_pattern.py` | AST de expresiones (`Number`/`Add`/`Mul`) con double dispatch clásico mediante `accept()` y visitors de evaluación, impresión y conteo |
| `visitor-pattern.ts` | La misma implementación clásica de Visitor en TypeScript con una interfaz genérica `ExprVisitor<R>` |
| `visitor-like.ts` | Recorrido pequeño con objeto visitor donde el walker controla la recursión, parecido en forma a los handlers de ESLint/Babel |
| `run_experiment.py` | Compila versiones base, rotas y corregidas del mismo AST como Visitor clásico y como unión discriminada |
| `jdk_treevisitor_methods.py` | Descarga la documentación Oracle de `TreeVisitor` y cuenta métodos `visitX` únicos por versión del JDK |
| `experiment/` | Fixtures TypeScript usados por el experimento de compilador |
| `outputs/jdk-treevisitor-methods.json` | Conteos medidos de métodos JDK, metodología, URLs fuente y fecha de extracción |
| `outputs/experiment-summary.json` | Resumen legible por máquina del experimento de compilador |
| `outputs/*-tsc.txt` | Salida cruda de `tsc` para cada caso del experimento |

## Requisitos

- Python 3.10+ para el ejemplo Python y el runner del experimento
- Node.js y npm para los fixtures TypeScript
- Acceso a internet solo si quieres regenerar los conteos de la documentación JDK

## Ejecutarlo

```bash
npm install
npm test
```

`npm test` typechequea los archivos TypeScript válidos, compila y ejecuta los dos ejemplos TypeScript, ejecuta el ejemplo Python y repite el experimento de compilador.

Para ejecutar piezas individuales:

```bash
python visitor_pattern.py
npm run run:ts
python run_experiment.py
python jdk_treevisitor_methods.py
```

## Qué muestra el experimento

Los fixtures `add-node-unpatched` añaden un tipo de nodo `Sub` sin actualizar las tres operaciones existentes. TypeScript 5.9.3 produjo:

| Caso | errores con Visitor clásico | errores con unión discriminada |
|---|---:|---:|
| baseline | 0 | 0 |
| add-node-unpatched | 12 | 3 |
| add-node-patched | 0 | 0 |

Ambos estilos de implementación detectan los casos ausentes en compile time. La diferencia útil está en dónde caen los diagnósticos: Visitor clásico reporta implementaciones `visitSub` ausentes y después produce cascada en las llamadas recursivas `accept(this)`; la unión reporta directamente el `SubExpr` sin manejar en cada llamada exhaustiva a `assertNever`.

El dataset JDK cuenta métodos `visitX` únicos en la documentación Oracle de `TreeVisitor`. El 2026-12-05 los conteos fueron 53 para JDK 8, 60 para JDK 11, 66 para JDK 17, 69 para JDK 21 y 68 para JDK 26. El conteo es una medida del tamaño de la interfaz, no un conteo de tipos de nodo del lenguaje Java.
