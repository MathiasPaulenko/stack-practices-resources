import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Small teaching implementation with explicit executor ownership and a single
 * half-open probe. Production services should normally use a maintained library.
 */
public class CircuitBreaker {
    enum State { CLOSED, OPEN, HALF_OPEN }

    private final int failureThreshold;
    private final long openDurationMs;
    private final Executor executor;

    private State state = State.CLOSED;
    private int consecutiveFailures;
    private long openedAtMs;
    private boolean halfOpenProbeInFlight;

    public CircuitBreaker(int failureThreshold, long openDurationMs, Executor executor) {
        if (failureThreshold < 1) {
            throw new IllegalArgumentException("failureThreshold must be positive");
        }
        if (openDurationMs < 1) {
            throw new IllegalArgumentException("openDurationMs must be positive");
        }
        this.failureThreshold = failureThreshold;
        this.openDurationMs = openDurationMs;
        this.executor = executor;
    }

    public <T> CompletableFuture<T> execute(java.util.function.Supplier<T> supplier) {
        if (!admit()) {
            return CompletableFuture.failedFuture(new IllegalStateException("circuit open"));
        }

        CompletableFuture<T> result = new CompletableFuture<>();
        executor.execute(() -> {
            try {
                result.complete(supplier.get());
            } catch (Throwable failure) {
                result.completeExceptionally(failure);
            }
        });
        result.whenComplete((ignored, failure) -> {
            if (failure == null) {
                onSuccess();
            } else {
                onFailure();
            }
        });
        return result;
    }

    private synchronized boolean admit() {
        if (state == State.CLOSED) {
            return true;
        }
        if (state == State.OPEN) {
            long elapsed = System.currentTimeMillis() - openedAtMs;
            if (elapsed < openDurationMs || halfOpenProbeInFlight) {
                return false;
            }
            state = State.HALF_OPEN;
        }
        if (halfOpenProbeInFlight) {
            return false;
        }
        halfOpenProbeInFlight = true;
        return true;
    }

    private synchronized void onSuccess() {
        state = State.CLOSED;
        consecutiveFailures = 0;
        halfOpenProbeInFlight = false;
    }

    private synchronized void onFailure() {
        if (state == State.HALF_OPEN || ++consecutiveFailures >= failureThreshold) {
            state = State.OPEN;
            openedAtMs = System.currentTimeMillis();
        }
        halfOpenProbeInFlight = false;
    }

    public static void main(String[] args) throws Exception {
        AtomicInteger calls = new AtomicInteger();
        CircuitBreaker breaker = new CircuitBreaker(2, 100, Runnable::run);
        for (int i = 0; i < 2; i++) {
            breaker.execute(() -> {
                calls.incrementAndGet();
                throw new IllegalStateException("boom");
            }).exceptionally(ignored -> null).join();
        }
        breaker.execute(calls::incrementAndGet).exceptionally(ignored -> -1).join();
        if (calls.get() != 2) {
            throw new AssertionError("open circuit admitted work");
        }
        Thread.sleep(120);
        breaker.execute(calls::incrementAndGet).join();
        if (calls.get() != 3) {
            throw new AssertionError("half-open probe did not close the circuit");
        }
        System.out.println("circuit-breaker-invariants-ok");
    }
}
