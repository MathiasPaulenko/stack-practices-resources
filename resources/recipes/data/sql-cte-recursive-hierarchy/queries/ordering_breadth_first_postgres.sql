WITH RECURSIVE search_tree(id, parent_id, name) AS (
    SELECT id, parent_id, name
    FROM categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.id, c.parent_id, c.name
    FROM categories c
    INNER JOIN search_tree st ON c.parent_id = st.id
)
SEARCH BREADTH FIRST BY id SET ordercol
SELECT id, name, ordercol::text AS breadth_first_order
FROM search_tree
ORDER BY ordercol;
