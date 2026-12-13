import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;
import org.jooq.DSLContext;
import org.jooq.Record;
import org.jooq.SQLDialect;
import org.jooq.impl.DSL;

public class SqlInjectionHarness {
    private static final String ATTACK = "x' OR '1'='1";
    private static final String APOSTROPHE_EMAIL = "o'connor@example.com";
    private static final String LIKE_INPUT = "50%_off";
    private static final String MALICIOUS_SORT = "name; DROP TABLE users--";
    private static final Pattern SCHEMA_NAME = Pattern.compile("[a-z][a-z0-9_]*");

    private static final Object[][] SEED_ROWS = {
            {1, "Alice Example", "alice@example.com", true, "2026-01-05T10:00:00Z"},
            {2, "Owen O'Connor", APOSTROPHE_EMAIL, true, "2026-01-04T10:00:00Z"},
            {3, "50%_off Promo", "promo@example.com", true, "2026-01-03T10:00:00Z"},
            {4, "50xAoff Clone", "clone@example.com", true, "2026-01-02T10:00:00Z"},
            {5, "Inactive User", "inactive@example.com", false, "2026-01-01T10:00:00Z"},
    };

    @FunctionalInterface
    private interface QueryAttempt {
        List<UserRow> run() throws SQLException;
    }

    private record Attempt(String outcome, List<UserRow> rows) {
    }

    private record CaseResult(
            String id,
            String input,
            String unprotectedOutcome,
            String protectedOutcome,
            boolean passed,
            String details
    ) {
    }

    public static void main(String[] args) throws Exception {
        String jdbcUrl = requiredEnv("JDBC_URL");
        String user = requiredEnv("DB_USER");
        String password = requiredEnv("DB_PASSWORD");
        String schema = System.getenv().getOrDefault("LAB_SCHEMA", "java_lab");

        try (Connection conn = DriverManager.getConnection(jdbcUrl, user, password)) {
            resetDatabase(conn, schema);
            String databaseVersion = queryDatabaseVersion(conn);
            List<CaseResult> cases = runCases(conn);
            boolean allPassed = cases.stream().allMatch(CaseResult::passed);
            writeOutputs(databaseVersion, cases, allPassed);
            if (!allPassed) {
                System.exit(1);
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " is required");
        }
        return value;
    }

    private static void resetDatabase(Connection conn, String schema) throws SQLException {
        if (!SCHEMA_NAME.matcher(schema).matches()) {
            throw new IllegalArgumentException("Invalid lab schema: " + schema);
        }

        try (Statement stmt = conn.createStatement()) {
            stmt.execute("DROP SCHEMA IF EXISTS " + schema + " CASCADE");
            stmt.execute("CREATE SCHEMA " + schema);
            stmt.execute("SET search_path TO " + schema);
            stmt.execute("""
                    CREATE TABLE users (
                        id integer PRIMARY KEY,
                        name text NOT NULL,
                        email text NOT NULL UNIQUE,
                        active boolean NOT NULL,
                        created_at timestamptz NOT NULL
                    )
                    """);
        }

        String insert = "INSERT INTO users (id, name, email, active, created_at) VALUES (?, ?, ?, ?, ?)";
        try (var stmt = conn.prepareStatement(insert)) {
            for (Object[] row : SEED_ROWS) {
                stmt.setInt(1, (Integer) row[0]);
                stmt.setString(2, (String) row[1]);
                stmt.setString(3, (String) row[2]);
                stmt.setBoolean(4, (Boolean) row[3]);
                stmt.setObject(5, OffsetDateTime.parse((String) row[4]));
                stmt.executeUpdate();
            }
        }
    }

    private static String queryDatabaseVersion(Connection conn) throws SQLException {
        try (Statement stmt = conn.createStatement();
             ResultSet rs = stmt.executeQuery("SELECT version()")) {
            rs.next();
            return rs.getString(1);
        }
    }

    private static List<UserRow> findUserConcatenated(Connection conn, String email) throws SQLException {
        String sql = "SELECT id, name, email FROM users WHERE email = '" + email + "' AND active = true";
        try (Statement stmt = conn.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) {
            return UserRepository.readUsers(rs);
        }
    }

    private static List<UserRow> searchUsersUnescaped(Connection conn, String searchTerm) throws SQLException {
        String sql = "SELECT id, name, email FROM users WHERE name LIKE ? ORDER BY name";
        try (var stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, "%" + searchTerm + "%");
            try (ResultSet rs = stmt.executeQuery()) {
                return UserRepository.readUsers(rs);
            }
        }
    }

    private static List<UserRow> findUsersJooqInterpolated(Connection conn, String email) {
        String sql = "SELECT id, name, email FROM users WHERE email = '" + email + "' AND active = true";
        return fetchJooqUsers(conn, sql);
    }

    private static List<UserRow> findUsersJooqBound(Connection conn, String email) {
        String sql = "SELECT id, name, email FROM users WHERE email = ? AND active = true";
        return fetchJooqUsers(conn, sql, email);
    }

    private static List<UserRow> fetchJooqUsers(Connection conn, String sql, Object... bindings) {
        DSLContext dsl = DSL.using(conn, SQLDialect.POSTGRES);
        List<UserRow> users = new ArrayList<>();
        for (Record row : dsl.resultQuery(sql, bindings).fetch()) {
            users.add(new UserRow(
                    row.get("id", Integer.class),
                    row.get("name", String.class),
                    row.get("email", String.class)
            ));
        }
        return users;
    }

    private static String rowsLabel(int count) {
        return count + (count == 1 ? " row returned" : " rows returned");
    }

    private static Attempt countOrError(QueryAttempt query) {
        try {
            List<UserRow> rows = query.run();
            return new Attempt(rowsLabel(rows.size()), rows);
        } catch (SQLException error) {
            return new Attempt("SQL syntax error", null);
        }
    }

    private static CaseResult caseResult(
            String id,
            String input,
            String unprotectedOutcome,
            String protectedOutcome,
            boolean passed,
            String details
    ) {
        return new CaseResult(id, input, unprotectedOutcome, protectedOutcome, passed, details);
    }

    private static List<CaseResult> runCases(Connection conn) throws SQLException {
        List<CaseResult> cases = new ArrayList<>();

        Attempt classicVulnerable = countOrError(() -> findUserConcatenated(conn, ATTACK));
        List<String> classicSafeRows = UserRepository.findActiveUserNames(conn, ATTACK);
        cases.add(caseResult(
                "classic_injection",
                ATTACK,
                classicVulnerable.outcome(),
                rowsLabel(classicSafeRows.size()),
                classicVulnerable.rows() != null && classicVulnerable.rows().size() == 4 && classicSafeRows.isEmpty(),
                "The concatenated query also returns rows that do not match the email predicate."
        ));

        Attempt apostropheVulnerable = countOrError(() -> findUserConcatenated(conn, APOSTROPHE_EMAIL));
        List<String> apostropheSafeRows = UserRepository.findActiveUserNames(conn, APOSTROPHE_EMAIL);
        cases.add(caseResult(
                "legitimate_apostrophe",
                APOSTROPHE_EMAIL,
                apostropheVulnerable.outcome(),
                rowsLabel(apostropheSafeRows.size()),
                apostropheVulnerable.rows() == null && apostropheSafeRows.size() == 1,
                "Binding fixes correctness for a valid email containing an apostrophe."
        ));

        List<UserRow> validRows = UserRepository.getUsersSorted(conn, "name", "asc", 2, 0);
        boolean rejected = false;
        try {
            UserRepository.getUsersSorted(conn, MALICIOUS_SORT, "asc", 20, 0);
        } catch (IllegalArgumentException error) {
            rejected = error.getMessage().startsWith("Invalid sort column:");
        }
        cases.add(caseResult(
                "order_by_allowlist",
                MALICIOUS_SORT,
                "payload becomes ORDER BY text",
                "rejected before execution",
                rejected && validRows.size() == 2 && validRows.get(0).name().equals("50%_off Promo"),
                "Valid sort by name asc starts with '" + validRows.get(0).name() + "'; the malicious key is rejected."
        ));

        boolean directionRejected = false;
        try {
            UserRepository.getUsersSorted(conn, "name", "DESC; DROP TABLE users--", 20, 0);
        } catch (IllegalArgumentException error) {
            directionRejected = error.getMessage().startsWith("Invalid sort direction:");
        }
        cases.add(caseResult(
                "sort_direction_allowlist",
                "DESC; DROP TABLE users--",
                "payload becomes sort direction text",
                "rejected before execution",
                directionRejected,
                "Sort direction accepts only ASC or DESC; anything else is rejected before SQL is built."
        ));

        List<UserRow> unescapedRows = searchUsersUnescaped(conn, LIKE_INPUT);
        List<UserRow> escapedRows = UserRepository.searchUsersByName(conn, LIKE_INPUT);
        cases.add(caseResult(
                "like_wildcards",
                LIKE_INPUT,
                rowsLabel(unescapedRows.size()),
                rowsLabel(escapedRows.size()),
                unescapedRows.size() == 2 && escapedRows.size() == 1,
                "Both queries bind the pattern; only the escaped one treats % and _ as literals."
        ));

        List<UserRow> ormUnsafeRows = findUsersJooqInterpolated(conn, ATTACK);
        List<UserRow> ormSafeRows = findUsersJooqBound(conn, ATTACK);
        cases.add(caseResult(
                "orm_raw_escape_hatch",
                ATTACK,
                rowsLabel(ormUnsafeRows.size()),
                rowsLabel(ormSafeRows.size()),
                ormUnsafeRows.size() == 4 && ormSafeRows.isEmpty(),
                "Interpolating into a jOOQ plain-SQL query reopens injection; a bind variable keeps the value as data."
        ));

        String insert = "INSERT INTO users (id, name, email, active, created_at) VALUES (?, ?, ?, ?, ?)";
        try (var stmt = conn.prepareStatement(insert)) {
            stmt.setInt(1, 100);
            stmt.setString(2, "Mallory");
            stmt.setString(3, ATTACK);
            stmt.setBoolean(4, true);
            stmt.setObject(5, OffsetDateTime.parse("2026-01-06T10:00:00Z"));
            stmt.executeUpdate();
        }

        String storedEmail;
        try (var stmt = conn.prepareStatement("SELECT email FROM users WHERE id = ?")) {
            stmt.setInt(1, 100);
            try (ResultSet rs = stmt.executeQuery()) {
                rs.next();
                storedEmail = rs.getString(1);
            }
        }
        List<UserRow> unsafeRows = findUserConcatenated(conn, storedEmail);
        List<String> safeRows = UserRepository.findActiveUserNames(conn, storedEmail);
        cases.add(caseResult(
                "second_order_injection",
                "stored email reused in a later query",
                rowsLabel(unsafeRows.size()),
                rowsLabel(safeRows.size()),
                unsafeRows.size() == 5 && safeRows.size() == 1,
                "The insert was parameterized; concatenating the stored value later reopens the hole."
        ));

        return cases;
    }

    private static void writeOutputs(String databaseVersion, List<CaseResult> cases, boolean allPassed) throws IOException {
        Files.createDirectories(Path.of("/results"));
        String driverVersion = org.postgresql.Driver.class.getPackage().getImplementationVersion();
        if (driverVersion == null) {
            driverVersion = "unknown";
        }
        String jooqVersion = org.jooq.Constants.VERSION;
        String driverLabel = "postgresql-jdbc " + driverVersion + "; jOOQ " + jooqVersion;

        StringBuilder json = new StringBuilder();
        json.append("{\n");
        json.append("  \"stack\": \"java\",\n");
        json.append("  \"driver\": ").append(quote(driverLabel)).append(",\n");
        json.append("  \"database_version\": ").append(quote(databaseVersion)).append(",\n");
        json.append("  \"verified_at\": ").append(quote(java.time.Instant.now().toString())).append(",\n");
        json.append("  \"cases\": [\n");
        for (int i = 0; i < cases.size(); i++) {
            CaseResult item = cases.get(i);
            json.append("    {\n");
            json.append("      \"case\": ").append(quote(item.id())).append(",\n");
            json.append("      \"input\": ").append(quote(item.input())).append(",\n");
            json.append("      \"unprotected_outcome\": ").append(quote(item.unprotectedOutcome())).append(",\n");
            json.append("      \"protected_outcome\": ").append(quote(item.protectedOutcome())).append(",\n");
            json.append("      \"passed\": ").append(item.passed()).append(",\n");
            json.append("      \"details\": ").append(quote(item.details())).append("\n");
            json.append("    }").append(i == cases.size() - 1 ? "\n" : ",\n");
        }
        json.append("  ],\n");
        json.append("  \"all_passed\": ").append(allPassed).append("\n");
        json.append("}\n");
        Files.writeString(Path.of("/results/java.json"), json.toString(), StandardCharsets.UTF_8);

        List<String> lines = new ArrayList<>();
        lines.add("java harness — " + driverLabel + " — " + databaseVersion);
        for (CaseResult item : cases) {
            String status = item.passed() ? "PASS" : "FAIL";
            lines.add(status + " " + item.id() + ": unprotected=" + item.unprotectedOutcome()
                    + "; protected=" + item.protectedOutcome());
        }
        Files.writeString(Path.of("/results/java.txt"), String.join("\n", lines) + "\n", StandardCharsets.UTF_8);
        System.out.println(String.join("\n", lines));
    }

    private static String quote(String value) {
        StringBuilder escaped = new StringBuilder("\"");
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            switch (c) {
                case '\\' -> escaped.append("\\\\");
                case '"' -> escaped.append("\\\"");
                case '\n' -> escaped.append("\\n");
                case '\r' -> escaped.append("\\r");
                case '\t' -> escaped.append("\\t");
                default -> escaped.append(c);
            }
        }
        return escaped.append("\"").toString();
    }
}
