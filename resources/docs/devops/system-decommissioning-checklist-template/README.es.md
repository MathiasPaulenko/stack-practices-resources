# Checklist de baja de sistemas — Recursos companion

Archivos companion de la [plantilla de checklist de baja de sistemas](https://stackpractices.com/es/docs/system-decommissioning-checklist-template/) en StackPractices.com.

## Qué incluye

| Archivo | Descripción |
|---|---|
| `decommissioning-checklist.md` | Checklist en blanco orientada a evidencia: responsable, enlace de evidencia, reversibilidad, criterio de salida y estado por control |
| `decommissioning-checklist.es.md` | Versión en español de la misma checklist |
| `example-filled.md` | Ejemplo rellenado para el escenario sintético `legacy-auth-service` |
| `decommissioning-notification.txt` | Aviso final de apagado en inglés, con responsable de rollback, ticket de evidencia, ventana de observación y cadencia |
| `decommissioning-notification.es.txt` | Versión en español del aviso final de apagado |
| `post-decommissioning-audit.md` | Plantilla de auditoría en inglés para el ciclo de facturación/observación posterior al apagado |
| `post-decommissioning-audit.es.md` | Versión en español de la plantilla de auditoría post-desmantelamiento |
| `verify-remaining-resources.sh` | Wrapper de conveniencia que ejecuta el scanner testeado contra un export de inventario normalizado |
| `scan_decommission.py` | Scanner de recursos residuales para un inventario JSON normalizado |
| `analyze_access_log.py` | Utilidad de agrupación de logs que identifica consumidores por `client_id` o fingerprint estable |
| `fixtures/decommission-inventory.json` | Inventario normalizado con residuos activos, elementos en revisión, archivo retenido aprobado y comprobaciones limpias |
| `fixtures/decommission-inventory-clean.json` | Inventario remediado cuyo scan pasa manteniendo el archivo de evidencia aprobado |
| `fixtures/access-log.jsonl` | Log JSONL con consumidores batch, Excel/BI, uptime-check y desconocidos |
| `scan-output.txt` | Salida determinista fallida del scanner contra el inventario fixture |
| `scan-output-clean.txt` | Salida determinista aprobada del scanner contra el inventario remediado |
| `access-log-analysis.txt` | Salida determinista de la utilidad de logs contra el fixture |
| `failure-cases.csv` | Cuatro incidentes/casos públicos citados y mapeados a controles de la checklist |
| `generate_reversibility_svg.py` | Generador de los diagramas de reversibilidad EN/ES usados en la página |
| `generate_consumer_cadence_svg.py` | Generador de las líneas temporales EN/ES de cadencia de consumidores derivadas del fixture de logs |
| `assets/reversibility-*.svg` | Diagramas de reversibilidad generados, variantes desktop y móvil |
| `assets/consumer-cadence-*.svg` | Líneas temporales de cadencia generadas, variantes desktop, tablet y móvil |
| `test_companion.py` | Suite stdlib `unittest` para lógica del scanner, salidas deterministas, agrupación de fixtures, citas y plantillas |

## Inicio rápido

```bash
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory.json
python analyze_access_log.py fixtures/access-log.jsonl
python -m unittest -v test_companion.py
```

El scanner sale con código `1` cuando existen residuos activos, `2` cuando no queda nada activo pero hay elementos pendientes de decisión, `3` cuando `--service` contradice el campo `service` declarado en el inventario y `0` cuando el inventario está limpio. También fuerza una revisión (`2`) cuando el servicio no aparece en ninguna entrada DNS o de recursos: cero residuos activos es el resultado correcto, pero cero menciones totales suele significar un error de tipeo o un export equivocado. El fixture principal sale con `1` a propósito: es un ejemplo negativo de un cierre que todavía no puede firmarse. El fixture remediado sale con `0` manteniendo el archivo de evidencia aprobado, porque retener con responsable y caducidad no es un fallo.

## Formato de inventario

El scanner no necesita credenciales cloud. Consume un export JSON normalizado con dos arrays:

- `dns`: registros con `name`, `status` del resolver y `answers`.
- `resources`: objetos con `type`, `id`, `state`, `service` o tags, `disposition` (`retire` o `retain`) y `detail` opcional.

El campo `service` de primer nivel es opcional pero recomendable. Cuando existe, debe coincidir exactamente con `--service`; si no, el scanner se detiene con exit `3` antes de clasificar nada. Sin ese campo declarado, el scanner cubre el otro falso negativo: si ningún registro DNS ni recurso menciona el servicio, el informe queda en revisión en vez de aprobar un inventario que nunca menciona el servicio.

Esa frontera es deliberada: la recolección depende de cada cuenta y muchas organizaciones ya la tienen en CMDB, exports cloud o inventario de plataforma. Lo validado aquí es la lógica de decisión — en particular la regla DNS de que NXDOMAIN o respuesta vacía solo es limpio cuando la lista de respuestas está vacía, no porque el comando del resolver devuelva cero.

## Reproducir la evidencia

Desde este directorio:

```bash
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory.json > scan-output.txt
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory-clean.json > scan-output-clean.txt
python analyze_access_log.py fixtures/access-log.jsonl > access-log-analysis.txt
python generate_reversibility_svg.py --out assets
python generate_consumer_cadence_svg.py --out assets
python -m unittest -v test_companion.py
```

Los tests comparan todas las salidas CLI exactamente con los archivos versionados y regeneran los SVG de cadencia byte a byte tras normalizar saltos de línea. Si cambias la lógica o los fixtures intencionadamente, regenera las salidas en la misma corrida y actualiza los tests si cambian los conteos esperados.

## Límites

- El fixture es sintético. Demuestra la forma de la evidencia; no es una cuenta real de AWS ni un log de producción.
- El scanner valida un inventario normalizado. No sustituye el descubrimiento en cuentas cloud, Kubernetes, estado de Terraform o logs.
- Un scan sin residuos significa «no queda nada que coincida con este servicio en este inventario», no «ya no existe ninguna dependencia en la empresa».
