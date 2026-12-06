# Harness de conformidad para paths tipados flatten/unflatten

Implementaciones de referencia ejecutables y un corpus de conformidad compartido para aplanar y reconstruir datos anidados compatibles con JSON en Python, JavaScript y Java.

El punto de este companion no es la recursión. Es el contrato del path: las claves de objeto y los índices de array conservan tipos distintos, los caracteres reservados se entrecomillan, los contenedores vacíos son valores terminales explícitos, los conflictos fallan de forma visible, y la entrada profunda o cíclica se rechaza en lugar de corromper la salida.

## Qué incluye

| Archivo | Propósito |
| --- | --- |
| `conformance-corpus.json` | 22 casos compartidos con resultados esperados: lossless, error, changed, accepted o unsupported |
| `flatten.py` | Implementación de referencia Python del contrato typed-bracket |
| `flatten.js` | Implementación de referencia JavaScript/Node |
| `FlattenUtil.java` | Implementación de referencia Java |
| `test_flatten.py` | Tests del contrato en Python |
| `test-flatten.js` | Tests del contrato en JavaScript |
| `run_corpus.py` | Ejecuta la referencia Python y `flatten-dict==0.6.0` contra el corpus |
| `run-corpus.js` | Ejecuta la referencia JavaScript y `flat==6.0.1` contra el corpus |
| `RunCorpus.java` | Ejecuta la referencia Java y `json-flattener==0.18.5` contra el corpus |
| `merge_results.py` | Combina los resultados de los tres runtimes en `results.json` y `results-summary.csv` |
| `generate_matrix_svg.py` | Genera los heatmaps SVG desktop/mobile localizados que usa el artículo |
| `results.json` | Salida medida combinada de la ejecución documentada |
| `results-summary.csv` | Matriz compacta de resultados por caso |
| `conformance-console.txt` | Salida de terminal capturada de la ejecución documentada |
| `sample.json` | Payload pequeño de caso feliz usado por las demos de cada lenguaje |
| `requirements.txt` | Pin de dependencia Python |
| `package.json` | Pin de dependencia Node y scripts |
| `pom.xml` | Pins de dependencias/build Java |

## Ejecución

### Python

```bash
python -m venv .venv
source .venv/bin/activate  # Git Bash en Windows: source .venv/Scripts/activate
python -m pip install -r requirements.txt
python test_flatten.py
python run_corpus.py
```

### JavaScript

```bash
npm install
node test-flatten.js
node run-corpus.js
```

### Java

Se necesita Java 17+. Si no tienes un JDK local, usa Docker:

```bash
docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q compile
docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q exec:java -Dexec.mainClass=RunCorpus
```

En Git Bash de Windows, usa las variantes con prefijo para que MSYS no reescriba `/work` como ruta de Windows:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q compile
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/work" -w /work maven:3.9.11-eclipse-temurin-17 mvn -q exec:java -Dexec.mainClass=RunCorpus
```

### Combinar la evidencia

```bash
python merge_results.py
```

Resumen esperado de la ejecución documentada:

```text
python corpus: 34/44 implementation results match the contract
javascript corpus: 32/44 implementation results match the contract
java corpus: 38/44 implementation results match the contract
merged corpus: 104/132 implementation results match the contract
```

`conformance-console.txt` contiene la salida capturada. Las tres implementaciones de referencia pasan los 22 casos del contrato; los totales menores vienen de comparar librerías de producción cuyos defaults hacen trade-offs distintos a propósito.

## Regenerar los gráficos del artículo

```bash
python generate_matrix_svg.py --output-dir <ruta-a-stackpractices-web>/public/assets/images
```

Escribe SVGs desktop y móvil localizados:

- `flatten-unflatten-conformance-matrix.svg`
- `flatten-unflatten-conformance-matrix.es.svg`
- `flatten-unflatten-conformance-matrix-mobile.svg`
- `flatten-unflatten-conformance-matrix-mobile.es.svg`

## Fuente

- [Aplanar y Reconstruir Objetos Anidados](https://stackpractices.com/es/recipes/flatten-unflatten-objects/)
