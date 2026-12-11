package stackpractices.caffeinelab;

import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class SpringBootMetricsDemo {
  public static void main(String[] args) {
    SpringApplication.run(SpringBootMetricsDemo.class, args);
  }

  @Bean
  CacheManager cacheManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.registerCustomCache("users", Caffeine.newBuilder()
        .maximumSize(100)
        .recordStats()
        .build());
    manager.registerCustomCache("sessions", Caffeine.newBuilder()
        .maximumSize(100)
        .build());
    return manager;
  }

  @RestController
  static class TouchController {
    private final CacheManager cacheManager;

    TouchController(CacheManager cacheManager) {
      this.cacheManager = cacheManager;
    }

    @GetMapping("/touch")
    Map<String, Object> touchRegisteredCaches() {
      int users = touch(cacheManager.getCache("users"));
      int sessions = touch(cacheManager.getCache("sessions"));
      Map<String, Object> response = new LinkedHashMap<>();
      response.put("usersGetCalls", users);
      response.put("sessionsGetCalls", sessions);
      return response;
    }

    @GetMapping("/touch-lazy")
    Map<String, Object> touchLazyCache() {
      int lazy = touch(cacheManager.getCache("lazy"));
      return Map.of("lazyGetCalls", lazy);
    }

    private int touch(Cache cache) {
      cache.get("same-key", () -> "value");
      cache.get("same-key", () -> "value-after-race");
      return 2;
    }
  }
}
