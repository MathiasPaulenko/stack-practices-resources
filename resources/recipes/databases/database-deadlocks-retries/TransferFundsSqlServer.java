import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Arrays;

/**
 * SQL Server transfer shape. Error 1205 marks the deadlock victim.
 * In application code, retry the complete unit of work — not only the failed statement.
 */
public class TransferFundsSqlServer {
    private static final int SQL_SERVER_DEADLOCK_VICTIM = 1205;

    public static void transferOnce(Connection conn, int fromId, int toId, BigDecimal amount)
            throws SQLException {
        conn.setAutoCommit(false);
        int[] ids = Arrays.stream(new int[]{fromId, toId}).sorted().toArray();

        try (PreparedStatement lock = conn.prepareStatement(
                "SELECT id FROM accounts WITH (UPDLOCK, HOLDLOCK) WHERE id IN (?, ?) ORDER BY id")) {
            lock.setInt(1, ids[0]);
            lock.setInt(2, ids[1]);
            lock.executeQuery();
        }

        try (PreparedStatement update = conn.prepareStatement(
                "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
            update.setBigDecimal(1, amount.negate());
            update.setInt(2, fromId);
            update.executeUpdate();
            update.setBigDecimal(1, amount);
            update.setInt(2, toId);
            update.executeUpdate();
        }
        conn.commit();
    }

    public static boolean isDeadlockVictim(SQLException error) {
        return error.getErrorCode() == SQL_SERVER_DEADLOCK_VICTIM;
    }
}
