# RBAC Policy — [Organization / System Name]

> Fill in the bracketed placeholders. Keep this document next to `rbac-matrix.csv`; the matrix is the source of truth for role-to-system access.

## 1. Purpose and Scope

This policy governs access to **[systems, environments, and data classifications]**. It applies to employees, contractors, and service accounts. Access is granted through named roles only. Direct grants outside the approved role matrix require a written exception approved by **[risk committee / security team]**.

## 2. Source of Truth

The authoritative access model is `rbac-matrix.csv`. Each row defines one role-to-system entitlement with owner, approval, MFA requirement, provisioning method, review cadence, business justification, and expiry or exception reference.

The matrix is version-controlled with this policy. Changes to either file require review by **[policy owner]** and the system owner affected by the change.

## 3. Role Design Rules

- Roles describe functions, not people or job titles.
- Each system uses the smallest practical set of roles; start with three to five.
- `read` access can be broad where data classification allows it. Production write, approve, manage, and admin access require explicit approval.
- `admin` is reserved for security operations and break-glass recovery. Permanent admin use for daily work is a review finding.
- Service accounts use named roles, have an owning team, and include a purpose in the matrix.

## 4. Assignment Rules

| Rule | Requirement |
|------|-------------|
| Least privilege | Users receive the minimum role rows needed for current duties. |
| Approval | Every assignment has a documented approver and ticket. |
| Separation of duties | Forbidden role pairs are defined in `sod-conflicts.csv` and checked before approval. |
| Time-bound access | Contractors, temporary elevation, and exceptions have an expiry date. |
| One privileged identity | Admin and security work uses a separate privileged account, never the daily-use account. |
| Revocation on change | Roles are revoked the same day a user changes teams or leaves. |

## 5. Separation of Duties

The forbidden pairs for this system are maintained in `sod-conflicts.csv`. At minimum, no user may both operate production deployments and approve those deployments. Security administrators must not certify their own control operation. Auditors never receive write access to the systems they audit.

## 6. Access Request Workflow

| Step | Action | Owner | Evidence |
|------|--------|-------|----------|
| 1 | Requester submits business justification | Requester | Ticket |
| 2 | Manager or system owner approves | Approver | Approval in ticket |
| 3 | IAM/platform team provisions through the method in the matrix | IAM team | Provisioning record |
| 4 | Assignment is logged in the access register | IAM team | Register row |
| 5 | Drift validation runs before each review | System owner | Validator output |

Emergency requests may bypass the SLA, never the record. A time-bound grant must be logged within 24 hours and expire automatically.

## 7. Review and Evidence

| Activity | Frequency | Owner | Evidence |
|----------|-----------|-------|----------|
| Privileged access review | Quarterly | System owner | Attestation plus validator output |
| Role matrix review | Quarterly | Policy owner | Updated matrix diff |
| Service account review | Quarterly | Service owner | Owner/purpose confirmation |
| Exception review | Monthly | Risk owner | Exception register |
| Role model redesign | Annually | Security team | Approved matrix change |

Store the access register, exception register, review attestations, and validator output where auditors can retrieve them. The [access-control review process] defines certification mechanics; this policy defines the target model being certified.

## 8. Offboarding and Transfers

When HR marks a departure or team transfer, all role assignments tied to the old function end the same day. Deprovisioning should happen through the identity provider or provisioning method named in the matrix. Manual removal is a fallback and requires same-day confirmation in the access register.

## 9. Break-Glass Access

Break-glass access uses dedicated sealed accounts, not daily user accounts. Every use alerts security, creates an incident record, and receives a post-incident review within 24 hours. Break-glass credentials are tested at least quarterly without using them for routine work.

## 10. Exceptions

Exceptions require a written record in the exception register: requester, role, system, compensating control, approver, approval date, expiry date, and status. An exception without an expiry date is treated as a failed control.

---

**Document owner:** [name/team]  
**Matrix owner:** [name/team]  
**Last review:** [date]  
**Next review:** [date]
