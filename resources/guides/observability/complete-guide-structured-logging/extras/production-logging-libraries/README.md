# Production Logging Library Variants

Additional companion examples for [Structured Logging: JSON Logs, Correlation IDs, Aggregation](https://stackpractices.com/guides/complete-guide-structured-logging/). These variants cover libraries the guide does not use in its main walkthrough: Loguru for Python and Winston for Node.js, plus a compact SLF4J production-logging example.

## Files

| File | Stack | What it shows |
| --- | --- | --- |
| `python_loguru.py` | Python + Loguru | JSON output (`serialize=True`), rotation, async writes (`enqueue=True`), secret masking |
| `javascript_winston.js` | Node.js + Winston | JSON format, size-based rotation, metadata fields, child logger for request IDs |
| `src/main/java/UserService.java` + `src/main/resources/logback.xml` | Java + SLF4J/Logback | Parameterized messages, `MDC` correlation IDs printed by the encoder, exception logging |

## Run

Python:

```bash
pip install -r requirements.txt
python python_loguru.py
```

JavaScript:

```bash
npm install
node javascript_winston.js
```

Java (needs Maven):

```bash
mvn compile exec:java -Dexec.mainClass=UserService
```

The included `logback.xml` prints the MDC correlation ID on every line.
