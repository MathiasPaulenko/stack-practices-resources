# Hashing de contraseñas con bcrypt, Argon2id y PBKDF2

Código complementario para [Cómo hashear contraseñas de forma segura](https://stackpractices.com/es/recipes/password-hashing/).

Este directorio es un laboratorio pequeño, no solo una colección de snippets. Incluye ejemplos ejecutables en Python, Node.js y Java, vectores de verificación entre lenguajes, pruebas de casos límite, una demo de migración legacy, una matriz de benchmarks reproducible y los scripts que generan los gráficos publicados.

## Requisitos

- Python 3.11+ con `pip`
- Node.js 20+
- JDK 17+ y Maven 3.8+
- Dependencias de Python: `pip install -r requirements.txt`
- Dependencias de Node.js: `npm install`

Los artefactos medidos en `outputs/` se produjeron con Python 3.15.2, Node.js 26.13.1, OpenJDK 21.0.13.1 y Bouncy Castle 1.87 en Windows 11. Trátalos como mediciones controladas de bibliotecas en una máquina concreta, no como benchmarks universales de lenguajes.

## Archivos

| Archivo | Descripción |
| --- | --- |
| `hash_bcrypt.py` / `hash_bcrypt.js` / `HashBcrypt.java` | ejemplos de hash y verificación con bcrypt |
| `hash_argon2.py` / `hash_argon2.js` / `HashArgon2.java` | ejemplos de hash y verificación con Argon2id |
| `hash_pbkdf2.py` / `hash_pbkdf2.js` / `HashPBKDF2.java` | ejemplos con PBKDF2-HMAC-SHA-256 |
| `examples/quickstart.py` / `examples/quickstart.js` / `examples/Quickstart.java` | ejemplos copiables de las tres implementaciones por lenguaje |
| `QuickstartContract.java` | comprobaciones de contrato del quickstart Java para salts frescas, verificación e inputs malformados |
| `maven_utils.py` | resolución del ejecutable de Maven para los harnesses de Python en Windows |
| `verify_vectors.py` / `verify_vectors.js` / `VerifyVectors.java` | verificación de fixtures compartidos y vectores RFC 6070 |
| `vectors.properties` | fixtures de verificación compartidos |
| `benchmark_passwords.py` / `benchmark_passwords.js` / `BenchmarkPasswords.java` | harness de benchmark por runtime |
| `run_benchmarks.py` | ejecuta la matriz completa 3×3×3 y escribe el dataset fijado |
| `measure_argon2_concurrency.py` | mide memoria y latencia de Argon2id con verificación concurrente |
| `measure_argon2_memory_trace.py` | captura trazas de RSS con asignación, meseta y liberación en el tiempo |
| `edge_cases.py` / `edge_cases.js` / `EdgeCases.java` | pruebas del límite de 72 bytes de bcrypt, hashes malformados y comportamiento Unicode |
| `migration_demo.py` / `migration_demo.js` / `MigrationDemo.java` | demos de migración verify-then-rehash |
| `run_evidence.py` | regenera transcripts de verificación, casos límite, migración y ejemplos |
| `make_charts.py` | genera los SVG bilingües desde los JSON fijados |
| `test_password_hashing.py` | tests de regresión en Python |
| `pom.xml` | dependencias Java y configuración de ejecución |
| `requirements.txt` | dependencias de Python |
| `package.json` | dependencias de Node.js |

## Inicio rápido

### Python

```bash
pip install -r requirements.txt
python hash_bcrypt.py
python hash_argon2.py
python hash_pbkdf2.py
```

### Node.js

```bash
npm install
npm run bcrypt
npm run argon2
npm run pbkdf2
```

### Java

```bash
mvn compile
mvn exec:java -Dexec.mainClass=HashBcrypt
mvn exec:java -Dexec.mainClass=HashArgon2
mvn exec:java -Dexec.mainClass=HashPBKDF2
```

## Verificación y casos límite

Los ejemplos copiables de la página viven en `examples/` y se pueden ejecutar directamente: `python examples/quickstart.py`, `node examples/quickstart.js` o `mvn exec:java -Dexec.mainClass=Quickstart`.

```bash
python verify_vectors.py
node verify_vectors.js
mvn exec:java -Dexec.mainClass=VerifyVectors
python edge_cases.py
python -m pytest -q
```

La suite de vectores verifica los mismos hashes fixture de bcrypt y Argon2id en los tres runtimes y comprueba los vectores PBKDF2 de RFC 6070. La prueba de casos límite documenta fronteras de implementación, incluido el comportamiento de normalización Unicode. En particular: `bcrypt` 5.0.0 en Python rechaza entradas de más de 72 bytes, mientras que las implementaciones probadas de Node.js y Bouncy Castle las aceptan y reproducen la colisión clásica por truncamiento.

`run_evidence.py` ejecuta las verificaciones, ejemplos, demos de migración y pruebas de casos límite, y escribe transcripts compactos en `outputs/`.

## Benchmarks

Ejecuta la matriz completa:

```bash
python run_benchmarks.py
```

Mide tres algoritmos en tres runtimes:

- bcrypt con coste 10, 12 y 14
- Argon2id con el mínimo OWASP (`m=19 MiB, t=2, p=1`), el perfil de memoria reducida de RFC 9106 (`m=64 MiB, t=3, p=4`) y un control de 64 MiB con un solo lane
- PBKDF2-HMAC-SHA-256 con 210k, 600k y 1M iteraciones

La métrica principal es el tiempo de pared dentro del proceso por hash: mediana, p95, mínimo y máximo de siete ejecuciones después de dos warmups. El arranque del proceso queda excluido. Los resultados se escriben en `outputs/benchmark-results.json` y `outputs/benchmark-summary.csv`.

Ejecuta una celda individual cuando ajustes un solo runtime:

```bash
python benchmark_passwords.py --algorithm bcrypt --profile cost12 --output /tmp/bcrypt.json
node benchmark_passwords.js --algorithm argon2id --profile rfc-low-memory --output /tmp/argon2.json
mvn exec:java -Dexec.mainClass=BenchmarkPasswords -Dexec.args="--algorithm pbkdf2 --profile owasp-fips --output /tmp/pbkdf2.json"
```

La implementación Java usa el código bcrypt y Argon2 de Bouncy Castle, escrito en Java. Python y Node.js usan bindings nativos para bcrypt y Argon2. Compara el comportamiento de las implementaciones y el escalado de parámetros; no leas la matriz como un veredicto sobre los lenguajes.

## Concurrencia de Argon2id y gráficos

```bash
python measure_argon2_concurrency.py
python measure_argon2_memory_trace.py
python make_charts.py
```

El script de concurrencia inicia verificadores simultáneos en procesos Python nuevos, muestrea el pico de RSS cada 5 ms y escribe `outputs/argon2-concurrency.json`. El script de traza repite las mismas celdas con un muestreo objetivo de 1 ms y una cola de 40 ms tras completar, selecciona la prueba más cercana a la mediana del pico en cada celda y escribe `outputs/argon2-memory-trace.json`. El script de gráficos lee los JSON de benchmark fijados y escribe SVG de escritorio, móvil, inglés y español en `outputs/charts/`.

## Demos de migración

```bash
python migration_demo.py --output /tmp/migration-python.json
node migration_demo.js --output /tmp/migration-node.json
mvn exec:java -Dexec.mainClass=MigrationDemo -Dexec.args="--output /tmp/migration-java.json"
```

Cada demo verifica una contraseña legacy con MD5 sin salt, la rehashea con Argon2id, rechaza una contraseña incorrecta y ejecuta una verificación dummy para un usuario inexistente. El patrón es verify-then-rehash durante el login; no exige un reseteo de contraseña para todos los usuarios.
