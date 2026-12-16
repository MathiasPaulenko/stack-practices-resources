-- Bottom-up ancestor chain for Gaming Laptops.
-- Mirrors queries/ancestors.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE ancestors AS (
    SELECT id, parent_id, name, 0 AS steps_up
    FROM categories
    WHERE id = 8  -- Gaming Laptops

    UNION ALL

    SELECT c.id, c.parent_id, c.name, a.steps_up + 1
    FROM categories c
    INNER JOIN ancestors a ON c.id = a.parent_id
)
SELECT id, name, steps_up
FROM ancestors
ORDER BY steps_up;
