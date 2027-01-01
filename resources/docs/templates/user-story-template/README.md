# User Story Template — Companion Resources

Downloadable artifacts for the [User Story Template](https://stackpractices.com/docs/user-story-template/) on StackPractices.

The useful unit is not just the three-line story. It is the readiness loop: write a thin slice → state observable confirmation → bound the scope → lint the result → compare it with what public backlog items actually omit.

## Files

### Template, example, and variants

| File | What it is |
|------|------------|
| `user-story-template.md` | Copy-paste English Markdown template: canonical story, acceptance criteria, constraints, out-of-scope, open questions, and readiness check. |
| `user-story-template.es.md` | Spanish version of the same template. The linter understands the Spanish story format and headings. |
| `filled-example-push-notifications.md` | Filled English example. It deliberately keeps implementation choices out of the story statement instead of turning the card into a mini-spec. |
| `examples/filled-example-order-alerts.es.md` | Spanish version of the same filled example. |
| `examples/bad-story-mini-spec.md` | Broken fixture: generic role, implementation work inside the story, vague acceptance criteria, and no scope boundary. |
| `variants/bug-story-template.md` / `.es.md` | Bug variant that preserves expected user behavior, observed behavior, frequency, and regression boundary. |
| `variants/enabler-story-template.md` / `.es.md` | Enabler or technical-debt variant framed around the consumer of the capability and a measurable operational outcome. |
| `variants/spike-story-template.md` / `.es.md` | Investigation variant with decision question, timebox, evidence requirements, and explicit next action. |
| `trackers/github-user-story-form.yml` | GitHub issue form. Copy to `.github/ISSUE_TEMPLATE/user-story.yml`. |
| `trackers/jira-user-story-template.md` | Jira-flavored Markdown/wiki markup version for issue descriptions. |
| `case-studies.md` / `case-studies.es.md` | Four real public GitHub stories repaired into thinner, more testable cards, with source links. |

### Linter and fixtures

| File | What it is |
|------|------------|
| `story_lint.py` | Dependency-free Python heuristic that scores a completed Markdown user story from 0 to 10. Unresolved placeholders are blocking even when the numeric score is high. |
| `lint-output.good.txt` | Captured passing output for the English fixture. |
| `lint-output.good.es.txt` | Captured passing output for the Spanish fixture. |
| `lint-output.bad.txt` | Captured failing output for the mini-spec fixture. |
| `lint-output.blank-template.txt` | Captured output showing that the blank English template fails until placeholders are replaced. |
| `lint-output.blank-template.es.txt` | Same blocking behavior for the blank Spanish template. |
| `tests/` | Stdlib `unittest` suite covering extraction, fixtures, sampling, dataset consistency, and generated SVGs. |

### Public-story dataset and evidence

| File | What it is |
|------|------------|
| `collect_user_story_dataset.py` | Reproducible collector for the public GitHub dataset. Requires `gh auth login`. It scans fixed repositories and creation windows, selects evenly spaced matches, and stores metadata plus boolean classifications rather than full bodies. |
| `dataset/public-user-stories.csv` | Row-level dataset: 40 public stories, 10 per repository. |
| `dataset/summary.json` | Aggregate field and failure rates, scan counts, windows, and extraction date. |
| `dataset/README.md` | Sampling method and caveats. Read it before quoting percentages. |
| `generate_evidence_svgs.py` | Generates the corpus failure-rate and readiness-score SVGs used in the article from the CSV and summary. |
| `out/user-story-corpus-failures*.svg` | Generated desktop/mobile English/Spanish graphics for omission rates. |
| `out/user-story-readiness-scores*.svg` | Generated desktop/mobile English/Spanish graphics showing each sampled issue's structural lint score, repository means, and the 8/10 threshold. |

## Quick start

### 1. Fill the template

```bash
cp user-story-template.md STORY-123-order-status-alerts.md
```

Replace every bracketed placeholder. If a constraint does not apply, write `None beyond existing team standards` instead of leaving the section blank.

### 2. Lint before refinement

```bash
python story_lint.py STORY-123-order-status-alerts.md
```

The passing threshold is 8/10, but placeholder text is blocking at any score. Try the fixtures:

```bash
python story_lint.py filled-example-push-notifications.md
python story_lint.py examples/bad-story-mini-spec.md
python story_lint.py user-story-template.md
```

Expected results: pass, fail, fail. The blank template fails on purpose.

### 3. Install the tracker version

GitHub:

```bash
mkdir -p .github/ISSUE_TEMPLATE
cp trackers/github-user-story-form.yml .github/ISSUE_TEMPLATE/user-story.yml
```

The form requires the story, acceptance criteria, out-of-scope field, and readiness confirmations. The `user-story` label is applied only if that label exists in the repository.

Jira:

Copy `trackers/jira-user-story-template.md` into the issue description template or automation that creates stories. Jira does not enforce individual Markdown fields, so use the linter or review convention for quality control.

### 4. Run tests

```bash
python -m unittest discover -s tests -v
```

### 5. Regenerate the dataset and graphics

```bash
gh auth login
python collect_user_story_dataset.py --sample-per-repo 10 --output-dir dataset
python generate_evidence_svgs.py --dataset dataset/public-user-stories.csv --summary dataset/summary.json --output-dir out
```

## Related

- Doc: https://stackpractices.com/docs/user-story-template/
- Doc (ES): https://stackpractices.com/es/docs/user-story-template/
