import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Dependency-free invariant checks. These assertions are valid under any legal
 * scheduler interleaving; they do not assert timing.
 */
public class ConcurrencyTest {
    public static void main(String[] args) throws Exception {
        concurrentIncrementsPreserveTotal();
        completableFutureCompositionCompletes();
        System.out.println("concurrency-invariants-ok");
    }

    private static void concurrentIncrementsPreserveTotal() throws Exception {
        int threads = 8;
        int incrementsPerThread = 10_000;
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger counter = new AtomicInteger();

        ExecutorService executor = Executors.newFixedThreadPool(threads);
        try {
            for (int i = 0; i < threads; i++) {
                executor.execute(() -> {
                    ready.countDown();
                    try {
                        start.await();
                        for (int j = 0; j < incrementsPerThread; j++) {
                            counter.incrementAndGet();
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException("interrupted", e);
                    }
                });
            }
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("workers did not start");
            }
            start.countDown();
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                throw new AssertionError("workers did not finish");
            }
        }

        assertEquals(threads * incrementsPerThread, counter.get(), "atomic increment total");
    }

    private static void completableFutureCompositionCompletes() {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> pipeline = CompletableFuture
                    .supplyAsync(() -> "order", executor)
                    .thenApply(value -> value + "-accepted");
            assertEquals("order-accepted", pipeline.join(), "future composition result");
        } finally {
            executor.shutdownNow();
        }
    }

    private static void assertEquals(int expected, int actual, String label) {
        if (expected != actual) {
            throw new AssertionError(label + ": expected=" + expected + " actual=" + actual);
        }
    }

    private static void assertEquals(String expected, String actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(label + ": expected=" + expected + " actual=" + actual);
        }
    }
}
