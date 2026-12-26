Set Shell "bash"
Set FontSize 18
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 8ms
Set PlaybackSpeed 1.4

Output results/captures/dlq-replay-terminal.mp4

Hide
Type "clear" Enter
Show

Type "docker compose run --rm --entrypoint bash runner" Enter
Sleep 3.5s

Type "python scripts/dlq_replay_tool.py classify --input exports/rabbitmq-backlog.jsonl" Enter
Sleep 3s

Type "python scripts/dlq_replay_tool.py rabbitmq-replay --input exports/rabbitmq-backlog.jsonl --categories transient_outage,schema_mismatch_fixed --batch-size 1 --rate-per-second 5 --state-file /tmp/replay-state.json --dry-run" Enter
Sleep 3s

Type "python scripts/dlq_replay_tool.py rabbitmq-replay --input exports/rabbitmq-backlog.jsonl --categories transient_outage,schema_mismatch_fixed --batch-size 1 --rate-per-second 5 --state-file /tmp/replay-state.json" Enter
Sleep 4s

Type "python scripts/dlq_replay_tool.py rabbitmq-replay --input exports/rabbitmq-backlog.jsonl --categories transient_outage,schema_mismatch_fixed --batch-size 1 --rate-per-second 5 --state-file /tmp/replay-state.json" Enter
Sleep 4s

Type "python scripts/dlq_replay_tool.py rabbitmq-replay --input exports/rabbitmq-backlog.jsonl --categories transient_outage,schema_mismatch_fixed --batch-size 1 --rate-per-second 5 --state-file /tmp/replay-state.json" Enter
Sleep 4s
