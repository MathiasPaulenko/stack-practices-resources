# Value Object Pattern — companion examples

This folder contains runnable examples for the StackPractices pattern
[Value Object Pattern](https://stackpractices.com/patterns/value-object-pattern/).

## Files

| File | Description |
| --- | --- |
| `value_objects.py` | Python `dataclass(frozen=True)` versions of `EmailAddress` and `Money` |
| `value_objects.mjs` | Dependency-free Node.js versions with `Object.freeze()` and `equals()` |
| `src/main/java/ValueObjects.java` | Java `record` versions — immutability and `equals`/`hashCode` for free |
| `pom.xml` | Maven project for the Java example |
| `package.json` | Node scripts |

## Running the examples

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

Each demo validates at construction, shows value-based equality
(`Money(1999, "USD")` equals another `Money(1999, "USD")` even as a separate
instance), and rejects a negative amount.
