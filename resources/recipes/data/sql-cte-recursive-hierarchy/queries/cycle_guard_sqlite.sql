WITH RECURSIVE traversal AS (
    SELECT
        id,
        parent_id,
        '|' || id || '|' AS path,
        1 AS depth,
        0 AS has_cycle
    FROM graph_nodes
    WHERE id = 1

    UNION ALL

    SELECT
        n.id,
        n.parent_id,
        t.path || n.id || '|',
        t.depth + 1,
        t.path LIKE '%|' || n.id || '|%'
    FROM graph_nodes n
    INNER JOIN traversal t ON n.parent_id = t.id
    WHERE t.has_cycle = 0
      AND t.depth < 20
)
SELECT id, depth, has_cycle, path
FROM traversal
ORDER BY depth, id;
