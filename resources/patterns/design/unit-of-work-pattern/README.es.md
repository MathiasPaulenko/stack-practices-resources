# Patrón Unit of Work — Archivos complementarios

Ejemplos ejecutables para el recurso [Patrón Unit of Work](https://stackpractices.com/es/patterns/unit-of-work-pattern/) de StackPractices.

## Contenido

| Archivo | Lenguaje | Qué muestra |
| ------- | -------- | ----------- |
| `src/unit_of_work.py` | Python | `UnitOfWork` sobre `sqlite3` con seguimiento de cambios, identity map (misma fila → mismo objeto) y una demo de rollback que prueba que un cambio fallido no deja nada escrito. |
| `src/UnitOfWorkDemo.java` | Java | Demo en un solo archivo: clase de dominio `User`, `UnitOfWork` sobre JDBC con `setAutoCommit(false)` para que `commit()`/`rollback()` sean reales, y un `main` como punto de entrada. |
| `src/unit-of-work.js` | JavaScript | `UnitOfWork` sobre `node:sqlite` integrado en Node (`DatabaseSync`), sin dependencias; cada `commit()` se envuelve en `BEGIN`/`COMMIT`/`ROLLBACK`. |
| `schema.sql` | SQL | Tabla `users` mínima que usan las tres demos. |

## Ejecutar

```bash
# Python
python src/unit_of_work.py

# JavaScript (Node 22.5+; en Node 22 pasa --experimental-sqlite)
node src/unit-of-work.js

# Java (necesita el driver JDBC de SQLite en el classpath)
javac src/UnitOfWorkDemo.java && java -cp src UnitOfWorkDemo
```

Cada demo crea una tabla `users` en memoria, registra un par de entidades y las confirma en una única transacción. Las versiones de Python y JavaScript también muestran el identity map y un rollback forzado.
