# Manejar deadlocks y reintentos en bases de datos — laboratorio companion

Companion medido de la receta [Manejar deadlocks y reintentos en bases de datos](https://stackpractices.com/es/recipes/database-deadlocks-retries/).

El laboratorio usa PostgreSQL 16 en Docker y provoca deadlocks a propósito. Usa solo la base descartable del compose.

## Ejecutar el laboratorio medido

```bash
docker compose up -d --wait
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Unix: source .venv/bin/activate
pip install -r requirements.txt
python deadlock_lab.py
docker compose down -v
```

El script escribe `results/postgresql-deadlock-lab.json` e imprime el mismo resumen citado en el artículo. La planificación de threads no es determinista, así que cada repetición es una muestra de una distribución, no una salida idéntica bit a bit.


## Capturar el log de diagnóstico

```bash
python capture_deadlock_log.py
```

El script de captura activa `log_lock_waits`, fuerza un deadlock por orden opuesto y escribe el último extracto del log de la base en `results/postgresql-deadlock-log-excerpt.txt`. Usa el mismo reset destructivo del esquema descartable que el laboratorio medido.

## Archivos

| Archivo | Propósito |
| ------- | --------- |
| `docker-compose.yml` | PostgreSQL 16 descartable en localhost puerto 55432 |
| `schema.sql` | Tabla de cuentas y tabla `transfer_log` para idempotencia |
| `capture_deadlock_log.py` | Habilita logging de esperas, fuerza un deadlock y captura el último extracto del log PostgreSQL |
| `deadlock_lab.py` | Mide locking ordenado vs opuesto, reintento fijo vs jitter y el SQLSTATE de lock timeout |
| `retry_postgres.py` | Wrapper PostgreSQL de transacción completa con registro atómico de la operación |
| `retry_mysql.js` | Wrapper MySQL/InnoDB para errno 1213 |
| `TransferFundsSqlServer.java` | Forma de locking en SQL Server y clasificación del error 1205 |
| `results/postgresql-deadlock-lab.json` | Corrida medida citada por el artículo |
| `results/postgresql-deadlock-log-excerpt.txt` | Extracto real de log de deadlock PostgreSQL capturado con `log_lock_waits=on` |
