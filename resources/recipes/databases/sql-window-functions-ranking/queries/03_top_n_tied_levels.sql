WITH ranked AS (
  SELECT
    department,
    employee,
    salary,
    DENSE_RANK() OVER (
      PARTITION BY department
      ORDER BY salary DESC
    ) AS salary_level
  FROM employees
)
SELECT department, employee, salary, salary_level
FROM ranked
WHERE salary_level <= 2
ORDER BY department, salary_level, employee;
