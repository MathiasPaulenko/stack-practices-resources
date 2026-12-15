# REST API en Go con Gin y Middleware

Companion ejecutable para [REST API en Go con Gin y Middleware](https://stackpractices.com/es/recipes/go-rest-api-gin/).

Este repositorio es un laboratorio pequeño de contrato, no una plantilla completa de producción. Verifica cómo Gin v1.12.0 ejecuta middleware, qué hacen realmente `Next` y `Abort`, qué respuestas devuelve el baseline y cómo se comporta graceful shutdown con una request en curso.

## Archivos

- `main.go`: punto de entrada y configuración del token de demostración.
- `app/app.go`: wiring del router, trusted proxies, orden de middleware, ruta health y grupo protegido de API.
- `middleware/`: request ID, logging estructurado, guarda de token Bearer y envelope estable de errores.
- `handlers/user.go`: endpoints de health y usuarios con validación JSON mapeada a errores estables para el cliente.
- `server/server.go`: timeouts de `http.Server` y graceful shutdown sin `log.Fatalf` dentro de la goroutine que sirve tráfico.
- `lab/`: probes de middleware, HTTP, logger y shutdown.
- `cmd/evidence/`: generador de evidencia.
- `scripts/capture-evidence.sh`: ejecuta la suite de tests y regenera `evidence/`.
- `evidence/`: outputs versionados de Go 1.25.14 y Gin v1.12.0.

## Ejecutar la API

```bash
go mod download
go run .
```

El servidor escucha en `http://localhost:8080`. Define `DEMO_BEARER_TOKEN` para reemplazar el token público de demostración local.

```bash
curl http://localhost:8080/health

curl -H "Authorization: Bearer demo-token" \
  http://localhost:8080/api/v1/users

curl -X POST \
  -H "Authorization: Bearer demo-token" \
  -H "Content-Type: application/json" \
  -d '{"name":"alice","email":"alice@example.com","age":30}' \
  http://localhost:8080/api/v1/users
```

## Ejecutar tests y regenerar evidencia

Con un toolchain local de Go:

```bash
sh scripts/capture-evidence.sh
```

Con la imagen de contenedor fijada que se usó para la evidencia commiteada:

```bash
docker run --rm -v "$PWD:/src" -w /src golang:1.25.14-alpine sh scripts/capture-evidence.sh
```

El script escribe `evidence/go-test-output.txt` y regenera los transcripts JSON, Markdown, HTTP, logger y shutdown, además de los SVG bilingües derivados de los datos medidos. Los tiempos de paquete del transcript de tests están normalizados. Los tiempos de shutdown son mediciones intencionales y pueden variar unos pocos milisegundos, así que una nueva corrida puede actualizar esos artefactos con timestamps conservando el mismo contrato.

## Límites de alcance

- El middleware Bearer es una demostración de filtrado de requests. No es validación JWT, autorización ni reemplazo de un proveedor de identidad.
- `/health` queda fuera de `/api/v1` a propósito, para que una liveness probe no necesite una credencial de usuario.
- Rate limiting queda fuera de alcance. Un limiter por cliente correcto necesita su propio ciclo de vida de estado, y un despliegue multiinstancia necesita estado compartido como Redis.
- `SetTrustedProxies` confía solo en loopback en este baseline local. Cambia esa lista por las direcciones exactas de tus proxies en un despliegue real; no confíes en todos los proxies.
