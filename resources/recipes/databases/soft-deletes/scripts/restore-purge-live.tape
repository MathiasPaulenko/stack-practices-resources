Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 10ms
Set PlaybackSpeed 1.4

Output results/captures/soft-deletes-restore-purge-live.mp4

Hide
Type "export DOCKER_CLI_HINTS=false" Enter
Type "cd /d/Proyectos/codigo/stack-practices-resources/resources/recipes/databases/soft-deletes" Enter
Type "clear" Enter
Show

Type "docker compose up -d --wait postgres" Enter
Sleep 4s

Type "# restore conflict probe and batched purge: python experiments/restore_purge.py" Enter
Sleep 1s

Type "python experiments/restore_purge.py" Enter
Sleep 8s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "SELECT relname, n_live_tup, n_dead_tup FROM pg_stat_user_tables ORDER BY relname"` Enter
Sleep 3s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "VACUUM users"` Enter
Sleep 1.5s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "VACUUM posts"` Enter
Sleep 1.5s

Type `docker compose exec -T postgres psql -U demo -d soft_deletes_demo -c "SELECT relname, n_live_tup, n_dead_tup FROM pg_stat_user_tables ORDER BY relname"` Enter
Sleep 5s
