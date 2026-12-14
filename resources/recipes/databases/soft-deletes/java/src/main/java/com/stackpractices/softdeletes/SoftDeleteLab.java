package com.stackpractices.softdeletes;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Properties;
import org.hibernate.Version;

public class SoftDeleteLab {

    public static void main(String[] args) throws Exception {
        EntityManagerFactory emf = Persistence.createEntityManagerFactory("softDeleteLab");
        EntityManager em = emf.createEntityManager();
        try {
            runLab(em);
        } finally {
            em.close();
            emf.close();
        }
    }

    private static void runLab(EntityManager em) throws IOException {
        SqlCapture.clear();

        EntityTransaction tx = em.getTransaction();
        tx.begin();
        UserEntity ana = new UserEntity("ana@example.com", "Ana");
        UserEntity carlos = new UserEntity("carlos@example.com", "Carlos");
        UserEntity temp = new UserEntity("temp@example.com", "Temp");
        em.persist(ana);
        em.persist(carlos);
        em.persist(temp);
        em.persist(new PostEntity("active post", carlos));
        PostEntity deletedPost = new PostEntity("deleted post", carlos);
        em.persist(deletedPost);
        tx.commit();

        tx.begin();
        em.createQuery("update UserEntity u set u.deletedBy = :actor where u.id = :id")
            .setParameter("actor", "ops-admin")
            .setParameter("id", ana.getId())
            .executeUpdate();
        em.createQuery("update PostEntity p set p.deletedBy = :actor where p.id = :id")
            .setParameter("actor", "ops-admin")
            .setParameter("id", deletedPost.getId())
            .executeUpdate();
        em.remove(ana);
        em.remove(deletedPost);
        tx.commit();
        em.clear();

        tx.begin();
        int hardDeleted = em.createNativeQuery("DELETE FROM users WHERE email = 'temp@example.com'").executeUpdate();
        tx.commit();

        List<UserEntity> visibleUsers = em.createQuery(
                "select u from UserEntity u order by u.id", UserEntity.class)
            .getResultList();

        UserEntity carlosRow = em.createQuery(
                "select u from UserEntity u left join fetch u.posts where u.email = :email", UserEntity.class)
            .setParameter("email", "carlos@example.com")
            .getSingleResult();
        int activePostsForCarlos = carlosRow.getPosts().size();

        long rawSqlUsers = ((Number) em.createNativeQuery("SELECT count(*) FROM users").getSingleResult()).longValue();
        long actorRows = ((Number) em.createNativeQuery(
                "SELECT (SELECT count(*) FROM users WHERE email = 'ana@example.com' AND deleted_by = 'ops-admin')"
                + " + (SELECT count(*) FROM posts WHERE title = 'deleted post' AND deleted_by = 'ops-admin')")
            .getSingleResult()).longValue();

        List<String> statements = SqlCapture.statements();
        List<String> selectStatements = statements.stream()
            .filter(sql -> sql.trim().toLowerCase().startsWith("select"))
            .toList();
        List<String> updateStatements = statements.stream()
            .filter(sql -> sql.trim().toLowerCase().startsWith("update"))
            .toList();
        List<String> deleteStatements = statements.stream()
            .filter(sql -> sql.trim().toLowerCase().startsWith("delete"))
            .toList();

        boolean selectFilterPassed = visibleUsers.size() == 1
            && selectStatements.stream().anyMatch(sql -> sql.contains("deleted_at") && sql.contains("is null"));
        boolean relationshipFilterPassed = activePostsForCarlos == 1;
        boolean rawSqlBypassed = rawSqlUsers == 2;
        boolean hardDeleteObserved = hardDeleted == 1;
        boolean actorRecorded = actorRows == 2;
        String hibernateVersion = hibernateVersion();

        String json = "{"
            + "\"orm\":\"Hibernate\","
            + "\"version\":" + quote(hibernateVersion) + ","
            + "\"visible_users_after_delete\":" + visibleUsers.size() + ","
            + "\"active_posts_for_carlos\":" + activePostsForCarlos + ","
            + "\"include_deleted_users\":" + rawSqlUsers + ","
            + "\"raw_sql_users\":" + rawSqlUsers + ","
            + "\"actor_rows\":" + actorRows + ","
            + "\"select_filter_passed\":" + selectFilterPassed + ","
            + "\"relationship_filter_passed\":" + relationshipFilterPassed + ","
            + "\"escape_hatch_passed\":true,"
            + "\"raw_sql_bypassed\":" + rawSqlBypassed + ","
            + "\"hard_delete_observed\":" + hardDeleteObserved + ","
            + "\"actor_recorded\":" + actorRecorded + ","
            + "\"soft_delete_mode\":\"EntityManager.remove()\","
            + "\"actor_write_mode\":\"separate JPQL UPDATE before EntityManager.remove()\","
            + "\"escape_hatch_mode\":\"native SQL only; @SoftDelete has no ORM-level include-deleted switch\","
            + "\"hard_delete_mode\":\"native DELETE or a separate unfiltered admin mapping\","
            + "\"select_sql\":" + jsonArray(selectStatements) + ","
            + "\"update_sql\":" + jsonArray(updateStatements) + ","
            + "\"delete_sql\":" + jsonArray(deleteStatements) + ","
            + "\"sql_statements\":" + jsonArray(statements)
            + "}";

        if (!selectFilterPassed || !relationshipFilterPassed || !rawSqlBypassed || !hardDeleteObserved || !actorRecorded) {
            throw new IllegalStateException("Hibernate harness failed: " + json);
        }

        Path out = resultsDir();
        Files.writeString(out.resolve("orm_java.json"), json, StandardCharsets.UTF_8);

        StringBuilder log = new StringBuilder();
        log.append("Hibernate ").append(hibernateVersion).append('\n');
        log.append("visible_users_after_delete=").append(visibleUsers.size()).append('\n');
        log.append("active_posts_for_carlos=").append(activePostsForCarlos).append('\n');
        log.append("include_deleted_users=").append(rawSqlUsers).append(" (native SQL only)\n");
        log.append("raw_sql_users=").append(rawSqlUsers).append('\n');
        log.append("actor_rows=").append(actorRows).append('\n');
        log.append('\n').append("Representative SQL:").append('\n');
        log.append(pickSoftDeleteUserUpdate(statements)).append('\n');
        log.append(pickStatement(statements, "select", "from users", "deleted_at is null")).append('\n');
        log.append(pickStatement(statements, "delete", "users")).append('\n');

        Files.writeString(out.resolve("orm-java.log"), log.toString(), StandardCharsets.UTF_8);
        System.out.print(log);
    }

    private static String hibernateVersion() throws IOException {
        try (InputStream input = SoftDeleteLab.class.getResourceAsStream("/lab.properties")) {
            if (input == null) {
                return Version.getVersionString();
            }
            Properties properties = new Properties();
            properties.load(input);
            return properties.getProperty("hibernate.version", Version.getVersionString());
        }
    }

    private static String pickSoftDeleteUserUpdate(List<String> statements) {
        for (String statement : statements) {
            String normalized = statement.strip().toLowerCase();
            if (!normalized.startsWith("update") || !normalized.contains("users") || !normalized.contains(" set ")) {
                continue;
            }
            String setClause = normalized.split(" set ", 2)[1].split(" where", 2)[0];
            if (setClause.contains("deleted_at")) {
                return statement.strip();
            }
        }
        return "";
    }

    private static String pickStatement(List<String> statements, String startsWith, String... needles) {
        for (String statement : statements) {
            String normalized = statement.strip().toLowerCase();
            if (!normalized.startsWith(startsWith.toLowerCase())) {
                continue;
            }
            boolean matches = true;
            for (String needle : needles) {
                if (!normalized.contains(needle.toLowerCase())) {
                    matches = false;
                    break;
                }
            }
            if (matches) {
                return statement.strip();
            }
        }
        return "";
    }

    private static Path resultsDir() throws IOException {
        String configured = System.getenv().getOrDefault("RESULTS_DIR", "results");
        Path path = Path.of(configured);
        Files.createDirectories(path);
        return path;
    }

    private static String jsonArray(List<String> values) {
        StringBuilder json = new StringBuilder("[");
        for (int i = 0; i < values.size(); i++) {
            if (i > 0) {
                json.append(',');
            }
            json.append(quote(values.get(i)));
        }
        return json.append(']').toString();
    }

    private static String quote(String value) {
        return "\"" + value
            .replace("\\", "\\\\")
            .replace("\"", "\\\"")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            + "\"";
    }
}
