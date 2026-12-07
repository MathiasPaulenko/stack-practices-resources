# Runbook de Migración de Datos — Recursos Complementarios

Archivos complementarios de la [Plantilla de Runbook de Migración de Datos](https://stackpractices.com/es/docs/data-migration-runbook-template/) en StackPractices.com.

## Qué incluye

| Archivo | Formato | Descripción |
|---------|---------|-------------|
| `migration-runbook.md` | Markdown | Runbook en blanco: cabecera con responsables y deadline de rollback, captura de baseline, puerta de decisión del dry run, tabla de ejecución, validación y rollback |
| `example-filled.md` | Markdown | El mismo runbook rellenado de principio a fin para una migración realista de 80 GB PostgreSQL 14 → 16, con estimaciones, tiempos reales y evidencia |
| `validate-migration.sh` | Bash | Comparación de conteos de filas entre bases de datos PostgreSQL origen y destino, tabla por tabla |
| `bench-dump-restore.sh` | Bash + Docker | Benchmark reproducible: mide tiempos de `pg_dump`/`pg_restore` a tres escalas con paralelismo de restore 1/2/4/8 |
| `corruption-lab.sh` | Bash + Docker | Experimento de capas de validación: inyecta seis corrupciones controladas (truncamiento, mojibake, desplazamiento de tz, pérdida de precisión, NULLs, filas eliminadas) y mide qué capa detecta cuál — escribe `results/corruption-matrix.json` |
| `bench-results.csv` | CSV | Las mediciones detrás de los tiempos publicados en StackPractices, con notas de hardware y metodología abajo |

## Inicio rápido

### 1. Copia el runbook

```bash
cp migration-runbook.md oncall/migrations/$(date +%Y-%m-%d)-mi-migracion.md
```

Rellena cada hueco `______`: hostnames, conteos de filas, umbrales, responsables y el registro de decisión. Si no tienes claro cómo se ve un runbook rellenado, lee primero `example-filled.md` — es el mismo archivo completado para un escenario realista.

### 2. Ejecuta el script de validación

```bash
export DB_NAME=mydb DB_USER=readonly
export TABLES="orders users payments"

./validate-migration.sh \
  --source source.db.internal \
  --target target.db.internal
```

El script imprime una comparación por tabla y sale con código distinto de cero si algún conteo no coincide — intégralo en los pasos del dry run y de la validación post-migración.

### 3. Reproduce el benchmark

```bash
bash bench-dump-restore.sh
```

Solo necesitas Docker: el script levanta un contenedor desechable `postgres:16`, genera un dataset de 4 tablas a tres escalas (~0,25 / ~1 / ~3 GiB), mide `pg_dump` (formato custom en serie, formato directorio `-j1`/`-j4`/`-j8`) y `pg_restore -j1/2/4/8`, escribe `bench-results.csv` y elimina el contenedor. Cuenta con 20-30 minutos según el hardware.

### 4. Reproduce el lab de corrupción

```bash
bash corruption-lab.sh
```

~2 minutos, solo Docker. Construye una tabla origen de 500 filas (UTF-8 multibyte, timestamptz, numéricos), la copia con una corrupción controlada por variante y mide la detección por capa de validación. Salida: `results/corruption-matrix.json`. La matriz medida detrás de la sección de validación está commiteada en `results/` — re-ejecuta para verificar en tu propio hardware.

## Mediciones publicadas (2026-12-07)

Hardware y metodología, para que juzgues cómo se trasladan a los tuyos:

- AMD Ryzen 9 9950X3D (16C/32T), 62 GB RAM, SSD NVMe local, PostgreSQL 16 en Docker sobre Windows/WSL2
- Schema multi-tabla (customers, orders, order_items, payments) con índices secundarios — `pg_restore` paraleliza por tabla/índice, así que una prueba de una sola tabla subestimaría la aceleración paralela
- Los datos son filas tipo operacionales moderadamente compresibles; datos muy compresibles o cargados de binarios moverían los números

| Escala | Tamaño | Dump `-Fc` (serie) | Restore `-j1` | `-j2` | `-j4` | `-j8` |
|---|---|---|---|---|---|---|
| small (2,05M filas) | 0,24 GiB | 8,4 s | 3,6 s | 2,0 s | 1,8 s | 1,8 s |
| medium (8,2M filas) | 0,97 GiB | 34,4 s | 17,1 s | 8,1 s | 7,2 s | 7,1 s |
| large (24,6M filas) | 2,91 GiB | 106,3 s | 46,3 s | 25,4 s | 22,8 s | 22,0 s |

Dump paralelo sobre el dataset large (formato directorio `-Fd`, el único formato de `pg_dump` que soporta `-j`): 73,2 s a `-j1`, 34,1 s a `-j4`, 34,3 s a `-j8` — la misma historia de saturación que el restore.

Los números absolutos dependen del hardware; lo que se traslada es la forma: el dump comprimido en serie está ligado a CPU y es lento (~30 MiB/s aquí), el restore paralelo satura pronto, y los dumps comprimidos se encogen ~5x. Consulta el [análisis completo en StackPractices](https://stackpractices.com/es/docs/data-migration-runbook-template/).

## Ensaya antes de producción

1. Ejecuta la sección de dry run contra una copia de staging a escala de producción.
2. Registra las duraciones reales en el runbook — se convierten en la línea base de la próxima estimación.
3. Ensaya los pasos de rollback al menos una vez antes de la ventana de producción.
