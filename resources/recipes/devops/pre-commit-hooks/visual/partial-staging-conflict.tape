Output visual/pre-commit-hooks-partial-staging-conflict.mp4
Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 25ms

Hide
Sleep 1200ms
Type "true" Enter
Type "cd '__VISUAL_REPO_POSIX__' || exit 1" Enter
Sleep 700ms
Type "git reset --hard HEAD >/dev/null 2>&1; git clean -fd >/dev/null 2>&1" Enter
Type "git config core.hooksPath .husky/_" Enter
Type "mkdir -p src" Enter
Type "echo 'export function sum(a,b){return a+b}' > src/conflict.js" Enter
Type "git add src/conflict.js" Enter
Type "echo '// overlapping local edit' >> src/conflict.js" Enter
Type "clear" Enter
Show

Type "git status --short" Enter
Sleep 1000ms
Type "git commit -m 'test: partial staging conflict'" Enter
Sleep 5s
Type "git log -1 --oneline" Enter
Sleep 1200ms
Type "git status --short" Enter
Sleep 3s
Screenshot visual/pre-commit-hooks-partial-staging-conflict.png
