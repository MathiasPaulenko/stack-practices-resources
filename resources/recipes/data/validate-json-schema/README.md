# Validate JSON Schema — companion examples

This folder contains runnable examples for the StackPractices recipe
[Validate JSON Schema](https://stackpractices.com/recipes/validate-json-schema/).

## Files

| File | Description |
| --- | --- |
| `data/user_schema.json` | User schema with `required`, `format` and `additionalProperties: false` |
| `data/user_valid.json` | Document that passes the schema |
| `data/user_invalid.json` | Document with four violations to inspect the error output |
| `validate_jsonschema.py` | Python version with `jsonschema` (Draft 2020-12 + `FormatChecker`) |
| `requirements.txt` | Python dependencies |
| `validate_ajv.mjs` | Node.js version with Ajv + `ajv-formats` |
| `package.json` | Node dependencies and scripts |
| `pom.xml` | Maven project for the Java example |
| `src/main/java/ValidateJsonSchema.java` | Java version with networknt `json-schema-validator` |

## Running the examples

### Python

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
python validate_jsonschema.py                                # valid document
python validate_jsonschema.py data/user_invalid.json         # prints 4 errors
python validate_jsonschema.py my_doc.json my_schema.json     # your own files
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

Each validator exits with code 0 when the document is valid and prints the
list of violations (field path + message) when it is not.
