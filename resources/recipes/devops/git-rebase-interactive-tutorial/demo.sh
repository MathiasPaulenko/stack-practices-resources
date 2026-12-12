#!/usr/bin/env bash
# demo.sh — Builds a toy git repository with messy history so you can
# practice the interactive-rebase rewrite from the StackPractices recipe:
# https://stackpractices.com/recipes/git-rebase-interactive-tutorial/
#
# Usage:
#   ./demo.sh            # create ./rebase-demo and print the practice guide
#   ./demo.sh --cleanup  # remove ./rebase-demo

set -euo pipefail

DEMO_DIR="rebase-demo"

if [[ "${1:-}" == "--cleanup" ]]; then
  rm -rf "$DEMO_DIR"
  echo "Removed $DEMO_DIR"
  exit 0
fi

if [[ -d "$DEMO_DIR" ]]; then
  echo "$DEMO_DIR already exists — run ./demo.sh --cleanup first" >&2
  exit 1
fi

mkdir -p "$DEMO_DIR/src/models" "$DEMO_DIR/src/api" "$DEMO_DIR/tests"
cd "$DEMO_DIR"

git init -q -b main
git config user.name "Rebase Demo"
git config user.email "rebase-demo@example.com"
git config core.autocrlf false
git config core.eol lf

AUTHOR_DATE_BASE="2026-01-05T09"

commit_all() {
  local message="$1"
  local minute="$2"
  git add .
  GIT_AUTHOR_DATE="${AUTHOR_DATE_BASE}:${minute}:00 +0000" \
  GIT_COMMITTER_DATE="${AUTHOR_DATE_BASE}:${minute}:00 +0000" \
    git commit -qm "$message"
}

# Base commit: gives HEAD~5 a valid rebase target below the messy history.
cat > README.md <<'EOF'
# rebase-demo

Toy project for practicing `git rebase -i`.
EOF
commit_all "Initial project skeleton" "00"

# Commit 1: two changes packed into one commit — the split exercise.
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

# Commits 2-3: endpoint work that belongs in the endpoint commit after the split.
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

# Commit 4: something that should never ship — the drop target.
cat > src/debug.py <<'EOF'
print("debug checkpoint")
EOF
commit_all "Add debug logging" "04"

# Commit 5: a useful change with a misleading message — the reword target.
cat > src/api/users.py <<'EOF'
from src.api.validation import validate_user_id


def get_user(user_id):
    if not validate_user_id(user_id):
        raise ValueError("invalid user id")
    return {"id": user_id, "name": "Ada"}
EOF
commit_all "Fix typo in endpoint" "05"

cat <<'GUIDE'

=== rebase-demo created ===

History (git log --oneline, newest first):

  Fix typo in endpoint              <- reword: the message hides what changed
  Add debug logging                 <- drop: should never ship
  WIP: endpoint tests               <- squash into the endpoint commit
  WIP: endpoint validation          <- squash into the endpoint commit
  Add user model and API endpoints  <- edit: split into model + endpoint
  Initial project skeleton          <- base commit, stays untouched

Practice with:  git rebase -i HEAD~5

A clean todo list for the full rewrite looks like this:

  edit   <sha> Add user model and API endpoints
  squash <sha> WIP: endpoint validation
  squash <sha> WIP: endpoint tests
  drop   <sha> Add debug logging
  reword <sha> Fix typo in endpoint

When the rebase stops at the first line, split it:

  git reset HEAD^
  git add src/models/user.py
  git commit -m "Add user model"
  git add src/api/users.py
  git commit -m "Add user API endpoint"
  git rebase --continue

Squash the two WIP commits into the endpoint commit, drop the debug file,
and reword the last commit to "Rename endpoint id parameter".

Before force-pushing a real branch, inspect the rewrite:

  git range-diff <base> <old-tip> <new-tip>

See transcript-main.txt next to demo.sh for a complete scripted run.
run-lab.sh regenerates that transcript plus the conflict, recovery, exec,
and autosquash evidence in temporary repositories.

Cleanup: ./demo.sh --cleanup

GUIDE

git log --oneline
