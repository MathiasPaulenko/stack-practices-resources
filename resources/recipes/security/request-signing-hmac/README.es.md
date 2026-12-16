# Firma de peticiones HMAC — Archivos complementarios

Evidencia ejecutable de la receta [Firma HMAC verificada con ejemplos y AWS SigV4](https://stackpractices.com/es/recipes/request-signing-hmac/).

El repositorio hace tres cosas:

1. Demuestra que un contrato HMAC canónico produce los mismos bytes y la misma firma en Python, JavaScript, Java y Go.
2. Comprueba un firmante AWS SigV4 sin dependencias contra los 34 vectores conocidos vendorizados en `aws4_testsuite/`.
3. Ejercita el orden anti-replay, la rotación de claves y un laboratorio real de mutación de bytes con mitmproxy para que las afirmaciones operativas tengan evidencia ejecutable.

## Inicio rápido

```bash
python generate_vectors.py   # solo hace falta tras cambiar los inputs de vectores
python run_conformance.py
python run_operational_evidence.py

# laboratorio opcional de mutación de bytes; requiere mitmproxy en PATH
python run_proxy_lab.py
```

Salida esperada:

```text
hmac 20/20 language checks, 5/5 interop vectors, 2/2 positive controls, 9/9 negative scenarios, 20/20 edge cases; sigv4 34/34 vectors
```

Python y Node corren en local. Si `javac` o `go` no están instalados, el harness usa las imágenes Docker locales `eclipse-temurin:21-jdk` y `golang:1.25-alpine` con este directorio montado en `/work`.

## Contrato HMAC canónico

```text
METHOD
PATH
CANONICAL_QUERY
TIMESTAMP
SHA256_HEX(RAW_BODY)
```

- `CANONICAL_QUERY` decodifica una vez cada par clave/valor, lo vuelve a codificar con RFC 3986 y hex en mayúsculas, ordena después de codificar y une los pares como `key=value`.
- `TIMESTAMP` es RFC 3339 UTC con segundos enteros.
- La firma es HMAC-SHA256 hexadecimal en minúsculas en todos los lenguajes.
- `+` es un carácter más literal, no un espacio. El espacio es `%20`. Los escapes percent-encoded malformados y el UTF-8 inválido son rechazados por el verificador.

Los inputs fijados están en `golden-vectors.json`; la entrada neutral del runner es `cases.tsv`. No edites ninguno a mano. Cambia `generate_vectors.py`, regenera ambos y revisa el diff de firmas.

La matriz edge cross-language permanente vive en `edge-cases.tsv`; a diferencia de los vectores golden generados, esas filas son casos de regresión curados con relojes fijos.

## Archivos principales

| Archivo | Papel |
| --- | --- |
| `hmac_core.py` | Núcleo Python de firma y verificación mostrado verbatim en la receta |
| `hmac-core.js` | Núcleo JavaScript de firma y verificación mostrado verbatim en la receta |
| `HmacSigner.java` | Núcleo Java de firma y verificación mostrado verbatim en la receta |
| `sign-request.go` | Implementación Go y CLI de conformidad |
| `sign_request.py` | CLI Python de conformidad sobre `hmac_core.py` |
| `sign-request.js` | CLI JavaScript de conformidad sobre `hmac-core.js` |
| `RequestSigner.java` | CLI Java de conformidad; hereda el núcleo testeado de `HmacSigner` |
| `example_usage.py` | Copia ejecutable del round trip Python mostrado en la receta |
| `edge-cases.tsv` | Casos edge curados del verificador cross-language |
| `run_conformance.py` | Harness multilenguaje, pruebas negativas y runner de la suite SigV4 |
| `run_operational_evidence.py` | Runner determinista de evidencia de orden anti-replay y rotación de claves |
| `run_proxy_lab.py` | Orquesta el verificador local y el laboratorio de mutación de bytes con mitmproxy |
| `proxy_lab_server.py` | Servidor HTTP mínimo con verificación HMAC usado por el laboratorio proxy |
| `proxy_lab_addon.py` | Addon de mitmproxy que muta bytes firmados y registra resultados upstream |
| `aws-sigv4.py` | Firmante AWS Signature v4 sin dependencias y runner de la suite vendorizada |
| `results/` | Resultados JSON estables y paneles SVG generados |
| `webhook-verify.js` | Verificador Express + Redis; comprueba la firma antes de consumir el nonce, y su ejecución directa corre una demo sin dependencias |
| `webhook-stripe-verify.js` | Demo de verificador estilo Stripe `t=...,v1=...` |
| `nonce-cache.py` | Cache de nonces acotada en memoria para servicios de un proceso |
| `key-rotation.py` | Rotación por ventana de solapamiento usando el contrato canónico |
| `key-rotator.py` | Rotación con versión usando el contrato canónico |

## Suite AWS SigV4

`aws4_testsuite/` está vendorizado desde `tests/unit/auth/aws4_testsuite` de botocore, que preserva la suite de pruebas AWS Signature Version 4. La licencia Apache-2.0 original y los avisos están incluidos en ese directorio.

Ejecútala directamente:

```bash
python aws-sigv4.py --test-suite
```

El runner compara canonical request, string to sign y authorization header por separado. Documenta una reparación de fixture: `get-vanilla-with-session-token` omite `X-Amz-Security-Token` en `.req`, mientras que `.creq/.sts/.authz` esperados sí lo firman. El runner restaura el header desde `.sreq` y registra ese hecho en `results/sigv4-results.json`.

## Assets de evidencia

Refresca primero los resultados JSON y después genera los paneles SVG:

```bash
python run_operational_evidence.py
python run_proxy_lab.py   # opcional; requiere mitmproxy
python generate_visuals.py
```

Las salidas se escriben en `results/` y se copian manualmente al repositorio web cuando cambia la receta. Los JSON no llevan timestamps volátiles; una corrida limpia no debería ensuciar el tree si nada semántico cambió. `run_proxy_lab.py` es opcional para lectores porque necesita `mitmproxy`; su salida versionada es `results/proxy-lab.json`.
