# Pre-Commit Hooks — Laboratorio de evidencia

Código companion de la receta de StackPractices:  
https://stackpractices.com/es/recipes/pre-commit-hooks/

Este repositorio no es solo una colección de snippets. Contiene el harness de repositorios descartables usado para medir cómo se comportan los hooks y cuánto cuestan.

## Artefactos medidos

| Ruta | Qué contiene |
|---|---|
| Archivos Node de la raíz (`.husky/`, `package.json`, `package-lock.json`, `.lintstagedrc.cjs`) | Setup canónico de Node: husky 9, lint-staged 17, eslint 10 y prettier 3; commitlint y TypeScript son probes opcionales instalados explícitamente |
| `.pre-commit-config.yaml` | Configuración Python de pre-commit con black, flake8, mypy y gitleaks |
| `.pre-commit-local.yaml` | Hooks locales de eslint/prettier usados para benchmarkar el framework pre-commit contra los gestores Node |
| `examples/python-precommit/` | Archivo Python mínimo usado para validar la configuración de pre-commit |
| `examples/java-maven/` | Proyecto Maven/Spotless más el hook nativo de Git que lo ejecuta |
| `lefthook.yml` / `.simple-git-hooks.json` | Gestores alternativos usados en el benchmark |
| `.gitattributes` | Imposición de LF para scripts shell de hooks |

## Evidencia generada aquí

| Resultado | Contenido |
|---|---|
| `results/edge-cases.json` | Manifiesto legible por máquina de 18 escenarios reproducidos |
| `results/transcripts/*.txt` | Salida cruda de comandos para setup, edge cases y validación de artefactos |
| `results/benchmark.json` / `.csv` | Quince filas de hyperfine con tiempos crudos por corrida: sin hook más cuatro gestores con 1, 5 y 50 archivos en stage |
| `results/hook-manager-benchmark-*.svg` | Gráficos de medianas y distribución en inglés y español derivados de `benchmark.json` |
| `results/lefthook-parallel-benchmark.json` / `.csv` / `*.svg` | Benchmark separado de lefthook serial contra paralelo con checks de solo lectura |
| `results/example-validation.json` | Checks de éxito y fallo para los artefactos copiables de Python y Java |
| `visual/*.tape` | Guiones VHS versionados de la evidencia de terminal; el script de render también valida el estado final del repositorio |
| `visual/pre-commit-hooks-*.mp4` / `*-poster.webp` | Grabaciones de corridas reales de terminal para eslint fail→fix→pass, partial staging con y sin solapamiento, y el ciclo de vida de una instalación desactualizada de simple-git-hooks |

El benchmark original de gestores se midió el 2026-12-27; el benchmark paralelo se midió el 2026-12-28; la suite de edge cases se regeneró por última vez el 2026-12-29. Windows 11, Node 26.13.1, npm 11.20.0, Git 2.56.0.windows.4, Python 3.15.2 y hyperfine 2.0.0. Las versiones exactas de los paquetes quedan registradas en los manifiestos JSON.

Las pruebas nuevas cubren dos trampas de copy-paste: configs CommonJS `.js` en repositorios con `type: module`, y el ciclo de vida de simple-git-hooks en un clone fresco y después de editar la config.

## Reproducir

Prerrequisitos: Node.js, Python 3, Docker, hyperfine, VHS y ffmpeg con ffprobe. Los scripts descargan paquetes npm/Python fijados y, para la prueba directa de gitleaks, el binario v8.30.1 también fijado.

```bash
python scripts/run_edge_cases.py
python scripts/run_benchmark.py
python scripts/render_benchmark_chart.py
python scripts/render_benchmark_distribution.py
python scripts/run_lefthook_parallel_benchmark.py
python scripts/render_lefthook_parallel_chart.py
python scripts/run_example_validation.py
python scripts/render_visual_evidence.py
```

Los benchmarks tardan varios minutos porque usan una observación cold, dos calentamientos y siete commits medidos para cada combinación de gestor/modo y cantidad de archivos. Todo lo descartable se escribe en `scratch/`; la evidencia publicada queda en `results/` y `visual/`.

## Cómo leer los números

Las filas `no-hook` miden un `git commit` normal con los hooks deshabilitados. Las demás filas miden el tiempo total del commit cuando la misma carga de eslint/prettier pasa por cada gestor. Interpreta la diferencia como el costo de esa carga exacta en esta máquina, no como una constante universal. Otro linter, otro tamaño de repo u otro sistema operativo puede mover los números absolutos.

La clave parecida a AWS del fixture de gitleaks es sintética. Existe solo para demostrar que el escaneo de secretos en stage termina con código distinto de cero.

## Licencia

MIT — úsalo bajo tu propia responsabilidad en tus proyectos.
