# Caffeine Cache Configuration — Companion Lab

Runnable harness for [Caffeine Cache in Java: Measured Configuration and Tuning](https://stackpractices.com/recipes/java-caffeine-cache-configuration/).

The lab measures behavior that is easy to assert and hard to verify from API documentation alone:

- scan resistance of Caffeine's Window TinyLFU admission compared with a simple access-order LRU
- coalescing of concurrent loads through `LoadingCache`
- latency difference between `expireAfterWrite` and `refreshAfterWrite` on a hot key
- lazy physical removal after TTL expiry
- identity comparison in `weakKeys()`
- Spring Boot Actuator meter visibility with and without `recordStats()`

## Requirements

- Java 17 or newer
- Maven 3.8 or newer
- No Redis or external service is required for the measured lab

## Run

```bash
mvn compile exec:java
```

For less Maven output:

```bash
mvn -q compile exec:java
```

The harness prints machine-readable sections such as `[scan]`, `[misses]`, `[refresh]`, `[lazy-expiry]`, and `[weak-keys]`.

## Spring Boot metrics demo

```bash
cd spring-metrics-demo
mvn spring-boot:run
```

The application listens on port 18080. Call `/touch` or `/touch-lazy`, then query endpoints such as `/actuator/metrics/cache.gets?tag=name:users`. The measured transcript is stored in [`evidence/spring-boot-metrics-transcript.json`](evidence/spring-boot-metrics-transcript.json), and the startup warning is in [`evidence/spring-boot-startup.log`](evidence/spring-boot-startup.log).

In the measured run, `users` exposed two gets after two real reads. `sessions`, built without `recordStats()`, returned 404 for `cache.gets`; the startup log explains that no meters except `cache.size` were registered. The `lazy` cache created after startup served reads but had no cache meter series in that run.

## Evidence

The article uses the output stored in [`evidence/caffeine-lab-output.txt`](evidence/caffeine-lab-output.txt):

- Caffeine 3.3.1
- Temurin Java 17.0.21.1
- measured on 2026-12-11

Milliseconds can move between runs because loader sleeps and thread scheduling use wall-clock time. The structural comparisons should remain: Caffeine retains the hot set in the scan workload, one concurrent load is coalesced, refresh avoids the blocking reload, expired entries are invisible before cleanup, and weak keys use identity.

## Files

| Path | Purpose |
| --- | --- |
| `pom.xml` | Maven project pinned to Caffeine 3.3.1 |
| `src/main/java/stackpractices/caffeinelab/CaffeineLab.java` | Self-contained experiment harness |
| `evidence/caffeine-lab-output.txt` | Raw output used by the article |
| `spring-metrics-demo/` | Spring Boot 3.5.8 Actuator wiring demo |
| `evidence/spring-boot-metrics-transcript.json` | Exact Actuator requests and responses |
| `evidence/spring-boot-startup.log` | Startup log with the missing-stats warning |
| `legacy/` | Earlier standalone snippets retained for reference; they are not the measured harness |

The legacy `MultiLevelCache.java` is intentionally not part of the article's recommendation. A Caffeine L1 plus Redis L2 design needs cross-instance invalidation; use the site's dedicated two-level cache resources for that architecture.
