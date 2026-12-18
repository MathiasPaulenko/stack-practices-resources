# Soft Assertions de AssertJ en JUnit5 — harness de comportamiento

Proyecto companion de la receta de StackPractices sobre soft assertions de AssertJ en JUnit5. Tiene dos capas:

1. Ejemplos verdes y copiables que muestran el uso recomendado.
2. Un harness de comportamiento intencional que verifica cómo se comportan los recolectores de AssertJ en casos límite: `assertAll()` olvidado, mezcla hard/soft, proxies personalizados, excepciones, Hamcrest, tests parametrizados, comparación recursiva y aserciones generadas.

El harness es la evidencia detrás de las matrices y salidas enlazadas desde la receta.

## Requisitos

- Java 17 o superior. La matriz registrada se produjo con Java 21.
- Python 3.10 o superior para el runner de la matriz y el generador SVG.
- No hace falta instalar Maven aparte; usa el Maven Wrapper incluido.

## Ejemplos en verde

```bash
./mvnw test
```

En Windows, ejecuta `mvnw.cmd test` si la shell no ejecuta `./mvnw` directamente.

Resultado esperado: 10 tests pasan. La ejecución normal de Surefire solo incluye clases terminadas en `Test`:

- `AssertSoftlyUserTest`: el ejemplo corto de `assertSoftly` copiado en la receta.
- `UserSoftAssertionsTest`: ejemplos más amplios de recolectores manuales, colecciones, descripciones `.as()`, comparación recursiva, extensión y `assertAll` de JUnit.
- `GeneratedSoftAssertionsTest`: ejemplos en verde que usan las aserciones generadas desde `domain.User`.

Las clases bajo `src/test/java/behavior/` terminan en `Scenario`, así que Surefire no las recoge en el build normal.

## Matriz de comportamiento

Ejecuta los escenarios intencionales con:

```bash
python run_behavior_matrix.py
```

Salida esperada:

```text
behavior matrix: 19/19 scenarios matched expected behavior; maven exit 1
```

El código de salida 1 de Maven es esperado porque la mayoría de los escenarios falla a propósito. El runner de Python comprueba cada XML de Surefire contra `behavior-scenarios.json`; el propio runner solo sale con 0 cuando el comportamiento observado coincide con la especificación.

Salidas útiles:

- `results/behavior-matrix.json`: matriz estable en formato máquina con versiones, resultado, tipo de fallo y ruta de evidencia de cada escenario.
- `results/evidence/*.txt`: texto de fallos/errores depurado desde el XML de Surefire.
- `results/generated-files.txt`: árbol de salida del assertions-generator.
- `results/soft-assertions-behavior-matrix*.svg`: matrices visuales desktop/mobile en inglés y español.

Regenera los SVG después de cambiar la matriz con:

```bash
python generate_behavior_visuals.py
```

## Matriz de versiones de AssertJ

Ejecuta los mismos escenarios intencionales contra cinco versiones de AssertJ con:

```bash
python run_version_matrix.py
```

Resumen esperado:

```text
version matrix: 5 AssertJ versions x 19 scenarios
```

La matriz usa AssertJ 3.23.1, 3.24.0, 3.25.3, 3.26.3 y 3.27.7 manteniendo fijos JUnit, Surefire, Java y el código de test. En AssertJ 3.23.1 se espera una única diferencia: `multiple-exception-assertions` se detiene como un `AssertionError` estándar en vez de agregar los dos fallos por excepciones ausentes. Desde 3.24.0 las 19 filas coinciden con el comportamiento canónico de 3.27.7.

Salidas útiles:

- `results/version-matrix.json`: matriz completa de 95 celdas en formato máquina.
- `results/version-evidence/assertj-*/multiple-exception-assertions.txt`: evidencia depurada del cambio histórico de comportamiento.
- `results/soft-assertions-version-matrix*.svg`: visuales compactos desktop/mobile en inglés y español.

Regenera esos SVG con:

```bash
python generate_version_visuals.py
```

## Estructura

- `pom.xml`: JUnit 5.12.2, AssertJ 3.27.7, Surefire 3.5.3, Hamcrest 2.2 y `assertj-assertions-generator-maven-plugin` 2.2.0 pineados.
- `src/main/java/domain/User.java`: POJO que lee el generador de aserciones.
- `src/test/java/behavior/BehaviorFixtures.java`: fixture de usuario compartido, aserción personalizada, fábrica estática y punto de entrada soft proxificado.
- `src/test/java/behavior/*Scenario.java`: un comportamiento controlado del recolector por clase.
- `run_behavior_matrix.py`: ejecución de Maven, parser del XML de Surefire, comprobador de expectativas y escritor de evidencia.
- `run_version_matrix.py`: ejecución Maven entre versiones y comprobador de la regresión histórica.
- `generate_behavior_visuals.py`: generador de la matriz SVG.
- `generate_version_visuals.py`: generador SVG compacto de la matriz de versiones.

## Notas

- El plugin assertions-generator todavía emite `javax.annotation.Generated`; `javax.annotation-api` está en scope test para Java 17+.
- `target/` es salida de build. La evidencia reproducible pensada para lectores vive en `results/`.
