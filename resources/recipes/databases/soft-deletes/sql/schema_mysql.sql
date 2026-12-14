-- MySQL schema for the unique-constraint experiment.
-- MySQL has no partial indexes, so the generated column is NULL for deleted rows
-- and copies email only while the row is active. UNIQUE treats multiple NULLs as distinct.

DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    name VARCHAR(255),
    deleted_at DATETIME(6) NULL,
    active_email VARCHAR(255) GENERATED ALWAYS AS (
        CASE WHEN deleted_at IS NULL THEN email ELSE NULL END
    ) STORED,
    UNIQUE KEY uq_users_active_email (active_email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
