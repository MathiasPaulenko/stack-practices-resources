DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS revenue_entries;
DROP TABLE IF EXISTS monthly_revenue;
DROP TABLE IF EXISTS calendar_months;

CREATE TABLE employees (
  department VARCHAR(30) NOT NULL,
  employee VARCHAR(30) NOT NULL,
  salary NUMERIC(10,2) NOT NULL,
  bonus NUMERIC(10,2)
);

CREATE TABLE revenue_entries (
  entry_id INTEGER NOT NULL,
  sale_date DATE NOT NULL,
  amount NUMERIC(10,2) NOT NULL
);

CREATE TABLE monthly_revenue (
  month DATE NOT NULL,
  revenue NUMERIC(10,2) NOT NULL
);

CREATE TABLE calendar_months (
  month DATE NOT NULL
);

INSERT INTO employees (department, employee, salary, bonus) VALUES
  ('Engineering', 'Ana', 100, 20),
  ('Engineering', 'Bruno', 90, NULL),
  ('Engineering', 'Carla', 90, 15),
  ('Engineering', 'Diego', 80, 10),
  ('Sales', 'Elena', 95, 18),
  ('Sales', 'Fabio', 85, NULL),
  ('Sales', 'Gabi', 85, 12);

INSERT INTO revenue_entries (entry_id, sale_date, amount) VALUES
  (1, '2026-01-01', 100),
  (2, '2026-01-01', 200),
  (3, '2026-01-02', 150),
  (4, '2026-01-03', 50),
  (5, '2026-01-04', 75);

INSERT INTO monthly_revenue (month, revenue) VALUES
  ('2025-01-01', 1000),
  ('2025-02-01', 1025),
  ('2025-03-01', 1050),
  ('2025-04-01', 1075),
  ('2025-05-01', 1100),
  ('2025-07-01', 1150),
  ('2025-08-01', 1175),
  ('2025-09-01', 1200),
  ('2025-10-01', 1225),
  ('2025-11-01', 1250),
  ('2025-12-01', 1275),
  ('2026-01-01', 1300),
  ('2026-02-01', 1325),
  ('2026-03-01', 1350),
  ('2026-04-01', 1375),
  ('2026-05-01', 1400),
  ('2026-06-01', 1425),
  ('2026-07-01', 1450),
  ('2026-08-01', 1475),
  ('2026-09-01', 1500),
  ('2026-10-01', 1525),
  ('2026-11-01', 1550),
  ('2026-12-01', 1575);

INSERT INTO calendar_months (month) VALUES
  ('2025-01-01'),
  ('2025-02-01'),
  ('2025-03-01'),
  ('2025-04-01'),
  ('2025-05-01'),
  ('2025-06-01'),
  ('2025-07-01'),
  ('2025-08-01'),
  ('2025-09-01'),
  ('2025-10-01'),
  ('2025-11-01'),
  ('2025-12-01'),
  ('2026-01-01'),
  ('2026-02-01'),
  ('2026-03-01'),
  ('2026-04-01'),
  ('2026-05-01'),
  ('2026-06-01'),
  ('2026-07-01'),
  ('2026-08-01'),
  ('2026-09-01'),
  ('2026-10-01'),
  ('2026-11-01'),
  ('2026-12-01');
