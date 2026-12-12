#!/usr/bin/env bash
# run-lab.sh — Executes the rebase scenarios used as evidence in the
# StackPractices recipe and regenerates the transcript-*.txt files.
#
# Usage:
#   ./run-lab.sh
#
# The script uses temporary repositories and removes them when it finishes.
# It requires bash and git 2.32+.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${OUT_DIR:-$SCRIPT_DIR}"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

GIT_VERSION="$(git --version)"
AUTHOR_DATE_BASE="2026-01-05T09"
FIXED_REBASE_DATE="2026-01-05T12:00:00 +0000"

commit_all() {
  local message="$1"
  local minute="$2"
  git add .
  GIT_AUTHOR_DATE="${AUTHOR_DATE_BASE}:${minute}:00 +0000" \
  GIT_COMMITTER_DATE="${AUTHOR_DATE_BASE}:${minute}:00 +0000" \
    git commit -qm "$message"
}

print_cmd_output() {
  local command_text="$1"
  local output="$2"
  local status="$3"
  output="${output//$'\r'/$'\n'}"
  printf '\n$ %s\n' "$command_text"
  if [[ -n "$output" ]]; then
    printf '%s\n' "$output"
  fi
  printf '[exit %s]\n' "$status"
}

run_capture() {
  local command_text="$1"
  shift
  local output status
  set +e
  output="$("$@" 2>&1)"
  status=$?
  set -e
  print_cmd_output "$command_text" "$output" "$status"
  return "$status"
}

write_helper_scripts() {
  cat > "$WORK_DIR/main-sequence-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
file="$1"
tmp="$file.rewritten"
: > "$tmp"
while IFS= read -r line; do
  if [[ -z "$line" || "$line" == \#* ]]; then
    printf '%s\n' "$line" >> "$tmp"
    continue
  fi
  read -r action hash rest <<< "$line"
  subject="$(printf '%s' "$rest" | sed 's/^# //')"
  case "$subject" in
    "Add user model and API endpoints") new_action="edit" ;;
    "WIP: endpoint validation"|"WIP: endpoint tests") new_action="squash" ;;
    "Add debug logging") new_action="drop" ;;
    "Fix typo in endpoint") new_action="reword" ;;
    *) new_action="$action" ;;
  esac
  printf '%s %s %s\n' "$new_action" "$hash" "$subject" >> "$tmp"
done < "$file"
cat "$tmp" > "$file"
EOF

  cat > "$WORK_DIR/main-message-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
file="$1"
if grep -q 'This is a combination of' "$file"; then
  cat > "$file" <<'MSG'
Add user API endpoint with validation and tests

Validate endpoint input and cover the endpoint with its first test.
MSG
elif grep -q '^Fix typo in endpoint' "$file"; then
  cat > "$file" <<'MSG'
Rename endpoint id parameter
MSG
fi
EOF

  cat > "$WORK_DIR/conflict-sequence-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
file="$1"
line_a=""
line_b=""
while IFS= read -r line; do
  [[ -z "$line" || "$line" == \#* ]] && continue
  read -r action hash rest <<< "$line"
  subject="$(printf '%s' "$rest" | sed 's/^# //')"
  case "$subject" in
    "Tune API timeout") line_a="$action $hash $subject" ;;
    "Raise timeout for batch exports") line_b="$action $hash $subject" ;;
  esac
done < "$file"
{
  printf '%s\n' "$line_b"
  printf '%s\n' "$line_a"
} > "$file"
EOF

  cat > "$WORK_DIR/exec-sequence-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
file="$1"
tmp="$file.rewritten"
: > "$tmp"
while IFS= read -r line; do
  if [[ -z "$line" || "$line" == \#* ]]; then
    printf '%s\n' "$line" >> "$tmp"
    continue
  fi
  read -r action hash rest <<< "$line"
  subject="$(printf '%s' "$rest" | sed 's/^# //')"
  printf '%s %s %s\n' "$action" "$hash" "$subject" >> "$tmp"
  printf 'exec sh tests/run.sh\n' >> "$tmp"
done < "$file"
cat "$tmp" > "$file"
EOF

  cat > "$WORK_DIR/autosquash-sequence-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
file="$1"
cp "$file" "$CAPTURE_FILE"
sed -i '/^#/d;/^$/d' "$file"
EOF

  cat > "$WORK_DIR/autosquash-amend-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cat > "$1" <<'MSG'
amend! Add user endpoint

Add user endpoint with validation

Validate ids before returning users.
MSG
EOF

  cat > "$WORK_DIR/autosquash-reword-editor.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cat > "$1" <<'MSG'
amend! Add report exporter

Add CSV report exporter
MSG
EOF

  chmod +x "$WORK_DIR"/*-editor.sh
}

create_main_repo() {
  local repo="$1"
  mkdir -p "$repo/src/models" "$repo/src/api" "$repo/tests"
  cd "$repo"
  git init -q -b main
  git config user.name "Rebase Demo"
  git config user.email "rebase-demo@example.com"
  git config core.autocrlf false
  git config core.eol lf

  cat > README.md <<'EOF'
# rebase-demo

Toy project for practicing `git rebase -i`.
EOF
  commit_all "Initial project skeleton" "00"

  cat > src/models/user.py <<'EOF'
class User:
    def __init__(self, name):
        self.name = name
EOF
  cat > src/api/users.py <<'EOF'
def get_user(id):
    return {"id": id, "name": "Ada"}
EOF
  commit_all "Add user model and API endpoints" "01"

  cat > src/api/validation.py <<'EOF'
def validate_user_id(user_id):
    return isinstance(user_id, int) and user_id > 0
EOF
  cat > src/api/users.py <<'EOF'
from src.api.validation import validate_user_id


def get_user(id):
    if not validate_user_id(id):
        raise ValueError("invalid user id")
    return {"id": id, "name": "Ada"}
EOF
  commit_all "WIP: endpoint validation" "02"

  cat > tests/test_users.py <<'EOF'
from src.api.validation import validate_user_id


def test_validate_user_id():
    assert validate_user_id(1)
    assert not validate_user_id(0)
EOF
  commit_all "WIP: endpoint tests" "03"

  cat > src/debug.py <<'EOF'
print("debug checkpoint")
EOF
  commit_all "Add debug logging" "04"

  cat > src/api/users.py <<'EOF'
from src.api.validation import validate_user_id


def get_user(user_id):
    if not validate_user_id(user_id):
        raise ValueError("invalid user id")
    return {"id": user_id, "name": "Ada"}
EOF
  commit_all "Fix typo in endpoint" "05"
}

run_main_scenario() {
  local repo="$WORK_DIR/main-repo"
  local transcript="$OUT_DIR/transcript-main.txt"
  create_main_repo "$repo"

  {
    printf 'Interactive rebase evidence — main rewrite\n'
    printf 'Generated by run-lab.sh using %s\n' "$GIT_VERSION"
    printf '\nThe timestamps in the repositories are fixed so the exercise can be repeated.\n'

    printf '\n== Before: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    local base old new orig_head
    base="$(git rev-parse HEAD~5)"
    old="$(git rev-parse HEAD)"

    printf '\nBase: %s\n' "$base"
    printf 'Old tip: %s\n' "$old"

    printf '\n== Todo list written by the sequence editor ==\n'
    printf 'edit  <sha> Add user model and API endpoints\n'
    printf 'squash <sha> WIP: endpoint validation\n'
    printf 'squash <sha> WIP: endpoint tests\n'
    printf 'drop   <sha> Add debug logging\n'
    printf 'reword <sha> Fix typo in endpoint\n'

    local output status
    set +e
    output="$(GIT_SEQUENCE_EDITOR="$WORK_DIR/main-sequence-editor.sh" \
      GIT_EDITOR="$WORK_DIR/main-message-editor.sh" \
      GIT_COMMITTER_DATE="$FIXED_REBASE_DATE" \
      git rebase -i HEAD~5 2>&1)"
    status=$?
    set -e
    print_cmd_output "git rebase -i HEAD~5" "$output" "$status"

    if [[ $status -ne 0 || ! -d "$(git rev-parse --git-path rebase-merge)" ]]; then
      printf 'ERROR: rebase did not stop at the edit commit as expected.\n' >&2
      return 1
    fi

    printf '\n== Split the paused commit ==\n'
    run_capture "git reset HEAD^" git reset HEAD^

    git add src/models/user.py
    GIT_AUTHOR_DATE="2026-01-05T10:00:00 +0000" \
    GIT_COMMITTER_DATE="2026-01-05T10:00:00 +0000" \
      git commit -qm "Add user model"
    printf '\n$ git add src/models/user.py && git commit -m "Add user model"\n'
    printf '[created %s]\n' "$(git rev-parse --short HEAD)"

    git add src/api/users.py
    GIT_AUTHOR_DATE="2026-01-05T10:01:00 +0000" \
    GIT_COMMITTER_DATE="2026-01-05T10:01:00 +0000" \
      git commit -qm "Add user API endpoint"
    printf '\n$ git add src/api/users.py && git commit -m "Add user API endpoint"\n'
    printf '[created %s]\n' "$(git rev-parse --short HEAD)"

    set +e
    output="$(GIT_EDITOR="$WORK_DIR/main-message-editor.sh" \
      GIT_COMMITTER_DATE="$FIXED_REBASE_DATE" \
      git rebase --continue 2>&1)"
    status=$?
    set -e
    print_cmd_output "git rebase --continue" "$output" "$status"

    if [[ $status -ne 0 || -d "$(git rev-parse --git-path rebase-merge)" ]]; then
      printf 'ERROR: rebase did not finish cleanly.\n' >&2
      return 1
    fi

    printf '\n== After: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    new="$(git rev-parse HEAD)"
    orig_head="$(git rev-parse ORIG_HEAD)"
    printf '\nNew tip: %s\n' "$new"
    printf 'ORIG_HEAD after rebase: %s\n' "$orig_head"
    printf 'ORIG_HEAD still matches the old tip: %s\n' "$([[ "$orig_head" == "$old" ]] && printf yes || printf no)"
    printf 'Reason: git reset HEAD^ during the split overwrote ORIG_HEAD. Use the reflog for full recovery.\n'

    printf '\n== git range-diff --no-color <base> <old-tip> <new-tip> ==\n'
    git range-diff --no-color "$base" "$old" "$new"
  } > "$transcript" 2>&1

  local recovery_repo="$WORK_DIR/recovery-repo"
  cp -a "$repo" "$recovery_repo"
  cd "$recovery_repo"
  {
    printf 'Interactive rebase evidence — recovery after the rewrite\n'
    printf 'Generated by run-lab.sh using %s\n' "$GIT_VERSION"
    printf '\nThis copy preserves the state of the main rewrite, including ORIG_HEAD and the reflog.\n'
    printf 'The split used git reset HEAD^, so ORIG_HEAD no longer points to the pre-rebase tip.\n'
    printf '\n== Before recovery: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    printf '\n== First attempt: the ORIG_HEAD shortcut ==\n'
    run_capture "git reset --hard ORIG_HEAD" git reset --hard ORIG_HEAD
    printf '\n== After resetting to ORIG_HEAD: git log --oneline --reverse ==\n'
    git log --oneline --reverse
    printf '\nORIG_HEAD recovered only the intermediate state created while splitting the commit.\n'
    printf 'The full pre-rebase tip is still in the reflog.\n'

    printf '\n== git reflog --oneline -12 ==\n'
    git reflog --oneline -12

    printf '\n== Recover the recorded pre-rebase tip ==\n'
    run_capture "git reset --hard $old" git reset --hard "$old"
    printf '\n== After recovery: git log --oneline --reverse ==\n'
    git log --oneline --reverse
  } > "$OUT_DIR/transcript-recovery.txt" 2>&1
}

create_conflict_repo() {
  local repo="$1"
  mkdir -p "$repo/src"
  cd "$repo"
  git init -q -b main
  git config user.name "Rebase Demo"
  git config user.email "rebase-demo@example.com"
  git config core.autocrlf false
  git config core.eol lf

  cat > src/config.ini <<'EOF'
[api]
timeout = 30
retries = 2
EOF
  commit_all "Add API configuration" "10"

  cat > src/config.ini <<'EOF'
[api]
timeout = 45
retries = 2
EOF
  commit_all "Tune API timeout" "11"

  cat > src/config.ini <<'EOF'
[api]
timeout = 60
retries = 2
EOF
  commit_all "Raise timeout for batch exports" "12"
}

run_conflict_scenario() {
  local repo="$WORK_DIR/conflict-repo"
  mkdir -p "$repo"
  create_conflict_repo "$repo"
  cd "$repo"
  local transcript="$OUT_DIR/transcript-conflict.txt"

  {
    printf 'Interactive rebase evidence — reorder conflict\n'
    printf 'Generated by run-lab.sh using %s\n' "$GIT_VERSION"
    printf '\nThe original order applies Tune API timeout before Raise timeout for batch exports.\n'
    printf 'The rebase reverses those two commits.\n'

    printf '\n== Before: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    local output status
    set +e
    output="$(GIT_SEQUENCE_EDITOR="$WORK_DIR/conflict-sequence-editor.sh" \
      GIT_EDITOR=true \
      git rebase -i HEAD~2 2>&1)"
    status=$?
    set -e
    print_cmd_output "git rebase -i HEAD~2   # reordered todo list" "$output" "$status"

    if [[ $status -eq 0 || ! -d "$(git rev-parse --git-path rebase-merge)" ]]; then
      printf 'ERROR: expected the reordered rebase to stop with a conflict.\n' >&2
      return 1
    fi

    printf '\n== git status --short --branch ==\n'
    git status --short --branch

    printf '\n== git rebase --show-current-patch (first 80 lines) ==\n'
    git rebase --show-current-patch | sed -n '1,80p'

    printf '\n== Conflicted file: src/config.ini ==\n'
    cat src/config.ini

    printf '\nDuring a rebase, HEAD/ours is the state already rebuilt by the rebase; theirs is the commit being replayed.\n'
    printf 'That is the reverse of what many people expect from merge conflict terminology.\n'

    run_capture "git rebase --abort" git rebase --abort

    printf '\n== After abort: git log --oneline --reverse ==\n'
    git log --oneline --reverse
  } > "$transcript" 2>&1
}

create_exec_repo() {
  local repo="$1"
  mkdir -p "$repo/src" "$repo/tests"
  cd "$repo"
  git init -q -b main
  git config user.name "Rebase Demo"
  git config user.email "rebase-demo@example.com"
  git config core.autocrlf false
  git config core.eol lf

  cat > src/config.txt <<'EOF'
timeout = 30
EOF
  cat > tests/run.sh <<'EOF'
#!/usr/bin/env sh
if grep -q '^timeout = 0' src/config.txt; then
  echo "FAIL: timeout must never be zero"
  exit 1
fi
echo "PASS: timeout configuration is valid"
EOF
  commit_all "Add timeout check" "20"

  cat > src/config.txt <<'EOF'
timeout = 0
EOF
  commit_all "Temporarily disable timeout" "21"

  cat > src/config.txt <<'EOF'
timeout = 60
EOF
  commit_all "Restore safe timeout" "22"
}

run_exec_scenario() {
  local repo="$WORK_DIR/exec-repo"
  mkdir -p "$repo"
  create_exec_repo "$repo"
  cd "$repo"
  local transcript="$OUT_DIR/transcript-exec.txt"

  {
    printf 'Interactive rebase evidence — exec test gate\n'
    printf 'Generated by run-lab.sh using %s\n' "$GIT_VERSION"
    printf '\nThe todo list runs sh tests/run.sh after every pick.\n'
    printf 'The middle commit leaves timeout = 0, so the first exec must stop the replay.\n'

    printf '\n== Before: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    printf '\n== Todo list written by the sequence editor ==\n'
    printf 'pick   <sha> Temporarily disable timeout\n'
    printf 'exec   sh tests/run.sh\n'
    printf 'pick   <sha> Restore safe timeout\n'
    printf 'exec   sh tests/run.sh\n'

    local output status
    set +e
    output="$(GIT_SEQUENCE_EDITOR="$WORK_DIR/exec-sequence-editor.sh" \
      GIT_EDITOR=true \
      git rebase -i HEAD~2 2>&1)"
    status=$?
    set -e
    print_cmd_output "git rebase -i HEAD~2" "$output" "$status"

    if [[ $status -eq 0 || ! -d "$(git rev-parse --git-path rebase-merge)" ]]; then
      printf 'ERROR: expected the failing exec command to stop the rebase.\n' >&2
      return 1
    fi

    printf '\n== git status --short --branch ==\n'
    git status --short --branch

    run_capture "git rebase --abort" git rebase --abort

    printf '\n== After abort: git log --oneline --reverse ==\n'
    git log --oneline --reverse
  } > "$transcript" 2>&1
}

create_autosquash_repo() {
  local repo="$1"
  mkdir -p "$repo/src"
  cd "$repo"
  git init -q -b main
  git config user.name "Rebase Demo"
  git config user.email "rebase-demo@example.com"
  git config core.autocrlf false
  git config core.eol lf

  cat > README.md <<'EOF'
# autosquash-demo
EOF
  commit_all "Initial project skeleton" "30"

  cat > src/users.py <<'EOF'
def get_user(user_id):
    return {"id": user_id}
EOF
  commit_all "Add user endpoint" "31"
  local user_target
  user_target="$(git rev-parse HEAD)"

  cat > src/exporter.py <<'EOF'
def export_rows(rows):
    return rows
EOF
  commit_all "Add report exporter" "32"
  local exporter_target
  exporter_target="$(git rev-parse HEAD)"

  cat > src/users.py <<'EOF'
def get_user(user_id):
    if user_id <= 0:
        raise ValueError("invalid user id")
    return {"id": user_id}
EOF
  git add src/users.py
  GIT_AUTHOR_DATE="${AUTHOR_DATE_BASE}:33:00 +0000" \
  GIT_COMMITTER_DATE="${AUTHOR_DATE_BASE}:33:00 +0000" \
    git commit -q --fixup="$user_target"

  cat > src/users.py <<'EOF'
def get_user(user_id):
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("invalid user id")
    return {"id": user_id}
EOF
  git add src/users.py
  GIT_AUTHOR_DATE="${AUTHOR_DATE_BASE}:34:00 +0000" \
  GIT_COMMITTER_DATE="${AUTHOR_DATE_BASE}:34:00 +0000" \
  GIT_EDITOR="$WORK_DIR/autosquash-amend-editor.sh" \
    git commit -q --fixup=amend:"$user_target"

  GIT_AUTHOR_DATE="${AUTHOR_DATE_BASE}:35:00 +0000" \
  GIT_COMMITTER_DATE="${AUTHOR_DATE_BASE}:35:00 +0000" \
  GIT_EDITOR="$WORK_DIR/autosquash-reword-editor.sh" \
    git commit -q --fixup=reword:"$exporter_target"
}

run_autosquash_scenario() {
  local repo="$WORK_DIR/autosquash-repo"
  mkdir -p "$repo"
  create_autosquash_repo "$repo"
  cd "$repo"
  local transcript="$OUT_DIR/transcript-autosquash.txt"
  export CAPTURE_FILE="$WORK_DIR/autosquash-todo.txt"

  {
    printf 'Interactive rebase evidence — autosquash\n'
    printf 'Generated by run-lab.sh using %s\n' "$GIT_VERSION"
    printf '\nThe branch contains a plain fixup, an amend fixup with content, and a reword-only fixup.\n'

    printf '\n== Before: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    local output status
    set +e
    output="$(GIT_SEQUENCE_EDITOR="$WORK_DIR/autosquash-sequence-editor.sh" \
      GIT_EDITOR=true \
      GIT_COMMITTER_DATE="$FIXED_REBASE_DATE" \
      git rebase -i --autosquash HEAD~5 2>&1)"
    status=$?
    set -e
    print_cmd_output "git rebase -i --autosquash HEAD~5" "$output" "$status"

    if [[ $status -ne 0 ]]; then
      printf 'ERROR: autosquash rebase failed.\n' >&2
      return 1
    fi

    printf '\n== Todo list generated by --autosquash ==\n'
    sed -n '1,12p' "$CAPTURE_FILE"

    printf '\n== After: git log --oneline --reverse ==\n'
    git log --oneline --reverse

    printf '\n== Final messages ==\n'
    git log --reverse --format='%s' HEAD~2..HEAD
  } > "$transcript" 2>&1

  unset CAPTURE_FILE
}

main() {
  write_helper_scripts
  run_main_scenario
  run_conflict_scenario
  run_exec_scenario
  run_autosquash_scenario

  printf 'Wrote transcripts to %s\n' "$OUT_DIR"
  printf '  transcript-main.txt\n'
  printf '  transcript-recovery.txt\n'
  printf '  transcript-conflict.txt\n'
  printf '  transcript-exec.txt\n'
  printf '  transcript-autosquash.txt\n'
}

main "$@"
