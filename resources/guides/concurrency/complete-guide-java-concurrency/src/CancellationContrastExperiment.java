import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationContrastExperiment {
    private CancellationContrastExperiment() {
    }

    static void run(Map<String, String> options) throws Exception {
        long workMs = LabUtil.longOption(options, "workMs", 500);
        long timeoutMs = LabUtil.longOption(options, "timeoutMs", 100);
        warmUpTimeoutScheduler();
        timeoutOnly(workMs, timeoutMs);
        cooperativeToken(workMs, timeoutMs);
    }

    private static void warmUpTimeoutScheduler() throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(1, LabUtil.namedFactory("timeout-warmup-"));
        try {
            CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
                try {
                    Thread.sleep(20);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
                return "warmup";
            }, executor);
            try {
                future.orTimeout(1, TimeUnit.MILLISECONDS).join();
            } catch (CompletionException expectedTimeout) {
                // Warm up the exceptional completion path only.
            }
        } finally {
            LabUtil.shutdownAndAwait(executor, 1_000);
        }
    }

    private static void timeoutOnly(long workMs, long timeoutMs) throws Exception {
        String scenario = "orTimeout-only";
        long started = System.nanoTime();
        ExecutorService executor = Executors.newFixedThreadPool(1, LabUtil.namedFactory("timeout-only-worker-"));
        try {
            CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
                long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(workMs);
                event(started, scenario, "worker-started");
                while (System.nanoTime() < deadline) {
                    try {
                        Thread.sleep(20);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        event(started, scenario, "worker-interrupted-but-continues");
                    }
                }
                event(started, scenario, "worker-finished");
                return "done";
            }, executor);

            try {
                future.orTimeout(timeoutMs, TimeUnit.MILLISECONDS).join();
                event(started, scenario, "future-completed-normally");
            } catch (CompletionException timeout) {
                event(started, scenario, "future-completed-exceptionally");
            }

            Thread.sleep(workMs + 80);
        } finally {
            LabUtil.shutdownAndAwait(executor, 2_000);
        }
    }

    private static void cooperativeToken(long workMs, long timeoutMs) throws Exception {
        String scenario = "orTimeout-plus-cancellation-token";
        long started = System.nanoTime();
        AtomicBoolean cancellationRequested = new AtomicBoolean();
        ExecutorService executor = Executors.newFixedThreadPool(1, LabUtil.namedFactory("cooperative-worker-"));
        try {
            CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
                long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(workMs);
                event(started, scenario, "worker-started");
                while (System.nanoTime() < deadline) {
                    if (cancellationRequested.get()) {
                        event(started, scenario, "worker-cancelled");
                        return "cancelled";
                    }
                    try {
                        Thread.sleep(20);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        event(started, scenario, "worker-interrupted");
                        return "interrupted";
                    }
                }
                event(started, scenario, "worker-finished");
                return "done";
            }, executor);

            try {
                future.orTimeout(timeoutMs, TimeUnit.MILLISECONDS).join();
                event(started, scenario, "future-completed-normally");
            } catch (CompletionException timeout) {
                event(started, scenario, "future-completed-exceptionally");
                cancellationRequested.set(true);
                event(started, scenario, "cancellation-token-set");
            }

        } finally {
            LabUtil.shutdownAndAwait(executor, 2_000);
        }
    }

    private static synchronized void event(long started, String scenario, String event) {
        long elapsed = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);
        System.out.printf("%s,%d,%s,%s%n", scenario, elapsed, Thread.currentThread().getName(), event);
        System.out.flush();
    }
}
