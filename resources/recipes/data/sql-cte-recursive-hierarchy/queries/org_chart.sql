WITH RECURSIVE reports AS (
    SELECT employee_id, manager_id, employee_name, 1 AS depth
    FROM employees
    WHERE manager_id = 2  -- VP Engineering; the manager itself is not a report

    UNION ALL

    SELECT e.employee_id, e.manager_id, e.employee_name, r.depth + 1
    FROM employees e
    INNER JOIN reports r ON e.manager_id = r.employee_id
    WHERE r.depth < 20
)
SELECT employee_id, employee_name, manager_id, depth
FROM reports
ORDER BY depth, employee_id;
