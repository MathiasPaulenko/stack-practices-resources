# Validar JSON Schema — ejemplos del companion

Esta carpeta contiene ejemplos ejecutables para la receta de StackPractices
[Validar JSON Schema](https://stackpractices.com/es/recipes/validate-json-schema/).

## Archivos

| Archivo | Descripción |
| --- | --- |
| `data/user_schema.json` | Schema de usuario con `required`, `format` y `additionalProperties: false` |
| `data/user_valid.json` | Documento que pasa la validación |
| `data/user_invalid.json` | Documento con cuatro violaciones para inspeccionar la salida de errores |
| `validate_jsonschema.py` | Versión en Python con `jsonschema` (Draft 2020-12 + `FormatChecker`) |
| `requirements.txt` | Dependencias de Python |
| `validate_ajv.mjs` | Versión en Node.js con Ajv + `ajv-formats` |
| `package.json` | Dependencias y scripts de Node |
| `pom.xml` | Proyecto Maven para el ejemplo en Java |
| `src/main/java/ValidateJsonSchema.java` | Versión en Java con `json-schema-validator` de networknt |

## Ejecutar los ejemplos

### Python

```bash
python -m venv .venv
source .venv/bin/activate  # o .venv\Scripts\activate en Windows
pip install -r requirements.txt
python validate_jsonschema.py                                # documento válido
python validate_jsonschema.py data/user_invalid.json         # imprime 4 errores
python validate_jsonschema.py mi_doc.json mi_schema.json     # tus propios archivos
```

### Node.js

```bash
npm install
node validate_ajv.mjs
node validate_ajv.mjs data/user_invalid.json
```

### Java (Maven)

```bash
mvn compile exec:java -Dexec.mainClass=ValidateJsonSchema
mvn compile exec:java -Dexec.mainClass=ValidateJsonSchema -Dexec.args="data/user_invalid.json"
```

Cada validador sale con código 0 si el documento es válido e imprime la
lista de violaciones (ruta del campo + mensaje) cuando no lo es.
