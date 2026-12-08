package com.stackpractices.pooling;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

/**
 * Correct borrow/use/release shape for HikariCP and OkHttp.
 *
 * The JDBC example deliberately uses pgJDBC properties. cachePrepStmts and
 * prepStmtCacheSize belong to MySQL Connector/J, not PostgreSQL.
 */
public final class HikariOkHttpExample {
    private HikariOkHttpExample() {
    }

    public static void main(String[] args) throws Exception {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(System.getenv().getOrDefault("JDBC_URL", "jdbc:postgresql://127.0.0.1:55432/bench"));
        config.setUsername(System.getenv().getOrDefault("PGUSER", "bench"));
        config.setPassword(System.getenv().getOrDefault("PGPASSWORD", "bench"));
        config.setMaximumPoolSize(4);
        config.setMinimumIdle(4);
        config.setConnectionTimeout(2_000);
        config.setIdleTimeout(10_000);
        config.setMaxLifetime(30_000);
        config.addDataSourceProperty("prepareThreshold", "5");
        config.addDataSourceProperty("preparedStatementCacheQueries", "256");
        config.addDataSourceProperty("preparedStatementCacheSizeMiB", "5");

        try (HikariDataSource dataSource = new HikariDataSource(config)) {
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement statement = connection.prepareStatement("SELECT pg_backend_pid()")) {
                try (ResultSet rows = statement.executeQuery()) {
                    rows.next();
                    System.out.println("postgres backend pid: " + rows.getInt(1));
                }
            }

            System.out.println("hikari saturation demo: maximumPoolSize=4 tasks=8 pg_sleep(1s)");
            java.util.Set<Integer> backendPids = java.util.concurrent.ConcurrentHashMap.newKeySet();
            java.util.concurrent.ExecutorService executor = java.util.concurrent.Executors.newFixedThreadPool(8);
            java.util.concurrent.CountDownLatch startGate = new java.util.concurrent.CountDownLatch(1);
            java.util.List<java.util.concurrent.Future<?>> futures = new java.util.ArrayList<>();
            for (int task = 0; task < 8; task++) {
                futures.add(executor.submit(() -> {
                    try {
                        startGate.await();
                        try (Connection connection = dataSource.getConnection();
                             PreparedStatement statement = connection.prepareStatement("SELECT pg_backend_pid(), pg_sleep(1)")) {
                            try (ResultSet rows = statement.executeQuery()) {
                                rows.next();
                                backendPids.add(rows.getInt(1));
                            }
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    } catch (java.sql.SQLException sql) {
                        throw new IllegalStateException("saturation query failed", sql);
                    }
                }));
            }
            long saturationStarted = System.nanoTime();
            startGate.countDown();
            for (int sample = 1; sample <= 4; sample++) {
                Thread.sleep(150);
                long elapsedMs = (System.nanoTime() - saturationStarted) / 1_000_000;
                System.out.println("t=" + elapsedMs + "ms active="
                    + dataSource.getHikariPoolMXBean().getActiveConnections()
                    + " idle=" + dataSource.getHikariPoolMXBean().getIdleConnections()
                    + " waiting=" + dataSource.getHikariPoolMXBean().getThreadsAwaitingConnection());
            }
            try {
                for (java.util.concurrent.Future<?> future : futures) {
                    future.get();
                }
            } finally {
                executor.shutdownNow();
            }
            System.out.println("completed=8 distinct_backend_pids=" + backendPids.size()
                + " wall_ms=" + ((System.nanoTime() - saturationStarted) / 1_000_000));
        }

        ConnectionPool httpPool = new ConnectionPool(4, 5, TimeUnit.MINUTES);
        OkHttpClient httpClient = new OkHttpClient.Builder()
            .connectionPool(httpPool)
            .connectTimeout(2, TimeUnit.SECONDS)
            .callTimeout(5, TimeUnit.SECONDS)
            .build();

        Request request = new Request.Builder()
            .url(System.getenv().getOrDefault("HTTP_BASE_URL", "http://127.0.0.1:18080") + "/fast")
            .build();

        try (Response response = httpClient.newCall(request).execute()) {
            System.out.println("http status: " + response.code());
            System.out.println("http body: " + response.body().string());
        }

        httpClient.dispatcher().executorService().shutdown();
        httpClient.connectionPool().evictAll();
    }
}
