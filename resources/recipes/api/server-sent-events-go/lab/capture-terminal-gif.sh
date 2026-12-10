#!/bin/sh
# Records the split-screen terminal evidence GIF: the same wget against the
# same Go server, once through the broken nginx (HTTP/1.0 upstream + buffering)
# and once through the working one. Left pane stays empty, right pane fills —
# that contrast is the whole story. Output: /out/sse-proxy-stream.gif
set -e

COLS=96
ROWS=26
SECS=13

tmux kill-session -t cap 2>/dev/null || true
tmux new-session -d -s cap -x $COLS -y $ROWS
tmux split-window -h -t cap

# fixed pane titles (border status) so labels never scroll away
tmux set -g pane-border-status top
tmux set -g pane-border-format " #{pane_title} "
tmux select-pane -t cap:0.0 -T " nginx: HTTP/1.0 upstream, buffering on "
tmux select-pane -t cap:0.1 -T " same nginx, proxy_buffering off "

(
  sleep 2
  tmux send-keys -t cap:0.0 'wget -q -O- http://nginx-legacy/events-no-xaccel' Enter
  tmux send-keys -t cap:0.1 'wget -q -O- http://nginx-unbuffered/events-no-xaccel' Enter
  sleep "$SECS"
  tmux kill-session -t cap 2>/dev/null || true
) &

stty cols $COLS rows $ROWS 2>/dev/null || true
asciinema rec --overwrite -c "tmux attach -t cap" /out/sse-proxy-stream.cast || true

agg --font-size 15 --speed 1.0 --theme monokai /out/sse-proxy-stream.cast /out/sse-proxy-stream.gif
ls -la /out/sse-proxy-stream.gif
