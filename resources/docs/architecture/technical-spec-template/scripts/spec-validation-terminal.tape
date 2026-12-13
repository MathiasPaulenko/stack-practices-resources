Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 12ms
Set PlaybackSpeed 1.15

Output results/captures/spec-validation-terminal.mp4

Hide
Type "cd /d/Proyectos/codigo/stack-practices-resources/resources/docs/architecture/technical-spec-template" Enter
Type "clear" Enter
Show

Type "python validate_spec.py example-filled-spec.md" Enter
Sleep 1.8s
Type "python validate_spec.py example-filled-spec.es.md" Enter
Sleep 1.8s
Type "python validate_spec.py broken-spec.fixture.md; echo broken-exit=$?" Enter
Sleep 4.2s
