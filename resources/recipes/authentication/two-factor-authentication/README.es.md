# Harness de producción para autenticación de dos factores (TOTP)

Companion ejecutable de la receta de StackPractices. Mide cómo se comportan pyotp, otplib y java-totp con vectores del RFC y edge cases, y luego implementa la parte que la mayoría de ejemplos se salta: verificación de un solo uso atómica bajo concurrencia.

## Qué incluye

- `totp_service.py` — servicio Python con SQLite: secretos cifrados, enrolamiento pendiente, challenges de login, verificación segura contra replay, rate limits, backup codes y eventos de auditoría.
- `totp-service.js` — servicio Node.js con otplib v13 y `node:sqlite`, usando la misma protección de update condicional contra replay.
- `src/main/java/ReplayAwareTotp.java` — helper Java que devuelve el paso temporal que coincidió y lo persiste con un update JDBC condicional.
- `app.py` — adaptador FastAPI pequeño para el flujo de enrolamiento, confirmación, challenge, verificación y desactivación.
- `measure_harness.py`, `measure-otplib.js`, `TotpProbe.java` — harness de medición cross-library.
- `results/` — artefactos JSON y SVG commiteados de la ejecución medida.

## Requisitos

- Python 3.13+ con los paquetes de `requirements.txt`
- Node.js 22+ (`node:sqlite` es obligatorio; medido con Node.js 26)
- JDK 21 y Maven 3.9+ para la sonda Java

## Ejecutar

```bash
python -m pip install -r requirements.txt
python -m pytest test_totp.py -q
npm install
npm test
python measure_harness.py
```

`measure_harness.py` escribe artefactos nuevos en `results/`. Ejecuta la sonda Java cuando `mvn` está disponible; sin Maven reutiliza el resultado Java commiteado cuando existe y deja marcada esa reutilización en el JSON.

Define `TOTP_ENCRYPTION_KEY` con 64 caracteres hex (32 bytes aleatorios) antes de usar una base de datos persistente. Si se omite, el proceso genera una clave temporal y los secretos escritos por un proceso anterior no podrán descifrarse tras reiniciar. No hardcodees esa clave en el repositorio.

Para probar el adaptador HTTP:

```bash
python -m uvicorn app:app --reload
```

El endpoint de creación de challenges es cableado de demo. En una aplicación real, crea el challenge dentro del handler de login con contraseña después de que el primer factor tenga éxito.

## Resultado medido

El 2026-12-09, con pyotp 2.11.2, otplib 13.6.0 y java-totp 1.7.1:

- los tres verificadores sin estado aceptaron el mismo token repetidamente;
- 10 verificaciones concurrentes sin protección aceptaron 10 veces;
- el update SQL condicional aceptó exactamente 1 de 10 intentos concurrentes y clasificó los otros 9 como replay;
- pyotp aceptó dígitos Unicode de ancho completo, otplib los rechazó con error de entrada y java-totp devolvió false;
- java-totp aceptó padding Base32 sobrante que pyotp y otplib rechazaron.

Consulta `results/cross-library.json`, `results/replay-race.json` y `results/otpauth-compat.json` para la salida exacta. La ejecución también escribe `results/api-flow.json` —un flujo FastAPI extremo a extremo con status codes y eventos de auditoría, sin secretos— además de `results/enrollment-qr.png`, un QR de demo escaneable para el secret del vector RFC, `results/backup-code-keyspace.json` con la aritmética de los backup codes, y los pares SVG de carrera de replay/keyspace generados desde esos artefactos. `results/api-docs-swagger.png` y `results/api-docs-swagger-mobile.png` son capturas reales de navegador del adapter FastAPI en ejecución, con procedencia en `results/api-docs-capture.json`.
