import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Runnable executor examples. The measured evidence lives in the laboratory
 * harness; this file keeps the small reusable factory shapes executable.
 */
public class ExecutorExamples {

    public static ThreadPoolExecutor boundedPool() {
        AtomicInteger threadNames = new AtomicInteger();
        ThreadFactory factory = runnable ->
                new Thread(runnable, "example-worker-" + threadNames.incrementAndGet());
        return new ThreadPoolExecutor(
                4,
                8,
                30L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(32),
                factory,
                new ThreadPoolExecutor.CallerRunsPolicy());
    }

    public static void virtualThreadExample() throws InterruptedException {
        AtomicInteger completed = new AtomicInteger();
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 1_000; i++) {
                executor.submit(() -> {
                    try {
                        Thread.sleep(100);
                        completed.incrementAndGet();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });
            }
        }
        if (completed.get() != 1_000) {
            throw new AssertionError("virtual example completion mismatch");
        }
    }

    public static void shutdown(ExecutorService executor) throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            throw new AssertionError("executor did not terminate");
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor bounded = boundedPool();
        AtomicInteger completed = new AtomicInteger();
        for (int i = 0; i < 100; i++) {
            bounded.execute(() -> {
                try {
                    Thread.sleep(10);
                    completed.incrementAndGet();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
        }
        shutdown(bounded);
        if (completed.get() != 100) {
            throw new AssertionError("bounded example completion mismatch");
        }

        virtualThreadExample();
        System.out.println("executor-examples-ok");
    }
}
