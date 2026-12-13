import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class UserRepository {
    private static final Map<String, String> ALLOWED_SORT_COLUMNS = Map.of(
            "name", "name",
            "email", "email",
            "created_at", "created_at"
    );

    private UserRepository() {
    }

    public static List<String> findActiveUserNames(Connection conn, String email) throws SQLException {
        String sql = "SELECT name FROM users WHERE email = ? AND active = ?";
        List<String> names = new ArrayList<>();
        try (PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, email);
            stmt.setBoolean(2, true);
            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    names.add(rs.getString("name"));
                }
            }
        }
        return names;
    }

    public static List<UserRow> getUsersSorted(
            Connection conn,
            String sortBy,
            String sortDir,
            int limit,
            int offset
    ) throws SQLException {
        String column = ALLOWED_SORT_COLUMNS.get(sortBy);
        if (column == null) {
            throw new IllegalArgumentException("Invalid sort column: " + sortBy);
        }

        String direction = sortDir.toUpperCase(Locale.ROOT);
        if (!direction.equals("ASC") && !direction.equals("DESC")) {
            throw new IllegalArgumentException("Invalid sort direction: " + sortDir);
        }
        String sql = "SELECT id, name, email, created_at FROM users "
                + "WHERE active = true ORDER BY " + column + " " + direction
                + " LIMIT ? OFFSET ?";
        try (PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setInt(1, limit);
            stmt.setInt(2, offset);
            try (ResultSet rs = stmt.executeQuery()) {
                return readUsers(rs);
            }
        }
    }

    public static List<UserRow> searchUsersByName(Connection conn, String searchTerm) throws SQLException {
        String escapedTerm = escapeLikeTerm(searchTerm);
        String sql = "SELECT id, name, email FROM users "
                + "WHERE name LIKE ? ESCAPE '\\' "
                + "ORDER BY name LIMIT ?";
        try (PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, "%" + escapedTerm + "%");
            stmt.setInt(2, 20);
            try (ResultSet rs = stmt.executeQuery()) {
                return readUsers(rs);
            }
        }
    }

    private static String escapeLikeTerm(String term) {
        return term
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_");
    }

    static List<UserRow> readUsers(ResultSet rs) throws SQLException {
        List<UserRow> users = new ArrayList<>();
        while (rs.next()) {
            users.add(new UserRow(
                    rs.getInt("id"),
                    rs.getString("name"),
                    rs.getString("email")
            ));
        }
        return users;
    }
}
