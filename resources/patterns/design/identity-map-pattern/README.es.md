# Patrón Identity Map — Código complementario

Implementaciones ejecutables del patrón Identity Map y los scripts de
demostración cuyos outputs el artículo cita verbatim. Fuente:
<https://stackpractices.com/es/patterns/identity-map-pattern/>

## Archivos

| Archivo | Lenguaje | Qué muestra |
| --- | --- | --- |
| `identity_map.py` | Python | Identity map sobre `sqlite3` — fíjate en la línea `row_factory`; sin ella las filas llegan como tuplas y `row["id"]` falla |
| `identity-map.js` | JavaScript | La misma estructura contra una db asíncrona mínima (compatible con `node:sqlite` / `sqlite`) |
| `IdentityMapDemo.java` | Java | La misma estructura; cambia JDBC por una tabla en memoria para ejecutarse con `javac` sin drivers |
| `without_map.py` | Python | El anti-ejemplo: el mismo mapper sin el mapa — dos `find` crean dos objetos y el segundo `save` borra el primero sin avisar |
| `query_counter.py` | Python | Cuenta SELECTs con una conexión proxy: 10 búsquedas -> 1 consulta con el mapa, 10 sin él |
| `staleness_demo.py` | Python | Una segunda conexión confirma un cambio mientras el mapa vive: sigue sirviendo el objeto viejo |
| `composite_key.py` | Python | `OrderLine` indexado por la tupla `(order_id, line_no)`, y qué se rompe cuando la clave no es única |
| `weak_refs.py` | Python | Mapa con `WeakValueDictionary`: las entradas viven exactamente lo que su última referencia fuerte |

## Ejecutar

```bash
python identity_map.py
node identity-map.js
javac IdentityMapDemo.java && java IdentityMapDemo

python without_map.py
python query_counter.py
python staleness_demo.py
python composite_key.py
python weak_refs.py
```

Cada implementación carga `User(id=1)` dos veces e imprime `true`: la segunda
llamada viene del mapa, no de la base de datos. `find_all`/`findAll` también
reutiliza el mapa, que es la parte que la gente suele olvidar.

Los scripts de demostración reproducen las tres afirmaciones del artículo: sin
el mapa, el segundo `save` pisa al primero sin avisar (`without_map.py`), los
aciertos del mapa son consultas que nunca ocurren (`query_counter.py`), y un
mapa que sobrevive a su unidad de trabajo sirve datos que otros escritores ya
movieron (`staleness_demo.py`).

## Notas

- El mapa vive una unidad de trabajo. Si vive más, empieza a servir datos obsoletos.
- Al hacer rollback, vacía el mapa: los objetos no confirmados no deberían quedar en él.
- `staleness_demo.py` usa una base de datos real en archivo temporal para que
  dos conexiones se comporten como dos escritores; en Windows el archivo puede
  quedar bloqueado un segundo.
