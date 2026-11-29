# Generación de UUID — Ejemplos ejecutables

Código de apoyo para [Generación de UUID](https://stackpractices.com/es/recipes/uuid-generation/).

- `uuid_generation.py` — v4 vs v7, encoding ULID desde un uuid7 y roundtrip de almacenamiento binario de 16 bytes.
- `uuid-generation.js` — `uuid` (v4/v7), `ulid` y `nanoid` en TypeScript/JavaScript.
- `schema.sql` — tabla PostgreSQL con `uuid-ossp` y default `gen_random_uuid()`.
- `test_uuid_generation.py` — suite unittest de stdlib (versiones, ordenamiento, formato ULID, roundtrip).

Ejecutar:

```bash
python uuid_generation.py          # demo
python -m unittest test_uuid_generation.py
node uuid-generation.js            # requiere: npm install uuid ulid nanoid
```
