Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 12ms
Set PlaybackSpeed 1.25

Output results/captures/sql-injection-harness-terminal.mp4
Env COMPOSE_PROJECT_NAME sqlinjectionprevention

Hide
Type "docker compose up -d db" Enter
Sleep 3s
Type "clear" Enter
Show

Type "docker compose run --rm python-runner" Enter
Sleep 5s
Type "docker compose run --rm node-runner" Enter
Sleep 5s
Type "docker compose run --rm java-runner" Enter
Sleep 6s
Type "docker compose run --rm aggregator" Enter
Sleep 4s
Type "clear" Enter
Sleep 0.5s
Type "tail -n +1 results/python.txt results/node.txt results/java.txt" Enter
Sleep 4s
Hide
Type "docker compose down --remove-orphans" Enter
Sleep 3s
