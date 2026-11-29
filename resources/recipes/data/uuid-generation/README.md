# UUID Generation — Runnable Examples

Companion code for [UUID Generation](https://stackpractices.com/recipes/uuid-generation/).

- `uuid_generation.py` — v4 vs v7, ULID encoding from a uuid7, and 16-byte binary storage roundtrip.
- `uuid-generation.js` — `uuid` (v4/v7), `ulid`, and `nanoid` in TypeScript/JavaScript.
- `schema.sql` — PostgreSQL `uuid-ossp` table with `gen_random_uuid()` default.
- `test_uuid_generation.py` — stdlib unittest suite (versions, ordering, ULID format, roundtrip).

Run:

```bash
python uuid_generation.py          # demo
python -m unittest test_uuid_generation.py
node uuid-generation.js            # needs: npm install uuid ulid nanoid
```
