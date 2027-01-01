#!/usr/bin/env python3
"""Generate the endpoint-control verification matrix from pinned osquery specs.

The curation below (which osquery table verifies which control) is editorial.
The availability of every table on every platform is NOT editorial — it is
computed from the pinned osquery 5.24.1 spec files, so the matrix cannot claim
a verification path that osquery does not build for that platform. Run:

    python build_platform_matrix.py

Regenerates osquery-endpoint-matrix.json in place. Output is deterministic:
sorted keys, no timestamps. Provenance lives in the fixed fields of the
document itself (osquery version, spec source).
"""

from __future__ import annotations

import json
from pathlib import Path

from validate_queries import DIR_PLATFORMS, SKIP_DIRS, SPECS_DIR, load_specs

PLATFORMS = ["windows", "macos", "linux"]

# Control -> per-platform verification candidate. table=None means the curation
# claims there is no osquery core verification path on that platform; the
# generator checks the positive claims against the specs (a claim that names a
# table the platform does not build fails the build).
CURATION = [
    {
        "control": "Full-disk encryption",
        "windows": {
            "table": "bitlocker_info",
            "notes": "conversion_status=1 and protection_status=1 means encrypted and protected. Requires elevated osquery — the BitLocker WMI provider refuses unprivileged queries and returns zero rows.",
        },
        "macos": {
            "table": "disk_encryption",
            "notes": "Join to mounts on de.name = m.device_alias to attribute rows to filesystems. filevault_status is macOS-only.",
        },
        "linux": {
            "table": "disk_encryption",
            "notes": "Same table as macOS; LUKS/dm-crypt state. Join to mounts for attribution.",
        },
    },
    {
        "control": "Host firewall enabled",
        "windows": {
            "table": None,
            "notes": "windows_firewall_rules lists rules but not whether the firewall profile is enabled. Verify through the MDM/Defender compliance report instead.",
        },
        "macos": {
            "table": "alf",
            "notes": "global_state: 0 off, 1 on with exceptions, 2 block all inbound. allow_signed_enabled, firewall_unload and logging_option are not supported on macOS 15+.",
        },
        "linux": {
            "table": "iptables",
            "notes": "Rules are visible; whether they are the enforced policy depends on the distro firewall layer (ufw, firewalld, nftables). Treat as partial verification.",
        },
    },
    {
        "control": "EDR/AV agent running",
        "windows": {
            "table": "processes",
            "notes": "Match process names per vendor: MsMpEng (Defender), csagent (CrowdStrike), SentinelAgent (SentinelOne). Presence of the process is necessary, not sufficient — pair with the vendor console.",
        },
        "macos": {
            "table": "processes",
            "notes": "Same query, vendor-specific names.",
        },
        "linux": {
            "table": "processes",
            "notes": "Same query, vendor-specific names.",
        },
    },
    {
        "control": "Supported, patched OS",
        "windows": {
            "table": "os_version",
            "notes": "name/version/build per host. Patch level itself is not in osquery core — use the MDM or patch tooling report.",
        },
        "macos": {
            "table": "os_version",
            "notes": "Same.",
        },
        "linux": {
            "table": "os_version",
            "notes": "Same.",
        },
    },
    {
        "control": "Removable media control",
        "windows": {
            "table": None,
            "notes": "usb_devices does not exist on Windows and osquery core has no equivalent. Use EDR or device-control tooling.",
        },
        "macos": {
            "table": "usb_devices",
            "notes": "Currently attached devices only — no history. Columns are model and serial (not product/serial_number).",
        },
        "linux": {
            "table": "usb_devices",
            "notes": "Same as macOS.",
        },
    },
    {
        "control": "Approved software only",
        "windows": {
            "table": "programs",
            "notes": "Installed programs inventory; diff against the approved list.",
        },
        "macos": {
            "table": "apps",
            "notes": "Installed applications inventory; diff against the approved list.",
        },
        "linux": {
            "table": None,
            "notes": "No single osquery core table covers all Linux package managers and manual installs. Use the distro package inventory (deb/rpm tables exist per-family) or fleet tooling.",
        },
    },
    {
        "control": "Local admin rights restricted",
        "windows": {
            "table": "users",
            "notes": "Local accounts inventory. Group membership needs a join or a privileged agent — treat as partial and pair with the MDM report.",
        },
        "macos": {
            "table": "users",
            "notes": "Same caveat.",
        },
        "linux": {
            "table": "users",
            "notes": "Same caveat; sudoers is not an osquery core table.",
        },
    },
    {
        "control": "Screen lock / session locking",
        "windows": {
            "table": None,
            "notes": "No osquery core table for lock timeout policy. Enforce and report through the MDM profile.",
        },
        "macos": {
            "table": None,
            "notes": "Same — MDM profile territory.",
        },
        "linux": {
            "table": None,
            "notes": "Same — desktop-environment dependent.",
        },
    },
    {
        "control": "Remote wipe capability",
        "windows": {
            "table": None,
            "notes": "Management-plane capability, not endpoint state. Verify in the MDM console with a drill.",
        },
        "macos": {
            "table": None,
            "notes": "Same.",
        },
        "linux": {
            "table": None,
            "notes": "Same.",
        },
    },
]


def main() -> int:
    tables = load_specs(SPECS_DIR)
    problems: list[str] = []
    controls_out = []

    for entry in CURATION:
        verification = {}
        for platform in PLATFORMS:
            claim = entry[platform]
            table = claim["table"]
            if table is None:
                verification[platform] = {
                    "method": None,
                    "available": False,
                    "notes": claim["notes"],
                }
                continue
            spec = tables.get(table)
            if spec is None:
                problems.append(f"{entry['control']}/{platform}: table `{table}` not in specs")
                continue
            if platform not in spec.platforms:
                problems.append(
                    f"{entry['control']}/{platform}: table `{table}` not built for {platform} "
                    f"(builds for {sorted(spec.platforms)})"
                )
                continue
            verification[platform] = {
                "method": "osquery",
                "table": table,
                "available": True,
                "notes": claim["notes"],
            }
        controls_out.append({"control": entry["control"], "verification": verification})

    if problems:
        for problem in problems:
            print(f"ERROR: {problem}")
        print("\nMatrix NOT written — curation contradicts the pinned specs.")
        return 1

    document = {
        "osqueryVersion": "5.24.1",
        "specSource": "github.com/osquery/osquery, specs/ tree at tag 5.24.1, pinned in specs/osquery-5.24.1/",
        "platforms": PLATFORMS,
        "controls": controls_out,
    }
    out = Path(__file__).parent / "osquery-endpoint-matrix.json"
    out.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    available = sum(
        1 for c in controls_out for p in PLATFORMS if c["verification"][p]["available"]
    )
    total = len(controls_out) * len(PLATFORMS)
    print(f"Wrote {out.name}: {len(controls_out)} controls, {available}/{total} control-platform pairs verifiable in osquery core")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
