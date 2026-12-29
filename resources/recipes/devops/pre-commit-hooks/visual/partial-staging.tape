Output visual/pre-commit-hooks-partial-staging.mp4
Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 35ms

Hide
Sleep 1200ms
Type "true" Enter
Type "cd '__VISUAL_REPO_POSIX__' || exit 1" Enter
Sleep 700ms
Type "git reset --hard HEAD >/dev/null 2>&1; git clean -fd >/dev/null 2>&1" Enter
Type "git config core.hooksPath .husky/_" Enter
Type "mkdir -p src" Enter
Type "echo 'const value=1' > src/visual-partial.js" Enter
Type "echo '' >> src/visual-partial.js" Enter
Type "echo 'export function getValue() {' >> src/visual-partial.js" Enter
Type "echo '  return value' >> src/visual-partial.js" Enter
Type "echo '}' >> src/visual-partial.js" Enter
Type "git add src/visual-partial.js" Enter
Type "echo '' >> src/visual-partial.js" Enter
Type "echo '// local unstaged note' >> src/visual-partial.js" Enter
Type "clear" Enter
Show

Type "git commit -m 'test: partial staging'" Enter
Sleep 4s
Type "git show HEAD:src/visual-partial.js | head -n 5" Enter
Sleep 1300ms
Type "git diff -- src/visual-partial.js | tail -n 8" Enter
Sleep 3s
Screenshot visual/pre-commit-hooks-partial-staging.png
