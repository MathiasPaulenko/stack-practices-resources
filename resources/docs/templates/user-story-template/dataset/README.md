# Public User-Story Dataset

`public-user-stories.csv` contains 40 public GitHub issues that use a recognizable user-story statement. The sample is stratified by repository: 10 rows each from `18F/cic-site`, `18F/dol-whd-14c`, `mdn/sprints`, and `alphagov/govuk-infrastructure`.

## Method

For each repository the collector:

1. Scans repository issues newest-first with the GitHub REST API.
2. Keeps issues inside a fixed creation window.
3. Detects an English `As a / I want / so that` statement in the title or body with the same parser used by `story_lint.py`.
4. Sorts matches in scan order and selects an evenly spaced sample of 10.
5. Stores metadata and boolean field classifications, not full issue bodies.

The fixed windows are in `collect_user_story_dataset.py`. The selection is deterministic for a fixed issue history; edited or deleted issues can still change reproduction results because GitHub is a live system.

## Caveats

- This is not a random sample of all software teams. It deliberately samples public repositories that use user stories in visible issue trackers.
- Boolean fields are transparent heuristics, not human truth labels. They are good enough to show gross omissions, not to judge an individual team.
- `scope_boundary_present` means the issue literally uses language such as `out of scope`, `non-goal`, or `not included`. Teams can bound scope in other systems without using those words in the issue.
- `criterion_is_testable` looks for Given/When/Then, checkboxes in the acceptance section, or observable/measurable language. It does not execute acceptance tests.
- `negative_or_edge_path_present` inspects the acceptance section when one is detected, and the whole issue otherwise. It does not count a readiness checklist merely claiming that edge cases are covered.
- `nonfunctional_constraint_addressed` accepts explicit non-functional language, an explicitly bounded time budget, or an explicit `None`/equivalent in the constraints section.
- `implementation_details_stay_out` only inspects the extracted story statement for implementation terms. It does not object to technical details elsewhere in the issue.
- `story_score` is the sum of the same ten transparent checks used by `story_lint.py`. It measures structural completeness, not user value, implementation quality, or whether the team made the right product decision.

## Regenerate

Requires the authenticated GitHub CLI:

```bash
gh auth login
python collect_user_story_dataset.py --sample-per-repo 10 --output-dir dataset
python generate_evidence_svgs.py --dataset dataset/public-user-stories.csv --summary dataset/summary.json --output-dir out
```

`summary.json` contains aggregate rates, scan counts, windows, and the extraction date.
