# Patrón Value Object — ejemplos del companion

Esta carpeta contiene ejemplos ejecutables para el patrón de StackPractices
[Patrón Value Object](https://stackpractices.com/es/patterns/value-object-pattern/).

## Archivos

| Archivo | Descripción |
| --- | --- |
| `value_objects.py` | Versiones en Python con `dataclass(frozen=True)` de `EmailAddress` y `Money` |
| `value_objects.mjs` | Versiones en Node.js sin dependencias, con `Object.freeze()` y `equals()` |
| `src/main/java/ValueObjects.java` | Versiones en Java con `record` — inmutabilidad y `equals`/`hashCode` gratis |
| `pom.xml` | Proyecto Maven para el ejemplo en Java |
| `package.json` | Scripts de Node |

## Ejecutar los ejemplos

### Python

```bash
python value_objects.py
```

### Node.js

```bash
node value_objects.mjs
```

### Java (Maven)

```bash
mvn compile exec:java -Dexec.mainClass=ValueObjects
```

Cada demo valida en el constructor, muestra la igualdad por valor
(`Money(1999, "USD")` es igual a otro `Money(1999, "USD")` aunque sea otra
instancia) y rechaza un monto negativo.
