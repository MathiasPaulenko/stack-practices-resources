package stackpractices.caffeinelab;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class CaffeineLab {
  private static final int CACHE_SIZE = 100;
  private static final int HOT_KEYS = 50;
  private static final int SCAN_KEYS = 100;
  private static final int WARM_ROUNDS = 30;

  private CaffeineLab() {
  }

  public static void main(String[] args) throws Exception {
    System.out.println("caffeineVersion=" + Caffeine.class.getPackage().getImplementationVersion());
    System.out.println("javaVersion=" + System.getProperty("java.version"));
    scanResistance();
    concurrentMisses();
    refreshVsExpire();
    lazyExpiry();
    weakKeysIdentity();
  }

  private static void scanResistance() {
    int trials = 10;
    int[] caffeineHits = new int[trials];
    int[] lruHits = new int[trials];
    for (int trial = 0; trial < trials; trial++) {
      ScanResult result = runScanTrial();
      caffeineHits[trial] = result.caffeineHits();
      lruHits[trial] = result.lruHits();
    }

    System.out.println("[scan]");
    System.out.println("cacheSize=" + CACHE_SIZE);
    System.out.println("hotKeys=" + HOT_KEYS);
    System.out.println("scanKeys=" + SCAN_KEYS);
    System.out.println("warmRounds=" + WARM_ROUNDS);
    System.out.println("trials=" + trials);
    System.out.println("caffeineHotHitsByTrial=" + java.util.Arrays.toString(caffeineHits));
    System.out.println("lruHotHitsByTrial=" + java.util.Arrays.toString(lruHits));
    System.out.println("caffeineHotHitsMedian=" + median(caffeineHits));
    System.out.println("lruHotHitsMedian=" + median(lruHits));
  }

  private static ScanResult runScanTrial() {
    Cache<String, Integer> caffeine = Caffeine.newBuilder()
        .maximumSize(CACHE_SIZE)
        .build();
    LruCache<String, Integer> lru = new LruCache<>(CACHE_SIZE);

    for (int round = 0; round < WARM_ROUNDS; round++) {
      for (int i = 0; i < HOT_KEYS; i++) {
        accessCaffeine(caffeine, "hot-" + i);
        accessLru(lru, "hot-" + i);
      }
    }

    for (int i = 0; i < SCAN_KEYS; i++) {
      accessCaffeine(caffeine, "scan-" + i);
      caffeine.cleanUp();
      accessLru(lru, "scan-" + i);
    }
    caffeine.cleanUp();

    int caffeineHits = 0;
    int lruHits = 0;
    for (int i = 0; i < HOT_KEYS; i++) {
      if (caffeine.getIfPresent("hot-" + i) != null) {
        caffeineHits++;
      }
      if (lru.get("hot-" + i) != null) {
        lruHits++;
      }
    }
    return new ScanResult(caffeineHits, lruHits);
  }

  private static int median(int[] values) {
    int[] copy = java.util.Arrays.copyOf(values, values.length);
    java.util.Arrays.sort(copy);
    return copy[copy.length / 2];
  }

  private record ScanResult(int caffeineHits, int lruHits) {
  }

  private static void concurrentMisses() throws Exception {
    int callers = 50;
    AtomicInteger loadingInvocations = new AtomicInteger();
    LoadingCache<String, String> loadingCache = Caffeine.newBuilder()
        .maximumSize(10)
        .build(key -> slowLoad(key, loadingInvocations));

    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<String>> futures = new ArrayList<>();
    for (int i = 0; i < callers; i++) {
      futures.add(pool.submit(() -> {
        start.await();
        return loadingCache.get("same-key");
      }));
    }
    start.countDown();
    for (Future<String> future : futures) {
      future.get();
    }

    ConcurrentHashMap<String, String> naive = new ConcurrentHashMap<>();
    AtomicInteger naiveInvocations = new AtomicInteger();
    CountDownLatch naiveStart = new CountDownLatch(1);
    List<Future<?>> naiveFutures = new ArrayList<>();
    for (int i = 0; i < callers; i++) {
      naiveFutures.add(pool.submit(() -> {
        naiveStart.await();
        String value = naive.get("same-key");
        if (value == null) {
          value = slowLoad("same-key", naiveInvocations);
          naive.put("same-key", value);
        }
        return value;
      }));
    }
    naiveStart.countDown();
    for (Future<?> future : naiveFutures) {
      future.get();
    }
    pool.shutdown();

    System.out.println("[misses]");
    System.out.println("callers=" + callers);
    System.out.println("loadingCacheLoaderInvocations=" + loadingInvocations.get());
    System.out.println("naiveLoaderInvocations=" + naiveInvocations.get());
  }

  private static void refreshVsExpire() throws Exception {
    ManualTicker expireTicker = new ManualTicker();
    ManualTicker refreshTicker = new ManualTicker();
    AtomicInteger expireLoads = new AtomicInteger();
    AtomicInteger refreshLoads = new AtomicInteger();

    LoadingCache<String, String> expiring = Caffeine.newBuilder()
        .ticker(expireTicker)
        .expireAfterWrite(1, TimeUnit.SECONDS)
        .build(key -> slowLoad(key, expireLoads));

    LoadingCache<String, String> refreshing = Caffeine.newBuilder()
        .ticker(refreshTicker)
        .expireAfterWrite(10, TimeUnit.SECONDS)
        .refreshAfterWrite(1, TimeUnit.SECONDS)
        .build(key -> slowLoad(key, refreshLoads));

    expiring.get("hot");
    refreshing.get("hot");
    expireTicker.advanceMillis(1_500);
    refreshTicker.advanceMillis(1_500);

    long expireStart = System.nanoTime();
    expiring.get("hot");
    long expireMillis = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - expireStart);

    long refreshStart = System.nanoTime();
    refreshing.get("hot");
    long refreshMillis = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - refreshStart);
    waitFor(() -> refreshLoads.get() >= 2);

    System.out.println("[refresh]");
    System.out.println("loaderSleepMillis=120");
    System.out.println("expireAfterWriteBlockingReadMillis=" + expireMillis);
    System.out.println("refreshAfterWriteStaleReadMillis=" + refreshMillis);
    System.out.println("expireLoaderInvocations=" + expireLoads.get());
    System.out.println("refreshLoaderInvocations=" + refreshLoads.get());
  }

  private static void lazyExpiry() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(1, TimeUnit.SECONDS)
        .build();

    cache.put("session", "expired-value");
    ticker.advanceMillis(2_000);
    long beforeRead = cache.estimatedSize();
    boolean visible = cache.getIfPresent("session") != null;
    long afterRead = cache.estimatedSize();
    cache.cleanUp();
    long afterCleanup = cache.estimatedSize();

    System.out.println("[lazy-expiry]");
    System.out.println("estimatedSizeBeforeRead=" + beforeRead);
    System.out.println("visibleAfterExpiry=" + visible);
    System.out.println("estimatedSizeAfterRead=" + afterRead);
    System.out.println("estimatedSizeAfterCleanup=" + afterCleanup);
  }

  private static void weakKeysIdentity() {
    Cache<String, String> cache = Caffeine.newBuilder()
        .weakKeys()
        .build();
    String key1 = new String("tenant-settings");
    String key2 = new String("tenant-settings");
    cache.put(key1, "value");

    System.out.println("[weak-keys]");
    System.out.println("keysEquals=" + key1.equals(key2));
    System.out.println("sameReference=" + (key1 == key2));
    System.out.println("lookupOriginalKeyHit=" + (cache.getIfPresent(key1) != null));
    System.out.println("lookupEqualKeyHit=" + (cache.getIfPresent(key2) != null));
  }

  private static void accessCaffeine(Cache<String, Integer> cache, String key) {
    if (cache.getIfPresent(key) == null) {
      cache.put(key, 1);
    }
  }

  private static void accessLru(LruCache<String, Integer> cache, String key) {
    if (cache.get(key) == null) {
      cache.put(key, 1);
    }
  }

  private static String slowLoad(String key, AtomicInteger invocations) {
    invocations.incrementAndGet();
    try {
      Thread.sleep(120);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
    }
    return "value-for-" + key;
  }

  private static void waitFor(Check check) throws InterruptedException {
    long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
    while (!check.done() && System.nanoTime() < deadline) {
      Thread.sleep(5);
    }
  }

  @FunctionalInterface
  private interface Check {
    boolean done();
  }

  private static final class LruCache<K, V> extends LinkedHashMap<K, V> {
    private final int maximumSize;

    private LruCache(int maximumSize) {
      super(16, 0.75f, true);
      this.maximumSize = maximumSize;
    }

    @Override
    protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
      return size() > maximumSize;
    }
  }

  private static final class ManualTicker implements Ticker {
    private final AtomicLong nanos = new AtomicLong();

    @Override
    public long read() {
      return nanos.get();
    }

    void advanceMillis(long millis) {
      nanos.addAndGet(Duration.ofMillis(millis).toNanos());
    }
  }
}
