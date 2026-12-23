import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedExecutorExample {
    public static void main(String[] args) throws InterruptedException {
        AtomicInteger threadNames = new AtomicInteger();
        ThreadFactory factory = runnable ->
                new Thread(runnable, "orders-worker-" + threadNames.incrementAndGet());

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4,
                8,
                30L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(32),
                factory,
                new ThreadPoolExecutor.CallerRunsPolicy());

        AtomicInteger completed = new AtomicInteger();
        AtomicInteger callerRuns = new AtomicInteger();
        AtomicInteger maxQueueObserved = new AtomicInteger();

        try {
            for (int i = 0; i < 100; i++) {
                executor.execute(() -> {
                    if (Thread.currentThread().getName().equals("main")) {
                        callerRuns.incrementAndGet();
                    }
                    try {
                        Thread.sleep(20); // Stand-in for a bounded downstream call.
                        completed.incrementAndGet();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                });
                maxQueueObserved.accumulateAndGet(executor.getQueue().size(), Math::max);
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.printf(
                "completed=%d callerRuns=%d largestPool=%d maxQueueObserved=%d%n",
                completed.get(),
                callerRuns.get(),
                executor.getLargestPoolSize(),
                maxQueueObserved.get());
    }
}
