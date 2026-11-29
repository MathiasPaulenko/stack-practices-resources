# Type Object Pattern

Runnable examples for [stackpractices.com/patterns/type-object-pattern/](https://stackpractices.com/patterns/type-object-pattern/).

| File | Shows |
|------|-------|
| `monster_types.json` | The designer-editable type data the registry loads |
| `type_object.py` | Frozen `MonsterType` dataclass + registry `load_from_json` |
| `type-object.js` | Same pattern with classes + `Map` registry |
| `MonsterTypeRegistry.java` | Immutable `MonsterType` + `HashMap` registry |

## Run

```bash
python type_object.py
node type-object.js
javac MonsterTypeRegistry.java && java MonsterTypeRegistry
```

Key idea: `MonsterType` is shared immutable data; `Monster` is per-instance state. New breeds ship in `monster_types.json` — no recompile.
