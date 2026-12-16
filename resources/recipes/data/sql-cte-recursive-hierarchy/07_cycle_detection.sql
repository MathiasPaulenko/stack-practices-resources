-- PostgreSQL typed-array cycle detection. Run setup first, then create a cycle with: UPDATE graph_nodes SET parent_id = 2 WHERE id = 1;
-- Mirrors queries/cycle_array_postgres.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE traversal AS (
    SELECT
        id,
        parent_id,
        ARRAY[id] AS path,
        1 AS depth,
        false AS has_cycle
    FROM graph_nodes
    WHERE id = 1

    UNION ALL

    SELECT
        n.id,
        n.parent_id,
        t.path || n.id,
        t.depth + 1,
        n.id = ANY(t.path)
    FROM graph_nodes n
    INNER JOIN traversal t ON n.parent_id = t.id
    WHERE NOT t.has_cycle
      AND t.depth < 20
)
SELECT
    id,
    depth,
    has_cycle,
    array_to_string(path, ' > ') AS path
FROM traversal
ORDER BY depth, id;
