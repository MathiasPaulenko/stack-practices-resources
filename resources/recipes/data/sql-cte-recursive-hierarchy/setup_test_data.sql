-- Shared fixture for the recursive-CTE examples.
-- Uses plain INT/VARCHAR/DECIMAL types so the same logical rows can be loaded in
-- PostgreSQL, MySQL, SQLite, and SQL Server. Drop and recreate the tables before rerunning.

DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS nodes;
DROP TABLE IF EXISTS bill_of_materials;
DROP TABLE IF EXISTS graph_nodes;

CREATE TABLE categories (
    id INT PRIMARY KEY,
    parent_id INT NULL,
    name VARCHAR(100) NOT NULL
);

INSERT INTO categories (id, parent_id, name) VALUES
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
    (12, 7, 'Chargers');

CREATE TABLE products (
    id INT PRIMARY KEY,
    category_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    price DECIMAL(10, 2) NOT NULL
);

INSERT INTO products (id, category_id, name, price) VALUES
    (1, 8, 'Alienware m15', 1999.99),
    (2, 9, 'MacBook Air M3', 1199.99),
    (3, 10, 'Samsung Galaxy S24', 899.99),
    (4, 11, 'iPhone 15 Pro', 1099.99),
    (5, 7, 'USB-C Cable', 19.99),
    (6, 5, 'Dell OptiPlex', 799.99),
    (7, 12, 'USB-C Charger', 29.99);

CREATE TABLE employees (
    employee_id INT PRIMARY KEY,
    manager_id INT NULL,
    employee_name VARCHAR(100) NOT NULL
);

INSERT INTO employees (employee_id, manager_id, employee_name) VALUES
    (1, NULL, 'CEO'),
    (2, 1, 'VP Engineering'),
    (3, 1, 'VP Sales'),
    (4, 2, 'Engineering Manager'),
    (5, 2, 'DevOps Lead'),
    (6, 3, 'Sales Manager'),
    (7, 4, 'Senior Developer'),
    (8, 4, 'Junior Developer'),
    (9, 5, 'DevOps Engineer'),
    (10, 6, 'Sales Rep');

CREATE TABLE nodes (
    id INT PRIMARY KEY,
    parent_id INT NULL,
    name VARCHAR(100) NOT NULL,
    amount DECIMAL(10, 2) NOT NULL
);

INSERT INTO nodes (id, parent_id, name, amount) VALUES
    (1, NULL, 'Root', 100.00),
    (2, 1, 'Child A', 50.00),
    (3, 1, 'Child B', 75.00),
    (4, 2, 'Grandchild A1', 25.00),
    (5, 2, 'Grandchild A2', 30.00),
    (6, 3, 'Grandchild B1', 40.00);

CREATE TABLE bill_of_materials (
    id INT PRIMARY KEY,
    assembly_id VARCHAR(50) NOT NULL,
    component_id VARCHAR(50) NOT NULL,
    quantity INT NOT NULL
);

INSERT INTO bill_of_materials (id, assembly_id, component_id, quantity) VALUES
    (1, 'PRODUCT-001', 'SUB-ASSY-A', 1),
    (2, 'PRODUCT-001', 'SUB-ASSY-B', 2),
    (3, 'SUB-ASSY-A', 'PART-X', 3),
    (4, 'SUB-ASSY-A', 'PART-Y', 1),
    (5, 'SUB-ASSY-B', 'PART-X', 4),
    (6, 'SUB-ASSY-B', 'PART-Z', 5),
    (7, 'PART-X', 'RAW-MATERIAL-1', 2);

CREATE TABLE graph_nodes (
    id INT PRIMARY KEY,
    parent_id INT NULL,
    name VARCHAR(100) NOT NULL
);

INSERT INTO graph_nodes (id, parent_id, name) VALUES
    (1, NULL, 'Root'),
    (12, 1, 'Node 12'),
    (3, 12, 'Node 3'),
    (2, 3, 'Node 2');

CREATE INDEX idx_categories_parent ON categories(parent_id);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_employees_manager ON employees(manager_id);
CREATE INDEX idx_nodes_parent ON nodes(parent_id);
CREATE INDEX idx_bom_assembly ON bill_of_materials(assembly_id);
CREATE INDEX idx_graph_nodes_parent ON graph_nodes(parent_id);
