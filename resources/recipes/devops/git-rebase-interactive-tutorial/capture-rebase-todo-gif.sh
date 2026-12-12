#!/bin/sh
set -e

COLS=96
ROWS=28

rm -rf /work
mkdir -p /work
cp /bin/demo.sh /work/demo.sh
chmod +x /work/demo.sh
cd /work
./demo.sh >/dev/null

tmux kill-session -t cap 2>/dev/null || true
tmux new-session -d -s cap -x "$COLS" -y "$ROWS"
tmux set -g status off
READY=/tmp/rebase-editor-ready
rm -f "$READY"

change_action() {
  action="$1"
  tmux send-keys -t cap:0.0 '0'
  sleep 0.25
  tmux send-keys -t cap:0.0 'cw'
  sleep 0.25
  tmux send-keys -t cap:0.0 -l "$action"
  sleep 0.25
  tmux send-keys -t cap:0.0 Escape
  sleep 0.45
}

(
  sleep 1.0
  tmux send-keys -t cap:0.0 'cd /work/rebase-demo' Enter
  sleep 0.7
  tmux send-keys -t cap:0.0 'clear' Enter
  sleep 0.5
  tmux send-keys -t cap:0.0 'git rebase -i HEAD~5' Enter
  sleep 2.8
  touch "$READY"
  sleep 1.0

  change_action edit
  tmux send-keys -t cap:0.0 'j'
  sleep 0.45
  change_action squash
  tmux send-keys -t cap:0.0 'j'
  sleep 0.45
  change_action squash
  tmux send-keys -t cap:0.0 'j'
  sleep 0.45
  change_action drop
  tmux send-keys -t cap:0.0 'j'
  sleep 0.45
  change_action reword

  sleep 0.8
  tmux send-keys -t cap:0.0 'ZZ'
  sleep 4.5
  tmux detach-client -s cap 2>/dev/null || true
) &

tries=0
while [ ! -f "$READY" ] && [ "$tries" -lt 80 ]; do
  sleep 0.1
  tries=$((tries + 1))
done
[ -f "$READY" ] || { echo 'editor did not open' >&2; exit 1; }

asciinema rec --overwrite --quiet --idle-time-limit 2 --cols "$COLS" --rows "$ROWS" -c "tmux attach -t cap" /out/git-rebase-interactive-todo.cast || true
tmux kill-session -t cap 2>/dev/null || true

head -n -4 /out/git-rebase-interactive-todo.cast > /out/git-rebase-interactive-todo.trimmed.cast
printf '[16.5, "o", "\u001b[?25l"]
' >> /out/git-rebase-interactive-todo.trimmed.cast
mv /out/git-rebase-interactive-todo.trimmed.cast /out/git-rebase-interactive-todo.cast

agg --font-size 15 --speed 1.15 --theme monokai /out/git-rebase-interactive-todo.cast /out/git-rebase-interactive-todo.gif
ls -la /out/git-rebase-interactive-todo.cast /out/git-rebase-interactive-todo.gif
