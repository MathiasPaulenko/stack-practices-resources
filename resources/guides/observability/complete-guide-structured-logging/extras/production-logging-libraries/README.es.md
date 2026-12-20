# Variantes de logging en producción

Ejemplos companion adicionales de [Logging Estructurado: JSON, IDs de Correlación y Agregación](https://stackpractices.com/es/guides/complete-guide-structured-logging/). Estas variantes cubren librerías que la guía no usa en su recorrido principal: Loguru para Python y Winston para Node.js, más un ejemplo compacto de logging en producción con SLF4J.

## Archivos

| Archivo | Stack | Qué muestra |
| --- | --- | --- |
| `python_loguru.py` | Python + Loguru | Salida JSON (`serialize=True`), rotación, escrituras asíncronas (`enqueue=True`), enmascarado de secretos |
| `javascript_winston.js` | Node.js + Winston | Formato JSON, rotación por tamaño, campos de metadata, logger hijo para IDs de request |
| `src/main/java/UserService.java` + `src/main/resources/logback.xml` | Java + SLF4J/Logback | Mensajes parametrizados, IDs de correlación con `MDC` impresos por el encoder, logging de excepciones |

## Ejecutar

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

Java (requiere Maven):

```bash
mvn compile exec:java -Dexec.mainClass=UserService
```

El `logback.xml` incluido imprime el ID de correlación de MDC en cada línea.
