#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 <cloudfront|cloudflare|fastly> <path-or-key>" >&2
  echo "Env: CF_DISTRIBUTION_ID | CF_ZONE_ID+CF_API_TOKEN | FASTLY_SERVICE_ID+FASTLY_API_TOKEN" >&2
  echo "Set FASTLY_SOFT_PURGE=1 to mark Fastly content stale instead of removing it." >&2
  exit 2
}

if [[ $# -ne 2 ]]; then
  usage
fi

provider="$1"
target="$2"

case "$provider" in
  cloudfront)
    : "${CF_DISTRIBUTION_ID:?set CF_DISTRIBUTION_ID}"
    aws cloudfront create-invalidation \
      --distribution-id "${CF_DISTRIBUTION_ID}" \
      --paths "${target}"
    ;;
  cloudflare)
    : "${CF_ZONE_ID:?set CF_ZONE_ID}"
    : "${CF_API_TOKEN:?set CF_API_TOKEN}"
    curl --fail-with-body -sS -X POST "https://api.cloudflare.com/client/v4/zones/${CF_ZONE_ID}/purge_cache" \
      -H "Authorization: Bearer ${CF_API_TOKEN}" \
      -H "Content-Type: application/json" \
      --data "{\"files\":[\"${target}\"]}"
    ;;
  fastly)
    : "${FASTLY_SERVICE_ID:?set FASTLY_SERVICE_ID}"
    : "${FASTLY_API_TOKEN:?set FASTLY_API_TOKEN}"
    args=(
      -X POST "https://api.fastly.com/service/${FASTLY_SERVICE_ID}/purge/${target}"
      -H "Fastly-Key: ${FASTLY_API_TOKEN}"
    )
    if [[ "${FASTLY_SOFT_PURGE:-0}" == "1" ]]; then
      args+=(-H "Fastly-Soft-Purge: 1")
    fi
    curl --fail-with-body -sS "${args[@]}"
    ;;
  *)
    echo "Unknown provider: $provider" >&2
    usage
    ;;
esac
