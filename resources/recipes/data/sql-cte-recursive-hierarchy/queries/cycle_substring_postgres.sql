WITH RECURSIVE traversal AS (
    SELECT
        id,
        parent_id,
        CAST(id AS VARCHAR(1000)) AS path,
        1 AS depth,
        false AS has_cycle
    FROM graph_nodes
    WHERE id = 1

    UNION ALL

    SELECT
        n.id,
        n.parent_id,
        CAST(t.path || ' -> ' || CAST(n.id AS VARCHAR(1000)) AS VARCHAR(1000)),
        t.depth + 1,
        POSITION(CAST(n.id AS VARCHAR(1000)) IN t.path) > 0
    FROM graph_nodes n
    INNER JOIN traversal t ON n.parent_id = t.id
    WHERE t.has_cycle = false
      AND t.depth < 20
)
SELECT id, depth, has_cycle, path
FROM traversal
ORDER BY depth, id;
