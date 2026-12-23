import java.util.Comparator;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

final class TimeoutExperiment {
    private TimeoutExperiment() {
    }

    static void run(Map<String, String> options) throws Exception {
        long workMs = LabUtil.longOption(options, "workMs", 500);
        long timeoutMs = LabUtil.longOption(options, "timeoutMs", 100);
        ConcurrentLinkedQueue<String> events = new ConcurrentLinkedQueue<>();
        long started = System.nanoTime();
        ExecutorService executor = Executors.newFixedThreadPool(1, LabUtil.namedFactory("timeout-worker-"));

        CompletableFuture<String> future = CompletableFuture.supplyAsync(() -> {
            long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(workMs);
            events.add(event(started, "worker-started"));
            while (System.nanoTime() < deadline) {
                try {
                    Thread.sleep(20);
                } catch (InterruptedException interrupted) {
                    events.add(event(started, "worker-interrupted-but-continues"));
                }
            }
            events.add(event(started, "worker-finished"));
            return "done";
        }, executor);

        CompletableFuture<String> timed = future.orTimeout(timeoutMs, TimeUnit.MILLISECONDS);
        try {
            timed.join();
            events.add(event(started, "future-completed-normally"));
        } catch (CompletionException timeout) {
            events.add(event(started, "future-completed-exceptionally"));
        }

        Thread.sleep(workMs + 80);
        LabUtil.shutdownAndAwait(executor, 2_000);
        events.stream()
                .map(line -> line.split(",", 4))
                .sorted(Comparator.comparing(parts -> Long.parseLong(parts[0])))
                .forEach(parts -> System.out.println(String.join(",", parts)));
    }

    private static String event(long started, String event) {
        long elapsed = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);
        return elapsed + "," + Thread.currentThread().getName() + "," + event;
    }
}
