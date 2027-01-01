# endpoint-verification.tape — records the verification harness running for real:
# the schema validator failing the legacy queries, passing the corrected file,
# and osqueryi executing both against this host. Every command executes; nothing
# is typed output.
#
# Requirements: bash, python 3, osqueryi 5.24.1, vhs 2.x with ffmpeg.
# Run it from this resource's root directory:
#   vhs evidence/endpoint-verification.tape
# Adjust the PATH export in the Hide block to wherever your osqueryi lives.

Set Shell "bash"
Set FontSize 18
Set Padding 24
Set Theme "Catppuccin Mocha"
Set CursorBlink false
Set TypingSpeed 30ms
Output evidence/endpoint-verification.mp4

Hide
Type@60ms "export PATH=/c/Users/mathi/tools/osquery:$PATH"
Enter
Sleep 500ms
Type@60ms "export PS1='$ '"
Enter
Sleep 500ms
Type@60ms "clear"
Enter
Sleep 1s
Show

# act 1 — the schema validator fails the legacy file the blogs still ship
Type@20ms "python validate_queries.py queries/legacy-queries-2026.sql --claim-platforms=windows,macos,linux"
Enter
Sleep 6s

# act 2 — the corrected file passes against the pinned osquery 5.24.1 specs
Type@20ms "python validate_queries.py queries/endpoint-compliance.sql"
Enter
Sleep 4s

# act 3 - the query the blogs ship, executed live in osqueryi: hard error
Type@20ms "osqueryi 'SELECT si.hostname, de.encrypted FROM disk_encryption de JOIN system_info si ON si.uuid = de.uuid WHERE de.encrypted = 0'"
Enter
Sleep 5s

# act 4 - the corrected os_version query returns real rows from this host
Type@20ms "osqueryi 'SELECT name, version, build, platform FROM os_version'"
Enter
Sleep 5s
