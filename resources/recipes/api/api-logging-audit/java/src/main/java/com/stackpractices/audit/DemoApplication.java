package com.stackpractices.audit;

import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.core.Ordered;

@SpringBootApplication
public class DemoApplication {
    private static final String FIXED_TIMESTAMP = "2026-12-17T12:00:00.000Z";

    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    AuditCore.AuditEventEmitter auditEventEmitter() throws IOException {
        Path outDir = Paths.get(System.getenv().getOrDefault("AUDIT_OUT_DIR", "../out/java"));
        AuditCore.JsonlAuditSink sink = new AuditCore.JsonlAuditSink(outDir.resolve("audit.jsonl"));
        if ("true".equals(System.getenv("AUDIT_TEST_MODE"))) {
            AtomicInteger count = new AtomicInteger();
            return new AuditCore.AuditEventEmitter(
                    "orders-api",
                    sink,
                    () -> FIXED_TIMESTAMP,
                    () -> String.format("00000000-0000-4000-8000-%012x", count.incrementAndGet()));
        }
        return new AuditCore.AuditEventEmitter("orders-api", sink);
    }

    @Bean
    FilterRegistrationBean<AuditCore.AuditFilter> auditFilter(AuditCore.AuditEventEmitter emitter) {
        FilterRegistrationBean<AuditCore.AuditFilter> registration = new FilterRegistrationBean<>();
        registration.setFilter(new AuditCore.AuditFilter(emitter));
        registration.addUrlPatterns("/*");
        registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return registration;
    }
}
