# Terminal demo: live streaming, client close, upstream cancellation proof.
# Runs the real relay against the deterministic fake upstream — nothing staged.
# Render from the resource directory:  vhs captures/llm-streaming-cancel-demo.tape
Set Shell "bash"
Set FontSize 19
Set Padding 28
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 8ms

Output "captures/llm-streaming-cancel-demo.mp4"

Hide
Type "export PATH=$(pwd)/.venv/Scripts:$PATH" Enter
Sleep 300ms
Type "clear" Enter
Show

Type "python demo_cancel.py" Enter
Sleep 4s
# tokens arrive one by one (~0.55 s apart); the close lands after the third
Sleep 3s
# proof block: upstream_cancelled record + measured latency line
Sleep 3s
