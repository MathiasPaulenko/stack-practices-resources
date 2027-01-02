import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedMemoizationContractTest {
    private BoundedMemoizationContractTest() {
    }

    public static void main(String[] args) throws Exception {
        int workers = 5;
        AtomicInteger loaderCalls = new AtomicInteger();
        CyclicBarrier start = new CyclicBarrier(workers);
        BoundedMemoization memoized = new BoundedMemoization(key -> {
            loaderCalls.incrementAndGet();
            try {
                Thread.sleep(75);
            } catch (InterruptedException exc) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(exc);
            }
            return new BoundedMemoization.Quote(key.sku(), key.region(), 1999);
        });

        ExecutorService pool = Executors.newFixedThreadPool(workers);
        List<Future<BoundedMemoization.Quote>> futures = new ArrayList<>();
        for (int index = 0; index < workers; index++) {
            futures.add(pool.submit(() -> {
                try {
                    start.await();
                    return memoized.quote("sku-42", "eu");
                } catch (Exception exc) {
                    throw new RuntimeException(exc);
                }
            }));
        }

        List<BoundedMemoization.Quote> results = new ArrayList<>();
        for (Future<BoundedMemoization.Quote> future : futures) {
            results.add(future.get(3, TimeUnit.SECONDS));
        }
        pool.shutdownNow();

        BoundedMemoization.Quote first = results.get(0);
        boolean sameImmutableInstance = results.stream().allMatch(quote -> quote == first);
        boolean correctValue = results.stream().allMatch(quote -> quote.priceCents() == 1999);
        if (loaderCalls.get() != 1 || !sameImmutableInstance || !correctValue) {
            throw new AssertionError(
                    "loaderCalls=" + loaderCalls.get()
                            + "; sameImmutableInstance=" + sameImmutableInstance
                            + "; correctValue=" + correctValue);
        }
        System.out.println(
                "artifactConcurrentLoaderCalls=1; workers=5; sameImmutableInstance=true");
    }
}
