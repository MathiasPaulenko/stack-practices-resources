# Migración de GraphQL vs REST — Código complementario

Companion ejecutable de [GraphQL vs REST: guía de decisión medida](https://stackpractices.com/es/guides/graphql-vs-rest-guide/).

El harness renderiza la misma pantalla de cinco formas y cuenta el tráfico HTTP en lugar de repetir la comparación de opiniones de siempre. Una pantalla con 10 posts y 10 autores distintos es lo bastante pequeña para ejecutarse en local, pero suficiente para exponer el problema N+1.

Ejecución actual versionada:

| Implementación | Requests navegador → API | Requests capa API → REST | Bytes de request | Bytes de response |
|---|---:|---:|---:|---:|
| Endpoints REST de recursos orquestados por el cliente | 11 | 0 | 96 | 1.207 |
| Fachada BFF REST sobre la API de recursos | 1 | 2 | 14 | 733 |
| Proxy GraphQL con resolvers ingenuos | 1 | 11 | 192 | 753 |
| Proxy GraphQL con DataLoader por request | 1 | 2 | 192 | 753 |
| GraphQL con batching repetido mediante un GET de persisted query | 1 | 2 | 215 | 753 |

El dataset versionado registra `screenParity.equal: true` en los cinco brazos: cada transporte devolvió los mismos diez objetos de post renderizados, así que la comparación de tráfico se mantiene sobre un mismo contrato de pantalla.

El brazo BFF es el control que mantiene honesta la comparación. Cuando REST del lado servidor compone la pantalla y usa el endpoint de batch, iguala el downstream de GraphQL/DataLoader: dos llamadas REST. El protocolo por sí solo no creó el ahorro; lo crearon la agregación server-side y el batching.

El resultado de persisted queries no se maquilla: para esta operación corta, el target GET con hash, variables y extensions ocupa **215 bytes**, más que el body POST normal de 191 bytes (192 bytes al contar el target `/` de un byte). Las automatic persisted queries siguen importando porque pueden convertir lecturas repetidas en GET, que CDN/API gateway pueden cachear cuando los headers de respuesta lo permiten, y porque las queries reales de una aplicación suelen ser mucho más largas que estos 117 bytes de query text.

La descomposición de bytes también queda medida: el parámetro `extensions` codificado representa 155 de esos 215 bytes del target GET, mientras el body POST normal ocupa 191 bytes.

La prueba APQ registra el handshake real: un request solo con hash falla con `PERSISTED_QUERY_NOT_FOUND`, el registro query+hash devuelve 200 y el GET posterior solo con hash también devuelve 200.

## Archivos

| Archivo | Propósito |
|---|---|
| `rest-server.mjs` | API REST simulada (`/posts`, `/users`, `/users?ids=`, `/posts/:id/comments`) con contador de requests |
| `api.mjs` | Cliente fetch mínimo para la API REST |
| `schema.mjs` | Schema GraphQL en SDL (`Post`, `User`, `Comment`, `Query`) |
| `resolvers.mjs` | Factories de resolvers ingenuos y batched; los loaders se crean por request |
| `server.mjs` | Instancia standalone de Apollo Server con contexto de loaders por request |
| `bff-server.mjs` | Fachada BFF REST que compone la misma pantalla mediante la API de recursos |
| `parity.mjs` | Construye el modelo de pantalla REST orquestado por cliente que usa el test de paridad |
| `measure.mjs` | Harness de medición de cinco brazos, prueba APQ miss/register/hit y contabilidad de bytes |
| `report.mjs` | Escritura de artefactos JSON/CSV |
| `chart.mjs` | Render SVG de los gráficos de fan-out y anatomía de bytes APQ, en inglés y español |
| `demo.mjs` | Demostración compacta end-to-end en terminal |
| `demo-format.mjs` | Formatea la misma medición en layout ancho o estrecho para capturas legibles |
| `scripts/run-measurement.mjs` | Ejecuta el harness y escribe `results/graphql-vs-rest-measurements.*` |
| `scripts/build-chart.mjs` | Reconstruye las ocho variantes localizadas de los SVG |
| `graphql-vs-rest-demo.tape` | Tape de VHS que captura la demo real de terminal en escritorio |
| `graphql-vs-rest-demo-mobile.tape` | Tape de VHS estrecho que captura la misma demo para lectura móvil |
| `tests/` | Cobertura Vitest de fan-out, paridad, reporte, APQ y aislamiento de loaders |
| `results/` | Dataset de medición, gráficos y capturas de terminal versionados |

## Ejecutar

```bash
npm install
npm test          # ejecuta la suite de regresión
npm run demo      # imprime fan-out medido, anatomía de bytes, APQ y paridad de pantalla
npm run demo:mobile # imprime la misma medición en layout estrecho para la captura móvil
npm run evidence  # regenera el JSON/CSV de medición y los gráficos SVG
```

Se necesita Node 22.18 o superior. Las versiones de dependencias son exactas; reinstala desde `package.json` para reproducir el experimento.

Para regenerar la captura fija de terminal, instala VHS y ffmpeg y ejecuta esto desde el directorio del companion:

```bash
vhs graphql-vs-rest-demo.tape
vhs graphql-vs-rest-demo-mobile.tape
```

El tape de escritorio ejecuta `npm run demo` y el móvil ejecuta `npm run demo:mobile`; no escriben ni pegan output grabado de antemano.

## Caveats de medición

- Los bytes no incluyen headers. Los bytes de request del navegador son el request target más los bytes del body; los GET no tienen body.
- Los bytes de response son los bytes exactos del JSON devuelto por el fixture local. El BFF REST devuelve un array JSON sin envoltura. La diferencia de 733 a 753 bytes es forma de protocolo, no rendimiento: 19 bytes son el envelope estándar `data` de GraphQL y un byte es el newline final que Apollo emite en este fixture.
- Es un fixture local, no un benchmark de latencia. Demuestra fan-out de requests, forma de respuesta y tamaño de payload; no afirma nada sobre p95 en producción.
- El fixture usa autores distintos a propósito. Reutilizar uno o dos autores ocultaría gran parte del efecto del batching por hits de cache.
