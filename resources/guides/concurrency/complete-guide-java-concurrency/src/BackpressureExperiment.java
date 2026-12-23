import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class BackpressureExperiment {
    private BackpressureExperiment() {
    }

    static void run(Map<String, String> options) throws Exception {
        int tasks = LabUtil.intOption(options, "tasks", 400);
        int delayMs = LabUtil.intOption(options, "delayMs", 50);
        int core = LabUtil.intOption(options, "core", 4);
        int max = LabUtil.intOption(options, "max", 8);
        int queueCapacity = LabUtil.intOption(options, "queue", 32);
        int payloadBytes = LabUtil.intOption(options, "payloadBytes", 4096);
        String mode = LabUtil.stringOption(options, "mode", "bounded");

        AtomicInteger completed = new AtomicInteger();
        AtomicInteger callerRuns = new AtomicInteger();
        AtomicInteger rejected = new AtomicInteger();
        AtomicInteger maxQueue = new AtomicInteger();

        BlockingQueue<Runnable> queue = "unbounded".equals(mode)
                ? new LinkedBlockingQueue<>()
                : new ArrayBlockingQueue<>(queueCapacity);
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                core,
                max,
                30L,
                TimeUnit.SECONDS,
                queue,
                LabUtil.namedFactory("backpressure-worker-"),
                new ThreadPoolExecutor.CallerRunsPolicy());

        long experimentStarted = System.nanoTime();
        for (int i = 0; i < tasks; i++) {
            byte[] payload = new byte[payloadBytes];
            try {
                executor.execute(() -> {
                    if (Thread.currentThread().getName().equals("main")) {
                        callerRuns.incrementAndGet();
                    }
                    try {
                        if (payload.length == -1) {
                            throw new IllegalStateException("unreachable payload guard");
                        }
                        Thread.sleep(delayMs);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    } finally {
                        completed.incrementAndGet();
                    }
                });
            } catch (RejectedExecutionException rejectedExecution) {
                rejected.incrementAndGet();
            }
            maxQueue.accumulateAndGet(executor.getQueue().size(), Math::max);
        }
        long producerMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - experimentStarted);
        LabUtil.shutdownAndAwait(executor, 60_000);
        long wallMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - experimentStarted);
        int queued = maxQueue.get();
        System.out.printf(Locale.ROOT,
                "experiment=backpressure,mode=%s,tasks=%d,delayMs=%d,core=%d,max=%d,queueCapacity=%s,payloadBytes=%d,producerMs=%d,wallMs=%d,maxQueueDepth=%d,maxQueuedKiB=%d,callerRuns=%d,rejected=%d,completed=%d%n",
                mode,
                tasks,
                delayMs,
                core,
                max,
                "unbounded".equals(mode) ? "unbounded" : Integer.toString(queueCapacity),
                payloadBytes,
                producerMs,
                wallMs,
                queued,
                queued * payloadBytes / 1024,
                callerRuns.get(),
                rejected.get(),
                completed.get());
    }
}
