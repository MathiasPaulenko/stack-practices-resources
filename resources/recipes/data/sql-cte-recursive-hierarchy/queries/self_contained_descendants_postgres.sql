WITH RECURSIVE demo_categories(id, parent_id, name) AS (
    SELECT * FROM (VALUES
        (1, NULL, 'Electronics'),
        (2, 1, 'Computers'),
        (3, 1, 'Phones'),
        (4, 2, 'Laptops'),
        (5, 2, 'Desktops'),
        (6, 3, 'Smartphones'),
        (7, 3, 'Accessories'),
        (8, 4, 'Gaming Laptops'),
        (9, 4, 'Ultrabooks'),
        (10, 6, 'Android'),
        (11, 6, 'iPhone'),
        (12, 7, 'Chargers')
    ) AS fixture(id, parent_id, name)
),
category_tree AS (
    SELECT
        id,
        parent_id,
        name,
        1 AS depth,
        ARRAY[id] AS path
    FROM demo_categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT
        c.id,
        c.parent_id,
        c.name,
        ct.depth + 1,
        ct.path || c.id
    FROM demo_categories c
    INNER JOIN category_tree ct ON c.parent_id = ct.id
)
SELECT
    id,
    name,
    depth,
    array_to_string(path, ' > ') AS path
FROM category_tree
ORDER BY path;
