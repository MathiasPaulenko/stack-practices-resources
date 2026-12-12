#!/bin/sh
# Prints what the container actually sees, every 2 seconds, forever.
# Every path is optional: the probe pod mounts all four, the pattern
# pods mount only one or two. Missing paths print "-".
while true; do
  envval="${GREETING:--}"
  vol="-"; sub="-"; proj="-"; baked="-"; sec="-"
  [ -f /etc/probe/vol/greeting ]  && vol=$(cat /etc/probe/vol/greeting)
  [ -f /etc/probe/sub/greeting ]  && sub=$(cat /etc/probe/sub/greeting)
  [ -f /etc/probe/proj/greeting ] && proj=$(cat /etc/probe/proj/greeting)
  [ -f /etc/app/app.conf ]        && baked=present || baked=hidden
  [ -f /etc/app/secrets/DATABASE_PASSWORD ] && sec=present
  echo "$(date -u +%H:%M:%S) env=$envval vol=$vol sub=$sub proj=$proj baked=$baked secret=$sec"
  sleep 1
done
