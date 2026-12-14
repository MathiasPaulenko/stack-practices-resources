# Weekly Ops Review: [YYYY-MM-DD] to [YYYY-MM-DD]

**Facilitator:** [name]
**Attendees:** [names/roles]
**Data sources:** [incident tracker], [monitoring/SLO dashboard], [paging tool], [cloud cost report], [deploy log]

Fill this document before the meeting. During the meeting, spend time on exceptions, decisions, and owners — not on reading tables aloud.

## 1. Previous action items

| ID | Action | Owner | Due | Status | Evidence or decision |
|---|---|---|---|---|---|
| [PA-x] | [action] | [owner] | [YYYY-MM-DD] | [Done/In progress/Blocked/Cancelled] | [link, metric, or reason] |

## 2. Week at a glance

| Metric | This week | Last week | Trend | Target |
|---|---:|---:|:---:|---|
| Incidents | [n] | [n] | [↑/↓/→] | [target] |
| SEV-1/SEV-2 incidents | [n] | [n] | [↑/↓/→] | [target] |
| Mean time to detect | [n min] | [n min] | [↑/↓/→] | [target] |
| Mean time to resolve | [n min] | [n min] | [↑/↓/→] | [target] |
| Paging alerts | [n] | [n] | [↑/↓/→] | [target] |
| Off-hours pages | [n] | [n] | [↑/↓/→] | [target] |
| Unactionable paging alerts | [%] | [%] | [↑/↓/→] | [target] |
| Cloud cost | [$ amount] | [$ amount] | [↑/↓/→] | [budget] |
| Error budget remaining | [%] | [%] | [↑/↓/→] | [floor] |

[One short paragraph: what changed this week, what needs a decision, and what is only context.]

## 3. Incidents and themes

| ID | Severity | Service | Root cause | MTTD | MTTR | Customer impact | Follow-up | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|
| [INC-x] | [SEV-x] | [service] | [cause, not symptom] | [n min] | [n min] | [users/impact/duration] | [follow-up] | [owner] | [status] |

### Themes that need action

| Theme | Occurrences | Services | Why it matters | Action |
|---|---|---|---|---|
| [pattern across incidents/alerts] | [n] | [services] | [operational consequence] | [specific action] |

## 4. Paging and alert quality

| Alert | Service | Pages | Actionable? | What happened | Decision |
|---|---|---:|---|---|---|
| [alert] | [service] | [n] | [Yes/No] | [outcome] | [keep/tune/remove/silence until date] |

### Non-paging signals worth acting on

| Signal | Service | Why it matters | Action |
|---|---|---|---|
| [metric/event that did not page] | [service] | [risk or explanatory value] | [action] |

## 5. Monitoring changes and silences

| Change | Alert/service | Owner | Reason | Review date |
|---|---|---|---|---|
| [created/updated/silenced/removed] | [alert or service] | [owner] | [why] | [YYYY-MM-DD] |

## 6. Planned production changes

| Change | Service/window | Risk | Rollback or mitigation | Owner |
|---|---|---|---|---|
| [change] | [service — window] | [Low/Medium/High + why] | [rollback trigger or mitigation] | [owner] |

## 7. Service health and error budgets

| Service | SLO | Actual | Error budget left | Saturation | Trend | Decision |
|---|---|---|---|---|---|---|
| [service] | [target] | [actual] | [%] | [CPU/memory/pool/disk peak] | [↑/↓/→ + burn note] | [proceed/restrict/freeze/exception] |

## 8. Cloud cost

| Category | This week | Last week | Delta | Budget | Notes |
|---|---:|---:|---:|---:|---|
| [compute/storage/transfer/managed service] | [$ amount] | [$ amount] | [%] | [$ amount] | [driver] |

### Efficiency measure, if the team already has one

| Measure | This week | Last week | Target | Notes |
|---|---:|---:|---|---|
| [cost per 1M requests/active customer/etc.] | [$ amount] | [$ amount] | [target] | [why it moved] |

### Cost drivers and actions

| Driver | Evidence | Action | Owner | Due |
|---|---|---|---|---|
| [cost driver] | [usage/billing evidence] | [specific action] | [owner] | [YYYY-MM-DD] |

## 9. Risks and escalations

| Risk | Signal | Impact | Mitigation | Owner | Escalation |
|---|---|---|---|---|---|
| [risk] | [metric/event] | [what breaks if ignored] | [mitigation] | [owner] | [who/when to escalate] |

## 10. New action items

| Priority | Action | Owner | Due | Done means |
|---|---|---|---|---|
| [P1/P2/P3] | [specific action] | [owner] | [YYYY-MM-DD] | [verifiable completion condition] |
