SELECT
  employee,
  bonus,
  ROW_NUMBER() OVER (
    ORDER BY
      CASE WHEN bonus IS NULL THEN 1 ELSE 0 END,
      bonus DESC,
      employee
  ) AS explicit_nulls_last
FROM employees
WHERE department = 'Engineering'
ORDER BY
  CASE WHEN bonus IS NULL THEN 1 ELSE 0 END,
  bonus DESC,
  employee;
