import java.util.ArrayList;
import java.util.List;

/**
 * Low-level persistence. In production this writes to SQL;
 * here it keeps rows in memory so the lab can count inserts.
 */
public class OrderDatabase {
    public final List<String> rows = new ArrayList<>();

    public void insert(String row) {
        rows.add(row);
    }
}
