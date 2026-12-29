Output visual/pre-commit-hooks-lint-fail-fix-pass.mp4
Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 20ms

Hide
Sleep 1200ms
Type "true" Enter
Type "cd '__VISUAL_REPO_POSIX__' || exit 1" Enter
Sleep 700ms
Type "git reset --hard HEAD >/dev/null 2>&1; git clean -fd >/dev/null 2>&1" Enter
Type "git config core.hooksPath .husky/_" Enter
Type "mkdir -p src" Enter
Type "echo 'const unused = 1;' > src/visual-lint.js" Enter
Type "clear" Enter
Show

Type "git add src/visual-lint.js" Enter
Sleep 500ms
Type "git commit -m 'test: lint failure'" Enter
Sleep 3s
Type "echo 'const used = 1;' > src/visual-lint.js" Enter
Type "echo 'console.log(used);' >> src/visual-lint.js" Enter
Sleep 700ms
Type "git add src/visual-lint.js" Enter
Sleep 500ms
Type "git commit -m 'test: lint fixed'" Enter
Sleep 4s
Screenshot visual/pre-commit-hooks-lint-fail-fix-pass.png
