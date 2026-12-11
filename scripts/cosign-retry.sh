#!/usr/bin/env bash
# Retry only idempotent publication; never turn a failed signature into success.
set -euo pipefail
cosign=${M7_COSIGN:-cosign}
case ${1:-} in
  sign|attest) ;;
  *) echo "Nur sign/attest sind fuer die begrenzte Wiederholung zugelassen." >&2; exit 2 ;;
esac
command -v "$cosign" >/dev/null || { echo "cosign fehlt" >&2; exit 2; }
delays=(15 30 60)
for attempt in 0 1 2 3; do
  if "$cosign" "$@"; then
    exit 0
  else
    result=$?
  fi
  if (( attempt == 3 )); then
    echo "Sigstore-Publikation nach vier Versuchen fehlgeschlagen." >&2
    exit "$result"
  fi
  delay=${delays[$attempt]}
  echo "Sigstore-Publikation fehlgeschlagen; erneuter Versuch in ${delay}s." >&2
  sleep "$delay"
done
