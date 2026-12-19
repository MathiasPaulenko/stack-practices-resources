# Incident notes for the CAP consistency contract

Primary sources used in the guide. These are not generic outage stories; each one maps to a field that belongs in a consistency contract.

## GitHub, 21 October 2018

Source: [October 21 post-incident analysis](https://blog.github.com/news-insights/company-news/oct21-post-incident-analysis/)

- Trigger: maintenance caused loss of connectivity between the US East Coast network hub and the primary East Coast data center. Connectivity returned after 43 seconds.
- Mechanism: Orchestrator redirected writes to the West Coast. A small amount of East Coast data was not replicated west before the topology change, so writes had diverged across regions.
- Operational consequence: GitHub degraded service for 24 hours and 11 minutes while reconciling state and preserving data integrity.
- Contract lesson: failover automation must say which writes may be lost or require manual reconciliation. A partition measured in seconds can create a consistency incident measured in days.
- Contract fields exercised: `writes.loss_tolerance`, `conflicts.resolution`, `partition.user_impact`, failover fencing/verification.

## GitLab, 16 November 2017 replication-lag incident

Source: [Replication Lag from 10.2.0-RC2-ee Deploy](https://gitlab.com/gitlab-com/gl-infra/production-engineering/-/work_items/3235)

- Trigger: a large post-deployment migration updated millions of merge-request rows.
- Mechanism: PostgreSQL follower nodes could not keep up with the primary. Replication lag peaked at roughly 27 GB, and users received pages with stale or missing data.
- Operational consequence: the migration was stopped, traffic management and recovery work followed, and the team treated replica lag as a user-facing correctness problem rather than a pure database metric.
- Contract lesson: replication lag is the measurable distance between "committed" and "visible where the read happened". A lag alert without a read-consistency contract does not tell the application what to do.
- Contract fields exercised: `reads.staleness_tolerance`, `reads.target`, `partition.user_impact`, monitoring and degradation behavior.

## Kagi Assistant read-replica incident

Source: [Kagi status postmortem](https://status.kagi.com/cmlzp50lx0hjxe6gj2n4d0130)

- Trigger: maintenance on a slow PostgreSQL table was followed by read replicas falling out of sync.
- Mechanism: writes were acknowledged by the main database but missing from read replicas, so users saw Assistant threads as disappeared. The replicas recovered without manual intervention.
- Contract lesson: read-your-writes is a user-facing guarantee. If the product needs it, the contract must either pin the session to the writer or carry enough replication-position information to route the next read safely.
- Contract fields exercised: `reads.read_your_writes`, `reads.target`, `writes.rejection_tolerance`, user-visible degradation.

Note: the Kagi status page history presents the incident in February 2026 while the postmortem summary text says February 2025. The mechanism is clear either way; the guide cites it without depending on the inconsistent year.
