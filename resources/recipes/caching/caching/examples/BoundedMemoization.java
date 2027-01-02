import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.Objects;
import java.util.function.Function;

public final class BoundedMemoization {
    public record QuoteKey(String sku, String region) {
        public QuoteKey {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(region, "region");
        }
    }

    public record Quote(String sku, String region, long priceCents) {
    }

    private final LoadingCache<QuoteKey, Quote> cache;

    public BoundedMemoization(Function<QuoteKey, Quote> loader) {
        this.cache = Caffeine.newBuilder()
                .maximumSize(128)
                .expireAfterWrite(Duration.ofMinutes(5))
                .build(loader::apply);
    }

    public Quote quote(String sku, String region) {
        return cache.get(new QuoteKey(sku, region));
    }

    public static void main(String[] args) {
        BoundedMemoization memoized = new BoundedMemoization(
                key -> new Quote(key.sku(), key.region(), 1999));
        Quote first = memoized.quote("sku-42", "eu");
        Quote second = memoized.quote("sku-42", "eu");
        if (first != second) {
            throw new AssertionError("equal keys should reuse the cached immutable value");
        }
        System.out.println("memoized immutable value: " + second);
    }
}
