# Runbook de rotación de claves de cifrado — Recursos companion

Archivos companion del [Runbook de rotación de claves de cifrado](https://stackpractices.com/es/docs/encryption-key-rotation-runbook/) en StackPractices.com.

El artefacto principal es un drill local reproducible. Modela envelope encryption con DEKs por registro envueltas por KEKs versionadas, interrumpe una migración a mitad de lote, la reanuda, bloquea una retirada insegura y muestra qué ocurre si alguien fuerza la retirada de la clave antigua demasiado pronto.

## Qué incluye

| Archivo | Descripción |
|---------|-------------|
| `migration-runbook.md` | Plantilla runbook en blanco en inglés incrustada en el artículo |
| `migration-runbook.es.md` | Plantilla runbook en blanco en español incrustada en el artículo español |
| `example-filled.md` | Ejemplo rellenado en inglés con la salida real del drill |
| `example-filled.es.md` | Ejemplo rellenado en español con la misma salida del drill |
| `rotation_lab.py` | Drill ejecutable de SQLite/envelope encryption y calculadora de solapamiento JWKS |
| `test_rotation_lab.py` | Suite pytest para interrupción, reanudación, verificación y fallo de retirada |
| `generate_drill_output.py` | Regenera `drill-output.txt` desde una ejecución real |
| `generate_jwks_timeline.py` | Regenera los SVG de la línea temporal del solapamiento JWKS (desktop/móvil, EN/ES) incrustados en el artículo |
| `drill-output.txt` | Salida estable capturada del drill completo |
| `verify_rotation.sh` | Verificador auxiliar para una base de datos local del drill |
| `migrate_keys.py` | Wrapper de compatibilidad para migraciones batch de rewrap |
| `rotation-mechanisms.json` | Matriz de proveedores/mecanismos con fecha de verificación y fuentes primarias |
| `jwks-dual-key.json` | JWKS sintético estructuralmente válido con dos claves públicas RSA |
| `results/jwks-overlap-timeline*.svg` | Figura de línea temporal generada e incrustada en el artículo (4 variantes) |
| `dual-key-config.yaml` | Parámetros del drill documentados en YAML |
| `requirements.txt` | Dependencias Python |

## Inicio rápido

```bash
pip install -r requirements.txt
python -m pytest test_rotation_lab.py -q
python generate_drill_output.py
cat drill-output.txt
```

Ejecuta un drill pequeño manualmente:

```bash
python rotation_lab.py init --db drill.db --keyring drill-keyring.json --records 100
python rotation_lab.py rotate --db drill.db --keyring drill-keyring.json --batch-size 25
python rotation_lab.py verify --db drill.db --keyring drill-keyring.json --sample 5
./verify_rotation.sh drill.db drill-keyring.json 5
```

Calcula una ventana de solapamiento JWKS:

```bash
python rotation_lab.py jwks-overlap --cache-ttl 300 --token-lifetime 900 --clock-skew 60
```

## Límite de seguridad

Esto es un laboratorio, no un gestor de claves. Las claves son sintéticas, el keyring existe solo para hacer reproducibles los modos de fallo y `--force` en la retirada es inseguro a propósito. No copies el diseño del keyring a producción.

## Referencias

- [Rotación de claves de AWS KMS](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html)
- [Rotación de claves de Google Cloud KMS](https://docs.cloud.google.com/kms/docs/rotate-key)
- [Rotación de claves de Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/keys/how-to-configure-key-rotation)
- [API de HashiCorp Vault Transit](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
