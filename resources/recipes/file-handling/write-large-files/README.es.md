# Escribir Archivos Grandes — Recursos companion

Proyecto companion de la [receta de escritura de archivos grandes](https://stackpractices.com/es/recipes/write-large-files/) en StackPractices — escritores bufferizados/streaming con seguridad ante caídas vía renombrado atómico y backpressure real.

## Contenido

- `atomic_write.py` — `atomic_write_lines` y `write_csv_streaming` (solo stdlib): temporal en el directorio del destino y `os.replace()`. Ejecuta `python atomic_write.py` para exportar un CSV demo de 100k filas.
- `write_csv_pipeline.js` — `pipeline()` de Node conectando un generador de filas a un `Transform` CSV y un `WriteStream`, respetando backpressure, con renombrado atómico. `npm start` escribe `/tmp/users-js.csv`.
- `LargeFileWriter.java` — escritor de texto `BufferedWriter`, escritor por chunks `FileChannel`, escritor binario memory-mapped, CSV streaming y append con lock.
- `atomic-write.sh` — helpers Bash: escritura atómica vía temp+mv y división con `split`.
- `package.json` — script de arranque.

## Uso

```bash
python atomic_write.py    # demo Python
npm start                 # demo Node
javac LargeFileWriter.java
```
