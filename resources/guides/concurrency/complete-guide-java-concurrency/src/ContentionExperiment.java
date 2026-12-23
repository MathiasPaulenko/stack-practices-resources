import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

final class ContentionExperiment {
    private ContentionExperiment() {
    }

    private interface Counter {
        void increment();

        long value();
    }

    private static final class AtomicCounter implements Counter {
        private final AtomicLong value = new AtomicLong();

        @Override
        public void increment() {
            value.incrementAndGet();
        }

        @Override
        public long value() {
            return value.get();
        }
    }

    private static final class AdderCounter implements Counter {
        private final java.util.concurrent.atomic.LongAdder value = new java.util.concurrent.atomic.LongAdder();

        @Override
        public void increment() {
            value.increment();
        }

        @Override
        public long value() {
            return value.sum();
        }
    }

    private static final class SynchronizedCounter implements Counter {
        private long value;

        @Override
        public synchronized void increment() {
            value++;
        }

        @Override
        public synchronized long value() {
            return value;
        }
    }

    static void run(Map<String, String> options) throws Exception {
        int threads = LabUtil.intOption(options, "threads", 16);
        int increments = LabUtil.intOption(options, "increments", 100_000);
        int rounds = LabUtil.intOption(options, "rounds", 5);
        String counterKind = LabUtil.stringOption(options, "counter", "atomic");

        warmUp(counterKind, threads, increments);
        for (int round = 1; round <= rounds; round++) {
            ContentionRound result = measureRound(counterKind, threads, increments);
            System.out.printf(Locale.ROOT,
                    "experiment=contention,counter=%s,round=%d,threads=%d,incrementsPerThread=%d,totalIncrements=%d,wallMs=%s,opsPerSecond=%s,finalValue=%d%n",
                    counterKind,
                    round,
                    threads,
                    increments,
                    (long) threads * increments,
                    LabUtil.number(result.wallMs),
                    LabUtil.number(result.opsPerSecond),
                    result.finalValue);
        }
    }

    private static Counter newCounter(String counterKind) {
        return switch (counterKind) {
            case "atomic" -> new AtomicCounter();
            case "adder" -> new AdderCounter();
            case "synchronized" -> new SynchronizedCounter();
            default -> throw new IllegalArgumentException("counter must be atomic, adder or synchronized");
        };
    }

    private static void warmUp(String counterKind, int threads, int increments) throws InterruptedException {
        for (int round = 0; round < 3; round++) {
            measureRound(counterKind, threads, increments);
        }
    }

    private static ContentionRound measureRound(String counterKind, int threads, int increments)
            throws InterruptedException {
        Counter counter = newCounter(counterKind);
        CountDownLatch start = new CountDownLatch(1);
        List<Thread> workers = new ArrayList<>();
        for (int i = 0; i < threads; i++) {
            Thread worker = new Thread(() -> {
                try {
                    start.await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return;
                }
                for (int j = 0; j < increments; j++) {
                    counter.increment();
                }
            }, "contention-worker-" + i);
            workers.add(worker);
            worker.start();
        }
        long started = System.nanoTime();
        start.countDown();
        for (Thread worker : workers) {
            worker.join(20_000);
        }
        long wallNanos = Math.max(1, System.nanoTime() - started);
        ContentionRound result = new ContentionRound();
        result.wallMs = wallNanos / 1_000_000.0;
        result.opsPerSecond = ((long) threads * increments) / (wallNanos / 1_000_000_000.0);
        result.finalValue = counter.value();
        return result;
    }

    private static final class ContentionRound {
        double wallMs;
        double opsPerSecond;
        long finalValue;
    }
}
