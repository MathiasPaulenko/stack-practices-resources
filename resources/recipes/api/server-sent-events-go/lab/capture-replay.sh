#!/bin/sh
# Replay evidence capture. First a plain connection (the ids the client saw),
# then silence while events keep broadcasting, then a reconnect carrying
# Last-Event-ID. The resume capture shows the missed events arriving in a
# burst within milliseconds, before live ticks resume at 1s spacing.
set -e

echo "-- first connection (4s)"
sse-measure -label replay-first-connect -url http://server:8080/events-no-xaccel -duration 4s -out /results/replay-first.json

ID=$(grep -o 'id: [0-9]*' /results/replay-first.json | tail -1 | awk '{print $2}')
if [ -z "$ID" ]; then echo "no id captured"; exit 1; fi
echo "-- disconnecting after id $ID; waiting 3s with no client"

sleep 3

echo "-- reconnecting with Last-Event-ID: $ID"
sse-measure -label replay-resume -url http://server:8080/events-no-xaccel -duration 6s -last-event-id "$ID" -out /results/replay-resume.json
echo "-- done; see replay-first.json / replay-resume.json"
