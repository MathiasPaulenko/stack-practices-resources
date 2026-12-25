Set Shell "bash"
Set FontSize 19
Set Padding 28
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 8ms

Output "results/captures/socketio-streams-recovery.mp4"

Hide
Type "docker compose up -d redis-streams streams-a streams-b >/dev/null 2>&1" Enter
Sleep 500ms
Type "node lab/wait-compose.mjs 19021 19022 >/dev/null" Enter
Sleep 300ms
Type "clear" Enter
Show

Type "node examples/streams-recovery-demo.mjs" Enter
Sleep 5600ms
