import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.ReentrantLock;

final class PinningExperiment {
    private PinningExperiment() {
    }

    private static final class Shard {
        private final ReentrantLock lock = new ReentrantLock();

        synchronized void synchronizedCall(InetSocketAddress address) throws IOException {
            blockingCall(address);
        }

        void reentrantCall(InetSocketAddress address) throws IOException {
            lock.lock();
            try {
                blockingCall(address);
            } finally {
                lock.unlock();
            }
        }

        private void blockingCall(InetSocketAddress address) throws IOException {
            try (Socket socket = new Socket()) {
                socket.connect(address, 2_000);
                socket.getOutputStream().write(1);
                socket.getOutputStream().flush();
                if (socket.getInputStream().read() == -1) {
                    throw new IOException("server closed without a response");
                }
            }
        }
    }

    static void run(Map<String, String> options) throws Exception {
        int tasks = LabUtil.intOption(options, "tasks", 1200);
        int shardCount = LabUtil.intOption(options, "shards", 128);
        int delayMs = LabUtil.intOption(options, "delayMs", 20);
        int rounds = LabUtil.intOption(options, "rounds", 5);
        String lockMode = LabUtil.stringOption(options, "lock", "synchronized");

        List<Shard> shards = new ArrayList<>();
        for (int i = 0; i < shardCount; i++) {
            shards.add(new Shard());
        }

        try (LabUtil.DelayedByteServer server = new LabUtil.DelayedByteServer(delayMs)) {
            InetSocketAddress address = new InetSocketAddress("127.0.0.1", server.port());
            warmUp(address, shards, lockMode, Math.min(128, tasks));
            for (int round = 1; round <= rounds; round++) {
                PinningRound result = measureRound(address, shards, lockMode, tasks, server);
                System.out.printf(Locale.ROOT,
                        "experiment=pinning,lock=%s,round=%d,tasks=%d,shards=%d,delayMs=%d,wallMs=%d,throughputPerSecond=%s,serverMaxActive=%d,errors=%d%n",
                        lockMode,
                        round,
                        tasks,
                        shardCount,
                        delayMs,
                        result.wallMs,
                        LabUtil.number(result.throughputPerSecond),
                        result.serverMaxActive,
                        result.errors);
            }
        }
    }

    private static void warmUp(InetSocketAddress address, List<Shard> shards, String lockMode, int tasks)
            throws Exception {
        ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
        List<Future<?>> futures = new ArrayList<>();
        for (int i = 0; i < tasks; i++) {
            Shard shard = shards.get(i % shards.size());
            futures.add(executor.submit(() -> {
                try {
                    callShard(shard, lockMode, address);
                } catch (IOException ignored) {
                    // Warmup only.
                }
                return null;
            }));
        }
        for (Future<?> future : futures) {
            try {
                future.get(10, TimeUnit.SECONDS);
            } catch (Exception ignored) {
                // Warmup only.
            }
        }
        LabUtil.shutdownAndAwait(executor, 5_000);
    }

    private static PinningRound measureRound(InetSocketAddress address, List<Shard> shards, String lockMode,
            int tasks, LabUtil.DelayedByteServer server) throws Exception {
        AtomicInteger errors = new AtomicInteger();
        CountDownLatch startGate = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>(tasks);
        ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
        try {
            for (int i = 0; i < tasks; i++) {
                Shard shard = shards.get(i % shards.size());
                futures.add(executor.submit(() -> {
                    startGate.await();
                    try {
                        callShard(shard, lockMode, address);
                    } catch (IOException e) {
                        errors.incrementAndGet();
                    }
                    return null;
                }));
            }
            server.resetMaxActive();
            long started = System.nanoTime();
            startGate.countDown();
            for (Future<?> future : futures) {
                future.get(30, TimeUnit.SECONDS);
            }
            long wallMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started);
            PinningRound result = new PinningRound();
            result.wallMs = wallMs;
            result.throughputPerSecond = tasks / (wallMs / 1000.0);
            result.serverMaxActive = server.maxActive();
            result.errors = errors.get();
            return result;
        } finally {
            LabUtil.shutdownAndAwait(executor, 10_000);
        }
    }

    private static void callShard(Shard shard, String lockMode, InetSocketAddress address) throws IOException {
        if ("synchronized".equals(lockMode)) {
            shard.synchronizedCall(address);
        } else if ("reentrant".equals(lockMode)) {
            shard.reentrantCall(address);
        } else {
            throw new IllegalArgumentException("lock must be synchronized or reentrant, got: " + lockMode);
        }
    }

    private static final class PinningRound {
        long wallMs;
        double throughputPerSecond;
        int serverMaxActive;
        int errors;
    }
}
