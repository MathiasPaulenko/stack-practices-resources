SELECT
  department,
  employee,
  salary,
  ROW_NUMBER() OVER (
    PARTITION BY department
    ORDER BY salary DESC, employee
  ) AS row_num,
  RANK() OVER (
    PARTITION BY department
    ORDER BY salary DESC
  ) AS rank_num,
  DENSE_RANK() OVER (
    PARTITION BY department
    ORDER BY salary DESC
  ) AS dense_rank_num
FROM employees
ORDER BY department, salary DESC, employee;
