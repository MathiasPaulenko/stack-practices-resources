# Patrón Type Object

Ejemplos ejecutables de [stackpractices.com/es/patterns/type-object-pattern/](https://stackpractices.com/es/patterns/type-object-pattern/).

| Archivo | Muestra |
|---------|---------|
| `monster_types.json` | Los datos de tipo editables por diseño que carga el registro |
| `type_object.py` | Dataclass `MonsterType` congelada + `load_from_json` del registro |
| `type-object.js` | El mismo patrón con clases + registro `Map` |
| `MonsterTypeRegistry.java` | `MonsterType` inmutable + registro `HashMap` |

## Ejecutar

```bash
python type_object.py
node type-object.js
javac MonsterTypeRegistry.java && java MonsterTypeRegistry
```

Idea clave: `MonsterType` es dato compartido inmutable; `Monster` es estado por instancia. Las nuevas razas llegan en `monster_types.json` — sin recompilar.
