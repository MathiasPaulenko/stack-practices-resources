#!/bin/bash
# FileVault status across managed Macs via the Jamf Pro API v4.
#
# Why v4: the v1 computers-inventory endpoints were deprecated 2025-06-30 and
# the response shape changed. In v4 each inventory item carries a diskEncryption
# object with fileVault2Enabled (boolean) — the old `.fileVault.diskEncryptionStatus`
# path you see in blog posts does not exist in either version.
#
# Validated against the Jamf Pro API v4 OpenAPI reference for
# GET /v4/computers-inventory (developer.jamf.com, schema excerpt pinned in
# evidence/jamf-v4-openapi-excerpt.json). NOT executed against a real Jamf
# server — test against yours before relying on it.
set -euo pipefail

JAMF_URL="https://yourorg.jamfcloud.com"
JAMF_USER="api-user"
JAMF_PASS="api-pass"

# Basic auth -> bearer token (the auth endpoint itself is still v1)
API_TOKEN=$(curl -s -u "$JAMF_USER:$JAMF_PASS" \
  -X POST "$JAMF_URL/api/v1/auth/token" | jq -r '.token')

# FileVault status fleet-wide: GENERAL for the device name, DISK_ENCRYPTION
# for fileVault2Enabled. You can also filter server-side in RSQL, e.g.
#   --get --data-urlencode 'filter=diskEncryption.fileVault2Enabled==false'
curl -s -H "Authorization: Bearer $API_TOKEN" \
  "$JAMF_URL/api/v4/computers-inventory?section=GENERAL&section=DISK_ENCRYPTION&page-size=100" |
  jq -r '.results[] | [
    .general.name,
    (.diskEncryption.fileVault2Enabled // "unknown")
  ] | @tsv'

# Always invalidate the token when done — Jamf tokens live longer than most scripts.
curl -s -o /dev/null -X POST \
  -H "Authorization: Bearer $API_TOKEN" \
  "$JAMF_URL/api/v1/auth/invalidate-token"
