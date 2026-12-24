SELECT
  department,
  employee,
  salary,
  ROW_NUMBER() OVER (
    PARTITION BY department
    ORDER BY salary DESC, employee
  ) AS row_num
FROM perf_employees
WHERE department = 'dept_01'
ORDER BY salary DESC, employee
LIMIT 10;
