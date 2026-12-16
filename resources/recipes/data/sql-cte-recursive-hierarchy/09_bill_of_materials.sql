-- Bill-of-materials explosion with multiplied quantities and repeated components aggregated.
-- Mirrors queries/bom.sql, which is executed by run_harness.py.
-- Load setup_test_data.sql first when running this file interactively.

WITH RECURSIVE bom_explosion AS (
    SELECT
        component_id,
        assembly_id,
        quantity,
        quantity AS extended_quantity,
        1 AS bom_level
    FROM bill_of_materials
    WHERE assembly_id = 'PRODUCT-001'

    UNION ALL

    SELECT
        b.component_id,
        b.assembly_id,
        b.quantity,
        b.quantity * be.extended_quantity,
        be.bom_level + 1
    FROM bill_of_materials b
    INNER JOIN bom_explosion be ON b.assembly_id = be.component_id
    WHERE be.bom_level < 20
)
SELECT
    component_id,
    SUM(extended_quantity) AS total_required,
    COUNT(*) AS path_count,
    MIN(bom_level) AS first_level,
    MAX(bom_level) AS deepest_level
FROM bom_explosion
GROUP BY component_id
ORDER BY MIN(bom_level), component_id;
