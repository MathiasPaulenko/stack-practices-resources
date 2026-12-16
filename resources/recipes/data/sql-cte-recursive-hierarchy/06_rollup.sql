-- Roll-up that separates own amounts, strict descendants, and total including self.
-- Mirrors queries/rollup_correct.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE ancestry AS (
    SELECT id AS descendant_id, id AS ancestor_id
    FROM nodes

    UNION ALL

    SELECT a.descendant_id, current_node.parent_id
    FROM ancestry a
    INNER JOIN nodes current_node ON current_node.id = a.ancestor_id
    WHERE current_node.parent_id IS NOT NULL
)
SELECT
    n.id,
    n.name,
    ROUND(n.amount, 2) AS own_amount,
    ROUND(COALESCE(SUM(CASE
        WHEN a.descendant_id <> a.ancestor_id THEN child.amount
        ELSE 0
    END), 0), 2) AS strict_descendant_total,
    ROUND(COALESCE(SUM(child.amount), 0), 2) AS total_including_self
FROM nodes n
LEFT JOIN ancestry a ON a.ancestor_id = n.id
LEFT JOIN nodes child ON child.id = a.descendant_id
GROUP BY n.id, n.name, n.amount
ORDER BY n.id;
