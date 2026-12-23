import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.locks.LockSupport;
import java.util.concurrent.TimeUnit;

final class IoExperiment {
    private IoExperiment() {
    }

    static void run(Map<String, String> options) throws Exception {
        int tasks = LabUtil.intOption(options, "tasks", 1200);
        int delayMs = LabUtil.intOption(options, "delayMs", 50);
        int rounds = LabUtil.intOption(options, "rounds", 3);
        int fixedThreads = LabUtil.intOption(options, "fixedThreads", 32);
        int downstreamLimit = LabUtil.intOption(options, "serverLimit", 0);
        String executorKind = LabUtil.stringOption(options, "executor", "virtual");

        try (LabUtil.DelayedHttpServer server = new LabUtil.DelayedHttpServer(delayMs, downstreamLimit)) {
            warmUp(server.port(), executorKind, fixedThreads, Math.min(120, tasks));
            for (int round = 1; round <= rounds; round++) {
                IoRound result = measureRound(server, executorKind, fixedThreads, tasks);
                System.out.printf(Locale.ROOT,
                        "experiment=io,executor=%s,serverLimit=%d,round=%d,tasks=%d,delayMs=%d,wallMs=%d,throughputPerSecond=%s,p50Ms=%s,p95Ms=%s,p99Ms=%s,serverMaxActive=%d,serverMaxInFlight=%d,errors=%d%n",
                        executorKind,
                        downstreamLimit,
                        round,
                        tasks,
                        delayMs,
                        result.wallMs,
                        LabUtil.number(result.throughputPerSecond),
                        LabUtil.number(result.p50Ms),
                        LabUtil.number(result.p95Ms),
                        LabUtil.number(result.p99Ms),
                        result.serverMaxActive,
                        result.serverMaxInFlight,
                        result.errors);
            }
        }
    }

    private static void warmUp(int port, String executorKind, int fixedThreads, int tasks) throws Exception {
        ExecutorService executor = newExecutor(executorKind, fixedThreads);
        List<Future<?>> futures = new ArrayList<>();
        for (int i = 0; i < tasks; i++) {
            futures.add(executor.submit(() -> {
                try {
                    sendSimpleHttp(port, "/warmup");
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

    private static IoRound measureRound(LabUtil.DelayedHttpServer server, String executorKind, int fixedThreads,
            int tasks) throws Exception {
        ExecutorService executor = newExecutor(executorKind, fixedThreads);
        CountDownLatch startGate = new CountDownLatch(1);
        Semaphore clientPermits = "virtualBounded".equals(executorKind) ? new Semaphore(16) : null;
        List<Future<Double>> futures = new ArrayList<>(tasks);
        for (int i = 0; i < tasks; i++) {
            int taskIndex = i;
            futures.add(executor.submit(() -> {
                startGate.await();
                LockSupport.parkNanos((taskIndex % 64) * 500_000L);
                long started = System.nanoTime();
                try {
                    if (clientPermits != null) {
                        clientPermits.acquire();
                    }
                    try {
                        sendSimpleHttp(server.port(), "/work");
                    } finally {
                        if (clientPermits != null) {
                            clientPermits.release();
                        }
                    }
                    return TimeUnit.NANOSECONDS.toMicros(System.nanoTime() - started) / 1000.0;
                } catch (IOException e) {
                    return -1.0;
                }
            }));
        }

        server.resetMaxActiveDownstream();
        long wallStarted = System.nanoTime();
        startGate.countDown();
        List<Double> latencies = new ArrayList<>(tasks);
        int errors = 0;
        for (Future<Double> future : futures) {
            double latency = future.get(30, TimeUnit.SECONDS);
            if (latency < 0) {
                errors++;
            } else {
                latencies.add(latency);
            }
        }
        long wallMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - wallStarted);
        LabUtil.shutdownAndAwait(executor, 10_000);

        IoRound result = new IoRound();
        result.wallMs = wallMs;
        result.throughputPerSecond = tasks / (wallMs / 1000.0);
        result.p50Ms = LabUtil.percentile(latencies, 50);
        result.p95Ms = LabUtil.percentile(latencies, 95);
        result.p99Ms = LabUtil.percentile(latencies, 99);
        result.serverMaxActive = server.maxActiveDownstream();
        result.serverMaxInFlight = server.maxInFlight();
        result.errors = errors;
        return result;
    }


    private static void sendSimpleHttp(int port, String path) throws IOException {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", port), 3_000);
            socket.setSoTimeout(5_000);
            String request = "GET " + path + " HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n";
            socket.getOutputStream().write(request.getBytes(StandardCharsets.US_ASCII));
            socket.getOutputStream().flush();
            byte[] buffer = new byte[1024];
            int total = 0;
            int read;
            while ((read = socket.getInputStream().read(buffer)) != -1) {
                total += read;
            }
            if (total == 0) {
                throw new IOException("empty response");
            }
        }
    }

    private static ExecutorService newExecutor(String executorKind, int fixedThreads) {
        if ("fixed".equals(executorKind)) {
            return Executors.newFixedThreadPool(fixedThreads, LabUtil.namedFactory("io-fixed-"));
        }
        if ("virtual".equals(executorKind) || "virtualBounded".equals(executorKind)) {
            return Executors.newVirtualThreadPerTaskExecutor();
        }
        throw new IllegalArgumentException("executor must be fixed, virtual or virtualBounded, got: " + executorKind);
    }

    private static final class IoRound {
        long wallMs;
        double throughputPerSecond;
        double p50Ms;
        double p95Ms;
        double p99Ms;
        int serverMaxActive;
        int serverMaxInFlight;
        int errors;
    }
}
