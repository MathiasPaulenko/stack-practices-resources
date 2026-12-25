Set Shell "bash"
Set FontSize 19
Set Padding 28
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 8ms

Output "captures/llm-prompt-ci-gate.mp4"

Hide
Type "python scripts/prepare_ci_sabotage.py .vhs-ci-sabotage >/dev/null" Enter
Sleep 300ms
Type "clear" Enter
Show

Type "python prompt_lab.py ci --threshold 0.9; echo exit=$?" Enter
Sleep 1800ms
Type "echo '# sabotaged copy flips cls-01 and cls-02 to BILLING'" Enter
Sleep 600ms
Type "cd .vhs-ci-sabotage" Enter
Sleep 350ms
Type "python prompt_lab.py ci --threshold 0.9; echo exit=$?" Enter
Sleep 2200ms
