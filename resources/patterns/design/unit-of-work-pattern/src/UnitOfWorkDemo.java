import java.sql.*;
import java.util.*;

/**
 * Unit of Work pattern over plain JDBC.
 *
 * The UoW disables auto-commit when it opens, batches every registered
 * change into one transaction, and rolls everything back on failure.
 * Without setAutoCommit(false), each statement would commit on its own
 * and rollback() would be a no-op.
 *
 * Run: javac UnitOfWorkDemo.java && java UnitOfWorkDemo
 *      (needs the SQLite JDBC driver on the classpath)
 */
public class UnitOfWorkDemo {

    public static void main(String[] args) throws SQLException {
        Connection conn = DriverManager.getConnection("jdbc:sqlite::memory:");
        conn.createStatement().execute(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)");

        UnitOfWork uow = new UnitOfWork(conn);
        User alice = new User("Alice", "alice@example.com");
        User bob = new User("Bob", "bob@example.com");

        uow.registerNew(alice);
        uow.registerNew(bob);
        uow.commit();
        System.out.println("Committed in one transaction: Alice id=" + alice.getId()
            + ", Bob id=" + bob.getId());
        uow.close();
        conn.close();
    }
}

class User {
    private Integer id;
    private String name;
    private String email;

    public User(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Integer getId() { return id; }
    public void setId(Integer id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}

enum ChangeAction { INSERT, UPDATE, DELETE }

record Change(User entity, ChangeAction action) {}

class UnitOfWork {
    private final Connection conn;
    private final List<Change> changes = new ArrayList<>();
    private boolean committed = false;

    public UnitOfWork(Connection conn) throws SQLException {
        this.conn = conn;
        // Without this, every statement auto-commits and rollback() does nothing.
        this.conn.setAutoCommit(false);
    }

    public void registerNew(User entity) { changes.add(new Change(entity, ChangeAction.INSERT)); }
    public void registerDirty(User entity) { changes.add(new Change(entity, ChangeAction.UPDATE)); }
    public void registerDeleted(User entity) { changes.add(new Change(entity, ChangeAction.DELETE)); }

    public void commit() throws SQLException {
        if (committed) throw new IllegalStateException("Already committed");
        try {
            for (Change change : changes) {
                switch (change.action()) {
                    case INSERT -> insert(change.entity());
                    case UPDATE -> update(change.entity());
                    case DELETE -> delete(change.entity());
                }
            }
            conn.commit();
            committed = true;
        } catch (SQLException e) {
            conn.rollback();
            throw e;
        }
    }

    public void close() throws SQLException {
        conn.setAutoCommit(true);
        conn.close();
    }

    private void insert(User user) throws SQLException {
        try (PreparedStatement stmt = conn.prepareStatement(
                "INSERT INTO users (name, email) VALUES (?, ?)", Statement.RETURN_GENERATED_KEYS)) {
            stmt.setString(1, user.getName());
            stmt.setString(2, user.getEmail());
            stmt.executeUpdate();
            try (ResultSet keys = stmt.getGeneratedKeys()) {
                if (keys.next()) user.setId(keys.getInt(1));
            }
        }
    }

    private void update(User user) throws SQLException {
        try (PreparedStatement stmt = conn.prepareStatement(
                "UPDATE users SET name = ?, email = ? WHERE id = ?")) {
            stmt.setString(1, user.getName());
            stmt.setString(2, user.getEmail());
            stmt.setInt(3, user.getId());
            stmt.executeUpdate();
        }
    }

    private void delete(User user) throws SQLException {
        try (PreparedStatement stmt = conn.prepareStatement("DELETE FROM users WHERE id = ?")) {
            stmt.setInt(1, user.getId());
            stmt.executeUpdate();
        }
    }
}
