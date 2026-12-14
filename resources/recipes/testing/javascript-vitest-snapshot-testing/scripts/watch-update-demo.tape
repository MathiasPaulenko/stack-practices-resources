Set Shell "bash"
Set FontSize 20
Set Width 1200
Set Height 800
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 4ms
Set PlaybackSpeed 1.0

Output artifacts/vitest-watch-update.mp4

Hide
# Vitest 5 disables watch mode when std-env detects an agent terminal.
# Clear those variables only inside the capture shell so the real watch UI starts.
Sleep 1s
Type "unset AI_AGENT EDITOR CLAUDECODE CLAUDE_CODE CODEX_SANDBOX CODEX_THREAD_ID CURSOR_AGENT COPILOT_AGENT COPILOT_CLI" Enter
Type "node scripts/prepare-watch-update-demo.mjs" Enter
Sleep 1s
Type "clear" Enter
Show

Type "./node_modules/.bin/vitest --config vitest.scenario.config.ts .tmp/watch-update-demo/Scenario.test.jsx" Enter
Sleep 4s
Type "u"
Sleep 4s
