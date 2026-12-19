# Patrón Interpreter — Código complementario

Implementaciones ejecutables y experimentos de fallo que acompañan a [Patrón Interpreter](https://stackpractices.com/es/patterns/interpreter-pattern/) en StackPractices.

## Archivos

| Archivo | Lenguaje | Qué muestra |
|---------|----------|-------------|
| `interpreter_pattern.py` | Python | AST de expresiones aritméticas (`Number`, `Variable`, `Add`, `Subtract`) evaluado contra un diccionario de contexto |
| `interpreter-pattern.js` | JavaScript | El mismo lenguaje aritmético con clases y valores por defecto mediante `??` |
| `InterpreterPattern.java` | Java | El mismo lenguaje aritmético como una única clase compilable |
| `config-dsl.ts` | TypeScript | Un mini-lenguaje de comandos (`SET`/`GET`/`DEL`) con un parser artesanal que produce un `SequenceExpression` |
| `failure_matrix.py` | Python | Variables ausentes, precedencia invertida, tipos incompatibles, lookup de contexto y sondas de fallo por recursión |
| `failure-matrix.js` | JavaScript | La misma matriz de fallos, incluida la fuga por la cadena de prototipos a través de `constructor` |
| `FailureMatrix.java` | Java | La misma matriz de fallos con un contexto tipado `Map<String, Double>` |
| `TypeMismatchBroken.java` | Java | Archivo intencionadamente inválido usado para capturar el rechazo de tipos de javac en compilación |
| `verify.py` | Python | Ejecuta todos los ejemplos, verifica las salidas estables y regenera `outputs/failure-matrix.txt` |
| `generate_pipeline_map.py` | Python | Genera los SVG localizados desktop/mobile del pipeline usados por el artículo |
| `generate_recursion_ladder.py` | Python | Genera los SVG localizados desktop/mobile de la escalera de recursión desde el JSON medido |
| `outputs/failure-matrix.txt` | Evidencia | Salidas registradas de la matriz de fallos en el entorno documentado |
| `outputs/recursion-depth-ladder.json` | Evidencia | Resultados machine-readable de la sonda de recursión por profundidad, con entorno y fecha de medición |

## Ejecutarlo todo

```bash
python verify.py
```

El verificador comprueba los ejemplos aritméticos (`8`, `8`, `8.0`), ejecuta el DSL de configuración con `tsx`, corre la matriz de fallos en los tres lenguajes, compila `TypeMismatchBroken.java` esperando un error de tipos, reescribe `outputs/failure-matrix.txt` con la corrida actual y escribe el dataset de recursión por profundidad en `outputs/recursion-depth-ladder.json`.

## Ejecutar ejemplos individuales

```bash
python interpreter_pattern.py        # 8
node interpreter-pattern.js          # 8
javac InterpreterPattern.java && java InterpreterPattern   # 8.0
npx tsx config-dsl.ts                # líneas OK/OK/Alice/OK
```

Para regenerar los diagramas del artículo, pasa explícitamente el directorio de assets web:

```bash
python generate_pipeline_map.py /path/to/stack-practices-web/public/assets/images
python generate_recursion_ladder.py /path/to/stack-practices-web/public/assets/images
```

Las filas de recursión informan cada resultado dentro de una escalera fija de profundidades (100, 500, 1000, ... 32000 nodos `Add` anidados) y después la primera sonda fallida. La escalera es una sonda de robustez, no un límite portable de pila ni una comparación de velocidad. Demuestra el comportamiento de fallo en el entorno registrado; los umbrales exactos varían con la versión del runtime, la configuración del stack y el estado del proceso.

Requiere Python 3.10+, Node 20+, un JDK y acceso a red la primera vez que `npx` resuelve `tsx`.
