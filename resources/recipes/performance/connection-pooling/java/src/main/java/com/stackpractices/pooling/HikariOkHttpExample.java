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
        config.setConnectionTimeout(500);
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

            System.out.println("hikari active: " + dataSource.getHikariPoolMXBean().getActiveConnections());
            System.out.println("hikari idle: " + dataSource.getHikariPoolMXBean().getIdleConnections());
            System.out.println("hikari waiting: " + dataSource.getHikariPoolMXBean().getThreadsAwaitingConnection());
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
