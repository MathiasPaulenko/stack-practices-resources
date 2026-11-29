# Write Large Files — Companion Resources

Companion project for the [write-large-files recipe](https://stackpractices.com/recipes/write-large-files/) on StackPractices — buffered/streaming writers with atomic-rename crash safety and real backpressure.

## Contents

- `atomic_write.py` — `atomic_write_lines` and `write_csv_streaming` (stdlib only): temp file in the target's directory, then `os.replace()`. Run `python atomic_write.py` to export a 100k-row demo CSV.
- `write_csv_pipeline.js` — Node `pipeline()` wiring a row generator through a CSV `Transform` into a `WriteStream`, honoring backpressure, then atomic rename. `npm start` writes `/tmp/users-js.csv`.
- `LargeFileWriter.java` — `BufferedWriter` text writer, `FileChannel` chunked writer, memory-mapped binary writer, streaming CSV, and append-with-lock.
- `atomic-write.sh` — Bash helpers: atomic write via temp+mv and `split` chunking.
- `package.json` — start script.

## Usage

```bash
python atomic_write.py    # Python demo
npm start                 # Node demo
javac LargeFileWriter.java
```
