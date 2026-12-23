import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class LabUtil {
    private LabUtil() {
    }

    static Map<String, String> parseOptions(String[] args) {
        Map<String, String> values = new HashMap<>();
        for (int i = 1; i < args.length; i++) {
            String key = args[i];
            if (!key.startsWith("--")) {
                throw new IllegalArgumentException("Expected --key at position " + i + ": " + key);
            }
            if (i + 1 >= args.length || args[i + 1].startsWith("--")) {
                values.put(key.substring(2), "true");
            } else {
                values.put(key.substring(2), args[++i]);
            }
        }
        return values;
    }

    static int intOption(Map<String, String> options, String key, int fallback) {
        return Integer.parseInt(options.getOrDefault(key, Integer.toString(fallback)));
    }

    static long longOption(Map<String, String> options, String key, long fallback) {
        return Long.parseLong(options.getOrDefault(key, Long.toString(fallback)));
    }

    static String stringOption(Map<String, String> options, String key, String fallback) {
        return options.getOrDefault(key, fallback);
    }

    static void shutdownAndAwait(ExecutorService executor, long timeoutMs) throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(timeoutMs, TimeUnit.MILLISECONDS)) {
            executor.shutdownNow();
            executor.awaitTermination(2, TimeUnit.SECONDS);
        }
    }

    static double percentile(List<Double> values, double percentile) {
        if (values.isEmpty()) {
            return Double.NaN;
        }
        List<Double> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = (int) Math.ceil(percentile / 100.0 * sorted.size()) - 1;
        return sorted.get(Math.max(0, Math.min(index, sorted.size() - 1)));
    }

    static String number(double value) {
        if (Double.isNaN(value)) {
            return "";
        }
        return String.format(Locale.ROOT, "%.2f", value);
    }

    static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return runnable -> {
            Thread thread = new Thread(runnable, prefix + sequence.incrementAndGet());
            thread.setDaemon(false);
            return thread;
        };
    }

    /** Minimal HTTP server whose handler sleeps while optionally bounded by a downstream semaphore. */
    static final class DelayedHttpServer implements AutoCloseable {
        private final ServerSocket serverSocket;
        private final ExecutorService connectionExecutor;
        private final Thread acceptThread;
        private final Semaphore downstreamPermits;
        private final AtomicInteger activeDownstream = new AtomicInteger();
        private final AtomicInteger maxActiveDownstream = new AtomicInteger();
        private final AtomicInteger inFlight = new AtomicInteger();
        private final AtomicInteger maxInFlight = new AtomicInteger();
        private final int delayMs;
        private volatile boolean running = true;

        DelayedHttpServer(int delayMs, int downstreamLimit) throws IOException {
            this.delayMs = delayMs;
            this.downstreamPermits = downstreamLimit > 0 ? new Semaphore(downstreamLimit) : null;
            this.serverSocket = new ServerSocket(0, 512, InetAddress.getByName("127.0.0.1"));
            this.connectionExecutor = Executors.newFixedThreadPool(256, namedFactory("http-server-"));
            this.acceptThread = new Thread(this::acceptLoop, "http-acceptor");
            this.acceptThread.setDaemon(true);
            this.acceptThread.start();
        }

        int port() {
            return serverSocket.getLocalPort();
        }

        int maxActiveDownstream() {
            return maxActiveDownstream.get();
        }

        int maxInFlight() {
            return maxInFlight.get();
        }

        void resetMaxActiveDownstream() {
            maxActiveDownstream.set(0);
            maxInFlight.set(0);
        }

        private void acceptLoop() {
            while (running) {
                try {
                    Socket socket = serverSocket.accept();
                    connectionExecutor.submit(() -> handle(socket));
                } catch (SocketException closed) {
                    return;
                } catch (IOException acceptFailure) {
                    if (running) {
                        acceptFailure.printStackTrace(System.err);
                    }
                }
            }
        }

        private void handle(Socket socket) {
            try (socket) {
                discardHttpHeaders(socket.getInputStream());
                int currentInFlight = inFlight.incrementAndGet();
                maxInFlight.accumulateAndGet(currentInFlight, Math::max);
                try {
                    if (downstreamPermits != null) {
                        downstreamPermits.acquire();
                    }
                    try {
                        int active = activeDownstream.incrementAndGet();
                        maxActiveDownstream.accumulateAndGet(active, Math::max);
                        Thread.sleep(delayMs);
                        byte[] body = "ok".getBytes(java.nio.charset.StandardCharsets.UTF_8);
                        String headers = "HTTP/1.1 200 OK\r\nContent-Length: " + body.length
                                + "\r\nConnection: close\r\n\r\n";
                        OutputStream out = socket.getOutputStream();
                        out.write(headers.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                        out.write(body);
                        out.flush();
                    } finally {
                        activeDownstream.decrementAndGet();
                        if (downstreamPermits != null) {
                            downstreamPermits.release();
                        }
                    }
                } finally {
                    inFlight.decrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } catch (IOException ignored) {
                // Clients can close during shutdown; measurement errors are counted client-side.
            }
        }

        private static void discardHttpHeaders(InputStream in) throws IOException {
            int matched = 0;
            int b;
            byte[] terminator = {'\r', '\n', '\r', '\n'};
            while ((b = in.read()) != -1) {
                if (b == terminator[matched]) {
                    matched++;
                } else {
                    matched = b == '\r' ? 1 : 0;
                }
                if (matched == terminator.length) {
                    return;
                }
            }
        }

        @Override
        public void close() throws InterruptedException, IOException {
            running = false;
            serverSocket.close();
            shutdownAndAwait(connectionExecutor, 2_000);
        }
    }

    /** Tiny byte echo server used by the pinning experiment. */
    static final class DelayedByteServer implements AutoCloseable {
        private final ServerSocket serverSocket;
        private final ExecutorService connectionExecutor;
        private final Thread acceptThread;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger maxActive = new AtomicInteger();
        private final int delayMs;
        private volatile boolean running = true;

        DelayedByteServer(int delayMs) throws IOException {
            this.delayMs = delayMs;
            this.serverSocket = new ServerSocket(0, 512, InetAddress.getByName("127.0.0.1"));
            this.connectionExecutor = Executors.newFixedThreadPool(256, namedFactory("byte-server-"));
            this.acceptThread = new Thread(this::acceptLoop, "byte-acceptor");
            this.acceptThread.setDaemon(true);
            this.acceptThread.start();
        }

        int port() {
            return serverSocket.getLocalPort();
        }

        int maxActive() {
            return maxActive.get();
        }

        void resetMaxActive() {
            maxActive.set(0);
        }

        private void acceptLoop() {
            while (running) {
                try {
                    Socket socket = serverSocket.accept();
                    connectionExecutor.submit(() -> handle(socket));
                } catch (SocketException closed) {
                    return;
                } catch (IOException acceptFailure) {
                    if (running) {
                        acceptFailure.printStackTrace(System.err);
                    }
                }
            }
        }

        private void handle(Socket socket) {
            try (socket) {
                if (socket.getInputStream().read() == -1) {
                    return;
                }
                int current = active.incrementAndGet();
                maxActive.accumulateAndGet(current, Math::max);
                try {
                    Thread.sleep(delayMs);
                    socket.getOutputStream().write(1);
                    socket.getOutputStream().flush();
                } finally {
                    active.decrementAndGet();
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } catch (IOException ignored) {
                // Measurement errors are counted client-side.
            }
        }

        @Override
        public void close() throws InterruptedException, IOException {
            running = false;
            serverSocket.close();
            shutdownAndAwait(connectionExecutor, 2_000);
        }
    }
}
