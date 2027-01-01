-- Endpoint compliance queries for osquery.
-- Validated against the osquery 5.24.1 table specs pinned in specs/osquery-5.24.1/
-- Run the validator before trusting any edit:
--   python validate_queries.py queries/endpoint-compliance.sql
--
-- How host attribution actually works: osquery runs each query ON the host, so
-- every row is already host-scoped. Most tables have no host-uuid column, and
-- there is nothing to join system_info on — when results centralize, the fleet
-- platform (Fleet, osqueryd over TLS, your EDR) tags each row with the host.
--
-- Platform tags: [all] [windows] [macos] [linux] [macos+linux]

-- [windows] BitLocker status of the system drive
-- Compliant when conversion_status = 1 AND protection_status = 1.
-- REQUIRES elevated osquery: the BitLocker WMI provider refuses unprivileged
-- queries and returns zero rows — which looks exactly like "nothing to report".
-- Fleet agents run as SYSTEM, so this works there; a manual unprivileged scan
-- silently tells you nothing.
SELECT drive_letter, conversion_status, protection_status, encryption_method, percentage_encrypted
FROM bitlocker_info
WHERE drive_letter = 'C:';

-- [macos+linux] Encryption status of the root filesystem
-- disk_encryption.name is a disk device alias, so join it to mounts.device_alias
-- to know which mount each row describes. This table does not exist on Windows.
SELECT m.path, m.device, de.encryption_status
FROM mounts m
JOIN disk_encryption de ON de.name = m.device_alias
WHERE m.path = '/';

-- [macos] Application Layer Firewall state
-- global_state: 0 = off, 1 = on with exceptions, 2 = on blocking all inbound.
-- Several alf columns are not supported on macOS 15+ (see the pinned spec);
-- global_state and stealth_enabled remain.
SELECT global_state, stealth_enabled
FROM alf;

-- [all] EDR/AV agent process running — adapt the names to whatever your fleet runs
-- csagent = CrowdStrike, SentinelAgent = SentinelOne, MsMpEng = Microsoft Defender.
-- Compliant when this returns at least one row.
SELECT name, pid
FROM processes
WHERE name LIKE '%csagent%'
   OR name LIKE '%SentinelAgent%'
   OR name LIKE '%MsMpEng%';

-- [macos+linux] Removable USB devices attached right now
-- usb_devices does not exist on Windows and osquery core has no Windows
-- equivalent — use your EDR or device-control tooling there. Columns are
-- `model` and `serial`, not the `product`/`serial_number` you see in blog posts.
SELECT vendor, model, serial
FROM usb_devices
WHERE removable = 1;

-- [all] OS version baseline
SELECT name, version, build, platform
FROM os_version;
