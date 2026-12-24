WITH ranked AS (
  SELECT
    department,
    employee,
    salary,
    ROW_NUMBER() OVER (
      PARTITION BY department
      ORDER BY salary DESC, employee
    ) AS row_num
  FROM employees
)
SELECT department, employee, salary
FROM ranked
WHERE row_num <= 2
ORDER BY department, row_num;
