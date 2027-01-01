# Endpoint Device Security Checklist

The standalone copy-paste artifact. The verification queries and scripts each
group references live in this same directory — `queries/endpoint-compliance.sql`
is validated against the pinned osquery 5.24.1 specs by `validate_queries.py`.

## 1. Device Configuration

- [ ] The OS is a supported release that still gets security patches.
- [ ] Automatic OS updates are turned on.
- [ ] Screen locks after a short period of inactivity.
- [ ] Strong password, PIN, or biometric authentication is required.
- [ ] Disk encryption covers the whole drive.
- [ ] The OS firewall runs.
- [ ] Guest and unused accounts are disabled.
- [ ] Remote wipe capability is configured.
- [ ] Device shows up in the MDM or endpoint management console.
- [ ] Location services stay off, or restricted to what the job needs.

Verify: osquery encryption + `os_version` queries where the matrix allows;
MDM compliance report for firewall state on Windows and screen-lock policy.

## 2. Identity and Access

- [ ] Every corporate account has MFA turned on.
- [ ] SSO covers whatever accounts it can.
- [ ] Local administrator privileges are restricted.
- [ ] Corporate credentials are never shared with personal accounts.
- [ ] The approved password manager is set up and in use.
- [ ] Remote access goes through the VPN or the zero-trust client.

Verify: IdP enrollment reports for MFA; MDM report for admin rights;
`ssh-passphrase-audit.sh` on developer workstations.

## 3. Software and Applications

- [ ] Nothing unapproved gets installed.
- [ ] Application whitelisting or store restrictions are enforced.
- [ ] Antivirus or EDR agent is installed and active.
- [ ] Browser runs the latest release with the approved security extensions.
- [ ] Unused and default applications are removed.
- [ ] Work apps self-update.

Verify: `programs`/`apps` inventory diff (Windows/macOS — Linux is fragmented);
EDR/AV process query for the agent-running check.

## 4. Network and Data Protection

- [ ] Nobody hits public Wi-Fi without the VPN on.
- [ ] Bluetooth on only when there's a real need for it.
- [ ] USB and removable media use is restricted or monitored.
- [ ] Sensitive data is stored in approved cloud locations, not locally.
- [ ] Cloud sync limited to the approved corporate tools.
- [ ] Backups are configured and encrypted.

Verify: `usb_devices` on macOS/Linux only — Windows needs EDR or
device-control tooling. Restore test on a sample of machines for backups.

## 5. Monitoring and Incident Response

- [ ] EDR agent is reporting to the security team.
- [ ] Device compliance status is visible in the management console.
- [ ] Alerts for lost or stolen devices are configured.
- [ ] Every user knows the route to report a lost device or a suspected compromise.
- [ ] Offboarding process revokes access and wipes corporate data.

Verify: last-seen timestamps in the EDR console, quarterly remote-wipe drill,
offboarding dry run. None of this is endpoint-queryable — it lives in the
management plane.

---

Exceptions: every deviation gets a written risk acceptance with an owner and
an expiry date. If a control doesn't apply, write "N/A: reason" next to it and
date it — never delete items silently.
