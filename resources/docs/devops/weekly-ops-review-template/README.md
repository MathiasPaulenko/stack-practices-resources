# Weekly Ops Review Template — Companion Resources

Downloadable files for the [Weekly Ops Review Template](https://stackpractices.com/docs/weekly-ops-review-template/) on StackPractices.

## Files

| File | What it is |
|------|------------|
| `weekly-ops-review.md` | Blank English minute. Copy it into your repo or wiki and fill it before the weekly review. |
| `weekly-ops-review.es.md` | Spanish version of the blank minute. |
| `week.example.json` | Synthetic but internally consistent week export used by the worked example. It contains incidents, paging volume, monitoring changes, service health, cost categories, one efficiency measure, risks, and actions. |
| `summarize-week.py` | Stdlib-only Python script that turns the JSON export into the “Week at a glance” table and warnings. |
| `summary.expected.md` | Exact output of `summarize-week.py week.example.json` for the checked-in fixture. |
| `render-weekly-ops-example.py` | Generates the filled Markdown minute from `week.example.json`. |
| `weekly-ops-review.example.md` | Generated worked example for the week of 2026-07-06 to 2026-07-12. Names and services are fictional; the calculations and validation are real. |
| `weekly-ops-review.bad.md` | Intentionally incomplete minute used to verify validator failures. |
| `validate-weekly-ops-review.py` | Stdlib-only validator for the EN/ES minutes that rejects missing sections, placeholders, vague owners, non-ISO due dates, and action items without a completion condition. |
| `render-evidence-assets.py` | Generates the deterministic SVG evidence assets from the fixture and coverage CSV. |
| `evidence/*.svg` | Localized desktop/tablet/mobile visual evidence: the fixture decision panels and the canonical-review coverage matrix. |
| `verify-companion.py` | Re-runs the full reproducibility chain: summary output, example rendering, SVG evidence regeneration, validator pass, and expected validator failures. |
| `coverage-matrix.csv` / `.md` | Machine-readable comparison of review fields across Google SRE, PagerDuty, Cortex, Stoa, and this template. Reviewed on 2026-12-14. |

## Usage

1. Copy `weekly-ops-review.md` into your repository or wiki.
2. Export the week’s facts into a JSON file shaped like `week.example.json`. The fixture is an input contract, not an integration: adapt the export step to PagerDuty/Opsgenie, your incident tracker, your SLO dashboard, and your cloud billing export.
3. Generate the executive table:

```bash
python summarize-week.py week.example.json
```

Expected output is checked in as `summary.expected.md`. The current fixture warns about a 5.5% cloud-cost increase, error budget falling to 42%, and 44% unactionable paging alerts.

4. Render the filled example:

```bash
python render-weekly-ops-example.py week.example.json weekly-ops-review.example.md
```

5. Validate a filled minute before closing the meeting:

```bash
python validate-weekly-ops-review.py weekly-ops-review.example.md
```

Expected result:

```text
PASS weekly-ops-review.example.md
required sections present: 10/10
new action items valid: 4/4
```

The blank template and `weekly-ops-review.bad.md` intentionally fail validation. Regenerate the visual evidence with:

```bash
python render-evidence-assets.py
```

Run the whole chain with:

```bash
python verify-companion.py
```

## Source documents used for the coverage matrix

- Google SRE, [Communications: Production Meetings](https://sre.google/sre-book/communication-and-collaboration/)
- Google SRE, [Example Production Meeting Minutes](https://sre.google/sre-book/production-meeting/)
- PagerDuty, [On-Call Review](https://docs.pagerduty.com/ops-guides/operational-reviews-guide/on-call-review)
- Cortex, [Running an OpEx Review](https://docs.cortex.io/solutions/drive-framework/running-an-opex-review)
- Stoa, [SRE Reliability Review](https://withstoa.com/templates/sre-reliability-review)

The CSV marks `partial` when a source discusses a signal but does not make it a standing field in the weekly artifact.
