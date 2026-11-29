# Pruebas Unitarias — Archivos complementarios

Ejemplos ejecutables para la receta [Pruebas Unitarias](https://stackpractices.com/es/recipes/unit-testing/) de StackPractices.

## Contenido

| Archivo | Lenguaje | Qué muestra |
| ------- | -------- | ----------- |
| `src/calculator.py` + `src/test_calculator.py` | Python | Funciones `add`/`divide` probadas con pytest, incluyendo tests de excepciones con `pytest.raises` y casos parametrizados con `@pytest.mark.parametrize`. |
| `src/calculator.js` + `src/calculator.test.js` | JavaScript | Las mismas funciones probadas con bloques `describe`/`test` de Jest, `expect(...).toThrow()` y `test.each` para casos en tabla. |
| `src/Calculator.java` + `src/CalculatorTest.java` | Java | Clase `Calculator` probada con métodos `@Test` de JUnit 5 y `assertThrows` para el camino de error. |

## Ejecutar

```bash
# Python (necesita pytest instalado)
cd src && pytest -q

# JavaScript (necesita jest instalado)
cd src && npx jest

# Java (necesita JUnit 5 en el classpath)
javac -cp ".:junit-platform-console-standalone.jar" src/Calculator.java src/CalculatorTest.java
```

Cada suite ejercita la misma estructura Arrange-Act-Assert en los tres frameworks, para que puedas comparar cómo expresa cada uno el mismo test.
