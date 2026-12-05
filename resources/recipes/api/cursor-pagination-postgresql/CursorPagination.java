// CursorPagination.java
// Java JDBC implementation of signed, filter-bound keyset pagination.
// JSON parsing is deliberately minimal because this example has no external
// dependencies; production code should use Jackson or Gson.

import java.nio.charset.StandardCharsets;
import java.sql.*;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class CursorPagination {

    private final Connection connection;
    private final String cursorSecret;

    public CursorPagination(Connection connection, String cursorSecret) {
        this.connection = connection;
        this.cursorSecret = cursorSecret;
    }

    public static final class CursorData {
        public final OffsetDateTime createdAt;
        public final String id;

        public CursorData(OffsetDateTime createdAt, String id) {
            this.createdAt = createdAt;
            this.id = id;
        }
    }

    public static final class PageResult {
        public final List<Object[]> data;
        public final String nextCursor;
        public final String prevCursor;
        public final boolean hasNext;
        public final boolean hasPrevious;

        public PageResult(List<Object[]> data, String nextCursor, String prevCursor,
                          boolean hasNext, boolean hasPrevious) {
            this.data = data;
            this.nextCursor = nextCursor;
            this.prevCursor = prevCursor;
            this.hasNext = hasNext;
            this.hasPrevious = hasPrevious;
        }
    }

    private static String b64(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    private static String hmac(String value, String secret) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder();
            for (byte b : digest) hex.append(String.format("%02x", b));
            return hex.substring(0, 32);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private String encodeCursor(CursorData cursor, String filterDigest) {
        long exp = System.currentTimeMillis() / 1000 + 3600;
        String json = String.format(
            "{\"v\":1,\"sort\":\"created_at_desc_id_desc\",\"values\":[\"%s\",\"%s\"],\"filters\":\"%s\",\"exp\":%d}",
            cursor.createdAt.toString(), cursor.id, filterDigest, exp
        );
        String body = b64(json.getBytes(StandardCharsets.UTF_8));
        return body + "." + hmac(body, cursorSecret);
    }

    private CursorData decodeCursor(String cursor, String filterDigest) {
        String[] parts = cursor.split("\\.", 2);
        if (parts.length != 2 || !hmac(parts[0], cursorSecret).equals(parts[1])) {
            throw new IllegalArgumentException("cursor signature mismatch");
        }
        String json = new String(Base64.getUrlDecoder().decode(parts[0]), StandardCharsets.UTF_8);
        if (!json.contains("\"filters\":\"" + filterDigest + "\"")) {
            throw new IllegalArgumentException("cursor does not match the requested filters");
        }
        int valuesStart = json.indexOf("\"values\":[\"") + 11;
        int split = json.indexOf("\",\"", valuesStart);
        int end = json.indexOf("\"]", split + 3);
        return new CursorData(
            OffsetDateTime.parse(json.substring(valuesStart, split)),
            json.substring(split + 3, end)
        );
    }

    public PageResult findPage(int limit, Optional<String> afterCursor, Optional<String> beforeCursor)
            throws SQLException {
        if (limit < 1 || limit > 100) throw new IllegalArgumentException("limit must be between 1 and 100");
        if (afterCursor.isPresent() && beforeCursor.isPresent()) {
            throw new IllegalArgumentException("use either afterCursor or beforeCursor, not both");
        }

        String filterDigest = "published-active";
        String query;
        CursorData cursor = null;
        boolean backward = beforeCursor.isPresent();

        if (afterCursor.isPresent()) {
            cursor = decodeCursor(afterCursor.get(), filterDigest);
            query = "SELECT id, created_at, title, score, status FROM posts " +
                    "WHERE status = 'published' AND deleted_at IS NULL " +
                    "AND (created_at, id) < (?, ?::uuid) " +
                    "ORDER BY created_at DESC, id DESC LIMIT ?";
        } else if (backward) {
            cursor = decodeCursor(beforeCursor.get(), filterDigest);
            query = "SELECT id, created_at, title, score, status FROM (" +
                    "  SELECT id, created_at, title, score, status FROM posts " +
                    "  WHERE status = 'published' AND deleted_at IS NULL " +
                    "  AND (created_at, id) > (?, ?::uuid) " +
                    "  ORDER BY created_at ASC, id ASC LIMIT ?" +
                    ") previous_rows ORDER BY created_at DESC, id DESC";
        } else {
            query = "SELECT id, created_at, title, score, status FROM posts " +
                    "WHERE status = 'published' AND deleted_at IS NULL " +
                    "ORDER BY created_at DESC, id DESC LIMIT ?";
        }

        try (PreparedStatement stmt = connection.prepareStatement(query)) {
            if (cursor != null) {
                stmt.setObject(1, cursor.createdAt);
                stmt.setObject(2, cursor.id);
                stmt.setInt(3, limit + 1);
            } else {
                stmt.setInt(1, limit + 1);
            }

            ResultSet rs = stmt.executeQuery();
            List<Object[]> rows = new ArrayList<>();
            while (rs.next()) {
                rows.add(new Object[]{
                    rs.getObject("id"), rs.getObject("created_at", OffsetDateTime.class), rs.getString("title"),
                    rs.getInt("score"), rs.getString("status")
                });
            }

            boolean hasExtra = rows.size() > limit;
            List<Object[]> data = new ArrayList<>(rows.subList(0, Math.min(limit, rows.size())));
            boolean hasNext = backward ? !data.isEmpty() : hasExtra;
            boolean hasPrevious = backward ? hasExtra : afterCursor.isPresent() && !data.isEmpty();

            String nextCursor = null;
            String prevCursor = null;
            if (hasNext && !data.isEmpty()) {
                Object[] last = data.get(data.size() - 1);
                nextCursor = encodeCursor(new CursorData((OffsetDateTime) last[1], String.valueOf(last[0])), filterDigest);
            }
            if (hasPrevious && !data.isEmpty()) {
                Object[] first = data.get(0);
                prevCursor = encodeCursor(new CursorData((OffsetDateTime) first[1], String.valueOf(first[0])), filterDigest);
            }
            return new PageResult(data, nextCursor, prevCursor, hasNext, hasPrevious);
        }
    }
}
