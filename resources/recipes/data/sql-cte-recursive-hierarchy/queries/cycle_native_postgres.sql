WITH RECURSIVE traversal(id, parent_id, depth) AS (
    SELECT id, parent_id, 1
    FROM graph_nodes
    WHERE id = 1

    UNION ALL

    SELECT n.id, n.parent_id, t.depth + 1
    FROM graph_nodes n
    INNER JOIN traversal t ON n.parent_id = t.id
    WHERE t.depth < 20
)
CYCLE id SET is_cycle TO true DEFAULT false USING cycle_path
SELECT id, depth, is_cycle, cycle_path::text AS cycle_path
FROM traversal
ORDER BY depth, id;
