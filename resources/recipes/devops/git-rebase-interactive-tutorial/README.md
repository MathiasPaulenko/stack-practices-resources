# Interactive Git Rebase — Practice Demo

Companion code for the StackPractices recipe:
https://stackpractices.com/recipes/git-rebase-interactive-tutorial/

## What's inside

| File | Purpose |
|---|---|
| `demo.sh` | Builds a toy git repo (`rebase-demo/`) with the same messy history used in the recipe, then prints the rewrite plan. |
| `run-lab.sh` | Runs the rewrite, conflict, recovery, `exec` gate, and autosquash scenarios in temporary repos. Regenerates all transcripts. |
| `make_charts.py` | Checks the rewrite hashes against `transcript-main.txt`, then regenerates the responsive EN/ES SVG map used by the recipe. |
| `capture-rebase-todo-gif.sh` + `Dockerfile.capture` | Rebuilds `rebase-demo`, records the real `git rebase -i` editor session with asciinema/tmux, and renders it with agg. |
| `git-rebase-interactive-todo.cast` / `.gif` | The recorded todo-list edit: `pick` becomes `edit`, `squash`, `squash`, `drop`, and `reword`, then Git stops at the split point. |
| `transcript-main.txt` | Full before/after evidence for the main rewrite, including split, squash, drop, reword, and `range-diff`. |
| `transcript-recovery.txt` | Shows why `ORIG_HEAD` is not enough after a split that uses `git reset HEAD^`, then recovers through the reflog. |
| `transcript-conflict.txt` | Real reorder conflict, `git rebase --show-current-patch`, conflict markers, and `--abort`. |
| `transcript-exec.txt` | Real `exec` test gate stopping the replay when an intermediate commit breaks the check. |
| `transcript-autosquash.txt` | Autosquash todo list and final history for plain fixup, `--fixup=amend:`, and `--fixup=reword:`. |

## Practice manually

1. Run `./demo.sh` — it creates `rebase-demo/` with this history:

```text
Fix typo in endpoint
Add debug logging
WIP: endpoint tests
WIP: endpoint validation
Add user model and API endpoints
Initial project skeleton
```

2. `cd rebase-demo` and run `git rebase -i HEAD~5`.
3. Use the todo plan printed by the script:
   - `edit` the combined model/API commit, then split it with `git reset HEAD^` and two commits.
   - `squash` both endpoint WIP commits into the endpoint half.
   - `drop` the debug commit.
   - `reword` the last commit as `Rename endpoint id parameter`.
4. Inspect the rewrite with `git range-diff <base> <old-tip> <new-tip>` before force-pushing a real branch.
5. `./demo.sh --cleanup` removes the practice repo.

## Regenerate the evidence

```bash
./run-lab.sh
```

The script builds temporary repos, executes the scenarios for real, removes the repos, and rewrites the five `transcript-*.txt` files in this directory. Timestamps are fixed so the exercise is repeatable.

## Regenerate the visuals

```bash
python make_charts.py

docker build -f Dockerfile.capture -t git-rebase-gif-capture .
docker run --rm -t -v "$PWD:/out" git-rebase-gif-capture
```

`make_charts.py` writes the SVGs into the sibling `stack-practices-web` checkout when it exists, or into `generated/` otherwise. The Docker command rewrites `git-rebase-interactive-todo.cast` and `.gif` here. On Git Bash for Windows, mount the output directory with `-v "$(pwd -W):/out"`.

Requires: git 2.32+ (for `--fixup=amend:` / `--fixup=reword:`), bash. The GIF capture also needs Docker.
