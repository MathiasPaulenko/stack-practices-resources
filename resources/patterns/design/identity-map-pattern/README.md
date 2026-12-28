# Identity Map Pattern — Companion Code

Runnable Identity Map implementations and the demo scripts whose outputs the
article quotes verbatim. Source:
<https://stackpractices.com/patterns/identity-map-pattern/>

## Files

| File | Language | What it shows |
| --- | --- | --- |
| `identity_map.py` | Python | Identity map over `sqlite3` — note the `row_factory` line, without it rows arrive as tuples and `row["id"]` crashes |
| `identity-map.js` | JavaScript | Same structure against a minimal async db stand-in (shape matches `node:sqlite` / `sqlite`) |
| `IdentityMapDemo.java` | Java | Same structure; swaps JDBC for an in-memory table so it runs with plain `javac`, no driver needed |
| `without_map.py` | Python | The anti-example: same mapper minus the map — two finds mint two objects and the second save silently erases the first |
| `query_counter.py` | Python | Counts SELECTs through a proxy connection: 10 finds -> 1 query with the map, 10 without |
| `staleness_demo.py` | Python | A second connection commits an update while the map lives: it keeps serving the pre-commit object |
| `composite_key.py` | Python | `OrderLine` keyed by the tuple `(order_id, line_no)`, plus what breaks when the key isn't unique |
| `weak_refs.py` | Python | `WeakValueDictionary` map: entries live exactly as long as their last strong reference |
| `queries_dataset.py` | Python | Sweeps `find_by_id` from 1 to 100 calls and writes `data/query_scaling.json` — the SELECT counts behind the page chart |
| `staleness_trace.py` | Python | Same two-writer scenario as `staleness_demo.py`, recorded as an ordered event trace in `data/staleness_trace.json` |
| `build_charts.py` | Python | Renders the site SVGs (EN/ES, desktop/mobile) from the two datasets into `charts/` |

## Run

```bash
python identity_map.py
node identity-map.js
javac IdentityMapDemo.java && java IdentityMapDemo

python without_map.py
python query_counter.py
python staleness_demo.py
python composite_key.py
python weak_refs.py

python queries_dataset.py   # writes data/query_scaling.json
python staleness_trace.py   # writes data/staleness_trace.json
python build_charts.py      # renders charts/*.svg from the datasets
```

Each implementation loads `User(id=1)` twice and prints `true`: the second
call comes from the map, not the database. `find_all`/`findAll` also reuses
the map, which is the part people usually forget.

The demo scripts reproduce the three claims in the article: without the map
the second save silently overwrites the first (`without_map.py`), hits on the
map are queries that never happen (`query_counter.py`), and a map that outlives
its unit of work serves data other writers already moved (`staleness_demo.py`).

## Notes

- The map lives for one unit of work. Longer and it starts serving stale data.
- On rollback, drop the map — uncommitted objects don't belong in it.
- `staleness_demo.py` uses a real temp-file database so two connections behave
  like two writers; on Windows it may leave the file locked for a second.
