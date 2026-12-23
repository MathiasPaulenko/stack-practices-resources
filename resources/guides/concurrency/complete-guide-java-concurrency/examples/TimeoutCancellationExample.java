import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class TimeoutCancellationExample {
    public static void main(String[] args) throws Exception {
        timeoutOnly();
        cooperativeCancellation();
    }

    private static void timeoutOnly() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        AtomicBoolean workerFinished = new AtomicBoolean();

        CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
            long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(500);
            while (System.nanoTime() < deadline) {
                try {
                    Thread.sleep(25);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return "interrupted";
                }
            }
            workerFinished.set(true);
            return "done";
        }, executor);

        try {
            future.orTimeout(100, TimeUnit.MILLISECONDS).join();
        } catch (CompletionException timeout) {
            System.out.println("future timed out");
        }

        System.out.println("worker still running: " + !workerFinished.get());
        Thread.sleep(500);
        System.out.println("worker finished later: " + workerFinished.get());

        executor.shutdownNow();
    }

    private static void cooperativeCancellation() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        AtomicBoolean cancellationRequested = new AtomicBoolean();
        AtomicBoolean workerCancelled = new AtomicBoolean();

        CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
            long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(500);
            while (System.nanoTime() < deadline) {
                if (cancellationRequested.get()) {
                    workerCancelled.set(true);
                    return "cancelled";
                }
                try {
                    Thread.sleep(25);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return "interrupted";
                }
            }
            return "done";
        }, executor);

        try {
            future.orTimeout(100, TimeUnit.MILLISECONDS).join();
        } catch (CompletionException timeout) {
            System.out.println("cooperative future timed out");
            cancellationRequested.set(true);
        }

        Thread.sleep(100);
        System.out.println("cooperative worker stopped: " + workerCancelled.get());

        executor.shutdownNow();
    }
}
