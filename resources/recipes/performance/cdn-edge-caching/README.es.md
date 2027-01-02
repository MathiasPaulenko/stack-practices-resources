# CDN Edge Caching — Archivos complementarios

Evidencia ejecutable de la receta [CDN Edge Caching: Cloudflare, CloudFront, Fastly](https://stackpractices.com/es/recipes/cdn-edge-caching/).

El companion cumple tres funciones:

1. ofrecer configuraciones copiables por proveedor;
2. demostrar que las partes riesgosas se comportan como se espera;
3. reproducir las mediciones de cache keys y los gráficos usados por el artículo.

## Archivos

- `cloudflare-rules.json` — dos cache rules ordenadas de Cloudflare: primero assets estáticos inmutables, después bypass para tráfico privado/autenticado.
- `cloudflare_cache_rules.py` — cliente idempotente de la Rulesets API. Lee el entrypoint de la fase y crea o actualiza solo las reglas con los refs de StackPractices. Nunca usa el `PUT` que reemplaza todo el ruleset.
- `mock_cloudflare.py` — fixture grabada de la API usada por tests y por la evidencia generada.
- `cloudfront.tf` — configuración Terraform de un bucket S3 privado detrás de CloudFront OAC, con cache behaviors separados para HTML y `/assets/*`.
- `fastly.vcl` — artefacto VCL completo con backend placeholder, bypass seguro, caché inmutable para estáticos, TTL de fallback y surrogate key `static` acotada.
- `fastly.test.vcl` — tests unitarios de falco para el comportamiento VCL.
- `purge.sh` — helper mínimo de purga para paths de CloudFront, URLs de Cloudflare y surrogate keys de Fastly. `FASTLY_SOFT_PURGE=1` activa soft purge.
- `cache_key_lab.py` — simulación determinista de fragmentación de cache keys.
- `edge_simulator.py` — edge de juguete con dos servidores locales que produce un transcript HTTP real de hit, normalización de query, bypass autenticado y archivos versionados.
- `make_charts.py` — genera SVG localizados desktop/mobile a partir de los datasets medidos.
- `validate_provider_artifacts.py` — valida Terraform y VCL de Fastly en imágenes Docker pineadas.
- `tests/` — tests de regresión para el flujo Cloudflare, el modelo de cache keys, el probe edge y los gráficos.
- `pytest.ini` — mantiene determinista la salida de warnings de pytest entre entornos.
- `outputs/` — evidencia canónica generada; `outputs/charts/` contiene los SVG listos para la página.
- `run_all.py` — regenera toda la evidencia y ejecuta los checks.

## Ejecutarlo

Evidencia que solo necesita Python:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt  # Windows
# .venv/bin/python -m pip install -r requirements.txt    # Linux/macOS
.venv/Scripts/python run_all.py --no-docker              # Windows
# .venv/bin/python run_all.py --no-docker                # Linux/macOS
```

La validación completa requiere Docker Desktop o un daemon Docker en Linux:

```bash
python run_all.py
```

Línea final esperada:

```text
all steps passed
```

Actualmente la corrida muestra `22 passed`; el contrato estable de finalización es `all steps passed`.

## Verificación canónica

Medido el 2027-01-02 con Python 3.15.2 en Windows, usando:

- pytest 8.3.5
- matplotlib 3.11.2
- Terraform 1.17.3 (`hashicorp/terraform:1.17.3`)
- Terraform AWS provider 6.75.0, pineado en `cloudfront.tf`
- falco 2.3.0
- ShellCheck 0.12.0

`outputs/validation.txt` guarda el transcript exacto:

- Terraform: `Success! The configuration is valid.` No se crean recursos cloud.
- Fastly lint: 0 errores, 0 warnings.
- Fastly tests: 9 passed, 15 assertions.

`outputs/cloudflare-fixture-diff.json` registra el fixture de Cloudflare antes y después de la ejecución con apply. Partiendo de un ruleset con `customer_existing_cache_rule`, el cliente emite un `GET` seguido de `POST` a nivel de regla para los dos refs faltantes. El estado final del fixture sigue conteniendo la regla del cliente, no se emite un `PUT` de ruleset completo y la regla preexistente no se devuelve en un payload de reemplazo.

`outputs/cloudflare-reorder-fixture.json` y `outputs/cloudflare-reorder-transcript.txt` registran la regresión de orden por separado. Empiezan con la regla bypass antes de la de assets estáticos y terminan con `static → bypass` tras un único `PATCH` a nivel de regla usando `position.after`; no se emite `PUT` ni `DELETE`.

## Medición de cache keys

`cache_key_lab.py` usa seed fija (`20270102`), 50.000 requests y 240 assets versionados. Es un modelo analítico de políticas de cache key, no una afirmación sobre internals ocultos de proveedores. Resultados canónicos:

| Política | Entradas de caché | Hit ratio |
| --- | ---: | ---: |
| query cruda + cookie | 20.890 | 58,2% |
| query cruda | 10.293 | 79,4% |
| query ordenada | 10.131 | 79,7% |
| tracking eliminado | 475 | 99,1% |
| toda la query ignorada, archivos versionados | 240 | 99,5% |

`outputs/cache-key-progression.json` y `outputs/cache-key-progression.csv` registran checkpoints de la misma carga cada 1.000 requests. Muestran las cache keys nuevas acumuladas durante la repetición, el dataset detrás de los SVG de progresión.

El edge de juguete de `edge_simulator.py` usa deliberadamente una key solo por path porque los archivos del probe llevan versiones inmutables. Su transcript está en `outputs/probe-transcript.txt`.

## Avisos por proveedor

- Cloudflare: usa un token con los permisos que Cloudflare documenta actualmente para gestionar cache rules: Zone > Cache Rules > Edit, Account Rulesets > Edit y Account Filter Lists > Edit. Restringe sus recursos de cuenta y zona lo máximo que permita la interfaz de tokens. Ejecuta `cloudflare_cache_rules.py` una vez sin `--apply`, revisa el plan JSON y después vuelve a ejecutarlo con `--apply`.
- Cloudflare: la regla de estáticos ignora toda la query string. Úsala solo cuando los nombres de archivo lleven hash de contenido o versiones inmutables.
- CloudFront: `bucket_name` tiene que ser globalmente único. El ejemplo sirve assets longevo bajo `/assets/*` y HTML de corta vida en el resto.
- Fastly: reemplaza el host `origin.example.com` por tu origen o adapta las subroutines al VCL generado del servicio. Las surrogate keys distinguen mayúsculas y los espacios separan keys.
