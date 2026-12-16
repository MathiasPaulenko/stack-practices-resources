-- Category aggregation that separates own products from descendant products.
-- Mirrors queries/aggregation.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE category_descendants AS (
    SELECT id AS root_category_id, id AS category_id
    FROM categories

    UNION ALL

    SELECT cd.root_category_id, c.id
    FROM categories c
    INNER JOIN category_descendants cd ON c.parent_id = cd.category_id
)
SELECT
    c.id,
    c.name,
    SUM(CASE
        WHEN p.id IS NOT NULL AND p.category_id = c.id THEN 1
        ELSE 0
    END) AS own_product_count,
    SUM(CASE
        WHEN p.id IS NOT NULL AND p.category_id <> c.id THEN 1
        ELSE 0
    END) AS descendant_product_count,
    COUNT(p.id) AS total_product_count,
    ROUND(COALESCE(SUM(p.price), 0), 2) AS total_value_including_descendants
FROM category_descendants cd
INNER JOIN categories c ON c.id = cd.root_category_id
LEFT JOIN products p ON p.category_id = cd.category_id
GROUP BY c.id, c.name
ORDER BY c.id;
