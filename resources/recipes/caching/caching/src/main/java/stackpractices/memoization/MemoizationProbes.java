package stackpractices.memoization;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class MemoizationProbes {
    private static final StringBuilder JSON = new StringBuilder();
    private static int probeCount = 0;

    private MemoizationProbes() {
    }

    record CacheKey(String tenant, long id) {
    }

    static final class MutableKey {
        private String tenant;
        private final long id;

        MutableKey(String tenant, long id) {
            this.tenant = tenant;
            this.id = id;
        }

        void moveTo(String nextTenant) {
            this.tenant = nextTenant;
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof MutableKey that)) {
                return false;
            }
            return id == that.id && Objects.equals(tenant, that.tenant);
        }

        @Override
        public int hashCode() {
            return Objects.hash(tenant, id);
        }
    }

    private static void record(
            String id,
            String probe,
            String expected,
            String observed,
            boolean passed,
            String detailsJson) {
        if (probeCount > 0) {
            JSON.append(',');
        }
        JSON.append('{')
                .append("\"id\":\"").append(escape(id)).append("\",")
                .append("\"runtime\":\"java\",")
                .append("\"probe\":\"").append(escape(probe)).append("\",")
                .append("\"expected\":\"").append(escape(expected)).append("\",")
                .append("\"observed\":\"").append(escape(observed)).append("\",")
                .append("\"pass\":").append(passed).append(',')
                .append("\"details\":{").append(detailsJson).append('}')
                .append('}');
        probeCount++;
        System.out.println(id + ": pass=" + passed + " expected=" + expected + " observed=" + observed);
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }

    private static String field(String name, Object value) {
        if (value instanceof Boolean || value instanceof Number) {
            return "\"" + name + "\":" + value;
        }
        return "\"" + name + "\":\"" + escape(String.valueOf(value)) + "\"";
    }

    private static void probeKeyEquality() {
        Map<CacheKey, String> cache = new HashMap<>();
        cache.put(new CacheKey("tenant-a", 42), "value");
        boolean equalKeyHit = cache.containsKey(new CacheKey("tenant-a", 42));
        boolean differentKeyHit = cache.containsKey(new CacheKey("tenant-a", 43));
        String observed = "equalKeyHit=" + equalKeyHit + "; differentKeyHit=" + differentKeyHit;
        record(
                "java-key-equality",
                "keys",
                "immutable keys with value equality reuse logically equal lookups",
                observed,
                equalKeyHit && !differentKeyHit,
                field("equalKeyHit", equalKeyHit) + ',' + field("differentKeyHit", differentKeyHit));
    }

    private static void probeNullLoaderResult() {
        AtomicInteger loaderCalls = new AtomicInteger();
        LoadingCache<String, String> cache = Caffeine.newBuilder().build(key -> {
            loaderCalls.incrementAndGet();
            return null;
        });
        String first = cache.get("key");
        String second = cache.get("key");
        long estimatedSize = cache.estimatedSize();
        boolean notRetained = first == null && second == null && estimatedSize == 0 && loaderCalls.get() == 2;
        String observed = "firstNull=" + (first == null)
                + "; secondNull=" + (second == null)
                + "; estimatedSize=" + estimatedSize
                + "; nullLoaderCalls=" + loaderCalls.get();
        record(
                "java-null-loader-result",
                "keys",
                "a null loader result is not retained; the next lookup loads again",
                observed,
                notRetained,
                field("firstNull", first == null)
                        + ',' + field("secondNull", second == null)
                        + ',' + field("estimatedSize", estimatedSize)
                        + ',' + field("nullLoaderCalls", loaderCalls.get()));
    }

    private static void probeMutableKey() {
        Map<MutableKey, String> cache = new HashMap<>();
        MutableKey key = new MutableKey("tenant-a", 42);
        cache.put(key, "value");
        key.moveTo("tenant-b");
        boolean sameReferenceAfterMutation = cache.containsKey(key);
        boolean originalValueAfterMutation = cache.containsKey(new MutableKey("tenant-a", 42));
        String observed = "sameReferenceAfterMutation=" + sameReferenceAfterMutation
                + "; originalValueAfterMutation=" + originalValueAfterMutation;
        record(
                "java-mutable-key",
                "keys",
                "mutating a key after insertion makes the entry unreachable",
                observed,
                !sameReferenceAfterMutation && !originalValueAfterMutation,
                field("sameReferenceAfterMutation", sameReferenceAfterMutation)
                        + ',' + field("originalValueAfterMutation", originalValueAfterMutation));
    }

    private static void probeMutableResult() {
        Map<String, List<String>> unsafe = new HashMap<>();
        List<String> first = unsafe.computeIfAbsent("key", ignored -> new ArrayList<>(List.of("original")));
        first.add("mutated by first caller");
        boolean poisoned = unsafe.get("key").contains("mutated by first caller");

        Map<String, List<String>> safe = new HashMap<>();
        List<String> safeFirst = safe.computeIfAbsent(
                "key", ignored -> List.copyOf(List.of("original")));
        boolean mutationRejected;
        try {
            safeFirst.add("mutated by first caller");
            mutationRejected = false;
        } catch (UnsupportedOperationException expected) {
            mutationRejected = true;
        }
        boolean immutableUnchanged = safe.get("key").equals(List.of("original"));
        String observed = "poisoned=" + poisoned + "; mutationRejected=" + mutationRejected
                + "; immutableUnchanged=" + immutableUnchanged;
        record(
                "java-mutable-result",
                "mutable-result",
                "a mutable cached value is shared; an immutable value rejects caller mutation",
                observed,
                poisoned && mutationRejected && immutableUnchanged,
                field("poisoned", poisoned)
                        + ',' + field("mutationRejected", mutationRejected)
                        + ',' + field("immutableUnchanged", immutableUnchanged));
    }

    private static void probeMemoryBound() {
        Cache<Integer, Integer> cache = Caffeine.newBuilder().maximumSize(3).build();
        for (int value = 0; value < 5; value++) {
            cache.put(value, value);
        }
        cache.cleanUp();
        long size = cache.estimatedSize();
        String observed = "estimatedSizeAfterFiveInserts=" + size;
        record(
                "java-memory-bound",
                "memory-bounds",
                "maximumSize=3 keeps at most three entries after five inserts",
                observed,
                size <= 3,
                field("estimatedSizeAfterFiveInserts", size));
    }

    private static void probeTtlSemantics() {
        AtomicLong now = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterWrite(Duration.ofSeconds(10))
                .ticker(now::get)
                .build();
        cache.put("key", "value");
        String beforeExpiry = cache.getIfPresent("key");
        now.set(TimeUnit.SECONDS.toNanos(11));
        long estimatedBeforeRead = cache.estimatedSize();
        boolean visibleAfterExpiry = cache.getIfPresent("key") != null;
        long estimatedAfterRead = cache.estimatedSize();
        cache.cleanUp();
        long estimatedAfterCleanup = cache.estimatedSize();
        String observed = "beforeExpiry=" + beforeExpiry
                + "; estimatedBeforeRead=" + estimatedBeforeRead
                + "; visibleAfterExpiry=" + visibleAfterExpiry
                + "; estimatedAfterRead=" + estimatedAfterRead
                + "; estimatedAfterCleanup=" + estimatedAfterCleanup;
        record(
                "java-ttl-semantics",
                "ttl",
                "expired values are invisible before the entry is physically reclaimed",
                observed,
                "value".equals(beforeExpiry)
                        && estimatedBeforeRead == 1
                        && !visibleAfterExpiry
                        && estimatedAfterRead == 1
                        && estimatedAfterCleanup == 0,
                field("estimatedBeforeRead", estimatedBeforeRead)
                        + ',' + field("visibleAfterExpiry", visibleAfterExpiry)
                        + ',' + field("estimatedAfterRead", estimatedAfterRead)
                        + ',' + field("estimatedAfterCleanup", estimatedAfterCleanup));
    }

    private static void probeConcurrentCoalescing() throws InterruptedException {
        int workers = 5;
        ConcurrentHashMap<String, Integer> naiveCache = new ConcurrentHashMap<>();
        AtomicInteger naiveCalls = new AtomicInteger();
        CyclicBarrier barrier = new CyclicBarrier(workers);
        ExecutorService naivePool = Executors.newFixedThreadPool(workers);
        CountDownLatch naiveDone = new CountDownLatch(workers);
        for (int i = 0; i < workers; i++) {
            naivePool.submit(() -> {
                try {
                    if (!naiveCache.containsKey("key")) {
                        naiveCache.put("key", loadWithBarrier(naiveCalls, barrier));
                    }
                } finally {
                    naiveDone.countDown();
                }
                return null;
            });
        }
        if (!naiveDone.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("naive concurrency probe timed out");
        }
        naivePool.shutdownNow();

        ConcurrentHashMap<String, Integer> correctCache = new ConcurrentHashMap<>();
        AtomicInteger correctCalls = new AtomicInteger();
        ExecutorService correctPool = Executors.newFixedThreadPool(workers);
        CountDownLatch correctDone = new CountDownLatch(workers);
        for (int i = 0; i < workers; i++) {
            correctPool.submit(() -> {
                try {
                    correctCache.computeIfAbsent("key", ignored -> {
                        correctCalls.incrementAndGet();
                        sleep(75);
                        return 42;
                    });
                } finally {
                    correctDone.countDown();
                }
                return null;
            });
        }
        if (!correctDone.await(3, TimeUnit.SECONDS)) {
            throw new AssertionError("coalesced concurrency probe timed out");
        }
        correctPool.shutdownNow();

        String observed = "naiveLoaderCalls=" + naiveCalls.get()
                + "; computeIfAbsentLoaderCalls=" + correctCalls.get();
        record(
                "java-concurrent-coalescing",
                "concurrency",
                "five racing callers run five naive loads but one computeIfAbsent load",
                observed,
                naiveCalls.get() == workers && correctCalls.get() == 1,
                field("workers", workers)
                        + ',' + field("naiveLoaderCalls", naiveCalls.get())
                        + ',' + field("computeIfAbsentLoaderCalls", correctCalls.get()));
    }

    private static int loadWithBarrier(AtomicInteger calls, CyclicBarrier barrier) {
        calls.incrementAndGet();
        try {
            barrier.await(2, TimeUnit.SECONDS);
        } catch (InterruptedException | BrokenBarrierException | java.util.concurrent.TimeoutException exc) {
            throw new AssertionError(exc);
        }
        return 42;
    }

    private static void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            throw new AssertionError(exc);
        }
    }

    private static void probeRecursiveComputeIfAbsent() {
        ConcurrentHashMap<Integer, Integer> recursive = new ConcurrentHashMap<>();
        String exceptionType;
        try {
            recursive.computeIfAbsent(5, key -> recursiveFactorialWithCompute(key, recursive));
            exceptionType = "none";
        } catch (IllegalStateException exc) {
            exceptionType = "IllegalStateException";
        }

        ConcurrentHashMap<Integer, Integer> safe = new ConcurrentHashMap<>();
        int safeResult = recursiveFactorialWithGetAndPut(5, safe);
        String observed = "recursiveComputeError=" + exceptionType + "; safeFactorial5=" + safeResult;
        record(
                "java-recursive-computeifabsent",
                "keys",
                "recursive computeIfAbsent is rejected; get/compute/putIfAbsent completes the recursion",
                observed,
                "IllegalStateException".equals(exceptionType) && safeResult == 120,
                field("recursiveComputeError", exceptionType)
                        + ',' + field("safeFactorial5", safeResult));
    }

    private static int recursiveFactorialWithCompute(int value, ConcurrentHashMap<Integer, Integer> cache) {
        if (value <= 1) {
            return 1;
        }
        return cache.computeIfAbsent(
                value,
                key -> key * recursiveFactorialWithCompute(key - 1, cache));
    }

    private static int recursiveFactorialWithGetAndPut(int value, ConcurrentHashMap<Integer, Integer> cache) {
        Integer cached = cache.get(value);
        if (cached != null) {
            return cached;
        }
        int computed = value <= 1 ? 1 : value * recursiveFactorialWithGetAndPut(value - 1, cache);
        Integer existing = cache.putIfAbsent(value, computed);
        return existing == null ? computed : existing;
    }

    public static void main(String[] args) throws Exception {
        JSON.append('[');
        probeKeyEquality();
        probeNullLoaderResult();
        probeMutableKey();
        probeMutableResult();
        probeMemoryBound();
        probeTtlSemantics();
        probeConcurrentCoalescing();
        probeRecursiveComputeIfAbsent();
        JSON.append(']');

        String version = System.getProperty("java.version");
        String payload = "{\"runtime\":\"java\",\"version\":\"" + version
                + "\",\"libraries\":{\"caffeine\":\"3.3.1\"},\"probes\":"
                + JSON + "}";
        java.nio.file.Path out = java.nio.file.Path.of("build", "java-results.json");
        java.nio.file.Files.createDirectories(out.getParent());
        java.nio.file.Files.writeString(out, payload + System.lineSeparator());
        System.out.println("wrote=" + out.getFileName() + "; probes=" + probeCount);
    }
}
