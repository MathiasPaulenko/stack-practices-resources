Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 10ms
Set PlaybackSpeed 1.4

Output results/captures/soft-deletes-unique-constraints-live.mp4

Hide
Type "export DOCKER_CLI_HINTS=false" Enter
Type "cd /d/Proyectos/codigo/stack-practices-resources/resources/recipes/databases/soft-deletes" Enter
Type "clear" Enter
Show

Type "docker compose up -d --wait postgres" Enter
Sleep 4s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -q -v ON_ERROR_STOP=1 < sql/schema_postgres.sql` Enter
Sleep 2s

Type "# live probes against PostgreSQL 16: partial unique index on users(email) WHERE deleted_at IS NULL" Enter
Sleep 1s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana')"` Enter
Sleep 1.8s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate')"` Enter
Sleep 3.2s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "UPDATE users SET deleted_at = now() WHERE id = 1"` Enter
Sleep 1.8s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana new')"` Enter
Sleep 2.6s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Upsert') ON CONFLICT (email) DO NOTHING"` Enter
Sleep 3.2s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Upsert') ON CONFLICT (email) WHERE deleted_at IS NULL DO UPDATE SET name = EXCLUDED.name"` Enter
Sleep 4s
