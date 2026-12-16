-- Basic recursive descent over the category tree.
-- Mirrors queries/descendants.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE category_tree AS (
    SELECT id, parent_id, name, 1 AS depth
    FROM categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.id, c.parent_id, c.name, ct.depth + 1
    FROM categories c
    INNER JOIN category_tree ct ON c.parent_id = ct.id
)
SELECT id, parent_id, name, depth
FROM category_tree
ORDER BY depth, id;
