SELECT
  employee,
  salary,
  LAST_VALUE(salary) OVER (
    ORDER BY salary DESC
  ) AS default_frame_last,
  LAST_VALUE(salary) OVER (
    ORDER BY salary DESC
    ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
  ) AS full_frame_last
FROM employees
WHERE department = 'Engineering'
ORDER BY salary DESC, employee;
