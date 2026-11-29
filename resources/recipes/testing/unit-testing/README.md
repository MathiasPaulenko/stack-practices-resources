# Unit Testing — Companion Files

Runnable examples for the [Unit Testing](https://stackpractices.com/recipes/unit-testing/) recipe on StackPractices.

## Contents

| File | Language | What it shows |
| ---- | -------- | ------------- |
| `src/calculator.py` + `src/test_calculator.py` | Python | `add`/`divide` functions tested with pytest, including exception testing via `pytest.raises` and parametrized cases via `@pytest.mark.parametrize`. |
| `src/calculator.js` + `src/calculator.test.js` | JavaScript | Same functions tested with Jest `describe`/`test` blocks, `expect(...).toThrow()`, and `test.each` for table-driven cases. |
| `src/Calculator.java` + `src/CalculatorTest.java` | Java | `Calculator` class tested with JUnit 5 `@Test` methods and `assertThrows` for the error path. |

## Run

```bash
# Python (needs pytest installed)
cd src && pytest -q

# JavaScript (needs jest installed)
cd src && npx jest

# Java (needs JUnit 5 on the classpath)
javac -cp ".:junit-platform-console-standalone.jar" src/Calculator.java src/CalculatorTest.java
```

Each suite exercises the same Arrange-Act-Assert structure across all three frameworks, so you can compare how each one expresses the same test.
