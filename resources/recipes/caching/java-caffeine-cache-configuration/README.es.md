# Configuración de Caffeine Cache — Laboratorio companion

Harness ejecutable para [Caffeine Cache en Java: configuración medida y ajuste](https://stackpractices.com/es/recipes/java-caffeine-cache-configuration/).

El laboratorio mide comportamiento fácil de afirmar y difícil de verificar solo con la documentación del API:

- resistencia al scan de la admisión Window TinyLFU de Caffeine frente a un LRU simple por orden de acceso
- coalescing de cargas concurrentes mediante `LoadingCache`
- diferencia de latencia entre `expireAfterWrite` y `refreshAfterWrite` en una clave caliente
- eliminación física lazy después del TTL
- comparación por identidad en `weakKeys()`
- visibilidad de métricas de Spring Boot Actuator con y sin `recordStats()`

## Requisitos

- Java 17 o superior
- Maven 3.8 o superior
- No hace falta Redis ni ningún servicio externo para el laboratorio medido

## Ejecutar

```bash
mvn compile exec:java
```

Con menos salida de Maven:

```bash
mvn -q compile exec:java
```

El harness imprime secciones legibles por máquina como `[scan]`, `[misses]`, `[refresh]`, `[lazy-expiry]` y `[weak-keys]`.

## Demo de métricas de Spring Boot

```bash
cd spring-metrics-demo
mvn spring-boot:run
```

La aplicación escucha en el puerto 18080. Llama a `/touch` o `/touch-lazy` y después consulta endpoints como `/actuator/metrics/cache.gets?tag=name:users`. La transcripción medida está en [`evidence/spring-boot-metrics-transcript.json`](evidence/spring-boot-metrics-transcript.json) y el warning de arranque en [`evidence/spring-boot-startup.log`](evidence/spring-boot-startup.log).

En la corrida medida, `users` expuso dos gets tras dos lecturas reales. `sessions`, construida sin `recordStats()`, devolvió 404 para `cache.gets`; el log de arranque explica que no se registraron meters excepto `cache.size`. La caché `lazy`, creada después del arranque, sirvió lecturas pero no tuvo series de métricas en esa corrida.

## Evidencia

El artículo usa la salida guardada en [`evidence/caffeine-lab-output.txt`](evidence/caffeine-lab-output.txt):

- Caffeine 3.3.1
- Temurin Java 17.0.21.1
- medido el 2026-12-11

Los milisegundos pueden cambiar entre corridas porque los sleeps del loader y la planificación de hilos usan tiempo real. Las comparaciones estructurales deberían mantenerse: Caffeine conserva el conjunto caliente en la carga de scan, una carga concurrente se coalesciona, refresh evita la recarga bloqueante, las entradas expiradas no son visibles antes del cleanup y las weak keys usan identidad.

## Archivos

| Ruta | Propósito |
| --- | --- |
| `pom.xml` | Proyecto Maven fijado a Caffeine 3.3.1 |
| `src/main/java/stackpractices/caffeinelab/CaffeineLab.java` | Harness autocontenido de experimentos |
| `evidence/caffeine-lab-output.txt` | Salida cruda usada por el artículo |
| `spring-metrics-demo/` | Demo de wiring con Spring Boot 3.5.8 y Actuator |
| `evidence/spring-boot-metrics-transcript.json` | Peticiones y respuestas exactas de Actuator |
| `evidence/spring-boot-startup.log` | Log de arranque con el warning de stats ausentes |
| `legacy/` | Snippets antiguos conservados como referencia; no son el harness medido |

El `MultiLevelCache.java` heredado no forma parte de la recomendación del artículo. Un diseño L1 Caffeine + L2 Redis necesita invalidación entre instancias; para esa arquitectura usa los recursos dedicados de caché de dos niveles del sitio.
