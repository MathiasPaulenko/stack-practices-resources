# Optimización de Multi-Stage Builds en Docker — Archivos complementarios

Dockerfiles ejecutables y scripts de benchmark para la receta en
[stackpractices.com](https://stackpractices.com/es/recipes/docker-multi-stage-build-optimization/).

## Qué hay aquí

- `Dockerfile.node` — build de Node.js con dependencias primero, esbuild, `node_modules` solo de producción, runtime no root y cache mounts de npm.
- `Dockerfile.python` — dependencias de Python instaladas con `pip --target` y copiadas a un runtime slim sin romper symlinks de venv.
- `Dockerfile.go-optimized` — binario estático de Go sobre `scratch`, con certificados CA, UID numérico no root y `-buildvcs=false`. El sufijo evita la trampa de `Dockerfile.go`: dentro del contexto, Go trataría ese nombre como fuente.
- `Dockerfile.java` — resolución de dependencias de Gradle antes de copiar el código, jar de Spring Boot y runtime Temurin JRE pequeño con un usuario creado.
- `benchmarks/` — variantes baseline, naive, ordenada y cache-mount, además del script de medición y los resultados versionados.
- `failure-receipts/` — salidas capturadas de los fallos de runtime/build explicados en la receta.
- `verify-size.sh` — comparación rápida de humo con Go; la matriz completa la produce el script Python.
- `extras/` — ejemplos tangenciales (etapas de test, multi-arquitectura, Rust y una ilustración separada de cache mounts) que no forman parte de la matriz medida.

La página muestra los cuatro Dockerfiles raíz byte a byte. El script de benchmark usa esos mismos archivos para las filas `cachemount`, no copias reescritas para el artículo.

## Ejecutar una imagen optimizada

```bash
docker build -f Dockerfile.go-optimized -t msopt:go-optimized .
docker run --rm -p 8080:8080 msopt:go-optimized
```

Después haz una petición a `/` en el puerto mapeado. Hay archivos equivalentes para Node (`3000`), Python (`8000`) y Java (`8080`), pero cada uno necesita sus propios archivos de proyecto de este directorio.

## Reproducir la matriz

```bash
python benchmarks/measure_builds.py --clean-cache-mounts
```

El script:

1. Usa un builder buildx dedicado de tipo `docker-container` llamado `stackp-msopt-bench`; no limpia la caché normal de tu builder de Docker.
2. Precalienta las imágenes base para que los builds fríos midan trabajo del proyecto y no la primera descarga de la base.
3. Construye cuatro variantes por runtime: baseline single-stage, multi-stage mal ordenado, multi-stage con dependencias primero y `.dockerignore`, y el Dockerfile raíz con cache mounts.
4. Mide bytes de imagen, transferencia comprimida del contexto, build frío, rebuild tras un cambio solo de código y rebuild tras editar el manifiesto de dependencias.
5. Ejecuta cada imagen y comprueba que el servicio demo devuelve `ok`.
6. Escribe `benchmarks/results/build-matrix.json`, `build-matrix.csv` e `image-inventory.txt`.

Cada contexto recibe ruido sintético determinista de repositorio: un pack `.git` falso de 12 MiB y 1 MiB de cobertura. Es deliberado. Hace visible el coste de no tener `.dockerignore` sin commitear basura binaria al repositorio.

Cada corrida escribe además un `benchmark-run-salt.txt` único en el contexto. Sin él, el fixture determinista produce contextos byte-idénticos entre corridas y la caché content-addressed de BuildKit convierte los rebuilds de una segunda corrida en no-ops — los tiempos medirían reuso de caché, no trabajo. La sal son unos pocos bytes; no cambia los tamaños de imagen y nunca llega a las imágenes finales.

Subconjuntos útiles mientras iteras:

```bash
python benchmarks/measure_builds.py --languages go --clean-cache-mounts
python benchmarks/measure_builds.py --languages node --variants baseline cachemount
```

`--clean` recrea el builder dedicado por completo. Normalmente no hace falta; `--clean-cache-mounts` solo elimina los registros de cache mounts dentro del builder dedicado antes de medir.

## Regenerar los gráficos

```bash
python benchmarks/render_size_chart.py
python benchmarks/render_rebuild_chart.py
```

Ambos leen `benchmarks/results/build-matrix.json` y regeneran los SVG en inglés y español, en tamaño desktop y móvil: `build-size-context*.svg` para tamaño de imagen y contexto, `build-rebuild-times*.svg` para los tiempos de rebuild. La fecha de medición del pie del SVG sale del dataset, no de la fecha actual del renderer.

## Capturar los logs de rebuild

```bash
python benchmarks/capture_rebuild_logs.py
```

Reejecuta los builds naive y dependency-first de cada runtime y escribe dos logs por variante en `benchmarks/results/rebuild-excerpts/`: el build en frío, cuyas líneas `transferring context` son la procedencia de la columna contextBytes, y el rebuild tras editar código, que muestra si el paso de dependencias vuelve como `CACHED` o se reejecuta. El script aborta si un excerpt ordered no muestra el paso cacheado o uno naive sí lo muestra, para que los excerpts no puedan dejar de discriminar en silencio. No modifica `build-matrix.json`.

## Reproducir los comprobantes de fallos

```bash
python benchmarks/reproduce_failures.py
```

Construye fixtures pequeños y captura la salida exacta de estos fallos:

- `USER temurin` en `eclipse-temurin:21-jre-alpine`, donde esa cuenta no existe.
- Copiar un venv de Python a distroless, donde el symlink del intérprete apunta al builder.
- Ejecutar un binario Go enlazado dinámicamente sobre `scratch`.
- Dejar que Go incruste datos de VCS tras copiar metadatos `.git` corruptos al builder, sin `-buildvcs=false`.

Los archivos de texto generados quedan en `failure-receipts/`.
