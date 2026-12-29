Output visual/pre-commit-hooks-simple-git-hooks-stale.mp4
Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 20ms

Hide
Sleep 1200ms
Type "true" Enter
Type "cd '__SIMPLE_REPO_POSIX__' || exit 1" Enter
Sleep 700ms
Type "git reset --hard HEAD >/dev/null 2>&1; git clean -fd >/dev/null 2>&1" Enter
Type "mkdir -p src" Enter
Type "clear" Enter
Show

Type "cat .simple-git-hooks.json" Enter
Sleep 1200ms
Type "grep -o 'npx lint-staged' .git/hooks/pre-commit" Enter
Sleep 1200ms
Type "sed -i 's#npx lint-staged#echo updated-hook#' .simple-git-hooks.json" Enter
Sleep 600ms
Type "cat .simple-git-hooks.json" Enter
Sleep 1300ms
Type "grep -o 'npx lint-staged' .git/hooks/pre-commit" Enter
Sleep 1500ms
Type "echo 'export const simpleBefore = 1;' > src/simple-valid-before.js" Enter
Type "git add src/simple-valid-before.js" Enter
Sleep 500ms
Type "git commit -m 'test: before cli rerun'" Enter
Sleep 4s
Type "npx simple-git-hooks" Enter
Sleep 1200ms
Type "grep -o 'echo updated-hook' .git/hooks/pre-commit" Enter
Sleep 1500ms
Type "echo 'export const simpleAfter = 1;' > src/simple-valid-after.js" Enter
Type "git add src/simple-valid-after.js" Enter
Sleep 500ms
Type "git commit -m 'test: after cli rerun'" Enter
Sleep 4s
Screenshot visual/pre-commit-hooks-simple-git-hooks-stale.png
